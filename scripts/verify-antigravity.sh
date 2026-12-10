#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
VERIFY_PY="$REPO_ROOT/tests/antigravity/verify_e2e.py"

PORT="${XERJ_VERIFY_PORT:-9299}"
VALIDATE_INSTALLED=0
NEURAL=0
HUB_ONLINE=0
WITH_MODEL=0
MODEL_DIR=""
POSTGRES_URL=""
POSTGRES_PW_ENV="PGVERIFY_PW"
POSTGRES_TABLE="public.orders"
BENCHMARK=0
JSON_OUT=""
BINARY=""

while [ "$#" -gt 0 ]; do
  case "$1" in
    --port) PORT="${2:?--port requires a value}"; shift 2 ;;
    --binary) BINARY="${2:?--binary requires a value}"; shift 2 ;;
    --validate-installed) VALIDATE_INSTALLED=1; shift ;;
    --neural) NEURAL=1; shift ;;
    --hub-online) HUB_ONLINE=1; shift ;;
    --with-model)
      WITH_MODEL=1
      if [ "$#" -gt 1 ] && [ "${2:0:1}" != "-" ]; then
        MODEL_DIR="$2"; shift 2
      else
        shift
      fi
      ;;
    --postgres-url) POSTGRES_URL="${2:?--postgres-url requires a value}"; shift 2 ;;
    --postgres-password-env) POSTGRES_PW_ENV="${2:?--postgres-password-env requires a value}"; shift 2 ;;
    --postgres-table) POSTGRES_TABLE="${2:?--postgres-table requires a value}"; shift 2 ;;
    --benchmark) BENCHMARK=1; shift ;;
    --json-out) JSON_OUT="${2:?--json-out requires a value}"; shift 2 ;;
    -h|--help)
      cat <<'EOF'
Usage: verify-antigravity.sh [OPTIONS]

Options:
  --port <PORT>          Preferred test node port (default: 9299)
  --binary <PATH>        Explicit xerj binary path
  --validate-installed   Validate ~/.gemini/config/plugins/xerj
  --neural               Run with --embed-mode neural
  --hub-online           Pull 12-factor-agents from Hub and verify xerj_hub_*
  --with-model [DIR]     Verify XERJ Query-1 (/_facts and xerj_facts_ask)
  --postgres-url <DSN>   Verify live Postgres CDC via xerj_sources
  --benchmark            Print latency & payload reduction receipt
  --json-out <PATH>      Save JSON receipt to file
EOF
      exit 0
      ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done

PY_BIN="$(command -v python3 || command -v python)"
ARGS=("$VERIFY_PY" "--port" "$PORT")
[ -n "$BINARY" ] && ARGS+=("--binary" "$BINARY")
[ "$VALIDATE_INSTALLED" = "1" ] && ARGS+=("--validate-installed")
[ "$NEURAL" = "1" ] && ARGS+=("--neural")
[ "$HUB_ONLINE" = "1" ] && ARGS+=("--hub-online")
if [ "$WITH_MODEL" = "1" ]; then
  ARGS+=("--with-model")
  [ -n "$MODEL_DIR" ] && ARGS+=("$MODEL_DIR")
fi
if [ -n "$POSTGRES_URL" ]; then
  ARGS+=("--postgres-url" "$POSTGRES_URL" "--postgres-password-env" "$POSTGRES_PW_ENV" "--postgres-table" "$POSTGRES_TABLE")
fi
[ "$BENCHMARK" = "1" ] && ARGS+=("--benchmark")
[ -n "$JSON_OUT" ] && ARGS+=("--json-out" "$JSON_OUT")

exec "$PY_BIN" "${ARGS[@]}"
