# model-pitfall-tracker

> 跨工具的 LLM 模型踩坑档案 — 让每个模型积累自己的"惯性错误教训"，定期泛化成定制 system prompt 戒律，自动注入回去。

**Status: PoC v1 (2026-05-30)** — Hermes 闭环已通；Claude Code / Codex 接入待做。

---

## 开发目的

每个 LLM 模型都有自己的惯性踩坑模式：

- claude-opus 写代码喜欢顺手"重构"，做了用户没要的事
- gpt-4o 把 patch 工具用成 sed
- minimax 在 tool_use ID 上反复犯错
- ......

这些观察散落在每次对话里，**用户每次重复纠正**，下次同一个模型还会在不同对话里再犯。

**本工具要解决的问题**：让纠正不再消失。

```
观察    →   档案     →   定期泛化     →   下次自动注入
zone    pitfalls/    LLM 出戒律     新会话 system prompt
```

把"用户花成本纠正过的事"沉淀成模型自身的 system prompt 增量，**让模型带着自己的教训去工作**。

## 谁能用

设计目标是同时服务三个工具，共享同一份模型档案：

| 工具 | 状态 |
|---|---|
| **Hermes Agent** | ✓ v1 已通（CLI + skill 已 ship）|
| **Claude Code** | ⏳ 接入待做（用 UserPromptSubmit hook + slash command）|
| **Codex** | ⏳ 接入待做（AGENTS.md 文本注入 + 显式命令）|

## 当前能力（v1）

通过 CLI `model-pitfall.py` 完成全闭环：

```bash
# 1. 记录一条 incident（用户纠正你时 / 你识别到绕弯路时）
model-pitfall log --model claude-opus-4-7 --tool hermes \
  --category user_correction --lesson "改文件用 patch 工具，不要 sed/awk" \
  --user-msg "不对，应该用 patch 不是 sed" \
  --context "改 fetch.py 加新字段时"

# 2. 看积累状况
model-pitfall list
model-pitfall show --model claude-opus-4-7

# 3. LLM 泛化生成 harness（≤ 400 字 markdown 戒律）
model-pitfall generate --model claude-opus-4-7

# 4. 输出可注入到 system prompt 的内容
model-pitfall inject --model claude-opus-4-7 --silent
```

实测产物（claude-opus-4-7 在 Hermes 下记录 2 条 incident 后泛化）：

```markdown
# Pitfalls observed for claude-opus-4-7

## 工具使用
- 改文件用 patch，不用 sed/awk

## 任务边界
- 用户要修哪一行就只改那一行，不顺手重写函数或重构周边
```

## 文件布局

```
model-pitfall-tracker/
├── README.md            （本文件）
├── DESIGN.md            （核心决策 + 架构）
├── ROADMAP.md           （v1 → v2 → v3 + 多工具接入）
├── cli/
│   └── model-pitfall.py （主 CLI）
├── integrations/
│   ├── hermes/
│   │   └── SKILL.md     （Hermes skill — agent 触发记录）
│   ├── claude-code/     （TODO）
│   └── codex/           （TODO）
├── examples/
│   └── claude-opus-4-7/ （示例数据 — 真实 PoC 产物）
└── tests/
    └── smoke_test.sh    （端到端冒烟）
```

## 安装（Hermes 用户）

```bash
# 1. clone 本仓库
git clone https://github.com/ztp559/model-pitfall-tracker.git ~/projects/model-pitfall-tracker

# 2. 把 CLI 链到 ~/.hermes/scripts/（Hermes 默认会把这个目录加到 PATH）
ln -s ~/projects/model-pitfall-tracker/cli/model-pitfall.py ~/.hermes/scripts/model-pitfall.py
ln -s ~/.hermes/scripts/model-pitfall.py ~/.hermes/scripts/model-pitfall

# 3. 把 skill 链到 ~/.hermes/skills/
mkdir -p ~/.hermes/skills/debugging/model-pitfall-tracker
ln -s ~/projects/model-pitfall-tracker/integrations/hermes/SKILL.md \
      ~/.hermes/skills/debugging/model-pitfall-tracker/SKILL.md

# 4. 验证
model-pitfall status     # 应该输出 root: ~/.model-pitfalls/
```

或者**不通过 Hermes**：直接把 `cli/model-pitfall.py` 拷到 PATH 里任意位置即可独立使用。

## 数据存储位置

CLI 跑在 `~/.model-pitfalls/`（不在仓库里 — 是用户本地档案）：

```
~/.model-pitfalls/
├── index.json
└── <safe-model-name>/
    ├── incidents.jsonl    # 一行一条原始观察
    ├── harness.md         # 泛化后的戒律（≤ 400 字）
    └── meta.json          # 上次泛化时间、incident 数
```

## 设计决策（用户在 PoC 启动时确认）

详见 [DESIGN.md](./DESIGN.md)。

| 决策 | 选项 | 理由（简） |
|---|---|---|
| 触发记录的方式 | skill + 显式命令 + 模型主动 `[PITFALL]` 块 | 不做关键词嗅探 — 噪声大 |
| harness 注入 system prompt | 自动注入 | 前提是泛化得足够紧凑（≤ 400 字硬上限）|
| 数据维度 | 单维度（按 model）+ tool 字段 | 泛化时可按 tool 过滤；存储扁平 |
| 实施顺序 | 先 Hermes，再 Claude Code，再 Codex | Hermes 接入最容易；后两个 hook 系统差异大 |

## 还没做（v2）

按价值排序：

1. **自动注入到 Hermes system prompt** — 当前 CLI 出 inject 内容，但需要一个 hook 在 session 启动时把它真的拼进 system prompt。否则 harness 文件就只是躺在磁盘上没人读。
2. **Claude Code 接入** — UserPromptSubmit hook 监听 `/log-pitfall` slash command，写到同一个 `~/.model-pitfalls/`。
3. **Codex 接入** — AGENTS.md 注入 + 显式 `codex pitfall log`。
4. **泛化频率** — 当前要手动 `generate`。可加阈值（每 N 条新 incident 自动泛化）或定时 cron。
5. **harness 治理** — 当前每次 generate 完整重写。要不要做"增量补充"（保留历史戒律 + 加新条）？

## 灵感来源

- 用户日常被 LLM 同样的错误纠正多次的痛点
- Hermes 的 `~/.hermes/skills/` 把"程序性知识"沉淀成可注入文档的成功经验
- Claude Code 的 `CLAUDE.md` / Codex 的 `AGENTS.md` 都是"用户写指令给模型"
- 本工具反过来：**让模型自己积累需要被告知的指令**

## 许可证

MIT。

## 致谢

PoC v1 是用 Hermes Agent + Claude Opus 4.7 完成的（2026-05-30）。开发过程中产生的踩坑就是工具的第一批实测数据。
