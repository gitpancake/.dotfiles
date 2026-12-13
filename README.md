# Dotfiles

Personal dotfiles for macOS and WSL2 (Ubuntu). Symlinked into `$HOME` by `install-mac.sh` / `install.sh`. Editing files in this repo updates the live config — no rebuild step.

## Setup

### macOS

```bash
git clone git@github.com:gitpancake/.dotfiles.git ~/.dotfiles
cd ~/.dotfiles
chmod +x install-mac.sh
./install-mac.sh
source ~/.zshrc
```

### Linux / WSL2

```bash
git clone git@github.com:gitpancake/.dotfiles.git ~/.dotfiles
cd ~/.dotfiles
chmod +x install.sh
./install.sh
source ~/.zshrc
```

After editing the installer or adding new symlink targets, run `./rewire-symlinks.sh` to re-apply links without a full reinstall.

## Structure

Each top-level folder has its own README with the deep dive — this tree is just the index.

```
.dotfiles/
├── zsh/                     # zsh config, theme            → zsh/README.md
├── tmux/                    # tmux config, status bar,
│                            #   parallel-lane agent board  → tmux/README.md
├── scripts/                 # CV publish, Google Doc
│                            #   render, art toy            → scripts/README.md
├── ghostty/                 # Ghostty config (Gruvbox Material Medium Dark)
├── iterm/                   # iTerm2 Gruvbox presets       → iterm/README.md
├── vim/                     # minimal .vimrc (gruvbox)     →  (file is the doc)
├── install-mac.sh           # macOS installer
├── install.sh               # Linux / WSL2 installer
├── rewire-symlinks.sh       # re-link without full reinstall
├── _link-dotfiles.sh        # symlink rules (sourced by installers)
└── CLAUDE.md                # project memory for Claude (this repo's gotchas)
```

## Cross-cutting concepts

**Symlinks, not copies.** Almost everything is `ln -sf`'d into `$HOME`. Edit the file in this repo, the change is live.

**Private state lives outside the repo.** `~/.claude/org/<org>/`, `~/.pi/agent/auth.json`, `~/.pi/agent/.env.local`, `~/.pi/agent/sessions/`, `~/.zshenv.local`, `scripts/*.config.local` — all gitignored or system-side only. `.gitignore` is the source of truth for what stays out.

**Claude Code config lives in its own repo.** Settings, hooks, agents, commands, skills, the statusline and the helper scripts are in [claude-config](https://github.com/gitpancake/claude-config), cloned to `~/.claude-config`. `_link-dotfiles.sh` runs its `install.sh` when the clone exists, with `--launchd` on macOS so the LaunchAgents that prune old transcripts and plans are loaded too. It skips that step under `sudo`, and a failure there does not stop the rest of the install.

**Pi config lives in its own repo.** Settings, keybindings, extensions, prompts, skills and themes are in `pye`, a private repo cloned to `~/.pye`. `_link-dotfiles.sh` runs its `install.sh` when the clone exists, which links it into `~/.pi/agent`. It skips that step under `sudo`, and a failure there does not stop the rest of the install.

**Lane workflow.** Parallel Claude lanes spawn via `wt <slug>`, which ships from [wt-lanes](https://github.com/gitpancake/wt-lanes). Each lane is fire-and-forget through to a PR. The agent board pane is the visible contract — one row per lane, color-coded by state. Full details in the wt-lanes README.

## Dependencies

- [Oh My Zsh](https://ohmyz.sh/), [nvm](https://github.com/nvm-sh/nvm), [Homebrew (Linuxbrew)](https://brew.sh/)
- [Claude Code](https://claude.ai/code)
- [jq](https://jqlang.org/) — required by statusline + cost + warn hooks
- [tmux](https://github.com/tmux/tmux), [zoxide](https://github.com/ajeetdsouza/zoxide), [fzf](https://github.com/junegunn/fzf), [glow](https://github.com/charmbracelet/glow)
- [`tix`](https://github.com/gitpancake/tix) — ticket explorer. `pipx install tix-cli`. Pure reader; `status:` is hand-driven (set directly or via tix's `d`/`x` pins) since `ticket-status-sync` was sunset.
- [`claude-config`](https://github.com/gitpancake/claude-config) — Claude Code config. `git clone https://github.com/gitpancake/claude-config ~/.claude-config && ~/.claude-config/install.sh` (add `--launchd` on macOS for the prune jobs).
- [`wt-lanes`](https://github.com/gitpancake/wt-lanes) — parallel-lane infrastructure. `git clone https://github.com/gitpancake/wt-lanes ~/.wt-lanes && ~/.wt-lanes/install.sh`. Provides `wt`, `wt-gc`, `agent-board`, lane hooks.
- Python 3 stdlib (`curses`) — terminal toys

## License

[MIT](LICENSE)
