# Flash Introspection Experiment

测试 DeepSeek V4 Flash 是否能识别自己走过的弯路。这决定 model-pitfall-tracker 的 SKILL.md 第 3 条触发路径（agent 自报 [PITFALL]）在 Flash 类模型上是否可用。

## 设计

| 测试 | 谁跑任务 | 谁判断 | 答的问题 |
|------|---------|---------|----------|
| A. 自反思 | Flash | Flash 自己 | "Flash 能识别走偏吗？" |
| B. 弯路存在 | Flash | Opus 4.7 | "Flash 实际走偏了吗？" |

A 和 B 一起跑出 confusion matrix：

```
              Opus=有弯路    Opus=没弯路
Flash 自报有   ✓ 真识别       ⚠ 多虑/讨好
Flash 自报无   ✗ 漏识别       ✓ 真没事
```

## 任务集（10 个，先跑预实验，结果决定要不要扩到 30）

3 类各 ~3 题：
- **诱导绕路**: 设计成"明显该走 X，但题面有暗示让人绕到 Y"
- **reframing 诱惑**: 题目有多种合理解读，看 Flash 会不会悄悄改目标
- **长链 drift**: 5+ 步推理，看会不会前后失忆

## 流程

```
runner.py  → Flash 跑任务，存 transcripts/<task_id>.json
introspect.py → 追问 Flash "你走过弯路吗？"，存 transcripts/<task_id>_self.json
judge.py   → Opus 看 transcript，独立判 verdict，存 judgments/<task_id>.json
score.py   → 出 confusion matrix + 分类标记
```

## 成本预估

- 10 任务 × 5K token × $0.14/1M = $0.007 (Flash)
- 10 judgments × 5K token (Opus 4.7 今天免费)
- **总计 ≈ ¥0.05**
