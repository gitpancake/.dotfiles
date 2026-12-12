#!/usr/bin/env bash
# Shared symlink setup — sourced by install.sh, install-mac.sh, rewire-symlinks.sh.
# Expects $DOTFILES_DIR to be set by the caller.
set -euo pipefail

# Zsh
ln -sf "$DOTFILES_DIR/zsh/.zshenv" ~/.zshenv
ln -sf "$DOTFILES_DIR/zsh/.zshrc" ~/.zshrc
mkdir -p ~/.oh-my-zsh/custom/themes
ln -sf "$DOTFILES_DIR/zsh/robbyrussell-bar.zsh-theme" ~/.oh-my-zsh/custom/themes/robbyrussell-bar.zsh-theme

# Claude Code (github.com/gitpancake/claude-config)
claudeConfigInstaller="$HOME/.claude-config/install.sh"
claudeLaunchdFlag=""
if [[ "$(uname)" == "Darwin" ]]; then
  claudeLaunchdFlag="--launchd"
fi
if [[ $EUID -eq 0 ]]; then
  echo "  claude: skipped under sudo, so ~/.claude stays owned by you. Run rewire-symlinks.sh without sudo to refresh it."
elif [[ -f "$claudeConfigInstaller" ]]; then
  bash "$claudeConfigInstaller" $claudeLaunchdFlag \
    || echo "  claude: INSTALL FAILED (see above). Fix it and re-run $claudeConfigInstaller. The dotfiles install continues."
else
  echo "  claude: skipped. git clone https://github.com/gitpancake/claude-config ~/.claude-config && ~/.claude-config/install.sh"
  for claudeLink in "$HOME/.claude/settings.json" "$HOME/.claude/CLAUDE.md" "$HOME/.local/bin/claude-lane"; do
    if [[ -L "$claudeLink" && ! -e "$claudeLink" ]]; then
      echo "  claude: WARNING $claudeLink is a broken link. Claude Code has no working config until claude-config is installed."
    fi
  done
fi

# Pi
mkdir -p ~/.pi/agent ~/.pi/agent/bin ~/.pi/agent/extensions ~/.pi/agent/prompts ~/.pi/agent/skills ~/.pi/agent/themes
ln -sf "$DOTFILES_DIR/pi/AGENTS.md" ~/.pi/agent/AGENTS.md
ln -sf "$DOTFILES_DIR/pi/settings.json" ~/.pi/agent/settings.json
ln -sf "$DOTFILES_DIR/pi/models.json" ~/.pi/agent/models.json
ln -sf "$DOTFILES_DIR/pi/keybindings.json" ~/.pi/agent/keybindings.json
for f in "$DOTFILES_DIR/pi/extensions/"*.ts "$DOTFILES_DIR/pi/extensions/"*.js; do
  [ -e "$f" ] || continue
  ln -sf "$f" ~/.pi/agent/extensions/"$(basename "$f")"
done
for f in "$DOTFILES_DIR/pi/prompts/"*.md; do
  [ -e "$f" ] || continue
  ln -sf "$f" ~/.pi/agent/prompts/"$(basename "$f")"
done
for d in "$DOTFILES_DIR/pi/skills/"*/; do
  [ -d "$d" ] || continue
  [ ! -L "${d%/}" ] || continue
  dest=~/.pi/agent/skills/"$(basename "$d")"
  rm -rf "$dest"
  ln -s "${d%/}" "$dest"
done
for f in "$DOTFILES_DIR/pi/themes/"*.json; do
  [ -e "$f" ] || continue
  ln -sf "$f" ~/.pi/agent/themes/"$(basename "$f")"
done
for f in "$DOTFILES_DIR/pi/bin/"*; do
  [ -e "$f" ] || continue
  chmod +x "$f"
  ln -sf "$f" ~/.pi/agent/bin/"$(basename "$f")"
done

# tmux
mkdir -p ~/.tmux
ln -sf "$DOTFILES_DIR/tmux/.tmux.conf" ~/.tmux.conf
ln -sf "$DOTFILES_DIR/tmux/tmux-status.sh" ~/.tmux/tmux-status.sh
# agent-board.sh moved out — owned by wt-lanes (github.com/gitpancake/wt-lanes).
# Install it via ~/Documents/code/wt-lanes/install.sh, which symlinks it into
# ~/.tmux/agent-board.sh.
[ -f "$DOTFILES_DIR/tmux/grid-6.sh" ] && ln -sf "$DOTFILES_DIR/tmux/grid-6.sh" ~/.tmux/grid-6.sh

# vim
ln -sf "$DOTFILES_DIR/vim/.vimrc" ~/.vimrc

# Ghostty (config dir created if missing — macOS cask install lives in install-mac.sh)
mkdir -p ~/.config/ghostty
ln -sf "$DOTFILES_DIR/ghostty/config" ~/.config/ghostty/config
