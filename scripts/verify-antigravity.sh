#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
VERIFY_PY="$REPO_ROOT/tests/antigravity/verify_e2e.py"

PORT="${XERJ_VERIFY_PORT:-9299}"
VALIDATE_INSTALLED=0
NEURAL=0
BENCHMARK=0
JSON_OUT=""
BINARY=""

while [ "$#" -gt 0 ]; do
  case "$1" in
    --port) PORT="${2:?--port requires a value}"; shift 2 ;;
    --binary) BINARY="${2:?--binary requires a value}"; shift 2 ;;
    --validate-installed) VALIDATE_INSTALLED=1; shift ;;
    --neural) NEURAL=1; shift ;;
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
[ "$BENCHMARK" = "1" ] && ARGS+=("--benchmark")
[ -n "$JSON_OUT" ] && ARGS+=("--json-out" "$JSON_OUT")

exec "$PY_BIN" "${ARGS[@]}"
