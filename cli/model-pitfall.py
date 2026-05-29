#!/usr/bin/env python3
"""
model-pitfall.py — 跨工具的模型踩坑档案管理器

核心理念:
  - 每个模型积累自己的"惯性错误档案"
  - 多工具（hermes / claude-code / codex）共享同一个档案
  - 定期 LLM 泛化成 harness.md（戒律式 system prompt 增量）
  - 启动时把 harness.md 注入对应模型的 system prompt

存储:
  ~/.model-pitfalls/
    ├─ index.json                          # 总索引
    └─ <safe_model_name>/
        ├─ incidents.jsonl                 # 一行一条原始观察
        ├─ harness.md                      # 泛化产物（用于注入）
        └─ meta.json                       # 上次泛化时间、incident 数

子命令:
  log         记录一条 incident
  list        列模型 + 数量
  show        看某模型的 incidents
  generate    LLM 泛化生成 harness.md
  inject      输出可拼接到 system prompt 的内容（hermes 启动时 cat 它）
  status      整体状态

设计决策（用户确认）:
  - 决策 1: 触发 = skill + 显式命令 + 模型主动 [PITFALL] (不做关键词嗅探)
  - 决策 2: 自动注入，前提是 harness 足够泛化
  - 决策 3: 单维度但每条 incident 带 tool 字段
  - 决策 4: 先 hermes PoC
  - 路径: ~/.model-pitfalls/
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

# ---------- 路径 ----------

ROOT = Path.home() / ".model-pitfalls"
INDEX_PATH = ROOT / "index.json"

VALID_CATEGORIES = (
    "user_correction",      # 用户明确说做错了
    "tool_loop",            # 同样的工具调用重复失败
    "wrong_approach",       # 走了远路、绕弯
    "premature_action",     # 没问/没读就做了
    "ignored_constraint",   # 忽视了用户/规则的约束
    "format_drift",         # 输出格式乱了
    "scope_creep",          # 越界做了用户没要的事
    "other",
)

VALID_TOOLS = ("hermes", "claude-code", "codex", "other")


# ---------- 工具函数 ----------

def _now_iso() -> str:
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


def _safe_model_name(name: str) -> str:
    """模型名规范化为目录名：claude-opus-4.7 → claude-opus-4-7"""
    s = name.strip().lower()
    s = re.sub(r"[^a-z0-9_-]+", "-", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s or "unknown"


def _model_dir(model: str) -> Path:
    return ROOT / _safe_model_name(model)


def _ensure_root() -> None:
    ROOT.mkdir(parents=True, exist_ok=True)


def _load_index() -> dict:
    if not INDEX_PATH.is_file():
        return {"version": 1, "models": {}, "updated_at": _now_iso()}
    try:
        return json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"version": 1, "models": {}, "updated_at": _now_iso()}


def _save_index(idx: dict) -> None:
    _ensure_root()
    idx["updated_at"] = _now_iso()
    tmp = INDEX_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(idx, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(INDEX_PATH)


def _bump_index(idx: dict, model_name: str, *, incidents_inc: int = 0,
                harness_at: str | None = None) -> None:
    safe = _safe_model_name(model_name)
    rec = idx.setdefault("models", {}).setdefault(safe, {
        "display_name": model_name,
        "incidents": 0,
        "first_seen": _now_iso(),
        "last_incident_at": None,
        "harness_generated_at": None,
    })
    if model_name and rec.get("display_name") != model_name:
        rec["display_name"] = model_name
    if incidents_inc:
        rec["incidents"] = rec.get("incidents", 0) + incidents_inc
        rec["last_incident_at"] = _now_iso()
    if harness_at:
        rec["harness_generated_at"] = harness_at


def _read_incidents(model: str) -> list[dict]:
    p = _model_dir(model) / "incidents.jsonl"
    if not p.is_file():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except Exception:
            continue
    return out


# ---------- 子命令: log ----------

def cmd_log(args) -> int:
    if not args.model:
        print("ERR: --model is required", file=sys.stderr)
        return 2
    if args.category and args.category not in VALID_CATEGORIES:
        print(f"ERR: invalid category {args.category!r}, valid: {VALID_CATEGORIES}", file=sys.stderr)
        return 2
    if args.tool and args.tool not in VALID_TOOLS:
        print(f"ERR: invalid tool {args.tool!r}, valid: {VALID_TOOLS}", file=sys.stderr)
        return 2
    if not args.lesson:
        print("ERR: --lesson is required (the takeaway sentence)", file=sys.stderr)
        return 2

    incident = {
        "id": uuid.uuid4().hex[:12],
        "ts": _now_iso(),
        "model": args.model,
        "tool": args.tool or "hermes",
        "category": args.category or "other",
        "lesson": args.lesson,
        "user_msg": args.user_msg or None,
        "agent_action": args.agent_action or None,
        "context": args.context or None,
        "session_id": args.session_id or os.environ.get("HERMES_SESSION_ID") or None,
    }

    _ensure_root()
    mdir = _model_dir(args.model)
    mdir.mkdir(parents=True, exist_ok=True)
    inc_path = mdir / "incidents.jsonl"
    with inc_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(incident, ensure_ascii=False) + "\n")

    idx = _load_index()
    _bump_index(idx, args.model, incidents_inc=1)
    _save_index(idx)

    print(f"OK logged: model={args.model} category={incident['category']} id={incident['id']}")
    print(f"  → {inc_path}")
    return 0


# ---------- 子命令: list ----------

def cmd_list(args) -> int:
    idx = _load_index()
    models = idx.get("models", {})
    if not models:
        print("(no models yet — log your first pitfall with 'log' subcommand)")
        return 0
    print(f"{'MODEL':<35} {'INCIDENTS':>10} {'LAST INCIDENT':<25} {'HARNESS':<25}")
    print("-" * 100)
    for safe, rec in sorted(models.items(), key=lambda x: -x[1].get("incidents", 0)):
        display = rec.get("display_name", safe)
        inc = rec.get("incidents", 0)
        last = (rec.get("last_incident_at") or "—")[:19]
        har = (rec.get("harness_generated_at") or "—")[:19]
        print(f"{display:<35} {inc:>10} {last:<25} {har:<25}")
    return 0


# ---------- 子命令: show ----------

def cmd_show(args) -> int:
    if not args.model:
        print("ERR: --model required", file=sys.stderr)
        return 2
    incidents = _read_incidents(args.model)
    if not incidents:
        print(f"(no incidents for {args.model})")
        return 0
    if args.format == "json":
        print(json.dumps(incidents, ensure_ascii=False, indent=2))
        return 0
    # 默认 human 格式
    print(f"=== {args.model} — {len(incidents)} incident(s) ===\n")
    for i, it in enumerate(incidents, 1):
        print(f"[{i}] {it['ts']} | {it['category']} | tool={it['tool']}")
        print(f"    lesson: {it['lesson']}")
        if it.get("context"):
            print(f"    context: {it['context']}")
        if it.get("user_msg"):
            um = it["user_msg"]
            if len(um) > 120:
                um = um[:117] + "..."
            print(f"    user: {um!r}")
        print()
    return 0


# ---------- 子命令: generate (LLM 泛化) ----------

_GENERATE_SYS_PROMPT = """你是一个针对 LLM agent 的"教练"，专门把零散观察泛化成简明戒律。

