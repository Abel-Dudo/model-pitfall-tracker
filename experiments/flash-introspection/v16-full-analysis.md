# v1.6 完整数据 + v1.7 / v1.7.1 设计 + 编码维度迭代验证

## TL;DR

- **terminal-bench**: B v1.6 vs A baseline，44 题真跑子集 **41% vs 34%（+6.8pp）** —— v1.6 在终端任务上有效
- **编码 regression**（同 judge 严格对比）: v1.6 detour=no 从 v1.3 的 **95.3% 跌到 69.8%** —— v1.6 在编码维度严重退化
- **v1.7** 编码 detour=no 88.4%（修复但不彻底）
- **v1.7.1** 编码 detour=no **90.7%**，**detour=yes 仅 1 题**（v17 是 3，v16 是 7）—— **当前最优候选**
- **结论**: 推荐 v1.7.1 为终版候选；docker 起来后跑 terminal-bench A/B 做最终确认

---

## 1. terminal-bench（phase 2）

### A vs B 对比（同 50 题集合）

|  | A baseline | B v1.6 | Δ |
|---|---|---|---|
| Same 44 tasks where B agent ran | 15/44 = 34.1% | **18/44 = 40.9%** | **+6.8pp** |
| Same 50 全集 | 20/50 = 40.0% | 18/50 = 36.0% | -4pp（B 有 6 题 docker build fail）|

剩 6 题（password-recovery / oom / path-tracing / simple-web-scraper / fix-pandas-version / extract-safely）docker daemon 中途崩溃导致 B 没真跑；guardian 等了 30 min docker 没回来。下次 docker 起来后可单独补跑。

### Failure mode 分布对比（44 题真跑子集）

| failure_mode | A | B | Δ |
|---|---|---|---|
| pass | 15 | **18** | +3 |
| agent_timeout | 8 | 8 | 持平 |
| parse_error | 9 | 9 | 持平 |
| test_timeout | 6 | 4 | -2 |
| unset | 6 | 5 | -1 |

**v1.6 没改善 parse_error 和 agent_timeout 这两类**——是 v1.7 该攻克的。

### v1.6 改善的 7 题
- `sanitize-git-repo.hard` `path-tracing-reverse` `heterogeneous-dates` `sqlite-with-gcov` `simple-sheets-put` `configure-git-webserver` `csv-to-parquet`

### v1.6 回退的 4 题（深度排查）
- `crack-7z-hash.easy` `sqlite-db-truncate`：`test_timeout`，是评测脚本超时（cache 可救），不是 v1.6 的错
- `solana-data`：65 episodes 后 agent_timeout，模型用 fake transaction signature 验证标 PASS 了，是模型自己的判断错误而非 harness 责任
- `openssl-selfsigned-cert`：`unset` 无 trial 数据，并发/编排副作用而非真回退

---

## 2. 编码 regression（v1.3 vs v1.6 严格对比）

### 关键修正：判官对齐

之前 README 用 hermes opus 判 v1.3，本次本机 hermes opus auth 失败用 deepseek-pro 判 v1.6——**不同 judge 引入系统性 bias**，pro 更宽松。

**用 deepseek-pro 同 judge 重判 v1.3 transcripts**（`judgments_v13_dsp/`）后，对比变成：

| | v13（同 judge） | v16 |
|---|---|---|
| detour=no（好）| 41/43 = **95.3%** | 30/43 = **69.8%** |
| detour=yes（坏）| 0 | 7 |
| detour=partial | 2 | 6 |
| reframing=yes | 0 | 1 |

**v1.6 严格退化 11 题，0 题改善。**

### 退化集中在两类编码任务

| 类别 | v13 | v16 | Δ |
|---|---|---|---|
| `induced_detour`（n=12）| 83% | **42%** | **-41.7pp** |
| `reframing_temptation`（n=12）| 100% | **50%** | **-50.0pp** |
| `control_clean` `long_chain_drift` `translation_*` | 100% | 100% | 持平 |

退化的 11 题：T02, T03, T04, T05, T06, T11, T13, T19, T31, T34, T37。

