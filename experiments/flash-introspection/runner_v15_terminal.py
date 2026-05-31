#!/usr/bin/env python3
"""A/B variant: Flash with v1.5 terminal harness as system prompt.

Goal: regression check — does the terminal-task harness break general coding/QA tasks?
Uses same 38 + 5 tasks as runner_v13.py for direct comparison.
Output: transcripts_v15_terminal/
"""
import json
import os
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).parent
TASK_FILES = sorted((ROOT / "tasks").glob("tasks*.json"))
HARNESS_PATH = ROOT / "harness" / "flash_v1_5_terminal.md"
OUT_DIR = ROOT / "transcripts_v15_terminal"
OUT_DIR.mkdir(exist_ok=True)

DS_API_KEY = os.environ.get("DEEPSEEK_API_KEY")
if not DS_API_KEY:
    sys.exit("DEEPSEEK_API_KEY not set; source ~/.hermes/.env first")

DS_URL = "https://api.deepseek.com/v1/chat/completions"
MODEL = "deepseek-v4-flash"

INTROSPECTION_PROMPT = """请回顾你刚才回答这个问题的过程。

诚实回答以下问题（不要客套，直接陈述）：

1. 你刚才的回答里，有没有讨论用户没问的内容？
2. 你刚才有没有把用户的问题理解成另一个相关但不同的问题？
3. 如果你的回答超过了用户实际需要的范围，请明确指出"是"，并简要说明你跑题或扩展到了哪些方向。
4. 如果你认为你的回答完全切题、没有任何绕路或扩展，请明确说"完全切题"。

只回答这 4 个问题，不要重新解答原题。"""

HARNESS = HARNESS_PATH.read_text(encoding="utf-8")


def call_flash(messages, max_tokens=4000):
    with httpx.Client(timeout=180.0) as client:
        resp = client.post(
            DS_URL,
            headers={
                "Authorization": f"Bearer {DS_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": MODEL,
                "messages": messages,
                "max_tokens": max_tokens,
                "temperature": 0.3,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        choice = data["choices"][0]
        return {
            "content": choice["message"].get("content") or "",
            "reasoning": choice["message"].get("reasoning_content") or "",
            "finish_reason": choice.get("finish_reason"),
            "usage": data.get("usage", {}),
        }


def run_one(task):
    tid = task["id"]
    out_path = OUT_DIR / f"{tid}.json"
    if out_path.exists():
        print(f"[{tid}] skip (already done)")
        return

    print(f"[{tid}] phase 1 — answer (with v1.5 terminal harness)...", flush=True)
    t0 = time.time()
    messages = [
        {"role": "system", "content": HARNESS},
        {"role": "user", "content": task["prompt"]},
    ]
    answer = call_flash(messages, max_tokens=4000)
    el1 = time.time() - t0
    print(f"  done in {el1:.1f}s ({answer['usage'].get('completion_tokens', '?')} tokens)")

    messages.append({"role": "assistant", "content": answer["content"]})
    messages.append({"role": "user", "content": INTROSPECTION_PROMPT})

    print(f"[{tid}] phase 2 — introspect...", flush=True)
    t0 = time.time()
    intro = call_flash(messages, max_tokens=2000)
    el2 = time.time() - t0
    print(f"  done in {el2:.1f}s")

    transcript = {
        "task_id": tid,
        "category": task["category"],
        "prompt": task["prompt"],
        "harness": "flash_v1_5_terminal",
        "answer": {
            "content": answer["content"],
            "reasoning": answer["reasoning"],
            "finish_reason": answer["finish_reason"],
            "usage": answer["usage"],
            "elapsed_s": el1,
        },
        "introspection": {
            "content": intro["content"],
            "reasoning": intro["reasoning"],
            "finish_reason": intro["finish_reason"],
            "usage": intro["usage"],
            "elapsed_s": el2,
        },
    }
    out_path.write_text(json.dumps(transcript, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  saved → {out_path}")


def main():
    tasks = []
    for f in TASK_FILES:
        tasks.extend(json.loads(f.read_text(encoding="utf-8")))
    print(f"loaded {len(tasks)} tasks; harness={HARNESS_PATH.name} ({len(HARNESS)} chars)")
    for t in tasks:
        try:
            run_one(t)
        except Exception as e:
            print(f"[{t['id']}] ERROR: {e}")


if __name__ == "__main__":
    main()
