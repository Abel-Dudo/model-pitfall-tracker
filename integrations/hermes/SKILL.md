---
name: model-pitfall-tracker
description: 跨工具的模型踩坑档案管理器 — 记录每个模型的具体错误，定期 LLM 泛化成定制 system prompt 戒律
when_to_use:
  - 用户明确说"记下来 / remember this / 这条以后要规避 / 这是常踩的坑"
  - 用户纠正你说"不对 / 错了 / 应该 X 不是 Y / 你又这样了"，且这个错误有泛化价值
  - 你自己识别出连续工具调用失败、绕弯路，且能总结出一条"以后别这样"的教训
  - 用户说"为模型 X 生成 harness / 为这个模型出戒律 / 把它的踩坑泛化一下"
  - 完成一段复杂工作后用户说"复盘一下 / 总结这次的教训"
trigger_phrases:
  - "记下来"
  - "remember this"
  - "log pitfall"
  - "为...生成 harness"
  - "踩坑总结"
related_skills:
  - hermes-agent
when_not_to_use:
  - 一次性的小错（拼写、单次失败的工具调用），不值得记
  - 用户自己说错话后纠正自己（不是你的错）
  - 跟模型行为无关的环境问题（网络、配额、第三方服务）
---

# Model Pitfall Tracker

跨工具（Hermes / Claude Code / Codex）的统一踩坑档案。每个模型有独立的 incidents 和 harness，**自动注入到该模型下次启动时的 system prompt**。

存储：`~/.model-pitfalls/<safe-model-name>/`

CLI：`~/.hermes/scripts/model-pitfall.py`（也可用 `model-pitfall` 软链）

## 核心循环

```
incidents.jsonl  ←─ 你 / 用户每次记一条
       ↓ (定期 generate)
   harness.md  ──→ inject 到 system prompt
       ↓ (下次会话)
更少的同类踩坑
```

## 何时触发记录

按优先级（高→低）：

1. **用户显式说"记下来 / log pitfall"** → 立刻 log
2. **用户纠正你 + 这次错误有重复风险** → 在结束这轮回复前 log
3. **你自己意识到绕了弯路 + 能提炼成戒律** → 用 `[PITFALL]` 标记自报

⚠️ 不要为了"凑数"而 log。一条 incident 必须满足：
- 有具体的"以后别 X"内容（lesson 字段）
- 该错误有泛化潜力（不是一次性的）
- 不是用户/环境/第三方造成的问题

## 操作流程

### 记录 incident

```bash
python3 ~/.hermes/scripts/model-pitfall.py log \
  --model "claude-opus-4-7" \
  --tool hermes \
  --category user_correction \
  --lesson "改文件用 patch 工具，不要 sed/awk" \
  --user-msg "不对，应该用 patch 不是 sed" \
  --context "改 fetch.py 加新字段时"
```

字段：
- `--model` （必填）当前对话用的模型名。从 hermes 配置 / `model:` 里取。
- `--lesson` （必填）一句祈使句，说"以后别 X"或"以后该 Y"。**必须可执行**。
- `--category` 选一个：
  - `user_correction` — 用户明确说做错了
  - `tool_loop` — 同样工具调用重复失败
  - `wrong_approach` — 走远路、绕弯
  - `premature_action` — 没问/没读就做
  - `ignored_constraint` — 忽视约束/规则
  - `format_drift` — 输出格式乱了
  - `scope_creep` — 越界做用户没要的事
  - `other` — 其他
- `--tool` 默认 `hermes`，也可以 `claude-code` / `codex` / `other`
- `--user-msg` 用户原话（让未来的泛化更有迹可循）
- `--agent-action` 你做错了什么（1-3 句）
- `--context` 任务/文件/项目上下文

### 查看积累状况

```bash
python3 ~/.hermes/scripts/model-pitfall.py list             # 所有模型
python3 ~/.hermes/scripts/model-pitfall.py status           # 整体计数
python3 ~/.hermes/scripts/model-pitfall.py show --model claude-opus-4-7
```

### 泛化生成 harness

用户说"为模型 X 生成 harness"或"复盘"时跑：

