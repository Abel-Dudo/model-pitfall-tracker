# 接力工作清单（HANDOFF）

> 上一次 session 已完成：v1.6 phase 2 数据、v1.7/v1.7.1 编码 regression。
> 本机阻塞：Docker Desktop 多次崩溃，且 WSL 整体重启清掉了所有守护进程。
> Commit `5fc8767` 已 包含全部代码 + judgments + transcripts + 守护脚本。

## 当前状态速查

| 维度 | 完成度 | 关键数据 |
|---|---|---|
| Phase 2 v1.6 vs A | ✅ 44/50 题真跑 | A 34.1% / B v1.6 40.9%（+6.8pp）|
| Phase 2 v1.6 缺 | 6 题 docker 崩溃 | password-recovery / oom / path-tracing / simple-web-scraper / fix-pandas-version / extract-safely |
| 编码 regression v1.6 | ✅ | detour=no 69.8%（v1.3 是 95.3% — **v1.6 编码退化 25.5pp**）|
| 编码 regression v1.7 | ✅ | 88.4% |
| 编码 regression v1.7.1 | ✅ | **90.7%（detour=yes 仅 1 题）** ← 当前最优 |
| Terminal A/B v1.7.1 | ⏸ 待跑 | 需 docker 起来 |

## 接力两条路径

### Path A：本机继续（需 Docker Desktop 起来）

1. 启动 Windows 上的 Docker Desktop，确认 WSL Integration 中 `Ubuntu-22.04` 已启用
2. WSL 内验证：`docker ps` 不报错
3. 跑 `bash experiments/flash-tbench/run_phase3_when_docker_back.sh`
   - 自动跑 v1.6 缺失 6 题（refill6）
   - 然后跑 v1.7.1 全 50 题
   - 预计 wall-clock 3-4 小时（之前 v1.6 用了 3h）
4. 跑完用 `python3 -c "..."` 算 v1.7.1 vs A 和 v1.6 的对比（脚本见 `runs/v16-analysis-summary.md` 思路）

**本机需要的**：
- 重新 apply 本机 patch_compose_proxy（删 proxy）：`git stash pop`
- 重新跑 `python3 patch_compose_proxy.py` patch 80 个 compose（如果重启后 ~/.cache/terminal-bench 还在就不用）
- 重新 fix `~/.docker/config.json`（删 credsStore=desktop.exe）：在重启后**很可能**自动恢复 `{"credsStore": "desktop.exe"}`，需要再清掉一次

### Path B：换台机器跑（推荐）

1. `git clone https://github.com/ztp559/model-pitfall-tracker.git`
2. `git checkout feat/flash-tbench-and-v16-regression`
3. 看 `experiments/flash-tbench/README.md`（已存在）+ 本文件
4. 那台机器要：
   - Docker（**稳定的**，不要 WSL2 + Docker Desktop 这套）
   - Python 3.11+ + uv
   - 国内/海外都行：本机的 `patch_compose_proxy.py` 默认是带 GFW 后机器的配置（PROXY_HOST=`host.docker.internal:7897` + Tsinghua mirror），海外机器需要把 PROXY 段删掉
   - `~/.hermes/.env` 要有 `DEEPSEEK_API_KEY=sk-...`
5. `uv tool install terminal-bench==0.2.18`（PyPI 没 0.1.1，0.2.18 兼容 dataset 0.1.1）
6. `bash experiments/flash-tbench/run_phase3_when_docker_back.sh` 自动续上

## 本机踩过的坑

- **PyPI 没 terminal-bench==0.1.1**：0.1.0 是另一个完全不同的 CLI（只有 `wizard`），实际要装 0.2.x（0.2.18 兼容）。原作者 README 写的版本号串了 dataset 版本号
- **dataset 拉取卡 GitHub.com**：tb 内部 `git clone github.com/laude-institute/terminal-bench` 在国内卡 5min 不动。手动 `git clone --depth 1 --branch dataset/terminal-bench-core/v0.1.x` 然后 cp 到 `~/.cache/terminal-bench/terminal-bench-core/0.1.1/` 即可
- **ghcr.io 403**：Docker Desktop 默认装 `~/.docker/config.json` 的 `credsStore=desktop.exe`，WSL 里跑会 403 拉不动镜像。删掉 credsStore（README 已记录）
- **Docker Desktop 在 WSL 不稳**：本机跑 phase2 期间崩了 2 次。建议换 native docker
- **judge LLM 必须对齐**：v1.3 用 hermes opus 判，v1.6 用 deepseek-pro 判，pro 比 opus 宽松会让 v1.6 看起来通过编码 regression（实际不通过）。**对比 v1.X harness 时必须用同一 judge**

## 待我审查的判断

- v1.7.1 用的是分级 markdown 列表（## + 1./2./3./4. + - 子项），字数 2206。比 v1.3 的 1780 多 24%。这违背"token 越少越好"原则，但换来更清晰的视觉强调
- 我没在 harness 里加任何针对单题的具体禁止词（曾经短暂尝试过"不绕到 SSL/代理"，因为是抄 T11 detour_signal 而被我自己拒绝——这是过拟合）

## 文件索引

```
experiments/flash-introspection/
├── harness/flash_v1_7_draft.md          # v1.7 草案（密集列表）
├── harness/flash_v1_7_1_draft.md        # v1.7.1 草案（分级列表）★ 推荐
├── runner_v17.py / runner_v17_1.py      # 跑编码 regression
├── judge_v13_dsp.py / judge_v16.py / judge_v17.py / judge_v17_1.py
├── judgments_v13_dsp/ / judgments_v17_1/ ...
├── transcripts_v17/ / transcripts_v17_1/
└── v16-full-analysis.md                 # ★ 总报告

experiments/flash-tbench/
├── templates/terminus-B-v17_1.txt        # v1.7.1 终端模板（已就绪）
├── run_phase3_when_docker_back.sh        # ★ 一键续跑
├── guardian_v2.sh                        # 等 docker 复活的守护
└── runs/v16-analysis-summary.md          # phase2 数据小结
```