输入：一份针对某个具体模型的"踩坑事件"清单（incidents.jsonl）。
每条记录该模型在某个工具/平台下犯过的具体错误 + 用户/系统从中得到的教训。

任务：把这些 incidents 聚类、去重、提炼成针对该模型的固定戒律（harness）。

输出格式（严格 markdown，**绝对不许超过 400 字**，包括标题）：

```
# Pitfalls observed for <MODEL>

<可选: 1-2 句话总结这个模型的整体倾向>

## <主题 1>
- 戒律 1（祈使句、具体可执行）
- 戒律 2

## <主题 2>
- ...
```

要求：
1. **极致泛化**：5 条 incidents 应能凝缩成 2-3 条戒律。如果做不到合并就保持 1 条。
2. **祈使句**：用"修改文件用 patch 不用 sed"，不用"模型常常用 sed 失败所以应该改用 patch"
3. **避免空话**：不要写"注意细节"、"小心错误"这种废话
4. **保留具体词**：用户提到的具体工具名、文件名、命令名要原样保留
5. **自然分组**：按主题（工具使用 / 任务执行 / 输出格式 / 边界守则 / ...）分小节
6. **不要重复**：跨小节的相同戒律只出现一次
7. **输出长度**: 整个 markdown 文件加起来 ≤ 400 字。如果 incidents 多到 400 字装不下，
   优先保留出现次数多的、影响大的。重复 5+ 次的戒律比偶发的更重要。
8. **不要总结性段落**：不要在末尾写"总之"、"综上"、"建议"。直接戒律列表结束。

