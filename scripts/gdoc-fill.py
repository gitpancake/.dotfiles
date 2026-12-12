#!/usr/bin/env python3
"""gdoc-fill — fill a Google Docs template, no MCP.

Template filling is a fixed transform, so it goes through the REST APIs directly
rather than an agent holding a Docs tool schema: copy the template (Drive
files.copy), then one documents.batchUpdate of replaceAllText requests. Server
side matching means a placeholder split across styled text runs still matches,
which index-based edits get wrong.

Subcommands:
  scan   list the {{placeholders}} a template contains
  fill   copy the template and substitute values, print "<docId>\\t<url>"

Placeholders are {{name}} by default; --open/--close take any delimiter pair.

Auth resolves in this order:
  1. gdoc-fill.sa.json beside this script (or --sa-key) - a service account key.
     The assertion is signed with openssl, so no crypto library is needed, and
     iat comes from the token endpoint's Date header because a skewed local
     clock otherwise gets every JWT rejected as "not in a reasonable timeframe".
  2. gcloud Application Default Credentials.

A service account needs no OAuth consent screen, which is why it is first: the
drive and documents scopes are restricted, and Google blocks gcloud's built-in
ADC client from requesting them ("This app is blocked"). Share each template or
its folder with the service account address as Editor.

Service accounts have no Drive storage, so they cannot own a new file: `fill`
must run --in-place against a copy you made yourself. Copying needs user
credentials, which means an OAuth client of your own (Desktop app, downloaded to
gdoc-fill.client.json, passed to `gcloud auth application-default login
--client-id-file=...`), or a Workspace account with shared drives.

Exit nonzero on any hard failure. Diagnostics go to stderr.
API shape: https://developers.google.com/workspace/docs/api/reference/rest
"""

from __future__ import annotations

import argparse
import base64
import email.utils
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

SA_KEY = Path(__file__).resolve().parent / "gdoc-fill.sa.json"
SCOPES = "https://www.googleapis.com/auth/drive https://www.googleapis.com/auth/documents"
DOCS_API = "https://docs.googleapis.com/v1/documents"
DRIVE_API = "https://www.googleapis.com/drive/v3/files"
DOC_ID_IN_URL = re.compile(r"/document/d/([A-Za-z0-9_-]+)")


def fail(message: str) -> None:
    print(f"gdoc-fill: {message}", file=sys.stderr)
    sys.exit(1)


def b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def sign_rs256(signing_input: str, private_key: str) -> str:
    handle, key_path = tempfile.mkstemp()
    try:
        with os.fdopen(handle, "w") as pem:
            os.chmod(key_path, 0o600)
            pem.write(private_key)
        signed = subprocess.run(
            ["openssl", "dgst", "-sha256", "-sign", key_path],
            input=signing_input.encode(),
            capture_output=True,
            check=True,
        )
    except subprocess.CalledProcessError as exc:
        fail(f"openssl could not sign the assertion ({exc.stderr.decode().strip()})")
    finally:
        os.unlink(key_path)
    return b64url(signed.stdout)


def server_now(token_uri: str) -> int:
    request = urllib.request.Request(token_uri, method="HEAD")
    try:
        with urllib.request.urlopen(request) as response:
            served = response.headers.get("Date")
    except urllib.error.HTTPError as exc:
        served = exc.headers.get("Date")
    except urllib.error.URLError:
        served = None
    if not served:
        return int(time.time())
    return int(email.utils.parsedate_to_datetime(served).timestamp())


