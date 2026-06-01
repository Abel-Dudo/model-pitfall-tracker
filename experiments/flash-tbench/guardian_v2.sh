#!/usr/bin/env bash
# Guardian-v2: wait up to 60min for docker to come back, then auto-run phase3.

set -uo pipefail
LOG=/tmp/tb-guardian2.log
echo "[$(date +%T)] guardian-v2 started, waiting for docker (up to 60min)..." | tee -a "$LOG"

DEADLINE=$(( $(date +%s) + 3600 ))
while [ "$(date +%s)" -lt "$DEADLINE" ]; do
    if /usr/bin/docker ps >/dev/null 2>&1; then
        echo "[$(date +%T)] docker is alive, launching phase3..." | tee -a "$LOG"
        break
    fi
    sleep 10
done

if ! /usr/bin/docker ps >/dev/null 2>&1; then
    echo "[$(date +%T)] FATAL: docker did not come back in 60min" | tee -a "$LOG"
    exit 1
fi

# Run phase3
~/projects/model-pitfall-tracker/experiments/flash-tbench/run_phase3_when_docker_back.sh 2>&1 | tee -a "$LOG"

echo "[$(date +%T)] guardian-v2 done" | tee -a "$LOG"
