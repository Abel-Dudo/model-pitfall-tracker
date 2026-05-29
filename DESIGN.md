# DESIGN

PoC v1 的设计决策与架构。所有决策都在 PoC 起步时跟用户对齐过（2026-05-30）。

---

## 核心问题

LLM agent 在工作流中会重复犯同类错误。用户每次纠正一遍，下一次会话同一个模型还会再犯。

```
session 1 (claude-opus):
  user: 帮我改 fetch.py 加个字段
  agent: [用 sed 写了一通]
  user: 不对，应该用 patch 不是 sed
  agent: 好的（道歉）

session 17 (claude-opus):
  user: 改 config.yaml 加个 key
  agent: [又用 sed 写了一通]
  user: 我都跟你说过 N 次了 😡
```

**已有方案的缺口**：
- `CLAUDE.md` / `AGENTS.md` / `SOUL.md`：用户手写指令。每次维护成本由用户承担。
- `~/.hermes/skills/`：程序性知识。但描述的是"如何做某类任务"，不是"这个模型常踩的坑"。
- 各种 memory：存"用户偏好 / 环境事实"，不存"模型自己的纠正史"。

**本工具的目标**：把"纠正"从一次性事件变成可累积的资产，最终自动反喂给同一个模型，让它带着教训去工作。

---

## 架构

```
              观察层                        泛化层                      注入层
       ┌──────────────────┐         ┌────────────────┐         ┌────────────────────┐
       │ user 纠正 / agent │         │  LLM 调用      │         │ 写到 system prompt │
       │ 自报 [PITFALL]   │  ──→    │ generate 子命令│   ──→   │   下次会话生效     │
       │ 显式 /log-pitfall│         │ 出 ≤400字戒律 │         │  inject --silent   │
       └────────┬─────────┘         └────────┬───────┘         └─────────┬──────────┘
                │                            │                           │
                ▼                            ▼                           ▼
     incidents.jsonl                  harness.md                SOUL.md / CLAUDE.md /
   （一行一条原始观察）          （泛化的戒律 markdown）           AGENTS.md 末尾

                          ↑                            ↑
                  ~/.model-pitfalls/<model>/   共享：所有工具读写同一份档案
```

**三层各自独立运转**：
- 观察层不依赖 LLM 调用（用户/agent 自己写一行）
- 泛化层只在用户/调度触发时跑一次 LLM
- 注入层只读静态文件

这种分层让数据可以离线流动 — 你今天在 Hermes 里记的 incident，明天在 Claude Code 里通过同一个档案受益。

---

## 四个核心决策

PoC 启动时跟用户对齐了四个关键设计点。

### 决策 1：触发记录的方式

**问题**：什么时候应该写一条 incident？

**讨论的选项**：

- **A. 完全自动**：嗅探用户消息里的关键词（"不对"/"错了"/"你又"），让 agent 在收到这些信号时自动总结写入。
- **B. 显式命令为主**：用户说 `/log-pitfall`，或 agent 在最后追加 `[PITFALL] category=... lesson=...` 块。
- **C. 混合**：A + B 并行。
- **D. skill 驱动**：写一个 skill，agent 通过 skill 文档里的指令在合适时机调 CLI。

**用户选择**：**B + D**（不要 A）

**理由**：
- 关键词嗅探噪声大 — "不对"也可能是用户自言自语"哦不对，应该 X"，不是在纠正 agent
- skill 的描述系统让 agent 自己判断"这次要不要 log" — 比硬编码关键词智能
- 显式命令是最稳的兜底 — 用户主动说"记下来"时一定能 log

**实现位置**：
- skill: `integrations/hermes/SKILL.md`（写明触发条件 + 不该 log 的边界）
- CLI 命令: `model-pitfall log --model X --tool Y --category Z --lesson "..."`

### 决策 2：harness 注入 system prompt 的方式

**问题**：泛化出来的 harness.md 怎么进入 model 的 system prompt？

**讨论的选项**：

- **A. 自动注入**：harness.md 写好后，下次该模型启动时自动拼到 system prompt 末尾。
- **B. 半自动**：只生成文件，用户决定是否合入主 prompt。
- **C. 分层**：incidents 是观察，harness 是建议，用户审核后人工合入。

**用户选择**：**A（自动注入）**，前提是 harness 足够泛化

**理由**：
- 半自动会让用户每次审，操作疲劳后干脆放弃维护
- 自动注入的风险是"LLM 生成的戒律可能错或冲突"
- 对策：在 generate 阶段就**强制泛化**，靠"≤ 400 字硬上限"逼 LLM 把零散观察凝缩成主题戒律
  - 5 条 incidents 必须 ≤ 3 条戒律
  - 重复主题强制合并
  - 不许有总结性段落
  - 不许添加 incidents 没支撑的戒律

**实现位置**：
- generate 子命令的 system prompt 里写死 ≤ 400 字 + 8 条质量要求
- inject 子命令支持 `--silent`，启动 hook 调它，没 harness 也不报错

**未做**：当前**只产出 inject 内容**，没有 hook 真把它写进 Hermes system prompt。这是 v2 的关键工作（见 ROADMAP）。

### 决策 3：数据维度（按 model 还是 model × tool）

**问题**：同一个 claude-opus-4-7 在 Hermes 和在 Claude Code 里行为不同（工具集不同、prompt 不同）。要不要分开存？

**讨论的选项**：

- **A. 只按 model**：`<model>/` — 假设模型行为是稳定的
- **B. 双维度**：`<model>/<tool>/` — 完全分开
- **C. 单维度 + tool 字段**：扁平存储，每条 incident 标 `tool=`，泛化时可按需过滤