def service_account_token(key_path: Path) -> str:
    key = json.loads(key_path.read_text())
    issued = server_now(key["token_uri"]) - 10
    claims = {
        "iss": key["client_email"],
        "scope": SCOPES,
        "aud": key["token_uri"],
        "iat": issued,
        "exp": issued + 3000,
    }
    header = b64url(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
    payload = b64url(json.dumps(claims).encode())
    signing_input = f"{header}.{payload}"
    assertion = f"{signing_input}.{sign_rs256(signing_input, key['private_key'])}"

    form = urllib.parse.urlencode(
        {
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "assertion": assertion,
        }
    ).encode()
    request = urllib.request.Request(key["token_uri"], data=form, method="POST")
    try:
        with urllib.request.urlopen(request) as response:
            return json.loads(response.read())["access_token"]
    except urllib.error.HTTPError as exc:
        fail(f"token exchange rejected the assertion\n{exc.read().decode()}")


def user_token() -> str:
    try:
        completed = subprocess.run(
            ["gcloud", "auth", "application-default", "print-access-token"],
            capture_output=True,
            text=True,
            check=True,
        )
    except FileNotFoundError:
        fail("gcloud not on PATH")
    except subprocess.CalledProcessError as exc:
        fail(f"no application default credentials ({exc.stderr.strip()})")
    return completed.stdout.strip()


def resolve_key(key_path: str | None) -> Path | None:
    chosen = Path(key_path) if key_path else SA_KEY
    if key_path and not chosen.exists():
        fail(f"no such key file: {chosen}")
    return chosen if chosen.exists() else None


def access_token(key_path: str | None = None) -> str:
    key = resolve_key(key_path)
    return service_account_token(key) if key else user_token()


def api(token: str, url: str, method: str = "GET", body: dict | None = None) -> dict:
    payload = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=payload, method=method)
    request.add_header("Authorization", f"Bearer {token}")
    if payload is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request) as response:
            return json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")
        fail(f"{method} {urllib.parse.urlsplit(url).path} -> {exc.code}\n{detail}")
    except urllib.error.URLError as exc:
        fail(f"network error: {exc.reason}")


def document_id(reference: str) -> str:
    match = DOC_ID_IN_URL.search(reference)
    return match.group(1) if match else reference


def document_text(document: dict) -> str:
    runs: list[str] = []

    def walk(node: object) -> None:
        if isinstance(node, dict):
            run = node.get("textRun")
            if isinstance(run, dict) and isinstance(run.get("content"), str):
                runs.append(run["content"])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(document)
    return "".join(runs)


def placeholder_pattern(opener: str, closer: str) -> str:
    return re.escape(opener) + r"\s*(.+?)\s*" + re.escape(closer)


def placeholders(text: str, pattern: str) -> list[str]:
    seen: dict[str, None] = {}
    for match in re.finditer(pattern, text, re.S):
        seen.setdefault(match.group(1), None)
    return list(seen)


def load_values(args: argparse.Namespace) -> dict[str, str]:
    values: dict[str, str] = {}
    if args.values:
        source = sys.stdin.read() if args.values == "-" else open(args.values).read()
        parsed = json.loads(source)
        if not isinstance(parsed, dict):
            fail("--values must hold a JSON object of name -> value")
        values.update({str(k): str(v) for k, v in parsed.items()})
    for pair in args.set or []:
        name, separator, value = pair.partition("=")
        if not separator:
            fail(f"--set expects name=value, got {pair!r}")
        values[name.strip()] = value
    return values


def fetch_document(token: str, doc_id: str) -> dict:
    return api(token, f"{DOCS_API}/{doc_id}")


def copy_template(token: str, template_id: str, name: str, folder: str | None) -> str:
    query = urllib.parse.urlencode({"supportsAllDrives": "true", "fields": "id"})
    body: dict[str, object] = {"name": name}
    if folder:
        body["parents"] = [folder]
    return api(token, f"{DRIVE_API}/{template_id}/copy?{query}", "POST", body)["id"]


