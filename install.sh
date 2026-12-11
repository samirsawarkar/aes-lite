#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
BIN_DIR="${AES_LITE_BIN_DIR:-$HOME/.local/bin}"

safe_link() {
  local src="$1"
  local dst="$2"
  if [ -L "$dst" ]; then
    ln -sfn "$src" "$dst"
    echo "Updated symlink: $dst -> $src"
  elif [ -e "$dst" ]; then
    local bak="${dst}.bak"
    if [ -e "$bak" ] || [ -L "$bak" ]; then
      bak="${dst}.bak.$(date +%Y%m%d-%H%M%S)"
    fi
    mv "$dst" "$bak"
    ln -s "$src" "$dst"
    echo "Moved existing $dst to $bak and linked: $dst -> $src"
  else
    ln -s "$src" "$dst"
    echo "Linked: $dst -> $src"
  fi
}

mkdir -p "$BIN_DIR"
safe_link "$REPO_DIR/aes_lite.py" "$BIN_DIR/aes-lite"

case ":${PATH:-}:" in
  *":$BIN_DIR:"*) ;;
  *)
    echo "Warning: $BIN_DIR is not on PATH. Add it to your shell profile: export PATH=\"$BIN_DIR:\$PATH\""
    ;;
esac

found_host=0
for parent in "$HOME/.claude" "$HOME/.codex"; do
  if [ -d "$parent" ]; then
    found_host=1
    skills_dir="$parent/skills"
    mkdir -p "$skills_dir"
    for skill_dir in "$REPO_DIR"/skills/*/; do
      [ -d "$skill_dir" ] || continue
      skill_dir="${skill_dir%/}"
      skill_name="$(basename "$skill_dir")"
      safe_link "$skill_dir" "$skills_dir/$skill_name"
    done
  fi
done

if [ "$found_host" -eq 0 ]; then
  echo "no Claude Code or Codex found"
fi

cat <<'EOF'

Next steps:
1. Install opencode and run `opencode auth login` (OpenCode Go).
2. Install pi and add `export OPENCODE_API_KEY=...` to your shell profile.
3. Optionally install agy (Antigravity CLI).
4. Verify your setup with: aes-lite doctor
EOF
