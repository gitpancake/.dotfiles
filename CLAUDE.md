# CLAUDE.md

## Project Overview

Personal dotfiles for macOS and WSL2 (Ubuntu). Symlinked into `$HOME` by `install-mac.sh` / `install.sh`. Use `rewire-symlinks.sh` to re-link without re-running the full installer.

Most surface area is documented in subdirectory READMEs:

- `README.md` — top-level: tree, lane workflow, agent board, art tooling
- `tmux/README.md` — tmux config + status bar
- `scripts/README.md` — terminal art toys + reactive matrix protocol

This file is the project memory layer for Claude — it captures the gotchas and editing rules that aren't obvious from the source.

## Symlink Layout

`install.sh` / `install-mac.sh` use `ln -sf`. Editing files in this repo updates the live config — no rebuild step. Touch points:

- `~/.zshrc`, `~/.zshenv` → `zsh/.zshrc`, `zsh/.zshenv`
- `~/.config/ghostty/config` → `ghostty/config` (primary terminal — replaced Alacritty 2026-05-27 over recurring memory-leak crashes; see alacritty/alacritty#8727)
- `~/.tmux.conf`, `~/.tmux/tmux-status.sh` → `tmux/` (lane-orchestration `~/.tmux/agent-board.sh` now owned by [wt-lanes](https://github.com/gitpancake/wt-lanes))
- `~/.claude/*` and the Claude entries in `~/.local/bin` are **not** linked from this repo. They come from claude-config and wt-lanes (see below).
- `~/.pi/agent/*` is **not** linked from this repo. It comes from `~/.pye` (private repo `gitpancake/pye`); `_link-dotfiles.sh` calls `~/.pye/install.sh` when the clone exists.
- The CV renderer (`cv-publish.py`, markdown to PDF through Tectonic) is **not** in this repo. It lives in the public [gitpancake/.latex-renderer](https://github.com/gitpancake/.latex-renderer): `git clone https://github.com/gitpancake/.latex-renderer ~/.latex-renderer`. Callers use `~/.latex-renderer/cv-publish.py`.
- focus-guard plists are **LaunchDaemons** — `install-mac.sh`/`rewire-symlinks.sh` *copy* (not symlink) `focus-guard/local.focus-*.plist` → `/Library/LaunchDaemons/` (root) and `bootstrap` them; scripts copied to `/usr/local/bin`. Editing the repo files does **not** hot-update — re-run install or `sudo rewire-symlinks.sh`.

`rewire-symlinks.sh` re-runs the symlinking pass alone. Use after adding a new file under a managed dir.

## Claude Code config — owned by claude-config

The global `CLAUDE.md`, `settings.json`, hooks, agents, commands, skills, `claude-lane`, the statusline and the Claude helper scripts (`linear-brief.py`, `langsmith.py`, `redact_chatlogs.py` and the rest) moved to [gitpancake/claude-config](https://github.com/gitpancake/claude-config) on 2026-12-11. Install: `git clone https://github.com/gitpancake/claude-config ~/.claude-config && ~/.claude-config/install.sh` (`--launchd` adds the macOS prune agents). `_link-dotfiles.sh` calls that installer when the clone exists and prints the clone command when it does not.

Edit Claude config there, never here. Its README and CLAUDE.md own the hook, lane-cap and write-guard doctrine. Private facts stay in `~/.claude/local/` and `~/.claude/.env`, outside both repos.

## Lane orchestration — owned by wt-lanes

Lane infrastructure (`wt`, `wt-gc`, `agent-board`, state-writer hooks, lane-watch, lane-pause, dag-parse) now lives in [gitpancake/wt-lanes](https://github.com/gitpancake/wt-lanes). Install: `git clone https://github.com/gitpancake/wt-lanes ~/.wt-lanes && ~/.wt-lanes/install.sh`. Its install.sh symlinks files into the same `~/.claude/scripts`, `~/.claude/hooks`, `~/.local/bin`, and `~/.tmux/` namespaces as claude-config.

`ticket-status-sync.py` was sunset (2026-06-16). `status:` in `~/.claude/tickets` is now a hand-driven frontmatter field (set directly, or via tix's `d`/`x` pins) — nothing auto-derives it from worktrees/PRs anymore. The `TIX_PRELOAD_HOOK` / `WT_TICKET_SYNC` env vars are gone from `zsh/.zshenv`; tix and wt no longer rewrite `status:`.

For lane semantics (state machine vocab, monitor pane contract), read wt-lanes' own README + CLAUDE.md. (Ralph loop retired 2026-06-09 — epics now run as sequential single lanes via /epic.) Don't duplicate that doctrine here.

## Editing rules

- `zsh/*.zsh*`: `zsh -n <file>` to syntax-check after editing.
- `tmux/tmux-status.sh`: keep fast — runs every 5s (`status-interval 5`).

- The README opens with `docs/banner.svg`.
- CI is `.github/workflows/ci.yml`: `zsh -n` on the three files under `zsh/`, on a macOS runner. It does not run `focus-guard/test/*.test.sh`: they expect `FG_*` overrides and `tick`/`block`/`unblock` subcommands that the tracked `focus-guard/focus-guard.sh` does not have.
- No versions and no release job. `main` is the live setup.

## Color thresholds (shared)

`tmux/tmux-status.sh` and claude-config's `statusline-command.sh` use the same severity scale so the desktop reads consistently:

| Range | Color |
| --- | --- |
| 0–25% | green |
| 26–50% | yellow |
| 51–75% | orange |
| 76–100% | red |

Battery is inverted (low = red).

## Privacy

- `~/.claude/org/<org>/` is gitignored — never committed.
- `scripts/*.config.local` files are gitignored — copy `*.config.example.json` to seed.

## Known quirks

- Target systems: macOS (uses `pmset` for battery) and WSL2/Linux (`/sys/class/power_supply/BAT1/capacity`).
- The zsh theme uses `add-zsh-hook precmd` to print the status bar (not `PROMPT`, to avoid cursor issues).
- Claude statusline keys session timers by `$PPID` so multiple concurrent sessions don't clobber each other's 5h/7d counters.
- `wt` lanes get per-lane ports `3100 + lane_index` written to `<wt>/.env.local.port`. Dev servers must read `PORT` from there, never hardcode.
- `node_modules` is per-worktree — first action in a fresh lane is usually `bun install`.
- ASCII art toys (`scripts/{hologram,city,ourman}.py`) are launched by the `art` zsh function, which resolves `art <name>` to `~/.local/share/art/<name>.py` (defaults to `hologram`). That dir is **hand-symlinked and installer-unmanaged** — neither `install*.sh` nor `rewire-symlinks.sh` populates it. A new toy needs a manual `ln -sf ~/.dotfiles/scripts/<name>.py ~/.local/share/art/`; without the link `art <name>` reports `Unknown art` even though the script is committed.
