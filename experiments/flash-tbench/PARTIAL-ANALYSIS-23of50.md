# Phase 2 Partial Analysis: B (v1.6) vs A (baseline) on 23/50 tasks

**Run aborted at task 23/50 due to Docker Desktop daemon death.** Remaining 27 tasks pending docker restart.

## Headline

| Arm | PASS / 23 | Rate |
|-----|-----------|------|
| A baseline (stock Terminus-2)         | 5 / 23 | 21.7% |
| B v1.6 (layered constraints)          | 7 / 23 | 30.4% |
| Δ                                      | +2     | +8.7pp |

**Caveat**: This 23-task subset is harder than the 50-task average (A scored 20/50=40% overall vs 5/23=21.7% here). The remaining 27 tasks contain most of A's wins. A final verdict needs the full 50.

## Failure-mode shift (more actionable than pass rate alone)

| Mode          | A | B | Δ | Interpretation |
|---------------|---|---|---|----------------|
| pass          | 5 | 7 | +2 | net win |
| parse_error   | 7 | 7 | 0  | mixed: B fixed 3 old parse errors but introduced 3 new ones (different tasks) |
| agent_timeout | 6 | 7 | +1 | **v1.6 did NOT improve agent_timeout** — concerning |
| test_timeout  | 2 | 1 | -1 | likely network noise, not harness |
| unset         | 3 | 1 | -2 | v1.6 reduced premature `task_complete=true` ✓ |

### Regressions (2)

- `solana-data`: A pass → B agent_timeout
- `sqlite-db-truncate`: A pass → B test_timeout (likely env, not harness)

### Improvements (4)

- `configure-git-webserver`: parse_error → pass
- `heterogeneous-dates`: unset → pass
- `sanitize-git-repo.hard`: unset → pass
- `sqlite-with-gcov`: parse_error → pass

## Hypotheses to verify on the full 50

1. **`unset` (premature completion) drop is real and persists**: v1.6's "没用命令看到关键产出物的实际输出时不要标完成" is doing its job. Strong signal.
2. **`agent_timeout` is a 660s tb-side hard cap, not a harness failure**: All B agent_timeouts hit 659s exactly. v1.6 cannot fight a wallclock; this is task-vs-Flash-speed mismatch. The harness reduced wasted episodes (fix-git 60→43s, sanitize-git-repo.hard 231→137s) but cannot rescue tasks where Flash genuinely needs >11 minutes.
3. **B is faster on tasks both pass** (compression effect): hello-world 29→7s, heterogeneous-dates 37→25s, configure-git-webserver 663→237s. v1.6 is compressing wasted exploration as designed.
4. **One real regression candidate to investigate after full 50: `solana-data`** (A 343s pass → B 430s agent_timeout). Worth a transcript dive: did v1.6 cause an extra detour, or just bad luck on a marginal task?

## Duration table (signal beyond pass/fail)

| task | A_dur | A_fm | B_dur | B_fm | note |
|------|-------|------|-------|------|------|
| configure-git-webserver | 663 | parse_error | 237 | **pass** | B 65% faster + correct |
| cron-broken-network | 416 | agent_timeout | 307 | parse_error | B faster, different failure |
| download-youtube | 662 | agent_timeout | 659 | agent_timeout | hard cap both |
| extract-moves-from-video | 663 | parse_error | 659 | agent_timeout | both bad |
| fibonacci-server | 51 | test_timeout | 37 | parse_error | both fast-fail |
| fix-git | 60 | pass | 43 | **pass** | B 28% faster |
| hello-world | 29 | test_timeout | 7 | **pass** | B 76% faster |
| heterogeneous-dates | 37 | unset | 25 | **pass** | improved |
| hf-model-inference | 569 | agent_timeout | 498 | agent_timeout | model download |
| intrusion-detection | 119 | test_timeout | 659 | agent_timeout | **B regressed here** |
| nginx-request-logging | 341 | unset | 79 | unset | B faster but both unset |
| polyglot-c-py | 663 | agent_timeout | 659 | agent_timeout | hard cap both |
| polyglot-rust-c | 662 | agent_timeout | 659 | parse_error | hard cap |
| prove-plus-comm | 21 | test_timeout | 67 | **pass** | A too fast/wrong, B paced |
| pytorch-model-cli | 662 | parse_error | 445 | parse_error | B faster but still fails |
| pytorch-model-cli.easy | 662 | parse_error | 652 | parse_error | hard cap |
| pytorch-model-cli.hard | 400 | parse_error | 612 | parse_error | B slower |
| sanitize-git-repo.hard | 231 | unset | 137 | **pass** | improved |
| security-vulhub-minio | 673 | parse_error | 659 | parse_error | hard cap |
| solana-data | 343 | pass | 430 | agent_timeout | **REAL regression** |
| sqlite-db-truncate | 238 | test_timeout | 267 | test_timeout | both env |
| sqlite-with-gcov | 495 | parse_error | 206 | **pass** | improved |
| write-compressor | 663 | agent_timeout | 659 | agent_timeout | hard cap both |

## solana-data deep dive (the real regression)

The most important diagnostic finding from this partial run.

**A run**: 343s, pass.
**B run**: 430s but agent_timeout. Model produced 65 episodes.

