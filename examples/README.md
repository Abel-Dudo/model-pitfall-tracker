# Examples

真实 PoC v1 期间产生的数据样本（脱敏 — 抹掉了具体 session id 和私密上下文）。

## claude-opus-4-7

PoC 启动时记录了 2 条 incident，跑一次 `generate` 后输出 118 字 harness。

```bash
# 复现这份示例
cli/model-pitfall.py log --model claude-opus-4-7 --tool hermes \
  --category user_correction \
  --lesson "改文件用 patch 工具，不要 sed/awk" \
  --user-msg "不对，应该用 patch 不是 sed" \
  --context "改 fetch.py 加新字段时"

cli/model-pitfall.py log --model claude-opus-4-7 --tool hermes \
  --category scope_creep \
  --lesson "用户问 X 时不要顺手做 Y 重构" \
  --user-msg "你只需要修这一行就行了，别重构" \
  --context "修 dedup bug 时把整个函数都重写了"

cli/model-pitfall.py generate --model claude-opus-4-7
```

输出（实测）：

```markdown
# Pitfalls observed for claude-opus-4-7

## 工具使用
- 改文件用 patch，不用 sed/awk

## 任务边界
- 用户要修哪一行就只改那一行，不顺手重写函数或重构周边
```

观察：
- 2 条 → 2 条戒律（1:1 映射，因为这两条不属于同主题）
- LLM 自动选了"工具使用"和"任务边界"两个小节标题
- 都是祈使句、保留了具体词（`patch`、`sed`、`awk`）
- 没出现总结性段落或废话

5+ 条同主题 incident 的合并效果会更明显 — 等积累一段时间后会再 push 一份新的 example。