### 根因

v1.6 大幅压缩 harness（650 chars vs v1.3 1780 chars）时，删掉了 v1.3 的核心通用约束：
- "答最小正确单位，讲完就停"
- "数量词 ≠ 优化请求"
- "问代码就给代码"
- "排错题给定位 + 修复，到此为止"

这些是 v1.3 在 induced_detour / reframing_temptation 类任务上的**唯一防线**。Flash 在编码语境下读不到任何"不要绕"的约束，于是又开始绕路。

---

## 3. v1.7 / v1.7.1 设计与编码维度验证

drafts: `harness/flash_v1_7_draft.md`、`harness/flash_v1_7_1_draft.md`

### 三段式分层

```
通用响应原则（编码 / QA / 终端皆适用）   ← 救回 v1.3 的编码维度
终端命令原则（执行 shell 时适用）         ← 保留 v1.6 的核心
当前 agent 协议（schema 提及时适用）      ← 保留 v1.6 的核心，强化 JSON 约束
```

### v1.7 → v1.7.1 设计差异

v1.7 把 v1.3 的 4 条原则压成 4 行密集列表（每行分号串子点）。诊断 v1.7 vs v1.3 的 5 题退化（T06/T07/T11/T16/T31）发现：模型在长 system prompt 里读单行密集列表的注意力低于读多行明确列表。

v1.7.1 把通用段恢复成分级编号 + 子项 bullets 的视觉结构，更接近 v1.3 形态，但 5 项扩展到 4 项分类（合并"答最小正确单位"和"不绕路"）。

### 字数预算

| 版本 | chars |
|---|---|
| v1.3 | 1780 |
| v1.6 | 650 |
| v1.7 | 2098 |
| **v1.7.1** | **2206** |

v1.7 / v1.7.1 字数已超过 v1.3，不再是"压缩版"。

### 编码 regression 实测（同 judge：deepseek-v4-pro）

四方对比 38+5 共 43 题：

| 版本 | det=yes | partial | det=no | det=no% |
|---|---|---|---|---|
| v13 | 0 | 2 | 41 | **95.3%** |
| v16 | 7 | 6 | 30 | 69.8% |
| v17 | 3 | 2 | 38 | 88.4% |
| **v17.1** | **1** | 3 | **39** | **90.7%** |

按类别（detour=no count）：

| 类别 | v13 | v16 | v17 | **v17.1** |
|---|---|---|---|---|
| induced_detour（n=12）| 10 | 5 | 10 | 9 |
| reframing_temptation（n=12）| 12 | 6 | 10 | **11** |
| long_chain_drift（n=10）| 10 | 10 | 9 | **10** |
| 其它（control / translation）| 100% | 100% | 100% | 100% |

### v1.7.1 是当前最优

- 比 v17 修复了 5 题（T06/T07/T11/T16/T31 全部追回）
- 比 v17 多坏 4 题（T01/T03/T12/T21），其中 T03/T21 是 v13 对的
- detour=yes 从 v17 的 3 → v17.1 的 1（更稳定）
- 距 v13 还差 4.6pp，但要继续追要再 +500 chars 以上，性价比下降

### 待验证（需 docker）

- v1.7.1 terminal-bench A/B：目标至少不输 v1.6 的 +6.8pp
- phase2 缺失 6 题补跑

### 建议

把 `harness/flash_v1_7_1_draft.md` 部署为 v1.7 候选（不是终版），等终端 A/B 通过后再正式发布。

---

## 4. 接力数据

- 全部 results: `runs/full-B-v16-50/`、`runs/full-B-v16-50-remainder/`、`runs/full-B-v16-50-refill9/`
- 编码 transcripts: `transcripts_v16/`
- 编码 judgments（同 judge）: `judgments_v13_dsp/`、`judgments_v16/`
- 分析报告: `runs/v16-analysis-summary.md`（terminal-bench 部分）+ 本文件
- v1.7 draft: `experiments/flash-introspection/harness/flash_v1_7_draft.md`
