<p align="center">
  <img src="docs/banner.svg" alt=".dotfiles: a terminal setup, linked into place" width="100%">
</p>

<p align="center">
  <a href="https://github.com/gitpancake/.dotfiles/actions/workflows/ci.yml"><img src="https://github.com/gitpancake/.dotfiles/actions/workflows/ci.yml/badge.svg?branch=main" alt="ci"></a>
  <img src="https://img.shields.io/badge/shell-zsh-blue" alt="zsh">
  <img src="https://img.shields.io/badge/platform-macOS_%7C_Linux-lightgrey" alt="macOS and Linux">
  <a href="LICENSE"><img src="https://img.shields.io/github/license/gitpancake/.dotfiles" alt="MIT licence"></a>
</p>

My terminal setup for macOS and Linux (including WSL2): zsh, tmux, vim and Ghostty.

An installer symlinks each config file into your home folder. After that, an edit in this repo is live, with no build step. It is a personal setup, so read it before you run it, and expect to change it.

- **Symlinks, not copies.** `~/.zshrc` points at `zsh/.zshrc` in the clone. Edit one and you have edited the other.
- **One look everywhere.** Gruvbox Material in Ghostty, tmux, vim and iTerm2.
- **A tmux status bar that tells you something.** Battery, CPU, memory and disk, coloured by how bad they are.
- **Secrets stay out.** Machine-only values go in `~/.zshenv.local`, which is outside the repo.
- **A site blocker for macOS.** `focus-guard` swaps `/etc/hosts` on a schedule. The macOS installer turns it on, so read [Focus guard](#focus-guard) first.

**Contents:** [Quick start](#quick-start) · [What gets linked](#what-gets-linked) · [What is in here](#what-is-in-here) · [How it works](#how-it-works) · [tmux keys](#tmux-keys) · [Focus guard](#focus-guard) · [Making it yours](#making-it-yours) · [Tests](#tests) · [Licence](#licence)

## Quick start

The installers overwrite `~/.zshrc`, `~/.zshenv`, `~/.tmux.conf`, `~/.vimrc` and `~/.config/ghostty/config` with links. They use `ln -sf` and keep no backup. Move your own copies aside first.

### Linux and WSL2

```bash
git clone https://github.com/gitpancake/.dotfiles ~/.dotfiles
cd ~/.dotfiles
./install.sh
source ~/.zshrc
```

`install.sh` only makes the links. It installs nothing, so install what `.zshrc` expects yourself. See [What you need](#what-you-need).

### macOS

```bash
git clone https://github.com/gitpancake/.dotfiles ~/.dotfiles
cd ~/.dotfiles
./install-mac.sh
source ~/.zshrc
```

`install-mac.sh` does much more than link files. It installs Homebrew if it is missing, then `tmux`, `zoxide`, `fzf`, `glow`, `jq`, Oh My Zsh, nvm and Ghostty. Then it asks for `sudo` and installs [Focus guard](#focus-guard): `mkcert`, `nss` and `nginx`, scripts in `/usr/local/bin`, and two LaunchDaemons that run as root. To skip that part, run the Linux installer on your Mac. It makes the same links.

Clone to `~/.dotfiles`. `rewire-symlinks.sh` assumes that path.

### What you need

`.zshrc` loads these and prints errors if they are missing:

- [Oh My Zsh](https://ohmyz.sh/), with the `zsh-nvm`, `zsh-autosuggestions` and `zsh-syntax-highlighting` plugins. Neither installer adds the plugins.
- [zoxide](https://github.com/ajeetdsouza/zoxide) and [fzf](https://github.com/junegunn/fzf)

The rest is optional: [tmux](https://github.com/tmux/tmux), [nvm](https://github.com/nvm-sh/nvm), [glow](https://github.com/charmbracelet/glow), [jq](https://jqlang.org/), [Ghostty](https://ghostty.org/).

## What gets linked

| In your home folder | Points at |
| --- | --- |
| `~/.zshenv` | `zsh/.zshenv` |
| `~/.zshrc` | `zsh/.zshrc` |
| `~/.oh-my-zsh/custom/themes/robbyrussell-bar.zsh-theme` | `zsh/robbyrussell-bar.zsh-theme` |
| `~/.tmux.conf` | `tmux/.tmux.conf` |
| `~/.tmux/tmux-status.sh` | `tmux/tmux-status.sh` |
| `~/.tmux/grid-6.sh` | `tmux/grid-6.sh` |
| `~/.vimrc` | `vim/.vimrc` |
| `~/.config/ghostty/config` | `ghostty/config` |

The rules are in `_link-dotfiles.sh`, which both installers and `rewire-symlinks.sh` share.

## What is in here

| Path | What it is |
| --- | --- |
| `zsh/` | `.zshenv` for every shell, `.zshrc` for interactive ones, and a theme: `robbyrussell` plus a status line. See [`zsh/README.md`](zsh/README.md). |
| `tmux/` | The tmux config, the status bar script and a pane layout. See [`tmux/README.md`](tmux/README.md). |
| `vim/` | A short `.vimrc`. |
| `ghostty/` | Ghostty config. |
| `iterm/` | Gruvbox Material colour presets for iTerm2. See [`iterm/README.md`](iterm/README.md). |
| `focus-guard/` | The macOS site blocker. See [Focus guard](#focus-guard). |
| `scripts/` | `gdoc-fill.py`, which fills a Google Docs template, and `ourman.py`, a terminal animation. |
| `install.sh` | Makes the links. |
| `install-mac.sh` | Installs the tools, makes the links, sets up Focus guard. |
| `rewire-symlinks.sh` | Makes the links again and refreshes Focus guard. |
| `_link-dotfiles.sh` | The link rules. |
| `CLAUDE.md` | Notes for Claude Code on this repo's quirks. |

A few things from `.zshrc` worth knowing:

| Command | What it does |
| --- | --- |
| `reload` | `source ~/.zshrc` |
| `config` | Opens `~/.zshrc` in vim |
| `ll`, `cls` | `ls -la`, `clear` |
| `g` | `git`. `g checkout <branch>` changes into the worktree that already has that branch checked out. |
| `env-edit` | Edits one value in `.env.local` in the current folder. `env-edit -l` lists the keys. |

## How it works

```mermaid
flowchart LR
    mac["install-mac.sh<br/>tools, then links,<br/>then Focus guard"] --> link["_link-dotfiles.sh"]
    linux["install.sh"] --> link
    rewire["rewire-symlinks.sh"] --> link
    link -->|"ln -sf"| home["config files in ~"]
    link -.->|"if ~/.claude-config exists"| cc["claude-config/install.sh"]
    link -.->|"if ~/.pye exists"| pye["pye/install.sh"]
    local["~/.zshenv.local<br/>your secrets"] -.->|"sourced by .zshenv"| home
```

1. Each installer works out where the clone is and sources `_link-dotfiles.sh`.
2. `_link-dotfiles.sh` makes the eight links in the table above.
3. If [claude-config](https://github.com/gitpancake/claude-config) is cloned at `~/.claude-config`, it runs that repo's installer too, with `--launchd` on macOS. If not, it prints the clone command and carries on.
4. It does the same for `~/.pye`, a private repo that holds config for another agent. You will not have it, and the step is skipped.
5. Both of those steps are skipped under `sudo`, so the files they make stay owned by you. A failure in either does not stop the install.
6. `.zshenv` ends by sourcing `~/.zshenv.local` if it exists. Put keys and machine-only settings there.

## tmux keys

All after the tmux prefix, unless marked.

| Key | Action |
| --- | --- |
| `\|` or `\` | Split left and right |
| `-` | Split top and bottom |
| `Alt` + arrows (no prefix) | Move between panes |
| `Ctrl` + `Left` / `Right` (no prefix) | Previous or next window |
| `r` | Rename the window |
| `t` | Set a pane title |
| `l` | Build the grid layout from `grid-6.sh` |
| `L` | Last window |
| `Q` to `P` | Jump to windows 11 to 19, then 10 |
| `A`, `a`, `b` | The lane board and jump menu from [wt-lanes](https://github.com/gitpancake/wt-lanes). They need that repo installed. |

The status bar refreshes every 5 seconds. CPU, memory and disk go green, yellow, orange, then red as they rise through 25%, 50% and 75%. Battery is the other way round.

## Focus guard

Focus guard is a website blocker for macOS. A LaunchDaemon runs `focus-guard.sh` as root every 10 minutes. During focus hours it copies `/etc/hosts.blocked` over `/etc/hosts`, and outside them it copies `/etc/hosts.open` back. A local nginx serves a status page for the blocked sites.

The focus hours are set in `focus-guard.sh`: 09:00 to 18:00 on weekdays and 11:00 to 15:00 at weekends.

`install-mac.sh` creates `/etc/hosts.blocked` from `focus-guard/hosts.blocked.example` if you have none. The example blocks nothing. Add your own sites to `/etc/hosts.blocked`; that file is never in the repo.

The scripts and daemons are copied, not linked. After you edit anything in `focus-guard/`, run `install-mac.sh` again.

[`focus-guard/README.md`](focus-guard/README.md) has the design notes.

## Making it yours

Fork it. Then:

- Change the exports at the bottom of `zsh/.zshenv`. They set defaults for my own tools.
- Remove the aliases and functions in `zsh/.zshrc` that point at paths you do not have.
- Put secrets in `~/.zshenv.local`, never in the repo. `.gitignore` also blocks any `*.local` file dropped inside the clone.
- After you add a file that needs a link, add a line to `_link-dotfiles.sh` and run `./rewire-symlinks.sh`.

Related repos: [claude-config](https://github.com/gitpancake/claude-config) for Claude Code, [wt-lanes](https://github.com/gitpancake/wt-lanes) for parallel agent lanes, and [tix](https://github.com/gitpancake/tix) for tickets in the terminal.

This repo has no versions and no releases. `main` is the setup I am using.

## Tests

```bash
zsh -n zsh/.zshrc
zsh -n zsh/.zshenv
zsh -n zsh/robbyrussell-bar.zsh-theme
```

`zsh -n` checks syntax without running the file. CI runs the same three commands on every push to `main` and every pull request, in `.github/workflows/ci.yml`.

`focus-guard/test/` holds two test scripts. They do not pass against the `focus-guard.sh` in this repo, so CI does not run them.

## Licence

MIT. See [`LICENSE`](LICENSE).