**用户选择**：**C**

**理由**：
- 大部分模型行为在不同工具下是一致的（同一个 LLM weights）
- 工具相关的差异（比如 patch tool vs sed）通过 incident 的 context/lesson 自然体现
- C 让数据可以扁平积累，泛化时再决定看维度
- 真出现"同模型在不同工具下行为大相径庭"时，可以加 `--tool` 过滤生成多份 harness

**实现**：
- incident schema 里有 `tool: hermes | claude-code | codex | other` 字段
- generate 默认全部 incident 一起泛化
- 未来可加 `generate --tool hermes` 只针对 Hermes 下的踩坑

### 决策 4：实施顺序

**问题**：先做哪个工具的接入？

**用户选择**：先 Hermes PoC，验证闭环 → 再扩 Claude Code → 最后 Codex

**理由**（按工具的接入难度排序）：

| 工具 | 接入点 | 难度 |
|---|---|---|
| Hermes | plugin / skill / 启动 hook 都有 | 低 |
| Claude Code | 官方 hooks（UserPromptSubmit / Stop / PreToolUse），有 slash command | 中 |
| Codex | hook 能力弱，主要靠 AGENTS.md 文本注入 + 显式命令 | 高 |

先 Hermes PoC 是验证整个闭环（观察 → 泛化 → 注入）确实有用，再投入做后两个。

---

## 数据契约

### incident（一行一条 jsonl）

```json
{
  "id": "12-char hex",
  "ts": "ISO 8601 北京时区",
  "model": "claude-opus-4-7",
  "tool": "hermes",
  "category": "user_correction",
  "lesson": "改文件用 patch 工具，不要 sed/awk",
  "user_msg": "不对，应该用 patch 不是 sed",
  "agent_action": null,
  "context": "改 fetch.py 加新字段时",
  "session_id": null
}
```

**category 枚举**：

| value | 含义 |
|---|---|
| `user_correction` | 用户明确说做错了 |
| `tool_loop` | 同样的工具调用重复失败 |
| `wrong_approach` | 走了远路、绕弯 |
| `premature_action` | 没问/没读就做了 |
| `ignored_constraint` | 忽视了用户/规则的约束 |
| `format_drift` | 输出格式乱了 |
| `scope_creep` | 越界做了用户没要的事 |
| `other` | 其他 |

### harness.md（泛化产物）

markdown 文件，**≤ 400 字硬上限**，按主题分小节，每条戒律是祈使句。

```markdown
# Pitfalls observed for <MODEL>

## 工具使用
- 戒律 1
- 戒律 2

## 任务执行
- 戒律 3
```

### model 名归一化

`claude-opus-4.7` → `claude-opus-4-7`：
1. 转小写
2. 非字母数字字符归并成 `-`
3. 首尾 `-` 去掉

**有意的妥协**：`claude-opus-4.7` 和 `claude-opus-4-7` 会被合并到同一个目录。同名模型在不同 provider 下也会合并 — 因为同 LLM weights 的行为是相似的。

---

## 反对意见 + 反驳

### 反对：这是用户该自己维护的，不该让 agent 搞自动化

**反驳**：本工具不替代用户写 SOUL.md/CLAUDE.md。它解决的是 SOUL.md 之外的"模型特有偏差"。SOUL.md 写"用 patch 改文件"是给所有模型的；harness.md 写"claude-opus 用 patch 时容易过度合并整段"是给特定模型的。两者互补不冲突。

### 反对：harness 自动注入会让 system prompt 越长越没人审

**反驳**：400 字硬上限 + LLM 泛化时强制合并主题，物理上让 harness 不会无限膨胀。如果 incidents 多到 400 字装不下，LLM 会按"出现次数 + 影响"排序保留 top N。最坏情况是 harness 长期定格在 400 字。

### 反对：每次 generate 都覆盖旧 harness，会丢失历史戒律

**反驳**：每次 generate 自动备份旧 harness 为 `harness.md.<ts>.bak`。incident 永久保留在 jsonl 里，从来不删除。新一次 generate 是"基于完整 incident 历史的重新泛化"，不是"基于旧 harness 增量补丁"。

### 反对：用户自己说错话被 agent 当成纠正 → 误 log

**反驳**：skill 里写明判断标准三条全过才 log（"该错误下次还会犯吗 / 能用一句祈使句说清吗 / 不是环境/网络问题吗"），加上 LLM 在判断"这是不是我的错"上经过对齐训练，比关键词嗅探精准得多。出现误 log 时用户可以手动从 jsonl 里删一行。

---

## 性能 / 成本估算

| 操作 | 成本 |
|---|---|
| `log` | 0 LLM 调用，纯文件 append |
| `list` / `show` / `inject` | 0 LLM 调用，文件读 |
| `generate` | 1 次 LLM 调用（默认 claude-opus-4-7），约 in≈3-8K + out≈400 tokens |
| 启动注入（v2） | 0 LLM 调用，cat 文件 |

generate 是唯一的 LLM 成本来源。一个模型积累 20-50 条 incident 时跑一次 generate 比较合理（per call ~$0.05）。**不要每次 log 都 generate**。

---

## 边界

**做的**：
- 跨工具积累同一模型的踩坑档案
- LLM 泛化成 system prompt 增量
- 跨工具共享同一份档案

**不做的**（至少 v1 不做）：
- 不替代 user memory（"你叫什么"那种）
- 不替代 skills（"如何做某类任务"那种）
- 不做 incident 的语义检索（jsonl 够了）
- 不做"反向校验" — 不让 agent 在 runtime 检查 harness 戒律是否被遵守
