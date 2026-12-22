#!/usr/bin/env bash
set -euo pipefail

URL="${XERJ_URL:-http://127.0.0.1:9200}"
DATA_DIR="${XERJ_DATA_DIR:-$HOME/xerj-data}"
EMBED_MODE="${XERJ_EMBED_MODE:-neural}"
MODEL_DIR="${XERJ_MODEL_DIR:-$HOME/.local/share/xerj/model}"
SKIP_BINARY=0
NO_AUTO_START=0
SKIP_SKILLS_INDEX=0
WITH_MODEL=0
SECURE=0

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
    --model-dir)
      MODEL_DIR="${2:?--model-dir requires a value}"
      shift 2
      ;;
    --with-model)
      WITH_MODEL=1
      shift
      ;;
    --secure)
      SECURE=1
      shift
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
  --with-model               Download and wire XERJ Query-1 model (--facts-model-dir)
  --model-dir <DIR>          Model directory (default: ~/.local/share/xerj/model)
  --secure                   Enable API-key auth (omit --insecure; uses <data-dir>/admin.key)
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
if [ -f "$REPO_ROOT/plugin.json" ]; then
  PLUGIN_SRC="$REPO_ROOT"
else
  PLUGIN_SRC="$REPO_ROOT/plugins/antigravity/xerj"
fi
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
NEED_MODEL_DL=0
if [ "$WITH_MODEL" = "1" ] && [ ! -f "$MODEL_DIR/bundle.json" ]; then
  NEED_MODEL_DL=1
fi

if [ -z "$XERJ_BIN" ] || [ "$NEED_MODEL_DL" = "1" ]; then
  if [ -z "$XERJ_BIN" ] && [ "$SKIP_BINARY" = "1" ]; then
    echo "error: xerj binary not found and --skip-binary-install was set" >&2
    exit 1
  fi
  echo "==> Installing xerj via https://xerj.org/get..."
  if [ "$WITH_MODEL" = "1" ]; then
    XERJ_MODEL_DIR="$MODEL_DIR" curl -fsSL https://xerj.org/get | sh -s -- --with-model
  else
    curl -fsSL https://xerj.org/get | sh
  fi
  XERJ_BIN="$(find_xerj || true)"
  if [ -z "$XERJ_BIN" ]; then
    echo "error: xerj binary still not found after running installer" >&2
    exit 1
  fi
fi

echo " ok  Found $XERJ_BIN ($("$XERJ_BIN" --version | head -n 1))"

USE_FACTS_MODEL=0
if [ "$WITH_MODEL" = "1" ]; then
  if [ ! -f "$MODEL_DIR/bundle.json" ]; then
    echo "error: XERJ-Query model bundle not found at $MODEL_DIR (expected bundle.json)" >&2
    exit 1
  fi
  USE_FACTS_MODEL=1
  echo " ok  XERJ-Query model bundle verified at $MODEL_DIR"
fi

mkdir -p "$PLUGIN_DEST"
for item in plugin.json mcp_config.json hooks.json README.md assets hooks rules skills; do
  if [ -e "$PLUGIN_SRC/$item" ]; then
    cp -R "$PLUGIN_SRC/$item" "$PLUGIN_DEST"/
  fi
done
chmod +x "$PLUGIN_DEST/hooks/run_session_start.cmd" "$PLUGIN_DEST/hooks/session_start.py" || true

EXTRA_ENV=""
if [ "$SECURE" = "1" ]; then
  EXTRA_ENV="${EXTRA_ENV},
        \"XERJ_SECURE\": \"true\""
fi
if [ "$USE_FACTS_MODEL" = "1" ]; then
  EXTRA_ENV="${EXTRA_ENV},
        \"XERJ_FACTS_MODEL_DIR\": \"$MODEL_DIR\""
fi

cat >"$PLUGIN_DEST/mcp_config.json" <<EOF
{
  "mcpServers": {
    "xerj": {
      "command": "$XERJ_BIN",
      "args": ["mcp"],
      "env": {
        "XERJ_URL": "$URL",
        "XERJ_DATA_DIR": "$DATA_DIR",
        "XERJ_MCP_TOOLS": "all",
        "XERJ_EMBED_MODE": "$EMBED_MODE"${EXTRA_ENV}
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
  PATH="$(dirname "$XERJ_BIN"):$PATH" agy plugin validate --strict "$PLUGIN_DEST"
fi

if [ "$NO_AUTO_START" = "0" ]; then
  mkdir -p "$DATA_DIR"
  SERVER_FLAGS=(--data-dir "$DATA_DIR" --embed-mode "$EMBED_MODE")
  if [ "$SECURE" = "0" ]; then
    SERVER_FLAGS=(--insecure "${SERVER_FLAGS[@]}")
  fi
  if [ "$USE_FACTS_MODEL" = "1" ]; then
    SERVER_FLAGS+=(--facts-model-dir "$MODEL_DIR")
  fi

  echo "==> Installing user service via xerj service install..."
  "$XERJ_BIN" service install "${SERVER_FLAGS[@]}" || true

  PROBE_ARGS=(-fsS)
  if [ "$SECURE" = "1" ] && [ -f "$DATA_DIR/admin.key" ]; then
    PROBE_ARGS+=(-H "Authorization: ApiKey $(cat "$DATA_DIR/admin.key")")
  fi
  if ! curl "${PROBE_ARGS[@]}" "$URL/" >/dev/null 2>&1; then
    echo "==> Starting detached XERJ node at $URL (mode: $EMBED_MODE)..."
    "$XERJ_BIN" --detach "${SERVER_FLAGS[@]}" || true
  fi

  if [ "$SKIP_SKILLS_INDEX" = "0" ]; then
    SKILL_ARGS=(autoindex --skills --url "$URL")
    if [ "$SECURE" = "1" ] && [ -f "$DATA_DIR/admin.key" ]; then
      SKILL_ARGS+=(--api-key "$(cat "$DATA_DIR/admin.key")")
    fi
    if command -v setsid >/dev/null 2>&1; then
      setsid -f "$XERJ_BIN" "${SKILL_ARGS[@]}" </dev/null >/dev/null 2>&1 || true
    else
      nohup "$XERJ_BIN" "${SKILL_ARGS[@]}" </dev/null >/dev/null 2>&1 &
    fi
    echo " ok  Background skill indexing launched under prefix 'skills-*'"
  fi
fi

echo ""
echo "XERJ is installed natively & always-on for Antigravity:"
echo "  Plugin dir: $PLUGIN_DEST"
echo "  Binary:     $XERJ_BIN"
echo "  Data dir:   $DATA_DIR"
echo "  Embed mode: $EMBED_MODE"
echo "  Auth mode:  $([ "$SECURE" = "1" ] && echo "api-key (admin.key)" || echo "insecure (loopback dev)")"
if [ "$USE_FACTS_MODEL" = "1" ]; then
  echo "  Query-1:    $MODEL_DIR"
fi
echo "  Endpoint:   $URL"
