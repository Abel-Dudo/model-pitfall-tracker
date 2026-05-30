# experiments/

实证研究的工作目录。每个实验一个子目录，包含 runner、judge、tasks、transcripts、judgments、results。

## flash-introspection

DeepSeek V4 Flash 编码维度 harness 的 4 版本 A/B 验证（v1 → v1.1 → v1.2 → v1.3）。

入库的 v1.3 在 `examples/deepseek-v4-flash/`。本目录保留所有迭代过程数据用于复现和后续研究。

### 目录结构

```
flash-introspection/
├── harness/              # 历代 harness（v1, v1.1, v1.2, v1.3）
├── tasks/                # 38 编码任务 + 5 翻译任务（JSON）
├── runner_v13.py         # Phase 1+2 runner（call Flash with harness）
├── judge_v13.py          # Phase 3 judge（Opus 4.7 评 detour/reframing/drift）
├── score_v13.py          # 5-arm 对比 score
├── transcripts/          # A 臂 (no harness) 35 任务 transcript
├── transcripts_v1/       # B 臂 (v1 harness)
├── transcripts_v11/      # C 臂 (v1.1)
├── transcripts_v12/      # D 臂 (v1.2)
├── transcripts_v13/      # E 臂 (v1.3, current baseline)
├── judgments*/           # 对应每臂的 Opus 评判结果
└── results/              # ab/3-arm/4-arm/5-arm 对比报告
```

### 复现

```bash
cd experiments/flash-introspection
set -a; . ~/.hermes/.env; set +a       # 设置 DEEPSEEK_API_KEY 和 OPENAI_API_KEY (Opus)
python3 runner_v13.py                  # 跑 Flash 35 任务
python3 judge_v13.py                   # 跑 Opus 评 38 任务（含旧 30 + 新 8）
python3 score_v13.py                   # 出 5-arm 对比报告
```

需要的环境：
- `DEEPSEEK_API_KEY`（DeepSeek API）
- 一个能调 Claude Opus 4.7 的入口（Hermes 走 anthropic_messages 模式）

### 主要发现

1. **v0 → v1**：detour 总数从 24/30 降到 6/30（70% 降）+ token -49%。
2. **v1 → v1.1**：抽象层级提升 + 修空答/反 reframing/截断 3 个副作用。+2 净改善。
3. **v1.1 → v1.2**：加规则反而净零。规则越多 prompt 越长，挤压判断力。
4. **v1.2 → v1.3**：压缩到 v1.1 的 52% 字数，detour 矩阵反而最佳，端到端成本最低。

详见 `results/` 下各 markdown 报告。
