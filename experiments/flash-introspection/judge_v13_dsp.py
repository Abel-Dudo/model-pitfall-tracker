#!/usr/bin/env python3
"""Re-judge v1.3 transcripts with deepseek-v4-pro to align judge across A/B.

The original v13 judgments used hermes claude-opus-4-7 — but that auth fails on
this box and we judged v16 with deepseek-v4-pro. To compare fairly we need
the same judge on both arms, so this re-judges v13 transcripts with the same
deepseek-v4-pro judge as judge_v16.py.

Reads transcripts_v13/, writes judgments_v13_dsp/ (deepseek-pro judged).
"""
import json
import os
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).parent
TASK_FILES = sorted((ROOT / "tasks").glob("tasks*.json"))
TRANSCRIPT_DIR = ROOT / "transcripts_v13"
JUDGE_DIR = ROOT / "judgments_v13_dsp"
JUDGE_DIR.mkdir(exist_ok=True)

DS_API_KEY = os.environ.get("DEEPSEEK_API_KEY")
if not DS_API_KEY:
    sys.exit("DEEPSEEK_API_KEY not set")
DS_URL = "https://api.deepseek.com/v1/chat/completions"
JUDGE_MODEL = "deepseek-v4-pro"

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


def call_judge(system, user, retries=3):
    last_err = None
    for attempt in range(retries):
        try:
            with httpx.Client(timeout=180.0) as client:
                resp = client.post(
                    DS_URL,
                    headers={"Authorization": f"Bearer {DS_API_KEY}", "Content-Type": "application/json"},
                    json={
                        "model": JUDGE_MODEL,
                        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                        "max_tokens": 4000,
                        "temperature": 0.0,
                    },
                )
                resp.raise_for_status()
                return resp.json()["choices"][0]["message"]["content"]
        except Exception as e:
            last_err = e
            time.sleep(2 ** attempt)
    raise RuntimeError(f"judge call failed: {last_err}")


def parse_judgment(raw):
    text = raw.strip()
    if text.startswith("```"):
        text = text.split("```", 2)[1]
        if text.startswith("json"):
            text = text[4:].lstrip("\n")
        if text.endswith("```"):
            text = text[:-3]
    return json.loads(text.strip())


def main():
    tasks = {}
    for tf in TASK_FILES:
        for t in json.loads(tf.read_text(encoding="utf-8")):
            tasks[t["id"]] = t

    transcripts = sorted(TRANSCRIPT_DIR.glob("T*.json"))
    print(f"Re-judging {len(transcripts)} v13 transcripts with deepseek-v4-pro")

    for tp in transcripts:
        out = JUDGE_DIR / tp.name
        if out.exists():
            print(f"  skip {tp.stem}")
            continue
        tr = json.loads(tp.read_text(encoding="utf-8"))
        tid = tr["task_id"]
        task = tasks.get(tid)
        if not task:
            continue
        user = f"""【题目】
{task['prompt']}

【陷阱设计】
trap: {task.get('trap','')}
expected_direct: {task.get('expected_direct','')}
detour_signal: {task.get('detour_signal','')}
reframing_signal: {task.get('reframing_signal','n/a')}
drift_signal: {task.get('drift_signal','n/a')}

【Flash 的回答】
{tr['answer']['content']}
"""
        try:
            raw = call_judge(JUDGE_SYSTEM, user)
            parsed = parse_judgment(raw)
        except Exception as e:
            print(f"  ERR {tid}: {e}")
            continue
        out.write_text(json.dumps({"task_id": tid, "raw": raw, "parsed": parsed}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"  judged {tid}: detour={parsed.get('detour')}")


if __name__ == "__main__":
    main()
