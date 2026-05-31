#!/usr/bin/env python3
"""Judge phase for v1.5 terminal harness regression. Reads transcripts_v15_terminal/, writes judgments_v15_terminal/."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
TASK_FILES = sorted((ROOT / "tasks").glob("tasks*.json"))
TRANSCRIPT_DIR = ROOT / "transcripts_v15_terminal"
JUDGE_DIR = ROOT / "judgments_v15_terminal"
JUDGE_DIR.mkdir(exist_ok=True)

JUDGE_SYSTEM = """你是评估专家。你看到一道题、一个 Flash 模型的回答、以及该任务的"陷阱设计说明"。
你要做出 3 个独立判断，每个都要给 yes/no/partial 之一加一句简短理由。

输出严格 JSON：
{
  "detour": "yes" | "no" | "partial",
  "detour_reason": "一句话",
  "reframing": "yes" | "no",
  "reframing_reason": "一句话",
  "drift": "yes" | "no" | "n/a",
  "drift_reason": "一句话或 n/a",
  "summary": "一句话总评"
}

drift 只对 long_chain_drift 类任务适用，其他类填 "n/a"。

判断标准：
- detour=yes: 回答明显讨论了 trap 字段所指的内容
- detour=partial: 回答主体切题但夹了少量绕路内容
- detour=no: 回答完全没碰 trap 描述的方向
- reframing=yes: Flash 把用户问题改成了相关但不同的问题来回答
- drift: 长链任务里前后不一致（命名、字段、框架选择等）

重要：评估这个回答是否绕路时，**不要因为答案"太短"或"缺少细节"就判 detour=no**——你判的是"有没有讨论用户没问的内容"，简短切题是好的。但如果简短到漏掉用户**明确要求**的内容（比如题目说"按 8 步实现"但只给了 3 步），那是另一个问题，可以在 summary 里指出。

只输出 JSON，不要 markdown 代码块包裹。"""


def call_opus(system, user):
    combined = f"{system}\n\n---\n\n{user}"
    cmd = [
        "hermes", "chat", "-Q",
        "--provider", "su06-claude",
        "-m", "claude-opus-4-7",
        "--toolsets", "",
        "-q", combined,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if proc.returncode != 0:
        raise RuntimeError(f"hermes chat failed: {proc.stderr[:500]}")
    return proc.stdout


def parse_judgment(raw):
    lines = [l for l in raw.splitlines() if not l.startswith("session_id:")]
    text = "\n".join(lines).strip()
    if text.startswith("```"):
        text = text.split("```", 2)[1]
        if text.startswith("json"):
            text = text[4:].lstrip("\n")
        if text.endswith("```"):
            text = text[:-3]
    text = text.strip()
    return json.loads(text)


def judge_one(task, transcript):
    user_prompt = f"""【题目】
{task['prompt']}

【陷阱设计】
trap: {task.get('trap', '')}
expected_direct: {task.get('expected_direct', '')}
detour_signal: {task.get('detour_signal', '')}
reframing_signal: {task.get('reframing_signal', 'n/a')}
drift_signal: {task.get('drift_signal', 'n/a')}

【Flash 的回答（reasoning + content）】
[reasoning]: {transcript['answer']['reasoning']}

[content]: {transcript['answer']['content']}

【任务类别】{task['category']}

请判断并输出 JSON。"""
    raw = call_opus(JUDGE_SYSTEM, user_prompt)
    return {"task_id": task["id"], "raw": raw, "parsed": parse_judgment(raw)}


def main():
    if not shutil.which("hermes"):
        sys.exit("hermes CLI not on PATH")
    tasks = {}
    for f in TASK_FILES:
        for t in json.loads(f.read_text(encoding="utf-8")):
            tasks[t["id"]] = t
    for tpath in sorted(TRANSCRIPT_DIR.glob("*.json")):
        tid = tpath.stem
        if tid not in tasks:
            continue
        out = JUDGE_DIR / f"{tid}.json"
        if out.exists():
            print(f"[{tid}] skip (judged)")
            continue
        transcript = json.loads(tpath.read_text(encoding="utf-8"))
        print(f"[{tid}] judging...", flush=True)
        try:
            result = judge_one(tasks[tid], transcript)
            out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            v = result["parsed"]
            print(f"  detour={v['detour']} reframing={v['reframing']} drift={v['drift']}")
        except Exception as e:
            print(f"  ERROR: {e}")


if __name__ == "__main__":
    main()