def substitute(token: str, doc_id: str, values: dict[str, str], token_of) -> dict[str, int]:
    requests = [
        {
            "replaceAllText": {
                "containsText": {"text": token_of(name), "matchCase": True},
                "replaceText": value,
            }
        }
        for name, value in values.items()
    ]
    if not requests:
        return {}
    replies = api(
        token, f"{DOCS_API}/{doc_id}:batchUpdate", "POST", {"requests": requests}
    ).get("replies", [])
    counts = {}
    for name, reply in zip(values, replies):
        counts[name] = reply.get("replaceAllText", {}).get("occurrencesChanged", 0)
    return counts


def command_scan(args: argparse.Namespace) -> None:
    token = access_token(args.sa_key)
    document = fetch_document(token, document_id(args.template))
    pattern = placeholder_pattern(args.open, args.close)
    names = placeholders(document_text(document), pattern)
    if args.json:
        print(json.dumps({name: "" for name in names}, indent=2))
        return
    print(f"{document.get('title', '(untitled)')}: {len(names)} placeholder(s)")
    for name in names:
        print(f"  {name}")


def command_fill(args: argparse.Namespace) -> None:
    key = resolve_key(args.sa_key)
    if key and not args.in_place:
        address = json.loads(key.read_text())["client_email"]
        fail(
            "service accounts have no Drive storage, so they cannot own a copy.\n"
            f"Copy the template yourself, share the copy with {address} as Editor,\n"
            "then rerun against the copy with --in-place."
        )

    token = access_token(args.sa_key)
    template_id = document_id(args.template)
    values = load_values(args)

    document = fetch_document(token, template_id)
    pattern = placeholder_pattern(args.open, args.close)
    found = placeholders(document_text(document), pattern)
    missing = [name for name in found if name not in values]
    unused = [name for name in values if name not in found]
    if unused:
        print(f"gdoc-fill: no placeholder for {', '.join(unused)}", file=sys.stderr)
    if missing and not args.allow_missing:
        fail(f"no value for {', '.join(missing)} (--allow-missing to leave them)")

    if args.dry_run:
        for name in found:
            marker = f"{args.open}{name}{args.close}"
            print(f"{marker} -> {values.get(name, '(left as is)')}")
        return

    name = args.name or f"{document.get('title', 'Document')} (filled)"
    target_id = template_id if args.in_place else copy_template(
        token, template_id, name, args.folder
    )
    counts = substitute(
        token, target_id, values, lambda key: f"{args.open}{key}{args.close}"
    )
    for key, count in counts.items():
        if count == 0:
            print(f"gdoc-fill: {key} replaced nothing", file=sys.stderr)
    print(f"{target_id}\thttps://docs.google.com/document/d/{target_id}/edit")


def main() -> None:
    parser = argparse.ArgumentParser(prog="gdoc-fill", description=__doc__)
    parser.add_argument("--sa-key", help="service account JSON (default: beside this script)")
    parser.add_argument("--open", default="{{", help="placeholder opening delimiter")
    parser.add_argument("--close", default="}}", help="placeholder closing delimiter")
    subparsers = parser.add_subparsers(dest="command", required=True)

    scan = subparsers.add_parser("scan", help="list a template's placeholders")
    scan.add_argument("template", help="doc URL or id")
    scan.add_argument("--json", action="store_true", help="print a values skeleton")
    scan.set_defaults(handler=command_scan)

    fill = subparsers.add_parser("fill", help="copy a template and substitute values")
    fill.add_argument("template", help="doc URL or id")
    fill.add_argument("--values", help="JSON file of name -> value, or - for stdin")
    fill.add_argument("--set", action="append", metavar="NAME=VALUE")
    fill.add_argument("--name", help="title for the copy")
    fill.add_argument("--folder", help="Drive folder id for the copy")
    fill.add_argument("--in-place", action="store_true", help="edit the template itself")
    fill.add_argument("--allow-missing", action="store_true")
    fill.add_argument("--dry-run", action="store_true")
    fill.set_defaults(handler=command_fill)

    args = parser.parse_args()
    args.handler(args)


if __name__ == "__main__":
    main()
