# scripts

User-facing helpers + terminal toys. Most are on `PATH` via `~/.dotfiles/scripts` exported in `.zshenv`.

## Files

| Script | What it does |
| --- | --- |
| _(tix moved out)_ | `tix` now ships from github.com/gitpancake/tix — install with `pipx install tix-cli`. It's a pure reader; `status:` is a hand-driven field (`ticket-status-sync.py` was sunset 2026-06-16). |
| _(art toys moved out)_ | The ASCII art pieces + their watcher daemons now ship from github.com/gitpancake/terminal-art (working copy: `$ART_REPO`, default `~/Documents/code/terminal-art`). Only the gitignored `*.config.local` watcher configs stay here. |
| _(Claude helpers moved out)_ | `linear-brief.py`, `langsmith.py`, `axiom.py`, `buffer.py`, `granola.py`, `granola-tix-review.py`, `pocket.py`, `git-watch.py` and `redact_chatlogs.py` now ship from github.com/gitpancake/claude-config and are linked into `~/.claude/scripts/`. |

## ASCII art toys

The pieces live in the terminal-art repo (github.com/gitpancake/terminal-art) — that clone is the working copy; edit and commit there. Launched via the `art` zsh function (defined in `zsh/.zshrc`): `art <name>` runs `~/.local/share/art/<name>.py`, defaulting to `hologram` with no args. Current toys: `art hologram`, `art city`, `art ourman`, `art eminem` (plus `art watch` for the reactive matrix).

**Adding a toy is two steps** — the launcher resolves names from `~/.local/share/art/`, which is **hand-managed** (no installer or `rewire-symlinks.sh` touches it):

1. Add `<name>.py` to the terminal-art repo.
2. `ln -sf $ART_REPO/<name>.py ~/.local/share/art/<name>.py`

Skip step 2 and `art <name>` prints `Unknown art: <name>` — the script exists but the dispatcher can't see it. Fresh machine: `art` prints the clone + symlink bootstrap when `$ART_REPO` is missing. Watcher configs (`commit-watcher.config.local`, `audio-watcher.config.local`) are machine-local and stay in this dir; the watchers default to these paths (override via `ART_WATCHER_CONFIG` / `ART_AUDIO_CONFIG`).

## ASCII art toys

Launched via the `art` zsh function (defined in `zsh/.zshrc`): `art <name>` runs `~/.local/share/art/<name>.py`, defaulting to `hologram` with no args. Current toys: `art hologram`, `art city`, `art ourman` (plus `art watch` for the reactive matrix).

**Adding a toy is two steps** — the launcher resolves names from `~/.local/share/art/`, *not* from this `scripts/` dir, and that directory is **hand-managed** (no installer or `rewire-symlinks.sh` touches it):

1. Drop `scripts/<name>.py` here.
2. `ln -sf ~/.dotfiles/scripts/<name>.py ~/.local/share/art/<name>.py`

Skip step 2 and `art <name>` prints `Unknown art: <name>` — the script exists but the dispatcher can't see it.

## Reactive matrix (commit-driven art installation)

`commit-watcher.py` is the driver. Polls a remote, computes palette from changed file paths and LOC delta → intensity, optionally calls the Anthropic API for a poetic 1-line description, writes shared state.

State file: `~/.local/share/art/state.json` (override via `ART_STATE_FILE`). Any compatible curses renderer can poll it for coordinated animation across panes.

State schema:

```jsonc
{
  "sha": "abc123",
  "ts": 1735689600.0,        // commit unix ts
  "burst_ts": 1735689600.0,  // when last burst triggered (decays ~5s)
  "intensity": 1.4,          // 0.2-3.0, drives spawn + mutation rate
  "palette": "green",        // green | amber | magenta | cyan | red
  "message": "...",          // optional scrolling banner on bottom row
  "files_touched": ["..."],
  "recent": [{"sha": "...", "palette": "...", "subject": "..."}]
}
```

On boot, replays commits from the last `backfill_minutes` (default 30) oldest→newest with `backfill_stagger_ms` delay between each, so panes show a ripple of recent history immediately. Empty window → seeds from `HEAD`.

Config:

```bash
cp scripts/commit-watcher.config.example.json scripts/commit-watcher.config.local
$EDITOR scripts/commit-watcher.config.local        # set repo_path + rules
python3 scripts/commit-watcher.py                  # foreground
# or background:
nohup python3 scripts/commit-watcher.py >/tmp/watcher.log 2>&1 &
```

LLM describer: set `describer_enabled: true` and export `ANTHROPIC_API_KEY`. Descriptions cached by sha at `~/.local/share/art/describer-cache/<sha>.txt`.

**Manually trigger a burst (testing):**

```bash
python3 -c '
import json, time, os
p = os.path.expanduser("~/.local/share/art/state.json")
s = json.load(open(p)) if os.path.exists(p) else {}
s.update({"burst_ts": time.time(), "intensity": 2.5, "palette": "magenta",
          "message": "test burst"})
json.dump(s, open(p, "w"), indent=2)
'
```

## Audio watcher

`audio-watcher.py` is a daemon that watches for audio events. See `audio-watcher.config.example.json` for setup.

## Terminal toys

```bash
python3 scripts/city.py
python3 scripts/hologram.py
```

`q` / Ctrl-C to exit.
