# Project halted on 2026-06-01

User decision: 完全停止 this experiment. The 7 unpushed local commits below
contain phase 2 results, v1.7 / v1.7.1 harness drafts, judge alignment work,
and the systemd guardian. They are NOT pushed to any remote because the old
`ztp559` GitHub account was suspended and the user did not request migration
of this repo to the new `Abel-Dudo` account.

## Where the data lives

- Local working tree: `~/projects/model-pitfall-tracker/`
- Local commits ahead of (now-inaccessible) origin: 7
- Cold backup: `~/backups/model-pitfall-tracker-20260601-1800.bundle` (1.3 MB)
  - To restore on another box: `git clone <bundle> model-pitfall-tracker`

## Last known status

- ✅ Phase 2 v1.6 vs A baseline (44 of 50 real-run tasks): A 34.1% / B v1.6 40.9% (+6.8pp)
- ✅ Coding regression v1.6 vs v1.3 (same judge): v1.6 detour=no 69.8%, v1.3 95.3% — v1.6 regresses 25.5pp
- ✅ Coding regression v1.7 / v1.7.1: 88.4% / 90.7% (v1.7.1 is the lowest detour=yes count → recommended draft)
- ❌ Phase 2 v1.6 missing 6 tasks (docker daemon crashed mid-run): never refilled
- ❌ Terminal A/B for v1.7 / v1.7.1: never run

## Why phase3 kept dying

WSL2 Docker Desktop with default 8 GB ceiling cannot survive `n_concurrent=2`
parallel `docker compose build` when builds install pandas / pip-installs heavy
packages. The daemon OOMs and restarts; tb-run aborts. The `phase3` script in
`experiments/flash-tbench/run_phase3_when_docker_back.sh` has been patched to
use `n_concurrent=1` but was never re-run.

If you resume:
1. start Docker Desktop on Windows
2. `bash experiments/flash-tbench/run_phase3_when_docker_back.sh`
3. expect ~150 min wall time for the 50-task v1.7.1 A/B run

## Files of interest

- `experiments/flash-introspection/v16-full-analysis.md` — full experiment writeup
- `experiments/flash-introspection/harness/flash_v1_7_1_draft.md` — recommended draft
- `experiments/flash-tbench/score_v17_1.py` — aggregate A vs v1.6 vs v1.7.1
- `HANDOFF.md` — multi-device continuation notes
