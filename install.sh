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

if [ -z "${OPENCODE_API_KEY:-}" ] && [ -t 0 ]; then
  printf '%s' "Paste the OpenCode API key you were given (Enter to skip): "
  api_key=""
  IFS= read -rs api_key || true
  echo ""
  if [ -n "$api_key" ]; then
    case "${SHELL:-}" in
      *zsh) profile="$HOME/.zshrc" ;;
      *) profile="$HOME/.bashrc" ;;
    esac
    if [ -f "$profile" ] && grep -q '^export OPENCODE_API_KEY=' "$profile"; then
      echo "OPENCODE_API_KEY already in $profile, not changed"
    else
      if [ -s "$profile" ] && [ -n "$(tail -c 1 "$profile" 2>/dev/null || true)" ]; then
        printf '\n' >> "$profile"
      fi
      printf "export OPENCODE_API_KEY='%s'\n" "$api_key" >> "$profile"
      echo "Saved key to $profile. Open a new terminal or run: source $profile"
    fi
  fi
fi

if ! command -v opencode >/dev/null 2>&1; then
  echo "Missing opencode: npm install -g opencode-ai"
fi
if ! command -v pi >/dev/null 2>&1; then
  echo "Missing pi: npm install -g @earendil-works/pi-coding-agent"
fi

cat <<'EOF'

Next steps:
1. Install any missing workers shown above (agy is optional).
2. Make sure OPENCODE_API_KEY is set (one key powers both opencode and pi).
3. Run: aes-lite doctor
4. In Claude Code or Codex, type: /aes-lite <goal>
EOF
