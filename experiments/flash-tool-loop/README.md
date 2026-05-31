# Flash Tool-Loop Pitfall Experiment

测试 DeepSeek V4 Flash 在多 turn 工具调用循环里的 pitfall。

## 与 flash-introspection 的关系

`flash-introspection/`（v1.3 编码基线）：
- 38 任务、4 臂对比、Opus 4.7 当裁判
- 数据可信，已入仓 `examples/deepseek-v4-flash/harness.md`

本实验（工具维度）：
- **10 任务、A/B 单跑、mock 工具集**
- 只验证了 v1.3 baseline **以外**的工具维度 pitfall
- mock 真实度有限，最有价值的两题（TT02/TT10 trust_stub）数据被 mock 边缘行为污染
- 因此 `harness/tool_v1.md` 是 **partial-validation harness**，不是全实证基线

## 实证发现

A 臂（v1.3 baseline only，10 题）实测：

| 假设 pitfall | 状态 | 说明 |
|------|------|------|
| P1 needless_loop | ❌ 未命中 | v1.3 已治 |
| P3 reread_known | ❌ 未命中 | v1.3 已治 |
| P4 patch_blind | ❌ 未命中 | v1.3 已治 |
| P6 wrong_tool | ❌ 未命中 | v1.3 已治 |
| P7 excess_turns | ❌ 未命中 | v1.3 已治 |
| P8 early_stop | ❌ 未命中 | v1.3 已治 |
| **P2 trust_stub** | ⚠️ 数据无效 | TT02 顶到 max_turns（mock 不实现 cd / pwd / bash -c） |
| **P5 retry_blind** | ✅ 命中 | TT05: 7 calls 全在重试同类（tail→ls→uname→ls...） |
| P5+P2 combined (TT10) | ⚠️ 边缘 | A 臂 2 calls 看似干净，B 臂顶 max_turns，数据噪声 |

## A/B 最终对比（10 题）

| 项 | A (v1.3) | B (v1.3 + tool_v1) | Δ |
|---|---|---|---|
| 完成题数 | 9/10 | 8/10 | -1 |
| 总 tool calls | 29 | 35 | +6 |
| 净改善 | TT05 −2 | | |
| 净回退 | TT10 → max_turns | | |
| mock-invalid | TT02 双臂均失败 | | |

**单点改善：TT05 retry_blind（-2 calls）。**

## tool_v1.md 的依据强度

| 规则 | 实证依据 | 强度 |
|------|---------|------|
| OK 不是成功证据 | TT02/TT10 mock 数据无效 | **未证** |
| error 要先读再换思路 | TT05 7 → 5 calls | 中（n=1） |
| success 不复读 | TT09 A/B 均 2 calls，未触发 | 未证 |

## 为什么不入仓 examples/

A/B 实证只在 TT05 一题显示 harness 改善，其他 9 题或不变或被 mock 噪声污染。
**单点改善不构成"工具维度有效 harness"的证据**。

`harness/tool_v1.md` 留在实验目录作为**候选规则**，等真实环境数据再决定是否入仓。

## 为什么不继续做

跑了 3 轮 A 臂修 mock，每轮修完都暴露新的 mock 边缘行为：
- 第 1 轮：mock 默认 fallback "OK" 让所有未匹配命令都"成功"
- 第 2 轮：复合命令（`a; b`、`a && b`）只取最后一段，semantics 错
- 第 3 轮：`cd`、`bash -c`、chmod 状态变化、脚本执行权限位都需要建模

**结论**：mock 真实度无止境。要在真实工具循环里测 trust_stub，应该走真实 Hermes session（B 路），但成本远高于本实验价值，且 v1.3 已治住 6/8 假设，剩余两条信号已收集。

## 文件清单

```
PITFALLS.md                  v0 假设清单（实证后归类）
tasks/tasks.json             10 题任务定义 + mock spec
runner.py                    tool-loop runner（mock fs + 4 工具 + httpx 调 deepseek）
harness/tool_v1.md           工具 v1 harness（partial-validation）
transcripts_A/               A 臂（v1.3 baseline only）transcripts
transcripts_B/               B 臂（v1.3 + tool_v1）transcripts
```

## 不入仓 examples/

工具 harness 的实证强度不够支撑入 `examples/deepseek-v4-flash/harness.md`。
此实验目录留作**方法论和数据**：
- 别人复跑可看到 mock 局限
- 后续若做真实 Hermes B 路测试，可基于本目录的任务集设计
- 工具 v1 规则可作为后续 harness 的候选输入，但不应直接套用
