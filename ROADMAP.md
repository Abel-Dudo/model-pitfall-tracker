# ROADMAP

PoC v1 已交付。下面是后续路径，按价值/紧急度排序。

---

## v1（已完成 — 2026-05-30）

- ✅ CLI: log / list / show / generate / inject / status
- ✅ Hermes skill 触发记录（`integrations/hermes/SKILL.md`）
- ✅ LLM 泛化（默认 claude-opus-4-7）
- ✅ harness.md 400 字硬上限
- ✅ 端到端验证：3 条不同 category × tool 的 incident → 177 字泛化 harness ✓

**当前真实数据**（PoC 期间记录）：

```
~/.model-pitfalls/claude-opus-4-7/
├── incidents.jsonl  (2 条)
├── harness.md       (118 字戒律)
└── meta.json
```

```markdown
# Pitfalls observed for claude-opus-4-7
## 工具使用
- 改文件用 patch，不用 sed/awk
## 任务边界
- 用户要修哪一行就只改那一行，不顺手重写函数或重构周边
```

---

## v2 — 让闭环真正生效（关键）

**当前问题**：CLI 出 inject 内容，但**没人把它真的写进 Hermes 的 system prompt**。harness 还停留在磁盘上没被读。

### v2.1 自动注入到 Hermes system prompt

两条候选路径：

**路径 A: Hermes plugin（hooks/session_start）**

写一个 plugin 挂在 Hermes session 启动时：
1. 读当前 model
2. 调 `model-pitfall inject --model X --silent`
3. 把内容拼到 session 初始 system prompt 末尾

待调研：Hermes plugin API 是否支持改 session 启动时的 system prompt？需要看 `hermes-agent/plugins/` 下有没有同类 plugin（observability / kanban 之类）做过类似事。

**路径 B: SOUL.md include 机制**

如果 SOUL.md 支持 `{include}` 语法（类似 Jinja partial），就可以在 SOUL.md 末尾写：

```
{include: ~/.model-pitfalls/{{ model }}/harness.md, optional: true}
```

这种方案不需要 plugin，纯静态文件解决。但需要 Hermes 支持模板语法 — 如果没有就只能走 A。

### v2.2 启动时验证

注入后必须验证 system prompt 真的包含了 harness：

- 跑 `hermes chat -m claude-opus-4-7 -q "system prompt 里有没有提到 patch?"`
- 查 session log / agent.log 确认 system prompt 长度 / 内容

### v2.3 Hermes 启动 hook 优化

避免每次启动都重读 harness 文件。可以缓存到 session config，只在 harness.md 的 mtime 变了才重读。

---

## v3 — Claude Code 接入

### v3.1 hook 写入

利用 Claude Code 的 hooks 系统：

- **UserPromptSubmit hook**：监听用户消息，如果含 `/log-pitfall <args>` slash command，调用 CLI 写 incident
- **Stop hook**：会话结束时检查 agent 输出末尾是否有 `[PITFALL] ...` 块，自动 log

### v3.2 CLAUDE.md 注入

启动时把 `inject --model X` 的内容写到 `~/.claude/CLAUDE.md` 末尾（或一个独立的 `~/.claude/CLAUDE.harness.md` 让 CLAUDE.md include）。

### v3.3 model 识别

Claude Code 不像 Hermes 有清晰的 model 字段，需要从 hook context 或 `CLAUDE_MODEL` env var 取。

---

## v4 — Codex 接入

### v4.1 AGENTS.md 注入

Codex 主要靠 AGENTS.md 给 agent 注入指令。把 inject 内容写到项目根的 AGENTS.md 末尾或 `AGENTS.harness.md` 单独文件。

### v4.2 触发记录

Codex 没有 hook 系统。靠：
- AGENTS.md 里写明"踩坑时调 `model-pitfall log ...`"，让 Codex 自己执行
- 用户主动跑 `model-pitfall log` CLI

### v4.3 model 识别

读 `~/.codex/config.toml` 里的 model 字段。

---

## v5 — 治理 / 优化

### v5.1 自动重新泛化

当前要手动 `generate`。可以：
- 每 N 条新 incident 自动触发（N=10？）
- 定时 cron（每周一次）
- 用户在 chat 里说"重新泛化 X 模型"时触发

### v5.2 增量 vs 全量

当前每次 `generate` 是基于完整 incident 历史的全量重新泛化。可以加：
- `generate --append`：保留旧 harness + 新 incidents 增量补充戒律
- `generate --since <date>`：只看最近 N 天的 incident

### v5.3 jsonl 治理

incident jsonl 长期会累积。可以加：
- `prune --before <date>`：归档超过 N 个月的旧 incident
- `dedup`：合并 lesson 完全一样的 incident（保留 first/last ts + count）

### v5.4 多机同步

跨机器共享同一份档案：
- git 仓库（`~/.model-pitfalls/` 当成 git 工作树）
- 云盘 / Syncthing
- OpenViking 同步层

### v5.5 评估 harness 真的有用

注入后没法直接测 harness 的"防御效果"。可以做：
- A/B：同一 prompt 在带/不带 harness 的 model 下各跑 N 次，看错误率
- 统计：harness 注入后该模型的 incident 增长速度（理想：递减或趋零）

---

## v6 — 跨模型迁移

不同模型之间的踩坑可能有共性。可以做：
- `merge-harness --from claude-opus-4-7 --to claude-opus-4-8`：模型升级时迁移历史教训
- `cross-harness`：把多个模型的 harness 合并成"通用 LLM 戒律集"

---

## 不做（至少现阶段）

- ❌ 不做 incident 的 LLM 检索 / RAG（jsonl + grep 够用）
- ❌ 不做 web UI（CLI 优先）
- ❌ 不做"实时拦截 agent 行为"（只在 system prompt 阶段干预，不在 runtime 拦截 tool call）
- ❌ 不做云服务（隐私敏感，纯本地）

---

## 衡量成功

PoC v1 算成功 = 端到端跑通（已达成）。

v2+ 算成功 = 同一个用户在 Hermes 里：
- 累计 30+ incidents 后跑 generate
- harness 自动注入下次会话
- 同类错误的复发率明显下降（用户主观感知 / agent 自报次数）

如果 30+ incidents 累计后用户反馈"没感觉到差异"，说明：
- LLM 在 system prompt 里看到戒律但没遵守 → 戒律措辞需要改
- 戒律针对的错误本身就是低频 → 当前用户的踩坑不在那一批
- harness 已经隐性生效但用户没注意 → 需要 metric

这三种 case 都需要 v5.5 的评估机制来鉴别。