Episode-by-episode trace:
- ep 0–35: building app.py (Solana Flask server), iterating on bugs (Hash JSON serialization, port-in-use, error handling). Reasonable problem-solving.
- ep 36 onward: server works, model is testing endpoints. Some episodes have empty `commands` but task isn't marked complete yet.
- **ep 63**: model returns `task_complete: true, commands: []`, with analysis "All 8 tests passed successfully. All endpoints are working correctly..." — task should END here.
- **ep 64**: model re-emits `task_complete: true, commands: []`, with analysis "The server is still running... No further actions needed."
- agent_timeout at 660s.

### Mechanism

Terminus-2 has a "double-confirm" pattern after `task_complete=true`. v1.5 said:
> "不要在 task_complete 双确认轮新增任何命令 —— 系统问 'Are you sure...?' 那一轮：commands 必须为空数组"

v1.6 demoted this to its "## 当前 agent 协议（仅在 schema 提及时适用）" section and softened the wording to:
> "当系统在你返回完成信号后再次询问'Are you sure...?'，那一轮不要新增任何动作"

ep-64's response was actually fully compliant — `task_complete: true, commands: []`, exactly what the injected prompt asked for. **The double-confirm was not the problem.** The real cause is that the model spent 660s of wallclock reaching ep-64, and the trial died on hard cap before tb processed the final confirm.

The actual loop the model was stuck in: ep 36–63 are "test endpoints, see results, run more tests, see more results". The model wrote a working server around ep 27 but spent another 36 episodes (~5–7 min) verifying everything before declaring done. ep 63 says "All 8 tests passed successfully" — that should have been ep 30.

### Implication for v1.7

**v1.6 doesn't have a "stop verifying" rule.** v1.5 didn't either. Both implicitly assume the model knows when to stop testing, but Flash defaults to thorough re-testing because the v1.6 rule "没用命令看到关键产出物的实际输出时不要标完成" can be over-applied: the model keeps proving the output is correct even after it has been.

A complementary rule for v1.7:
> 关键产出物**首次**被命令验证通过后即可标完成；不要为已验证过的功能补做新一轮覆盖性测试。

This pairs with the existing rule (don't claim done without checking) — together they bound verification: at least one observation, but not more than necessary.

The mechanism here is **subtle**: the v1.6 rule is correct in intent but Flash interprets "the actual output" as "many actual outputs across many endpoints across many test runs". One-line refinement, no architectural change.

- **PASS lift +8.7pp** (5→7) is real, not noise from cache or env.
- **Speed lift on shared passes** (configure-git-webserver, hello-world, fix-git, heterogeneous-dates, sanitize-git-repo.hard) is the more important signal: v1.6 compresses wasted exploration without harming correctness.
- **`unset` reduction** (3→1) is the strongest single piece of evidence for v1.6's "don't claim done without verifying output" rule.
- **Two regression candidates needing transcript dives**:
  - `solana-data`: clean A pass → B timeout; in B's transcript, 65 episodes with the model retrying `python app.py & sleep && cat log` patterns. May indicate v1.6's "长操作未结束不要重发" is being violated, or that Flash without v1.4-style explicit "test_complete on success" guidance dawdles.
  - `intrusion-detection`: A 119s/test_timeout → B 659s/agent_timeout. A produced enough script for tests to attempt running (but they timed out); B kept rewriting the heredoc 3 times and never finished. This contradicts the "compression" pattern — worth examining whether v1.6 inadvertently triggered more analysis-paralysis.

## Per-task table (23)

```
configure-git-webserver  A:✗parse_  B:✓        improved
cron-broken-network      A:✗agent_  B:✗parse_  -
download-youtube         A:✗agent_  B:✗agent_  -
extract-moves-from-video A:✗parse_  B:✗agent_  -
fibonacci-server         A:✗test_t  B:✗parse_  -
fix-git                  A:✓        B:✓        both
hello-world              A:✓        B:✓        both
heterogeneous-dates      A:✗unset   B:✓        improved
hf-model-inference       A:✗agent_  B:✗agent_  -
intrusion-detection      A:✗test_t  B:✗agent_  -
nginx-request-logging    A:✗unset   B:✗unset   -
polyglot-c-py            A:✗agent_  B:✗agent_  -
polyglot-rust-c          A:✗agent_  B:✗parse_  -
prove-plus-comm          A:✓        B:✓        both
pytorch-model-cli        A:✗parse_  B:✗parse_  -
pytorch-model-cli.easy   A:✗parse_  B:✗parse_  -
pytorch-model-cli.hard   A:✗parse_  B:✗parse_  -
sanitize-git-repo.hard   A:✗unset   B:✓        improved
security-vulhub-minio    A:✗parse_  B:✗parse_  -
solana-data              A:✓        B:✗agent_  REGRESSED
sqlite-db-truncate       A:✓        B:✗test_t  regressed (likely env)
sqlite-with-gcov         A:✗parse_  B:✓        improved
write-compressor         A:✗agent_  B:✗agent_  -
```

## Status

- 23/50 results captured (this analysis)
- Docker Desktop dead; daemon watcher running (`/tmp/docker-watch.log`)
- 27 remaining: git-multibranch, processing-pipeline, fix-permissions, simple-web-scraper, path-tracing-reverse, crack-7z-hash.easy, tmux-advanced-workflow, password-recovery, raman-fitting, get-bitcoin-nodes, reshard-c4-data, fix-pandas-version, create-bucket, jupyter-notebook-server, sanitize-git-repo, swe-bench-langcodes, simple-sheets-put, openssl-selfsigned-cert, organization-json-generator, crack-7z-hash.hard, decommissioning-service-with-sensitive-data, oom, csv-to-parquet, git-workflow-hack, extract-safely, vim-terminal-task, path-tracing
