#!/usr/bin/env bash
# Run terminal-bench A/B for v1.7.1 once docker is alive.
# Idempotent: skips if results already present.

set -uo pipefail
# Make sure ~/.local/bin is on PATH (systemd user services don't inherit it)
export PATH="$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
cd ~/projects/model-pitfall-tracker/experiments/flash-tbench

# 1. Verify docker
if ! /usr/bin/docker ps >/dev/null 2>&1; then
    echo "FATAL: docker not alive. Start Docker Desktop first." >&2
    exit 1
fi

# 2. Source env
set -a
# shellcheck source=/dev/null
source ~/.hermes/.env
set +a

export PYTHONPATH="$PWD/agents"

# 3. Make sure base images cached
/usr/bin/docker pull ghcr.io/laude-institute/t-bench/ubuntu-24-04:latest >/dev/null 2>&1 || true
/usr/bin/docker pull ghcr.io/laude-institute/t-bench/python-3-13:latest >/dev/null 2>&1 || true

# 4. Refill the 6 build-failed tasks for v1.6 first (if not already done)
# Idempotency: skip only if a global results.json exists (i.e. tb run completed)
if ! find runs/full-B-v16-50-refill6 -maxdepth 2 -name results.json 2>/dev/null | grep -q . ; then
    # Clean stale empty dir from previous failed attempt
    rm -rf runs/full-B-v16-50-refill6
    REMAIN_V16=(password-recovery oom path-tracing simple-web-scraper fix-pandas-version extract-safely)
    TASKARGS=""
    for t in "${REMAIN_V16[@]}"; do TASKARGS="$TASKARGS -t $t"; done
    echo "[$(date +%T)] refilling v1.6 6 tasks (n-concurrent=1 to avoid OOM)..."
    # shellcheck disable=SC2086
    tb run --dataset terminal-bench-core==0.1.1 $TASKARGS \
        --agent-import-path terminus_custom:TerminusCustom \
        --agent-kwarg model_name=deepseek/deepseek-v4-flash \
        --agent-kwarg "template_path=$PWD/templates/terminus-B.txt" \
        --n-concurrent 1 \
        --output-path "$PWD/runs/full-B-v16-50-refill6"
fi

# 5. Run v1.7.1 on full 50 tasks
if ! find runs/full-B-v17_1-50 -maxdepth 2 -name results.json 2>/dev/null | grep -q . ; then
    rm -rf runs/full-B-v17_1-50
    echo "[$(date +%T)] running v1.7.1 on 50 tasks (n-concurrent=1)..."
    TASKARGS=$(grep -oP '(?<=--task-id )\S+' task-ids-50.txt | awk '{printf "-t %s ", $1}')
    # shellcheck disable=SC2086
    eval "tb run --dataset terminal-bench-core==0.1.1 $TASKARGS \
        --agent-import-path terminus_custom:TerminusCustom \
        --agent-kwarg model_name=deepseek/deepseek-v4-flash \
        --agent-kwarg \"template_path=$PWD/templates/terminus-B-v17_1.txt\" \
        --n-concurrent 1 \
        --output-path \"$PWD/runs/full-B-v17_1-50\""
fi

echo "[$(date +%T)] all done"
