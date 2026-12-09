#!/usr/bin/env bash
set -euo pipefail

URL="${XERJ_URL:-http://localhost:9200}"
DATA_DIR="${XERJ_DATA_DIR:-$HOME/xerj-data}"
SKIP_BINARY=0
START_NODE=0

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
    --skip-binary-install)
      SKIP_BINARY=1
      shift
      ;;
    --start-node)
      START_NODE=1
      shift
      ;;
    -h|--help)
      cat <<'EOF'
Usage: install-antigravity.sh [OPTIONS]

Options:
  --url <URL>              XERJ node URL (default: http://localhost:9200)
  --data-dir <DIR>         Data directory if using --start-node (default: ~/xerj-data)
  --skip-binary-install    Fail instead of installing xerj if not already installed
  --start-node             Start a background loopback node if none responds at --url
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

mkdir -p "$(dirname "$PLUGIN_DEST")"
rm -rf "$PLUGIN_DEST"
cp -R "$PLUGIN_SRC" "$PLUGIN_DEST"

cat >"$PLUGIN_DEST/mcp_config.json" <<EOF
{
  "mcpServers": {
    "xerj": {
      "command": "$XERJ_BIN",
      "args": ["mcp"],
      "env": {
        "XERJ_URL": "$URL"
      }
    }
  }
}
EOF
echo " ok  Installed native Antigravity plugin to $PLUGIN_DEST"

if command -v agy >/dev/null 2>&1; then
  echo "==> Validating plugin with agy plugin validate --strict..."
  agy plugin validate --strict "$PLUGIN_DEST"
fi

if [ "$START_NODE" = "1" ]; then
  if curl -fsS "$URL/" >/dev/null 2>&1; then
    echo " ok  XERJ node already responding at $URL"
  else
    mkdir -p "$DATA_DIR"
    nohup "$XERJ_BIN" --insecure --data-dir "$DATA_DIR" >/dev/null 2>&1 &
    for _ in $(seq 1 30); do
      if curl -fsS "$URL/" >/dev/null 2>&1; then
        echo " ok  XERJ node is live at $URL"
        break
      fi
      sleep 0.5
    done
  fi
fi

echo ""
echo "XERJ is installed natively for Antigravity:"
echo "  Plugin dir: $PLUGIN_DEST"
echo "  Binary:     $XERJ_BIN"
echo "  Start node: $XERJ_BIN --insecure --data-dir $DATA_DIR"
echo "  Index repo: $XERJ_BIN autoindex <folder> --prefix <name>"
