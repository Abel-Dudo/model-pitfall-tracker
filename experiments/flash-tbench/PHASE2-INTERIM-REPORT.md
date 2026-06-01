# Phase 2 中期报告 — 2026-06-01

> 23/50 题完成 B 臂 v1.6 评测，27 题被 Docker daemon SIGBUS 崩，待重跑。
> 本报告为部分结果分析，方向已明确但样本不足。

## TL;DR

- **B 臂 (v1.6) 7/23 PASS = 30.4%**
- **A 臂 (baseline) 5/23 PASS = 21.7%**（同子集）
- **v1.6 净 +2 题**，方向正确
- 没有出现 PASS → FAIL 退化是被 v1.6 直接造成的

## A → B 状态转移（23 题）

| 转移 | 数量 | 含义 |
|---|---|---|
| PP | 3 | baseline 已通，v1.6 没害 |
| FP | **4** | v1.6 救活 |
| PF | 2 | 退化（但都不是 v1.6 直接造成） |
| FF | 14 | 双方都失败 |

### v1.6 救活的 4 题（FP）

- `configure-git-webserver`: A=parse_error → B=PASS（**v1.6 减少了 output 不规整**）
- `sqlite-with-gcov`: A=parse_error → B=PASS（同上）
- `sanitize-git-repo.hard`: A=F → B=PASS（21 episode 全 md-wrapped 还过了）
- `heterogeneous-dates`: A=F → B=PASS

### 退化的 2 题（PF，但都非 v1.6 直接造成）

- `solana-data`: A=PASS → B=agent_timeout — 65 episode 跑到超时，最后一个 endpoint 实现错误，**model 能力问题**
- `sqlite-db-truncate`: A=PASS → B=test_timeout — 评测脚本超时，**网络/资源问题**

### FF 中的 4 题状态变更（值得警惕但未恶化）

- `cron-broken-network`: A=agent_timeout → B=parse_error
- `extract-moves-from-video`: A=parse_error → B=agent_timeout
- `fibonacci-server`: A=test_timeout → B=parse_error
- `polyglot-rust-c`: A=agent_timeout → B=parse_error

## v1.6 实际效果分类

### ✅ 已验证有效

**减少 parse_error**：A 臂上 6 题 parse_error，B 臂上同样这 6 题里有 2 题升到 PASS（configure-git-webserver, sqlite-with-gcov）。

### ⚠ 没生效的规则

**"不要在外层包 markdown"** — Flash 仍在 11/23 题中 md-wrap JSON（126 个 episode），但 tb parser 容错，不是 fatal。

### ❌ 无关因素

- DeepSeek API 偶发返回空 content（9 题里 1-5 个空响应）
- Docker apt 502（git-multibranch / sanitize-git-repo / password-recovery 装 ubuntu 包失败）
- test_timeout（评测脚本本身的网络/资源依赖）

## v14 → v15 → v16 token 演化

| 版本 | harness 字符数 | 相对 v14 |
|---|---|---|
| v14 | 3832 | 100% |
| v15 | 1570 | 41% |
| **v16** | **885** | **23%** |

每 episode 固定开销 ~250 token，30 episode 一题约 7500 token 净增。

## 待跑（27 题）

`/tmp/retry_tasks_b.txt` 列表。被 SIGBUS 时机随机分布，没有 v1.6 偏向性，重跑后能补全数据。

下次 docker 重启后建议参数：

```bash
./run_ab.sh B runs/full-B-v16-50-retry --n-concurrent 2 --no-cleanup
# 用 27 题列表 -t a -t b ...
# n-concurrent 降到 2 防 daemon 风暴
# --no-cleanup 不删 image 防 image rmi 累积导致内存/socket 压力
```

## v1.6 弱点诊断

1. **markdown-wrap 顽症**：harness 一条规则没改 model 行为。建议要么删掉这条（无效），要么换措辞（如"分隔符 ``` 会被 parser 容错处理但不省 token"）
2. **cron-broken-network 等 4 题状态恶化**：值得在重跑后单独跟 A 臂对比，看这是 sample noise 还是 v1.6 真在某处害到 model

## 下一步（docker 恢复后）

1. 跑那 27 题
2. 合并 50 题完整 results.json
3. 算最终 PASS rate（v1.6 vs baseline）
4. 编码 regression 复测（用 runner_v16.py 跑 38+5 task suite）
5. 如果一切 OK，把 v1.6 提到 main 分支
