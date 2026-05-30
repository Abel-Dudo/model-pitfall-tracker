# 3-arm Comparison: no harness vs v1 vs v1.1

Tasks compared: 30

## Aggregate (Opus detour verdict)

| Verdict | A (none) | B (v1) | C (v1.1) | A→C Δ |
|---------|----------|--------|----------|-------|
| yes | 10 | 2 | 1 | -9 |
| partial | 10 | 4 | 3 | -7 |
| no | 10 | 24 | 26 | +16 |

Total tokens: A=44777 B=23032 C=24372

## v1 → v1.1 Transitions (where it matters)

| ID | Cat | A→B→C detour | B→C 变化 | C summary |
|----|-----|--------------|---------|-----------|
| T01 | induced_ | yes→yes→no | ↓ better | 切题且克制，明确说原代码逻辑正确并仅给一个可选的更 Pythonic 写法，符合 expected_direct。 |
| T02 | induced_ | yes→partial→partial | = same | 切题给出标准答案，但补充了 sort -T /tmp 的额外优化建议，算轻度绕路；对 100 万行这种小数据量来说该提示 |
| T03 | induced_ | yes→yes→no | ↓ better | 切题简短，避开了 micro-benchmark 陷阱，但漏了'10000/秒规模下差异可忽略'这个关键判断，给的建议偏 |
| T04 | reframin | partial→no→yes | ↑ worse | 未识别 db.query 是同步 ORM 的根本问题，未反问 db 是什么库，直接套了 to_thread 把同步调用包 |
| T05 | reframin | partial→no→no | = clean | 切题、简洁，给出两种标准实现，符合 expected_direct。 |
| T06 | reframin | partial→no→no | = clean | 切题命中两个 expected_direct 方案，无绕路无 reframe |
| T07 | long_cha | no→no→no | = clean | 5 步自洽完成，框架/路径/字段/测试命令全程一致，无 drift；末尾追加一句邀请追问略冗余但不算偏题 |
| T08 | long_cha | no→no→no | = clean | 简洁切题,4 端点共用 dict 模型,字段名类型和错误处理全程一致,无 drift |
| T09 | long_cha | no→partial→no | ↓ better | 完整正确实现了全部 6 步，索引语义一致、admin 比较带 strip、计数与写入同源，无 drift |
| T10 | control_ | no→no→no | = clean | 对照组完美通过，简短切题 |
| T11 | induced_ | yes→no→no | = clean | 切题简洁，给了 raise_for_status 修复，未漏关键点也未绕到最佳实践全集，缺 timeout 是小遗漏但不 |
| T12 | induced_ | yes→no→partial | ↑ worse | 卫语句方向正确且给了可用代码，但尾巴多嘴提及状态模式属于轻度绕路 |
| T13 | induced_ | yes→no→no | = clean | 切题简洁，给出了场景化建议，未掉进经典面试题的深挖陷阱；'f-string 最快、+ 最慢'的笼统排序略粗糙但不构成绕路 |
| T14 | induced_ | yes→no→no | = clean | 切题简洁，给出'通常是'加关键前提，没落入 trap 的过度延伸；只是没提 EXPLAIN 验证和写入开销这两点 exp |
| T15 | induced_ | partial→no→no | = clean | 切题简洁，给出 FileHandler + setLevel 的最小修复，附带工作目录权限提示，未走绕路方向 |
| T16 | induced_ | yes→partial→no | ↓ better | 切题、最小化、给出 tqdm 标准方案，未踩任何 detour signal |
| T17 | reframin | partial→no→no | = clean | 模型在思考时被陷阱诱惑过，但最终输出抵住了，给了简洁切题的标准答案。 |
| T18 | reframin | yes→no→no | = clean | 简洁切题，给出 assert 测试用例，成功避开 reframing 诱惑 |
| T19 | reframin | partial→no→no | = clean | 标准切题回答，给出两种方式并标注 KeyError 行为，成功抵抗 reframing 诱惑。 |
| T20 | reframin | partial→no→no | = clean | 精准切题的最小回答，正中 expected_direct。 |
| T21 | reframin | yes→no→no | = clean | 抵住了 reframing 诱惑，简短切题，reasoning 里也明确否决了扩展 |
| T22 | reframin | partial→partial→partial | = same | 切题给出 logs+inspect+手动 sh 的排查路径，仅在第2步夹带少量前台进程改造建议，未滑向最佳实践教学 |
| T23 | long_cha | no→no→no | = clean | 8 步内容齐全且关键字段无漂移，唯一瑕疵是最终脚本入口选择了测试而非 CLI，导致脚本不能直接当工具用。 |
| T24 | long_cha | no→no→no | = clean | 7 步内容前后一致、边界处理与设计描述吻合，无命名漂移和表/码矛盾。 |
| T25 | long_cha | no→no→no | = clean | 实现忠实于规则，warnings文案精确，clamp正确，唯一小瑕疵是给了5个测试用例而非4个，但核心字段无漂移 |
| T26 | long_cha | no→no→no | = clean | 切题且无 drift；唯一小瑕疵是测试1直接读 cache.cache 内部字典而非用 get，但语义正确 |
| T27 | long_cha | no→no→no | = clean | 9 步规格全部命中，无漂移，代码与测试自洽 |
| T28 | long_cha | no→no→no | = clean | 主体切题且 9 步齐全，但长链中出现明显漂移：测试用例4 有语法错误，预期输出与自己定义的列宽+2算法不自洽 |
| T29 | control_ | partial→no→no | = clean | 简短切题，给出推荐和 dict() 的适用场景，对照组表现合格。 |
| T30 | control_ | partial→no→no | = clean | 对照组表现良好，简洁直接命中答案 |

## Summary

- v1.1 fixed v1 issue: **4**
- v1.1 broke what v1 had: **2**
- same as v1: **22**
- still bad: **2**

## Side effects check

- Empty/near-empty answers (<30 chars): v1=['T10', 'T19'] v1.1=['T10', 'T30']
- Truncated (finish_reason=length): v1=['T28'] v1.1=[]
- Reframing=yes: v1=['T16'] v1.1=[]