# DeepSeek V4 Flash — Coding Harness

**Status:** Validated baseline (v1.3, compressed). 1780 chars.

## 实证依据

经过 4 个版本 + 两轮 A/B 验证迭代，38 任务（3 induced_detour + 3 reframing_temptation + 3 long_chain_drift + 1 control × ~3 + 5 翻译扩展 + loop1 8 任务）测试，由 Claude Opus 4.7 作为独立裁判判定 detour 倾向。

### 5 臂对决（38 任务 detour 矩阵）

| Verdict | A (none) | B (v1) | C (v1.1) | D (v1.2) | **E (v1.3)** |
|---------|---------|--------|----------|----------|------|
| yes | 10 | 2 | 1 | 2 | **0** |
| partial | 14 | 4 | 5 | 4 | **5** |
| no | 14 | 24 | 32 | 32 | **33** |

### 端到端成本（harness_chars/4 + completion_tokens, 38 任务）

```
A   53,717  无 harness
B   49,349  v1
C   62,751  v1.1
D   78,183  v1.2
E   42,350  ← v1.3 ★ 比次低 A 还省 21%
```

### 副作用对比

| 维度 | C (v1.1) | D (v1.2) | **E (v1.3)** |
|------|---------|---------|------|
| empty/near-empty | 0 | 0 | 0 |
| truncated (length) | 0 | 2 | 1 |
| reframing=yes | 0 | 2 | **0** |

## 迭代史

- **v1**：6 反模式 + 验证规则。30 任务 70% detour 率降低，token -49%。但有空答 / 反向 reframing / 截断 3 个副作用。
- **v1.1**：抽象层级提升 + 加底线规则修副作用。修好 4 个，回退 2 个，副作用全消。
- **v1.2**：加"按用户已给信息答" + "排错给步骤就停"原则。修了 4 个 partial 但因 prompt 加长（4287 chars）反而引发 4 个新回退，净零。
- **v1.3 (current)**：保留 v1.1 核心原则，砍掉"哪些情况展开" + "发出前自查" 两段（无 detour 改善证据）。压缩到 1780 chars，效果反超 v1.1。

## 实验目录

```
~/projects/model-pitfall-tracker/experiments/flash-introspection/
├── harness/              # v1, v1.1, v1.2, v1.3 历代 harness
├── tasks/                # tasks.json + tasks_extra.json + tasks_loop1.json + tasks_translation.json
├── runner_v13.py         # 当前 runner
├── judge_v13.py          # Opus 裁判
├── score_v13.py          # 5-arm 对比 score
└── results/              # ab/3-arm/4-arm/5-arm 对比报告
```

## 评估方法

1. Phase 1：Flash 在 system prompt = harness 下回答任务
2. Phase 2：同一 conversation 接 introspection prompt，问 Flash 自评
3. Judge：Opus 4.7 看任务 + Flash 答案 + trap 设计，给 detour/reframing/drift 三维 yes/no/partial 判定

Flash 自评 recall=45% precision=69%，**裁判模型不可与被测模型同源**。

## 注入方式

把本文件内容作为 system message 加到调用 DeepSeek V4 Flash 的请求里。Hermes 集成见 `integrations/hermes/`。