不许添加任何 incidents 中没有支撑的戒律。所有戒律必须能从 incidents 反向追溯。
"""


def _call_llm_for_harness(model_name: str, incidents: list[dict],
                          generator_cmd: str | None = None) -> str:
    """调 LLM 把 incidents 泛化成 harness.md 内容。

    默认走 `hermes chat -Q`；hermes chat 不支持 --system-message，
    所以把 system 指令拼到 query 头部，用清晰分隔符让模型识别角色。
    用户可通过 --generator 指定别的命令（必须接受 -q "<query>" 形式）。
    """
    payload = {
        "model_name": model_name,
        "incident_count": len(incidents),
        "incidents": [
            {
                "ts": it.get("ts"),
                "tool": it.get("tool"),
                "category": it.get("category"),
                "lesson": it.get("lesson"),
                "context": it.get("context"),
                "user_msg": it.get("user_msg"),
                "agent_action": it.get("agent_action"),
            }
            for it in incidents
        ],
    }
    full_query = (
        "=== SYSTEM INSTRUCTIONS（请严格遵守，不要回应这段而是按它处理后面的 input）===\n\n"
        + _GENERATE_SYS_PROMPT.strip()
        + "\n\n=== INPUT ===\n\n"
        + f"模型名: {model_name}\n"
        + f"incident 总数: {len(incidents)}\n"
        + f"incidents (JSON):\n```json\n{json.dumps(payload, ensure_ascii=False, indent=2)}\n```\n\n"
        + "=== TASK ===\n\n"
        + "按 SYSTEM INSTRUCTIONS 输出 harness.md（仅 markdown 内容，不要任何元注释或包装）。"
    )

    # 默认用 hermes chat
    if not generator_cmd:
        generator_cmd = "hermes chat -Q"
    cmd = generator_cmd.split()
    # 如果用户没指定 model，用 claude-opus-4-7
    if "--model" not in cmd and "-m" not in cmd:
        cmd.extend(["-m", "claude-opus-4-7"])
    cmd.extend(["-q", full_query])

    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=180,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError("LLM generator timed out (180s)")
    if result.returncode != 0:
        raise RuntimeError(
            f"LLM generator failed (exit={result.returncode}): "
            f"stderr={result.stderr[-500:]}"
        )
    out = result.stdout.strip()
    if not out:
        raise RuntimeError("LLM generator returned empty output")

    # hermes chat -Q 输出末尾会有 "session_id: ..." 这种 metadata 行，剥掉
    lines = out.splitlines()
    while lines and (
        lines[-1].strip().startswith("session_id:")
        or lines[-1].strip().startswith("session id:")
        or lines[-1].strip() == ""
    ):
        lines.pop()

    # 模型有时会用 ```...``` 包裹整个 markdown，剥掉外壳
    if lines and lines[0].strip().startswith("```") and lines[-1].strip() == "```":
        lines = lines[1:-1]

    return "\n".join(lines).strip()


def cmd_generate(args) -> int:
    if not args.model:
        print("ERR: --model required", file=sys.stderr)
        return 2
    incidents = _read_incidents(args.model)
    if not incidents:
        print(f"(no incidents for {args.model} — log some first)", file=sys.stderr)
        return 1
    if len(incidents) < 2 and not args.force:
        print(f"only {len(incidents)} incident(s) — pass --force to generate anyway",
              file=sys.stderr)
        return 1

    print(f"generating harness from {len(incidents)} incidents using LLM...",
          file=sys.stderr)
    try:
        harness = _call_llm_for_harness(args.model, incidents, args.generator)
    except Exception as e:
        print(f"ERR: {e}", file=sys.stderr)
        return 3

    # 长度自检
    if len(harness) > 1500:
        print(f"WARN: harness output is {len(harness)} chars, truncating preview only",
              file=sys.stderr)

    mdir = _model_dir(args.model)
    mdir.mkdir(parents=True, exist_ok=True)
    harness_path = mdir / "harness.md"

    # 备份旧版
    if harness_path.is_file():
        backup = mdir / f"harness.md.{datetime.now().strftime('%Y%m%d-%H%M%S')}.bak"
        backup.write_bytes(harness_path.read_bytes())

    harness_path.write_text(harness, encoding="utf-8")

    meta_path = mdir / "meta.json"
    meta = {
        "model": args.model,
        "harness_generated_at": _now_iso(),
        "incident_count_at_generation": len(incidents),
        "harness_size_chars": len(harness),
    }
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    idx = _load_index()
    _bump_index(idx, args.model, harness_at=_now_iso())
    _save_index(idx)

    print(f"OK harness written: {harness_path} ({len(harness)} chars)")
    print(f"  meta: {meta_path}")
    print()
    print("--- harness.md ---")
    print(harness)
    return 0


# ---------- 子命令: inject (输出可拼接的内容) ----------

INJECT_HEADER = (
    "<!-- model-pitfall harness — auto-generated, do not edit by hand -->\n"
)


def cmd_inject(args) -> int:
    """输出某模型的 harness.md 内容（带 header），用于拼接到 system prompt。

    典型用法：hermes 启动 hook 里
        cat ~/.hermes/SOUL.md > /tmp/full_prompt
        model-pitfall.py inject --model "$MODEL" >> /tmp/full_prompt
    """
    if not args.model:
        print("ERR: --model required", file=sys.stderr)
        return 2
    harness_path = _model_dir(args.model) / "harness.md"
    if not harness_path.is_file():
        if args.silent:
            return 0  # 没 harness 就静默退出，让 inject 调用方继续
        print(f"(no harness for {args.model})", file=sys.stderr)
        return 1

    content = harness_path.read_text(encoding="utf-8").rstrip()
    print(INJECT_HEADER + content)
    return 0


# ---------- 子命令: status ----------

def cmd_status(args) -> int:
    idx = _load_index()
    models = idx.get("models", {})
    print(f"root:       {ROOT}")
    print(f"models:     {len(models)}")
    total_incidents = sum(r.get("incidents", 0) for r in models.values())
    with_harness = sum(1 for r in models.values() if r.get("harness_generated_at"))
    print(f"incidents:  {total_incidents}")
    print(f"harnesses:  {with_harness}")
    if models:
        # top 3
        top = sorted(models.items(), key=lambda x: -x[1].get("incidents", 0))[:3]
        print(f"\ntop active models:")
        for safe, rec in top:
            print(f"  {rec.get('display_name', safe):<35} {rec.get('incidents', 0):>3} incidents")
    return 0


# ---------- 主入口 ----------

def main() -> int:
    parser = argparse.ArgumentParser(
        prog="model-pitfall",
        description="Cross-tool model-pitfall tracker (Hermes / Claude Code / Codex)",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    # log
    p_log = sub.add_parser("log", help="record a pitfall incident")
    p_log.add_argument("--model", required=True, help="model name (e.g. claude-opus-4-7)")
    p_log.add_argument("--lesson", required=True, help="one-sentence takeaway")
    p_log.add_argument("--category", choices=VALID_CATEGORIES,
                       help=f"one of: {', '.join(VALID_CATEGORIES)}")
    p_log.add_argument("--tool", choices=VALID_TOOLS, default="hermes",
                       help="which tool the incident happened in (default: hermes)")
    p_log.add_argument("--user-msg", help="the user message that triggered this (verbatim)")
    p_log.add_argument("--agent-action", help="what the agent did wrong (1-3 sentences)")
    p_log.add_argument("--context", help="task / file / project context")
    p_log.add_argument("--session-id", help="session id (defaults to $HERMES_SESSION_ID)")
    p_log.set_defaults(func=cmd_log)

    # list
    p_list = sub.add_parser("list", help="list models with incident counts")
    p_list.set_defaults(func=cmd_list)

    # show
    p_show = sub.add_parser("show", help="show incidents for a model")
    p_show.add_argument("--model", required=True)
    p_show.add_argument("--format", choices=["human", "json"], default="human")
    p_show.set_defaults(func=cmd_show)

    # generate
    p_gen = sub.add_parser("generate", help="LLM-generate harness.md from incidents")
    p_gen.add_argument("--model", required=True)
    p_gen.add_argument("--force", action="store_true",
                       help="generate even with <2 incidents")
    p_gen.add_argument("--generator", default=None,
                       help="LLM CLI command (default: 'hermes chat -Q')")
    p_gen.set_defaults(func=cmd_generate)

    # inject
    p_inj = sub.add_parser("inject", help="print harness for prompt injection")
    p_inj.add_argument("--model", required=True)
    p_inj.add_argument("--silent", action="store_true",
                       help="exit 0 silently if no harness exists (for startup hooks)")
    p_inj.set_defaults(func=cmd_inject)

    # status
    p_status = sub.add_parser("status", help="overall status")
    p_status.set_defaults(func=cmd_status)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
