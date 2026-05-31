# Flash + Terminal-bench A/B Experiment

DeepSeek V4 Flash 在 [Terminal-bench](https://github.com/laude-institute/terminal-bench) 上的 harness A/B 实验。
姊妹实验：`../flash-introspection/`（编码维度 v1.3 harness）和 `../flash-tool-loop/`（工具循环 mock）。

## 实验当前状态（2026-05-31）

```
A 臂 baseline (stock Terminus-2 prompt):
  full-A-short 59 题 → 50 有效样本，20 PASS (40%)，wall time ~2h

B 臂 harness 迭代:
  v1.4 指导式  → 0/10 (KeyError，花括号问题，已废)
  v1.4.1 精简 → 用户叫停（"开始跑偏，应该只做约束不做指导"）
  v1.5 纯约束 → 1/10 (但 9 条中 6 条绑死 Terminus-2 schema，编码 regression token +105%)
  v1.6 分层  → ✅ 编码 regression 通过（按"完成任务为主，token 省力而为"标准）
  v1.6 phase 2 50 题 → 待跑（本次接力的目标）
```

详细演化和决策：见 commit history 和 transcripts。

## 目录结构

```
flash-tbench/
├── README.md                       本文档
├── agents/
│   └── terminus_custom.py          继承 Terminus2，仅 override _get_prompt_template_path
├── templates/
│   ├── terminus-A.txt              A 臂：stock Terminus-2 模板（verbatim）
│   ├── terminus-B.txt              B 臂当前生效模板（v1.6 harness + stock）
│   ├── terminus-B-v14.txt ~ v16    历次 B 臂版本归档
│   └── terminus-B.txt.v14          v14 时的旧 B 模板备份
├── run_ab.sh                       统一运行入口
├── patch_compose_proxy.py          一次性给 80 个 docker-compose.yaml 注入代理/镜像/cache 卷
├── task-ids-50.txt                 50 题 phase 2 任务清单
├── exclude-long.txt                A 短链跑时排除的耗时题
└── results-archive/                关键 run 的 results.json + run_metadata.json
    ├── full-A/                     A 臂全量 80 题（首次）
    ├── full-A-short/               A 臂短链 59 题（剔除 docker build fail）
    ├── full-A-short-cached/        cache 重跑 12 个 test_timeout 题
    ├── mini-A/, mini-A-fill3/      A 早期 mini 验证
    ├── mini-B/                     B 早期 mini（v1.3 harness）
    ├── sanity-B-v14-fixed/         v1.4 sanity（花括号修复后）
    └── sanity-B-v15/               v1.5 sanity 10 题（1/10 PASS）
```

agent 对话日志（`runs/.../agent-logs/` 共 783M）和 tmux 录像（`runs/.../sessions/` 共 741M）
没入仓——失败分析在原机器做。如需要再单独打包归档。

## 接力跑 phase 2 50 题（性能更好的设备上）

### 1. 环境

```bash
# git clone + 切到分支
git clone https://github.com/ztp559/model-pitfall-tracker.git
cd model-pitfall-tracker
git checkout feat/flash-tbench-and-v16-regression
cd experiments/flash-tbench

# Python 3.11+，Docker，uv
uv tool install terminal-bench==0.1.1

# DeepSeek key（可改用其他 LiteLLM provider，见下文）
mkdir -p ~/.hermes && cat > ~/.hermes/.env <<EOF
DEEPSEEK_API_KEY=sk-...
EOF
```

### 2. 一次性 patch 80 个 docker-compose.yaml

注入 proxy、PyPI 镜像、pip/uv cache 挂载。**先按机器实际情况调整再跑。**

打开 `patch_compose_proxy.py`，根据机器情况修改：
- `PROXY_HOST`：本机如果不在 GFW 后，删掉 proxy 相关 env 即可
- `MIRROR`：海外机器改用 `https://pypi.org/simple` 或就近 mirror
- cache 路径用 `Path.home()` 取，无需改

```bash
# 让 terminal-bench 先把 dataset 下到 ~/.cache/terminal-bench/
tb run --dataset terminal-bench-core==0.1.1 --task-id hello-world \
       --agent-import-path terminus_custom:TerminusCustom \
       --agent-kwarg model_name=deepseek/deepseek-v4-flash \
       --agent-kwarg template_path="$PWD/templates/terminus-A.txt" \
       --output-path /tmp/smoke-test
# 这步会拉取 80 题的 task 定义到 cache。

# 然后批量 patch
mkdir -p ~/.cache/tb-pip-cache ~/.cache/tb-uv-cache
python patch_compose_proxy.py
```

### 3. 跑 phase 2

```bash
# B 臂 v1.6 全 50 题
./run_ab.sh B runs/full-B-v16-50 --task-ids-file task-ids-50.txt --n-concurrent 4

# 容器内存 ~500MiB/个，并发 4 需要 ~2.4G 可用。机器吃力就降到 --n-concurrent 2。
# Wall time 估算：A 臂 59 题 119 min，所以 50 题 v1.6 大约 2-3h。
```

### 4. 结果回传

跑完把 `runs/full-B-v16-50/<timestamp>/` 整个打包传回原机器分析：

```bash
tar czf full-B-v16-50.tar.gz runs/full-B-v16-50/
# 然后 scp / rsync / 网盘 都行
```

## 切换模型 provider

`run_ab.sh` 里 `--agent-kwarg model_name=...`，这是 LiteLLM 格式，常见：

```
deepseek/deepseek-v4-flash      # DeepSeek 直连，需 DEEPSEEK_API_KEY
openrouter/deepseek/deepseek-v4-flash  # OpenRouter，需 OPENROUTER_API_KEY
openai/gpt-4o-mini              # OpenAI，需 OPENAI_API_KEY
```

切 provider 时记得在 `~/.hermes/.env` 里换对应 key，其余不动。

## 已知坑

- Docker `credsStore=desktop.exe` 会导致 GHCR 拉镜像失败。修法：
  ```bash
  jq 'del(.credsStore)' ~/.docker/config.json > /tmp/c.json && mv /tmp/c.json ~/.docker/config.json
  ```
- 国内机器：MIRROR + cache 卷必备，没这俩 pip 安装会 timeout，直接误判模型超时。
- Terminus-2 有"双确认"机制（第一次 task_complete=true 后会再问一次确认）——这是 stock 模板没说明的隐藏行为，导致 agent_timeout 失败的主要原因。v1.6 harness 试图 mitigate 这个。
- B 模板的 `terminus-B.txt` 是当前 active 版本（v1.6）。v14/v141/v15 都在 templates/ 里归档可以随时切回。