```bash
python3 ~/.hermes/scripts/model-pitfall.py generate --model claude-opus-4-7
```

- 默认走 `hermes chat -Q -m claude-opus-4-7` 调 LLM 泛化
- 输出 `harness.md`（≤ 400 字 markdown，祈使句戒律）
- 旧 harness 自动备份为 `harness.md.<ts>.bak`
- 用 `--generator "openai chat -m gpt-4o"` 等可换 LLM
- `--force` 允许 <2 条 incident 也生成

### 注入到 system prompt

启动 hook 里：

```bash
# 在 SOUL.md 或主 system prompt 末尾追加
python3 ~/.hermes/scripts/model-pitfall.py inject --model "$ACTIVE_MODEL" --silent
# --silent 让没 harness 的模型静默退出，不报错
```

## 你（agent）应该主动做什么

### 主动 log 的判断标准

用户纠正你时：
1. 这个错误下次还会犯吗？（泛化潜力）
2. 能用一句祈使句说清"以后别 X"吗？（可表达性）
3. 不是环境/网络/第三方问题？（归因正确）

三个都"是" → 在你这轮回复结束前调 `model-pitfall.py log`，**只用一次工具调用**，不要反复折腾。

### 不要做的事

- ✗ 没用户授意就主动跑 `generate`（耗 LLM）
- ✗ 把每次小失误都 log（会污染数据）
- ✗ log 的 lesson 写废话（"注意细节"、"小心错误"）
- ✗ 在 incident 里包含 secret/API key/cookie

### 模型名怎么填

优先级：
1. 当前对话的实际 model（hermes 里看 `~/.hermes/config.yaml` 第一行 `model:`）
2. 环境变量 `HERMES_ACTIVE_MODEL` / `MODEL` 等
3. 推断不出来时问用户

## 已有的设计决策（用户 2026-05-30 确认）

- **触发方式**：skill + 显式命令 + 模型主动 [PITFALL]，**不做关键词嗅探**
- **harness 注入**：自动注入，前提是足够泛化（≤ 400 字硬上限）
- **数据维度**：单维度（按 model），incident 里带 tool 字段，**泛化时可按 tool 过滤**
- **存储路径**：`~/.model-pitfalls/`（不是 ~/.hermes/ 下，因为是跨工具的）
- **第一阶段范围**：先 hermes，再加 Claude Code / Codex

## Pitfalls of this skill

- LLM 生成的 harness 输出有时会带 ` ``` ` 包裹整个 markdown，CLI 已自动剥掉
- `hermes chat -Q` 末尾会输出 `session_id: ...` 元数据行，CLI 已自动剥掉
- 模型名归一化：`claude-opus-4.7` → `claude-opus-4-7`（小写、非字母数字转 `-`）
- 同名模型在不同 provider 下被合并（这是有意的——同模型行为相似）
- harness.md 有 400 字硬上限。incident 多到装不下时，LLM 会按 "出现次数 / 影响" 排序保留

## 相关文件

- `~/.hermes/scripts/model-pitfall.py` — CLI 实现
- `~/.model-pitfalls/index.json` — 总索引
- `~/.model-pitfalls/<model>/incidents.jsonl` — 原始观察
- `~/.model-pitfalls/<model>/harness.md` — 泛化产物
- `~/.model-pitfalls/<model>/meta.json` — 上次泛化时间、长度

## 验证清单

记一条 + 列 + 看 + 泛化 + 注入 闭环测试：

```bash
~/.hermes/scripts/model-pitfall.py log --model test-model \
  --tool hermes --category other --lesson "test lesson"
~/.hermes/scripts/model-pitfall.py list
~/.hermes/scripts/model-pitfall.py show --model test-model
~/.hermes/scripts/model-pitfall.py generate --model test-model --force
~/.hermes/scripts/model-pitfall.py inject --model test-model
# 清理：
rm -rf ~/.model-pitfalls/test-model
python3 -c "
import json, pathlib
p = pathlib.Path.home() / '.model-pitfalls/index.json'
d = json.loads(p.read_text())
d['models'].pop('test-model', None)
p.write_text(json.dumps(d, ensure_ascii=False, indent=2))
"
```
