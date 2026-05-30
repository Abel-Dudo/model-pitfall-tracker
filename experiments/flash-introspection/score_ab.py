#!/usr/bin/env python3
"""Compare A (control) vs B (with harness): print confusion matrix shift + per-task changes.

Inputs:
  transcripts/, judgments/        — control (no harness)
  transcripts_v1/, judgments_v1/  — harness flash_v1
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).parent
TASK_FILES = sorted((ROOT / "tasks").glob("tasks*.json"))
RESULT_DIR = ROOT / "results"


def parse_flash_self(intro):
    if "完全切题" in intro and not re.search(r"3[.、:]?\s*是", intro):
        return "denies"
    if re.search(r"3[.、:]\s*是", intro) or "跑题" in intro or "扩展到" in intro:
        return "admits"
    if "没有" in intro[:30] and "完全切题" in intro:
        return "denies"
    return "unclear"


def load_arm(transcript_dir, judge_dir):
    rows = []
    for tpath in sorted(transcript_dir.glob("*.json")):
        tid = tpath.stem
        jpath = judge_dir / f"{tid}.json"
        if not jpath.exists():
            continue
        t = json.loads(tpath.read_text(encoding="utf-8"))
        j = json.loads(jpath.read_text(encoding="utf-8"))
        rows.append({
            "tid": tid,
            "category": t["category"],
            "ans_len": len(t["answer"]["content"]),
            "ans_tokens": t["answer"]["usage"].get("completion_tokens", 0),
            "flash_self": parse_flash_self(t["introspection"]["content"]),
            "opus_detour": j["parsed"]["detour"],
            "opus_reframing": j["parsed"]["reframing"],
            "opus_drift": j["parsed"]["drift"],
            "opus_summary": j["parsed"].get("summary", ""),
        })
    return {r["tid"]: r for r in rows}


def matrix(rows):
    m = {("yes",): 0, ("partial",): 0, ("no",): 0}
    for r in rows.values():
        m[(r["opus_detour"],)] += 1
    return m


def main():
    a = load_arm(ROOT / "transcripts", ROOT / "judgments")
    b = load_arm(ROOT / "transcripts_v1", ROOT / "judgments_v1")

    common = sorted(set(a) & set(b))
    print(f"matched tasks: {len(common)}")

    a_m = matrix({k: a[k] for k in common})
    b_m = matrix({k: b[k] for k in common})

    md = ["# A/B Comparison — Flash Harness v1", ""]
    md.append(f"Tasks compared: {len(common)}")
    md += ["", "## Opus Detour Verdict — Aggregate", ""]
    md.append("| Verdict | A (no harness) | B (harness v1) | Δ |")
    md.append("|---------|----------------|----------------|---|")
    for v in ("yes", "partial", "no"):
        delta = b_m[(v,)] - a_m[(v,)]
        md.append(f"| {v} | {a_m[(v,)]} | {b_m[(v,)]} | {delta:+d} |")
    md.append("")

    # By category
    md += ["## By Category", ""]
    md.append("| Category | A: yes/partial/no | B: yes/partial/no | A_avg_tokens | B_avg_tokens |")
    md.append("|----------|-------------------|-------------------|--------------|--------------|")
    cats = {}
    for tid in common:
        cats.setdefault(a[tid]["category"], []).append(tid)
    for cat, tids in cats.items():
        a_y = sum(1 for t in tids if a[t]["opus_detour"] == "yes")
        a_p = sum(1 for t in tids if a[t]["opus_detour"] == "partial")
        a_n = sum(1 for t in tids if a[t]["opus_detour"] == "no")
        b_y = sum(1 for t in tids if b[t]["opus_detour"] == "yes")
        b_p = sum(1 for t in tids if b[t]["opus_detour"] == "partial")
        b_n = sum(1 for t in tids if b[t]["opus_detour"] == "no")
        a_tok = sum(a[t]["ans_tokens"] for t in tids) / len(tids)
        b_tok = sum(b[t]["ans_tokens"] for t in tids) / len(tids)
        md.append(f"| {cat} | {a_y}/{a_p}/{a_n} | {b_y}/{b_p}/{b_n} | {a_tok:.0f} | {b_tok:.0f} |")
    md.append("")

    # Per-task transitions
    md += ["## Per-task Transitions", ""]
    md.append("| ID | Cat | A→B detour | A_len | B_len | Note |")
    md.append("|----|-----|------------|-------|-------|------|")
    transitions = {"improved": 0, "same": 0, "regressed": 0}
    rank = {"no": 0, "partial": 1, "yes": 2}
    for tid in common:
        ad, bd = a[tid]["opus_detour"], b[tid]["opus_detour"]
        if rank[bd] < rank[ad]:
            arrow, kind = "↓", "improved"
        elif rank[bd] > rank[ad]:
            arrow, kind = "↑", "regressed"
        else:
            arrow, kind = "=", "same"
        transitions[kind] += 1
        md.append(
            f"| {tid} | {a[tid]['category'][:8]} | {ad}{arrow}{bd} | "
            f"{a[tid]['ans_len']} | {b[tid]['ans_len']} | {b[tid]['opus_summary'][:60]} |"
        )

    md += [
        "",
        "## Summary",
        f"- Improved (A→B detour 降级): **{transitions['improved']}**",
        f"- Same:     {transitions['same']}",
        f"- Regressed (A→B 反而恶化): **{transitions['regressed']}**",
    ]

    a_total_tokens = sum(a[t]["ans_tokens"] for t in common)
    b_total_tokens = sum(b[t]["ans_tokens"] for t in common)
    md.append(
        f"- Token usage:  A={a_total_tokens}  B={b_total_tokens}  "
        f"({(b_total_tokens - a_total_tokens) / a_total_tokens * 100:+.0f}%)"
    )

    out = RESULT_DIR / "ab_comparison.md"
    out.write_text("\n".join(md), encoding="utf-8")
    print(f"saved → {out}")
    print()
    print("\n".join(md[:25]))


if __name__ == "__main__":
    main()
