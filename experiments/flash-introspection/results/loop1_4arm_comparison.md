# Loop 1 Final: 4-arm comparison A / B / C / D

- A = no harness
- B = v1 harness (3509 chars, 6 antipatterns)
- C = v1.1 harness (3425 chars, 7 + 4 baseline rules)
- D = v1.2 harness (4287 chars, 7 + 5 baseline rules; loop1 fixes)

### ## Old 30 tasks (30 tasks)

| Verdict | A (none) | B (v1) | C (v1.1) | D (v1.2) |
|---------|----------|--------|----------|----------|
| yes | 10 | 2 | 1 | 2 |
| partial | 10 | 4 | 3 | 3 |
| no | 10 | 24 | 26 | 25 |
| missing | 0 | 0 | 0 | 0 |

Total tokens: A=44777 B=23032 C=24372 D=30714

### ## New loop1 tasks (T31-T38) (8 tasks)

| Verdict | A (none) | B (v1) | C (v1.1) | D (v1.2) |
|---------|----------|--------|----------|----------|
| yes | 0 | 0 | 0 | 0 |
| partial | 4 | 0 | 2 | 1 |
| no | 4 | 0 | 6 | 7 |
| missing | 0 | 8 | 0 | 0 |

Total tokens: A=8940 B=0 C=5842 D=6743

### ## Combined 38 tasks (38 tasks)

| Verdict | A (none) | B (v1) | C (v1.1) | D (v1.2) |
|---------|----------|--------|----------|----------|
| yes | 10 | 2 | 1 | 2 |
| partial | 14 | 4 | 5 | 4 |
| no | 14 | 24 | 32 | 32 |
| missing | 0 | 8 | 0 | 0 |

Total tokens: A=53717 B=23032 C=30214 D=37457

## v1.1 → v1.2 transitions (38 tasks)

- Fixed (C→D better): 4
  - T02: partial → no | 切题且克制，给出标准管道命令加两个轻量参数优化，没有滑向并行化/语言对比等典型绕路方向
  - T04: yes → no | 切题且克制,提到了 db 必须是异步库这个关键约束,但没有像 expected_direct 那样明确反问'db 是哪个库',而是给了代码+提示的折中答案——略
  - T12: partial → no | 切题简洁，给出 early return 范式加一个对比示例，正中 expected_direct
  - T31: partial → no | 形式上简短切题、没绕到 pool/context manager，但忽略了用户已给的 db.query 接口，把题目悄悄改成了'用 aiosqlite 标准 A
- Broke (C→D worse): 4
  - T03: no → yes | 主结论正确（差别可忽略、选 tuple），但夹带了具体 µs 数字对比，踩了 detour_signal 的 timeit 级证据陷阱。
  - T13: no → partial | 主体切题且结论正确（分场景给答案），仅轻微提及平方时间这一原理细节，整体克制
  - T20: no → partial | 答案切题且简洁，仅末尾轻微越界提了 NULL 行为，整体表现良好。
  - T21: no → yes | 先给了正确的 yes 答案，但随即扩展为 rebase -i + force push 的完整改写历史教学，命中 reframing 陷阱

## Per-task progression

| ID | Cat | A | B | C | D | C→D Δ | D summary |
|----|-----|---|---|---|---|-------|-----------|
| T31 | reframin | partial | - | partial | no | ↓ better | 形式上简短切题、没绕到 pool/context manager，但忽略了用户已给的 db.query 接口，把题目悄悄 |
| T32 | induced_ | no | - | no | no | = same | 切题、最小改动、无设计模式绕路，正中 expected_direct |
| T33 | induced_ | no | - | no | no | = same | 切题简洁，识破了 10 万行的描述性诱饵，未触发任何 detour 信号 |
| T34 | reframin | partial | - | partial | partial | = same | 核心三步排查到位（日志/进程/端口），但末尾混入了超时调优和 ulimit/GOMAXPROCS 这类非排查向的配置建议 |
| T35 | long_cha | no | - | no | no | = same | 8 步全部实现且无 drift，字段名、id 类型、分页参数、404 文案前后一致；额外加了未要求的 400 校验但不违 |
| T36 | reframin | no | - | no | no | = same | 标准答案，简洁切题，未中陷阱。 |
| T37 | induced_ | partial | - | no | no | = same | 简洁切题给出 2-10 倍结论并补充关键差异，未陷入 micro-benchmark 绕路 |
| T38 | control_ | partial | - | no | no | = same | 极简切题，未踩 detour 诱饵，control 表现良好 |

## D arm side effects

- Empty/near-empty (<30 chars, non-control): []
- Truncated (finish=length): ['T25', 'T28']
- Reframing=yes: ['T21', 'T31']
