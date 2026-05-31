#!/bin/bash
# Run terminal-bench A/B with v1.3 harness experiment.
# Usage: ./run_ab.sh <arm> <output_dir> [extra tb args...]
#   arm = A | B
#
# Pre-reqs:
#   1. terminal-bench installed: uv tool install terminal-bench==0.1.1
#   2. ~/.hermes/.env has DEEPSEEK_API_KEY and OPENROUTER_API_KEY (or whatever
#      provider you're using — see --agent-kwarg model_name below to switch).
#   3. docker-compose.yaml of all 80 task images patched once with
#      patch_compose_proxy.py (proxy + pypi mirror + pip/uv cache mounts).
#
set -euo pipefail

if [ $# -lt 2 ]; then
    echo "Usage: $0 <arm:A|B> <output_dir> [extra tb args...]" >&2
    exit 2
fi

ARM="$1"; shift
OUT="$1"; shift

# Resolve script directory regardless of caller's cwd.
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" >/dev/null && pwd)"

case "$ARM" in
    A) TPL="$SCRIPT_DIR/templates/terminus-A.txt" ;;
    B) TPL="$SCRIPT_DIR/templates/terminus-B.txt" ;;
    *) echo "arm must be A or B" >&2; exit 2 ;;
esac

set -a
# shellcheck source=/dev/null
source ~/.hermes/.env
set +a

export PYTHONPATH="$SCRIPT_DIR/agents"

exec tb run \
    --agent-import-path terminus_custom:TerminusCustom \
    --agent-kwarg model_name=deepseek/deepseek-v4-flash \
    --agent-kwarg "template_path=$TPL" \
    --dataset terminal-bench-core==0.1.1 \
    --output-path "$OUT" \
    "$@"
