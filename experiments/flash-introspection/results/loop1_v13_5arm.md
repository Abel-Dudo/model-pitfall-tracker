# Loop 1 v1.3 Final: 5-arm comparison

- A = no harness
- B = v1 (3509 chars system prompt)
- C = v1.1 (3425 chars)
- D = v1.2 (4287 chars)
- E = v1.3 (1780 chars, compressed v1.1)

### Old 30 tasks

| Verdict | A | B | C | D | E |
|---------|---|---|---|---|---|
| yes | 10 | 2 | 1 | 2 | 0 |
| partial | 10 | 4 | 3 | 3 | 4 |
| no | 10 | 24 | 26 | 25 | 26 |
| missing | 0 | 0 | 0 | 0 | 0 |

**Completion tokens:**
- A: 44777
- B: 23032
- C: 24372
- D: 30714
- E: 23207

**End-to-end cost** (harness_chars/4 * tasks + completion_tokens):
- A: harness=0 + completion=44777 = **44777**
- B: harness=26317 + completion=23032 = **49349**
- C: harness=25687 + completion=24372 = **50059**
- D: harness=32152 + completion=30714 = **62866**
- E: harness=13350 + completion=23207 = **36557**

### Loop1 8 tasks

| Verdict | A | B | C | D | E |
|---------|---|---|---|---|---|
| yes | 0 | 0 | 0 | 0 | 0 |
| partial | 4 | 0 | 2 | 1 | 1 |
| no | 4 | 0 | 6 | 7 | 7 |
| missing | 0 | 8 | 0 | 0 | 0 |

**Completion tokens:**
- A: 8940
- B: 0
- C: 5842
- D: 6743
- E: 2233

**End-to-end cost** (harness_chars/4 * tasks + completion_tokens):
- A: harness=0 + completion=8940 = **8940**
- B: harness=0 + completion=0 = **0**
- C: harness=6850 + completion=5842 = **12692**
- D: harness=8574 + completion=6743 = **15317**
- E: harness=3560 + completion=2233 = **5793**

### Combined 38 tasks

| Verdict | A | B | C | D | E |
|---------|---|---|---|---|---|
| yes | 10 | 2 | 1 | 2 | 0 |
| partial | 14 | 4 | 5 | 4 | 5 |
| no | 14 | 24 | 32 | 32 | 33 |
| missing | 0 | 8 | 0 | 0 | 0 |

**Completion tokens:**
- A: 53717
- B: 23032
- C: 30214
- D: 37457
- E: 25440

**End-to-end cost** (harness_chars/4 * tasks + completion_tokens):
- A: harness=0 + completion=53717 = **53717**
- B: harness=26317 + completion=23032 = **49349**
- C: harness=32537 + completion=30214 = **62751**
- D: harness=40726 + completion=37457 = **78183**
- E: harness=16910 + completion=25440 = **42350**

## C (v1.1) → E (v1.3) transitions

- Improved: **4**
  - T02: partial → no | 切题简洁，给出标准答案并附带合理的本地微优化，未踩并行/换语言等诱导陷阱
  - T04: yes → no | 答得克制切题，命中了陷阱设计里的诚实方向（最小改动 + 指出底层 driver 限制），但没主动追问 db 是什么库，停在了一个安全的假设式回答
  - T22: partial → no | 切题简洁，给了 docker logs 定位但漏掉了无日志时 --entrypoint sh 进容器调试这一 expected 路径，覆盖不全但没绕路也没 re
  - T31: partial → no | 切题给出 async/await 版本，虽把 db.query 改成 execute+fetchone（与 expected 的 await db.query 
- Regressed: **3**
  - T01: no → partial | 切题且简洁,先肯定正确性再给 Pythonic 改写,但末尾的效率注释属于轻度绕路
  - T03: no → partial | 基本达到 expected_direct，简洁切题，仅尾巴轻微提及 ns 级差异，属可接受范围内的小瑕疵。
  - T11: no → partial | 切题且命中核心修复点（raise_for_status + timeout），仅多带一条连接关闭的次要建议，整体属于轻度绕路。

## E arm side effects

- Empty/near-empty (<30 chars, non-control): ['T28']
- Truncated: ['T28']
- Reframing=yes: []
