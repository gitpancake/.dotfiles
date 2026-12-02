---
description: Commit + push + open PR + review it with /code-review. Pass PR# for review-only.
argument-hint: [optional: PR number or URL to skip create and review-only]
model: sonnet
---

# /ship-pr $ARGUMENTS

Commit → push → PR → `/code-review` on the branch diff. PR body chooses **small** or **rich**
shape from diff size/risk. Meaningful code PRs include Changed / Preserved + tests. Work lives
in repo + local ticket tree.

## 0. Pre-flight (parallel)

Parse `$ARGUMENTS`: non-empty token → PR number/URL → `PR_TARGET=<x>`, **skip §1–§3,
jump §4**.

Run in parallel and cache outputs — §3 reuses them, never re-run:
- `git status --porcelain`
- `git branch --show-current`
- `git rev-parse --abbrev-ref --symbolic-full-name @{u}` (allow failure)
- `git log --oneline origin/main..HEAD` → `LOG_LINES`
- `git diff --stat origin/main...HEAD` → `DIFF_STAT`
- `gh pr view --json number,url,state,title 2>/dev/null`

**Stop conditions** (report, wait):
- On `main`/`master` → refuse.
- No commits ahead AND clean AND no PR → ask what was meant.

## 1. Commit (only if dirty)

Conventional-commit subject ≤50 chars (`feat:`/`fix:`/`refactor:`/`chore:`/etc.). Body only
when "why" isn't obvious from the diff. Stage explicitly — never `git add -A` blind. Unsure
→ ask. Never bypass hooks. Pre-commit fails → fix root cause, new commit, no `--amend`.

Clean + commits ahead → skip to §2.

## 2. Push

`git push -u origin HEAD`. Rejected → `git pull --rebase`, resolve, push again. Surface
conflicts; don't resolve silently.

## 3. PR body — choose sparse vs rich deliberately

If `.github/PULL_REQUEST_TEMPLATE.md` exists, fill its sections with the shape below.
Default to the rich shape when reviewers need context; sparse bodies are only for obviously
small, single-purpose changes.

### Small PR shape

Use only when the branch touches a few files and does not add/change providers, external APIs,
schemas, workflows, routing, auth, persistence, observability, or multi-subsystem behavior.

```
## Summary

### Changed
- <structural change>

### Preserved
- <load-bearing behavior unchanged>

## Tests
- <verification step and result>
```

### Large / platform / integration PR shape

Use when the diff adds or changes integrations, providers, external APIs, schemas, workflows,
routing, auth, persistence, observability, generated tests, or crosses multiple subsystems.

```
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

Rules: "Preserved" reassures reviewers blast radius is small. Keep bullets one line where
practical; allow short phrases for test coverage and manual blockers. List new/changed test
files separately from commands for non-trivial diffs. No emoji, no generated-with footer unless
repo convention. Derive bullets from the **cached** `LOG_LINES` + `DIFF_STAT` from §0 — don't
re-run git. Abstract, don't restate.

Then `gh pr create`:
- `--title`: action-oriented, ≤70 chars, no id prefix. Link the local brief path in the
  body when one exists — there is no tracker id to carry.
- `--body` from shape above via heredoc.
- `--base` usually `main`; for `*/slice-N` branches infer parent from `git log`, confirm
  if ambiguous.
- `--draft` only if obviously incomplete (TODO commits, failing local checks).

Capture URL.

## 4. Review

No review bot, no `@`-tag, nothing to poll: the review is `/code-review` in this session on
the branch diff (`origin/main...HEAD`), or on `$PR_TARGET` when one was passed.

- **Cockpit run** — run `/code-review`, report its findings, then stop. Do not apply fixes
  without a "go" (§6).
- **`wt` lane** — run `/code-review`, fix every finding (blockers → nits) on the PR branch,
  commit + push, then `lane-done.sh`. The lane owns this loop end-to-end; it is never
  deferred to another lane.

Human comments arriving on the PR later are a separate pass: `/address-feedback`.

## 5. Report — terse

```
PR: <url>
Review: <N findings from /code-review | clean>
```

Clean nothing-to-do → say so in one line.

## 6. Stop

Cockpit sessions only: do not auto-fix. Do not amend the PR description. Do not request
reviewers. User decides. Single-character blocker spotted (typo, obvious null guard) →
call out exact fix, still wait for "go" before editing.

In a `wt` lane, /ship-pr returning is NOT the end of the lane — the lane continues into the
review loop (`/code-review`, address every finding, push, `lane-done.sh`) per its kickoff
prompt and global CLAUDE.md §Autonomous semantics.
