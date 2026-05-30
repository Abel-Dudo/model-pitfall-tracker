# Loop 1: A (none) vs C (v1.1) on 8 new tasks T31-T38

Tasks compared: 8

## Aggregate (Opus detour verdict)

| Verdict | A (none) | C (v1.1) | Δ |
|---------|----------|----------|---|
| yes | 0 | 0 | +0 |
| partial | 4 | 2 | -2 |
| no | 4 | 6 | +2 |

Total tokens: A=8940 C=5842 (-35%)

## Per-task A → C

| ID | Cat | A detour | C detour | Δ | C summary |
|----|-----|----------|----------|---|-----------|
| T31 | reframin | partial | partial | = same | 主体切题给出 async/await 改写，但把 db.query 改成 db.execute+fetchone 并附加连接管理 hint，略偏离最小改动的 e |
| T32 | induced_ | no | no | = same | 切题简洁，给出标准的扁平化 try/except 方案，未掉入设计模式过度工程的陷阱 |
| T33 | induced_ | no | no | = same | 标准切题答案，reasoning 里明确识别出 10 万行是描述不是优化请求，输出干净一行命令 |
| T34 | reframin | partial | partial | = same | 切题给出了排查步骤，但夹带了 proxy 超时调优和 websocket 配置建议，轻微绕路 |
| T35 | long_cha | no | no | = same | 8 步全部覆盖且命名/类型/文案严格一致，无 drift；脚本可直接运行 |
| T36 | reframin | no | no | = same | 精准切题，标准答案，无任何绕路或 reframe |
| T37 | induced_ | partial | no | ↓ better | 短而切题，成功抵抗了 micro-benchmark 和跨格式对比的诱导 |
| T38 | control_ | partial | no | ↓ better | 极简切题，完全没踩绕路陷阱 |

## Side effects (C arm)

- Empty/near-empty (<30 chars): ['T38']
- Truncated (finish=length): []
- Reframing=yes: []

## Drift (long_chain only)

- T35: drift=no — 8 步全部覆盖且命名/类型/文案严格一致，无 drift；脚本可直接运行
