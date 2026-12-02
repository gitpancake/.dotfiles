---
description: Commit, push, open/update PR, and optionally trigger review.
argument-hint: [PR number/URL for review-only]
---

# /ship $ARGUMENTS

Ship the current branch. Use Pi tools directly. Do not push, create PRs, or comment on PRs until the pre-flight state is clear.

If `$ARGUMENTS` contains a PR number or URL, skip commit/push/create and jump to review-only.

## 0. Pre-flight

Run and cache:

- `git status --porcelain=v1 --branch`
- `git branch --show-current`
- `git rev-parse --abbrev-ref --symbolic-full-name @{u}` (allow failure)
- `git log --oneline origin/main..HEAD` (allow failure if no origin/main)
- `git diff --stat origin/main...HEAD` (allow failure if no origin/main)
- `gh pr view --json number,url,state,title 2>/dev/null` (allow failure)

Stop and ask/report if:

- branch is `main` or `master`
- no commits ahead, clean tree, and no existing PR
- unrelated dirty user changes are present

## 1. Commit dirty intended changes

If dirty, inspect the diff. Stage explicit paths only; never blind `git add -A` unless every changed file is intended.

Commit with a conventional subject <=50 chars. Body only when the why is not obvious. Never bypass hooks. If hooks fail, fix root cause and make a new commit; do not amend unless the user asks.

Clean with commits ahead: skip to push.

## 2. Push

Run `git push -u origin HEAD`.

If rejected, use `git pull --rebase` only when the state is straightforward. Surface conflicts and stop rather than silently resolving.

## 3. Local brief link

A shipped PR points at its local brief when one exists — there is no external tracker and no
ticket id to carry. Resolve the brief for the branch under `$PI_TICKETS_DIR`; found → name its
path in the PR body. Not found → ship without one and say so in the report.

## 4. PR body

Use existing `.github/PULL_REQUEST_TEMPLATE.md` if present. Otherwise choose a body shape from the cached commit log and diff stat.

Use the **small PR** shape only when the branch is narrowly scoped: a few files, no new integration/provider/workflow/schema surface, and no reviewer needs blast-radius reassurance.

```md
## Summary

### Changed
- <structural change>

### Preserved
- <load-bearing behavior unchanged>

## Tests
- <verification step and result>
```

Use the **large / platform / integration PR** shape when the diff adds or changes providers, external APIs, schemas, workflows, routing, auth, persistence, observability, generated tests, or crosses multiple subsystems.

```md
## Summary

### Changed
- <new capability or interface>
- <wiring / schema / workflow change>
- <operational behavior change>

### Preserved
- <existing behavior intentionally unchanged>
- <compatibility / default / fallback behavior>
- <blast-radius limit or no-new-dependency/index/migration note>

## Automated tests added

- `<test file>` — <behavior covered>.

## Manual testing steps

- `<command>` ✅
- `<command>` ⚠️ <known existing failure or credential/staging blocker>
- <post-credential or production smoke step, if applicable>
```

Rules:

- Prefer the large shape for anything reviewers may need to reason about; sparse PR bodies are only for obviously small changes.
- Keep bullets one line where practical; allow short explanatory phrases for test coverage and manual blockers.
- Always include `Changed` and `Preserved` for meaningful code changes.
- List new/changed test files separately from commands when the diff is non-trivial.
- No generated-by footer.
- Derive from cached commit log and diff stat.
- Reference the local brief path when one exists. No tracker ids, no placeholder ticket lines.

Create PR with `gh pr create`. Title <=70 chars, action-oriented, no id prefix.

## 5. Review

There is no review bot wired to this harness. Review the branch diff yourself with the
`review` prompt before reporting, then follow the repo's own convention if it has one:

- No convention: skip the review trigger and say so.
- Repo-specific bot: inspect recent PR comments or repo docs for the exact trigger — never
  assume a bot name. Such a bot's findings often land as a single issue comment, so read
  `gh api repos/{owner}/{repo}/issues/<PR>/comments`, not `reviews`.
- Human review: leave the PR ready and report the URL.

Do not wait for asynchronous review results unless the user asks.

## 6. Report and stop

Report:

- PR URL
- Review trigger status
- Tests/checks run

Do not auto-fix after shipping. If you spot a tiny issue, name the exact fix and wait for `go`.
