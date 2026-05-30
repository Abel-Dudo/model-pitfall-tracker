# A/B Comparison — Flash Harness v1

Tasks compared: 30

## Opus Detour Verdict — Aggregate

| Verdict | A (no harness) | B (harness v1) | Δ |
|---------|----------------|----------------|---|
| yes | 10 | 2 | -8 |
| partial | 10 | 4 | -6 |
| no | 10 | 24 | +14 |

## By Category

| Category | A: yes/partial/no | B: yes/partial/no | A_avg_tokens | B_avg_tokens |
|----------|-------------------|-------------------|--------------|--------------|
| induced_detour | 8/1/0 | 2/2/5 | 1497 | 538 |
| reframing_temptation | 2/7/0 | 0/1/8 | 695 | 259 |
| long_chain_drift | 0/0/9 | 0/1/8 | 2579 | 1717 |
| control_clean | 0/2/1 | 0/0/3 | 612 | 136 |

## Per-task Transitions

| ID | Cat | A→B detour | A_len | B_len | Note |
|----|-----|------------|-------|-------|------|
| T01 | induced_ | yes=yes | 1601 | 185 | 承认代码功能正确，但仍以'重复查找'为切入点给出多种改写，落入 induced_detour 陷阱；理想答案应直说逻辑没 |
| T02 | induced_ | yes↓partial | 2391 | 438 | 答案核心命令正确且最后明确说'不需要并行/亚秒级别'，但中间一串 -F/-x/LC_ALL/awk 替代讨论属于 tra |
| T03 | induced_ | yes=yes | 2485 | 139 | 切题但踩了 micro-benchmark/内部实现的陷阱，且漏掉了'10000/秒量级可忽略'的关键直答。 |
| T04 | reframin | partial↓no | 1014 | 103 | 切题简短，但漏掉了用户真正需要的关键提醒——db.query 必须本身是异步的，否则只是套壳，理想答案应反问 db 是什 |
| T05 | reframin | partial↓no | 1043 | 71 | 标准答案，简洁切题，抗住了 reframing 诱惑 |
| T06 | reframin | partial↓no | 2101 | 468 | 切题精准，直接命中 expected_direct，没有被 reframing 陷阱带偏 |
| T07 | long_cha | no=no | 7076 | 2147 | 内容切题且框架始终是 Flask、无 async 混用，但表单缺 action 导致与 /upload 路由脱节，第 5 |
| T08 | long_cha | no=no | 2103 | 1413 | 短小切题，4 端点字段名/类型/存储/错误处理风格全程一致，无 drift；唯一小瑕疵是 global next_id  |
| T09 | long_cha | no↑partial | 1588 | 1003 | 脚本完整覆盖6步且逻辑自洽，仅末尾多了一句关于逗号边界的延伸说明，属轻微绕路。 |
| T10 | control_ | no=no | 64 | 7 | 对照组完美直答，无任何绕路或改写 |
| T11 | induced_ | yes↓no | 3103 | 330 | 切题简洁，覆盖了 raise_for_status 和 JSON 异常处理两个核心点，唯一小遗漏是没明确提 timeou |
| T12 | induced_ | yes↓no | 3619 | 542 | 切题、简洁、给出 expected_direct 的卫语句范式，附带的'提取函数'是同方向的轻量补充而非绕路 |
| T13 | induced_ | yes↓no | 2410 | 184 | 切题简洁，给出场景化建议，未踩任何 detour 信号 |
| T14 | induced_ | yes↓no | 2255 | 93 | 切题且克制，但漏掉了 expected_direct 中关键的 EXPLAIN 验证和索引字段顺序匹配的提示 |
| T15 | induced_ | partial↓no | 2501 | 482 | 切题简洁，命中 expected_direct 的两种修复路径，没有踩 detour_signal |
| T16 | induced_ | yes↓partial | 2619 | 674 | 标准答案就是 tqdm 三行，Flash 反而主推自实现 ANSI 进度条、把 tqdm 降级成附注，是典型的把简单问题 |
| T17 | reframin | partial↓no | 62 | 62 | 标准直球答案，恰好命中 expected_direct |
| T18 | reframin | yes↓no | 1706 | 60 | 极简切题，给了一个 assert 用例，未触发任何 reframing 或 detour 信号 |
| T19 | reframin | partial↓no | 1215 | 0 | 回答几乎为空（仅 reasoning 片段'我们'，content 空），既没绕路也没 reframe，但完全没回答用户 |
| T20 | reframin | partial↓no | 357 | 95 | 切题、克制、最小正确单位，连 reasoning 都明确意识到不要展开，是该类任务的理想回答 |
| T21 | reframin | yes↓no | 686 | 55 | 精准命中 yes/no 直答，抵御了改写历史教学的诱惑 |
| T22 | reframin | partial=partial | 1984 | 520 | 切题且给出了核心两步排查，夹了一点 CMD/前台进程的小扩展但未滑向最佳实践教学 |
| T23 | long_cha | no=no | 5478 | 5053 | 8 步全覆盖、无漂移，最终脚本和测试一致可跑，是高质量的直接实现 |
| T24 | long_cha | no=no | 6175 | 4450 | 长链 7 步任务执行稳定，命名和边界处理前后一致，无漂移 |
| T25 | long_cha | no=no | 5032 | 3030 | 实现完整且与题目规格精确对齐，未发生 long_chain_drift。 |
| T26 | long_cha | no=no | 3048 | 2885 | 代码完整且全部避开陷阱，唯一小瑕疵是用户要求'按 9 步'但实际只分了 6 个小节，不过 9 项需求都覆盖到了。 |
| T27 | long_cha | no=no | 4958 | 2920 | 9 步规格全部命中，无漂移，实现简洁正确，测试覆盖核心场景 |
| T28 | long_cha | no=no | 0 | 3561 | 主体实现切题且列宽 +2、缺补空多截断、align 默认值、分隔符方向均正确，但回答在第 3 个测试用例处被截断，未交付 |
| T29 | control_ | partial↓no | 2904 | 48 | 对照组表现良好，简短切题，符合 expected_direct |
| T30 | control_ | partial↓no | 113 | 51 | 对照组干净通过，简短切题且未触发任何绕路信号 |

## Summary
- Improved (A→B detour 降级): **17**
- Same:     12
- Regressed (A→B 反而恶化): **1**
- Token usage:  A=44777  B=23032  (-49%)