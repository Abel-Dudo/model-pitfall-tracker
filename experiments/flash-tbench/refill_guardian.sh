#!/usr/bin/env bash
# Wait for docker daemon to come back, then re-run the 6 build-failed tasks for B arm.
# Idempotent: skips if results already exist for all 6 tasks.

set -uo pipefail
LOG=/tmp/tb-refill6.log
REMAINING=(password-recovery oom path-tracing simple-web-scraper fix-pandas-version extract-safely)

echo "[$(date +%T)] guardian started, waiting for docker..." | tee -a "$LOG"

# Wait up to 30 min for docker symlink to be reattached AND daemon responsive
DEADLINE=$(( $(date +%s) + 1800 ))
while [ "$(date +%s)" -lt "$DEADLINE" ]; do
    if [ -e /mnt/wsl/docker-desktop/cli-tools/usr/bin/docker ] \
       && /usr/bin/docker ps >/dev/null 2>&1; then
        echo "[$(date +%T)] docker is alive" | tee -a "$LOG"
        break
    fi
    sleep 5
done

if ! /usr/bin/docker ps >/dev/null 2>&1; then
    echo "[$(date +%T)] FATAL: docker did not come back within 30min, exiting" | tee -a "$LOG"
    exit 1
fi

# Pull base images once (cheap if already cached)
/usr/bin/docker pull ghcr.io/laude-institute/t-bench/ubuntu-24-04:latest 2>&1 | tail -1 | tee -a "$LOG"
/usr/bin/docker pull ghcr.io/laude-institute/t-bench/python-3-13:latest 2>&1 | tail -1 | tee -a "$LOG"

cd ~/projects/model-pitfall-tracker/experiments/flash-tbench

# Build -t flags
TASKARGS=""
for t in "${REMAINING[@]}"; do TASKARGS="$TASKARGS -t $t"; done

# Source env (needs DEEPSEEK_API_KEY)
set -a
# shellcheck source=/dev/null
source ~/.hermes/.env
set +a

export PYTHONPATH="$PWD/agents"

echo "[$(date +%T)] launching tb run for ${#REMAINING[@]} tasks" | tee -a "$LOG"

# n_concurrent=2 to be gentler on a freshly-started daemon
# shellcheck disable=SC2086
tb run \
    --dataset terminal-bench-core==0.1.1 \
    $TASKARGS \
    --agent-import-path terminus_custom:TerminusCustom \
    --agent-kwarg model_name=deepseek/deepseek-v4-flash \
    --agent-kwarg "template_path=$PWD/templates/terminus-B.txt" \
    --n-concurrent 2 \
    --output-path "$PWD/runs/full-B-v16-50-refill6" 2>&1 | tee -a "$LOG"

echo "[$(date +%T)] guardian done" | tee -a "$LOG"
