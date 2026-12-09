#!/usr/bin/env bash
set -euo pipefail

URL="${XERJ_URL:-http://127.0.0.1:9200}"
DATA_DIR="${XERJ_DATA_DIR:-$HOME/xerj-data}"
EMBED_MODE="${XERJ_EMBED_MODE:-neural}"
SKIP_BINARY=0
NO_AUTO_START=0
SKIP_SKILLS_INDEX=0

while [ "$#" -gt 0 ]; do
  case "$1" in
    --url)
      URL="${2:?--url requires a value}"
      shift 2
      ;;
    --data-dir)
      DATA_DIR="${2:?--data-dir requires a value}"
      shift 2
      ;;
    --embed-mode)
      EMBED_MODE="${2:?--embed-mode requires neural or lexical}"
      shift 2
      ;;
    --skip-binary-install)
      SKIP_BINARY=1
      shift
      ;;
    --no-auto-start)
      NO_AUTO_START=1
      shift
      ;;
    --skip-skills-index)
      SKIP_SKILLS_INDEX=1
      shift
      ;;
    -h|--help)
      cat <<'EOF'
Usage: install-antigravity.sh [OPTIONS]

Options:
  --url <URL>                XERJ node URL (default: http://127.0.0.1:9200)
  --data-dir <DIR>           Data directory (default: ~/xerj-data)
  --embed-mode <MODE>        neural (default) or lexical
  --skip-binary-install      Fail instead of installing xerj if missing
  --no-auto-start            Do not install user service or start background node
  --skip-skills-index        Skip indexing installed agent skill folders
EOF
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      exit 2
      ;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
PLUGIN_SRC="$REPO_ROOT/plugins/antigravity/xerj"
PLUGIN_DEST="$HOME/.gemini/config/plugins/xerj"

if [ ! -f "$PLUGIN_SRC/plugin.json" ]; then
  echo "error: native Antigravity plugin not found at $PLUGIN_SRC" >&2
  exit 1
fi

find_xerj() {
  if command -v xerj >/dev/null 2>&1; then
    command -v xerj
    return 0
  fi
  if [ -x "$HOME/.local/bin/xerj" ]; then
    echo "$HOME/.local/bin/xerj"
    return 0
  fi
  return 1
}

XERJ_BIN="$(find_xerj || true)"
if [ -z "$XERJ_BIN" ]; then
  if [ "$SKIP_BINARY" = "1" ]; then
    echo "error: xerj binary not found and --skip-binary-install was set" >&2
    exit 1
  fi
  echo "==> Installing xerj via https://xerj.org/get..."
  curl -fsSL https://xerj.org/get | sh
  XERJ_BIN="$(find_xerj || true)"
  if [ -z "$XERJ_BIN" ]; then
    echo "error: xerj binary still not found after running installer" >&2
    exit 1
  fi
fi

echo " ok  Found $XERJ_BIN ($("$XERJ_BIN" --version | head -n 1))"

mkdir -p "$PLUGIN_DEST"
cp -R "$PLUGIN_SRC"/. "$PLUGIN_DEST"/

cat >"$PLUGIN_DEST/mcp_config.json" <<EOF
{
  "mcpServers": {
    "xerj": {
      "command": "$XERJ_BIN",
      "args": ["mcp"],
      "env": {
        "XERJ_URL": "$URL",
        "XERJ_DATA_DIR": "$DATA_DIR",
        "XERJ_EMBED_MODE": "$EMBED_MODE"
      }
    }
  }
}
EOF

PY_BIN="$(command -v python3 || command -v python || true)"
if [ -n "$PY_BIN" ]; then
  cat >"$PLUGIN_DEST/hooks.json" <<EOF
{
  "xerj-session-bootstrap": {
    "SessionStart": [
      {
        "type": "command",
        "command": "\"$PY_BIN\" hooks/session_start.py",
        "timeout": 5
      }
    ]
  }
}
EOF
fi
echo " ok  Installed native Antigravity plugin to $PLUGIN_DEST"

if command -v agy >/dev/null 2>&1; then
  echo "==> Validating plugin with agy plugin validate --strict..."
  agy plugin validate --strict "$PLUGIN_DEST"
fi

if [ "$NO_AUTO_START" = "0" ]; then
  mkdir -p "$DATA_DIR"
  echo "==> Installing user service via xerj service install..."
  "$XERJ_BIN" service install --insecure --data-dir "$DATA_DIR" --embed-mode "$EMBED_MODE" || true

  if ! curl -fsS "$URL/" >/dev/null 2>&1; then
    echo "==> Starting detached XERJ node at $URL (mode: $EMBED_MODE)..."
    "$XERJ_BIN" --detach --insecure --data-dir "$DATA_DIR" --embed-mode "$EMBED_MODE" || true
  fi

  if [ "$SKIP_SKILLS_INDEX" = "0" ] && curl -fsS "$URL/" >/dev/null 2>&1; then
    nohup "$XERJ_BIN" autoindex --skills --url "$URL" >/dev/null 2>&1 &
    echo " ok  Background skill indexing launched under prefix 'skills-*'"
  fi
fi

echo ""
echo "XERJ is installed natively & always-on for Antigravity:"
echo "  Plugin dir: $PLUGIN_DEST"
echo "  Binary:     $XERJ_BIN"
echo "  Data dir:   $DATA_DIR"
echo "  Embed mode: $EMBED_MODE"
echo "  Endpoint:   $URL"
