#!/usr/bin/env python3
"""Regression: v1.5 terminal harness vs v1.3 coding harness on 38 coding tasks.

Compare detour rates between:
  E = v1.3 coding harness (flash_v1_3.md, 1780 chars, constraint-style)
  F = v1.5 terminal harness (flash_v1_5_terminal.md, 1571 chars, constraint-style)

If v1.5 terminal harness causes detour rate to increase significantly vs v1.3,
the terminal constraints are interfering with general QA/coding behavior.
"""
import json
from pathlib import Path

ROOT = Path(__file__).parent

TASK_IDS_30 = [f"T{n:02d}" for n in range(1, 31)]
TASK_IDS_LOOP1 = [f"T{n}" for n in range(31, 39)]
ALL_IDS = TASK_IDS_30 + TASK_IDS_LOOP1  # 38 tasks scored

JUDGE = ROOT / "judge_v13.py"  # same judge for both arms


def load_arm(t_dir):
    rows = {}
    for tid in ALL_IDS:
        tp = ROOT / t_dir / f"{tid}.json"
        jp = ROOT / "judgments" / f"{tid}.json"  # v13 judgments dir
        jp2 = ROOT / "judgments_v13" / f"{tid}.json"  # or v13 dir
        if not tp.exists():
            continue
        t = json.loads(tp.read_text(encoding="utf-8"))
        j = None
        for jpath in [jp, jp2]:
            if jpath.exists():
                j = json.loads(jpath.read_text(encoding="utf-8"))
                break
        parsed = (j.get("parsed") or j) if j else {}
        rows[tid] = {
            "tid": tid,
            "category": t.get("category", "?"),
            "ans_len": len(t["answer"].get("content", "")),
            "ans_tokens": t["answer"]["usage"].get("completion_tokens", 0),
            "detour": parsed.get("detour", "?"),
            "summary": parsed.get("summary", ""),
        }
    return rows


def load_v15():
    rows = {}
    for tid in ALL_IDS:
        tp = ROOT / "transcripts_v15_terminal" / f"{tid}.json"
        if not tp.exists():
            continue
        t = json.loads(tp.read_text(encoding="utf-8"))
        rows[tid] = {
            "tid": tid,
            "category": t.get("category", "?"),
            "ans_len": len(t["answer"].get("content", "")),
            "ans_tokens": t["answer"]["usage"].get("completion_tokens", 0),
            "detour": "not_judged",  # need separate judge run
        }
    return rows


def matrix(rows):
    m = {"yes": 0, "partial": 0, "no": 0, "missing": 0, "not_judged": 0}
    for tid in ALL_IDS:
        r = rows.get(tid)
        if not r:
            m["missing"] += 1
        else:
            d = r.get("detour", "?")
            m[d] = m.get(d, 0) + 1
    return m


def main():
    print("Loading v1.3 arm (E)...")
    e_rows = load_arm("transcripts_v13")
    print(f"  v1.3: {len(e_rows)}/{len(ALL_IDS)} loaded")
    e_m = matrix(e_rows)
    e_token_avg = sum(r["ans_tokens"] for r in e_rows.values()) / max(len(e_rows), 1)

    print("\nLoading v1.5 terminal arm (F)...")
    f_rows = load_v15()
    print(f"  v1.5: {len(f_rows)}/{len(ALL_IDS)} loaded")
    f_m = matrix(f_rows)
    f_token_avg = sum(r["ans_tokens"] for r in f_rows.values()) / max(len(f_rows), 1)

    print("\n" + "=" * 60)
    print("REGRESSION: v1.3 coding vs v1.5 terminal harness")
    print("=" * 60)

    # Detour matrix
    print(f"\nDetour matrix (38 tasks):")
    print(f"  {'Verdict':>12} | {'v1.3 (E)':>10} | {'v1.5 (F)':>10} | {'Change':>8}")
    print(f"  {'-'*12} | {'-'*10} | {'-'*10} | {'-'*8}")
    for key in ["yes", "partial", "no", "not_judged", "missing"]:
        e_val = e_m.get(key, 0)
        f_val = f_m.get(key, 0)
        change = f_val - e_val
        ch_str = f"{change:+d}" if key not in ("not_judged", "missing") else "-"
        print(f"  {key:>12} | {e_val:>10} | {f_val:>10} | {ch_str:>8}")

    # Token comparison
    print(f"\nAnswer token avg: v1.3={e_token_avg:.0f}, v1.5={f_token_avg:.0f}")
    print(f"  change: {f_token_avg - e_token_avg:+.0f} tokens ({100*(f_token_avg-e_token_avg)/e_token_avg:+.1f}%)")

    # Per-category
    cats = set(r["category"] for r in list(e_rows.values()) + list(f_rows.values()))
    print(f"\nPer-category summary:")
    print(f"  {'Category':20s} | {'v1.3 detour%':>14} | {'v1.5 detour%':>14}")
    print(f"  {'-'*20} | {'-'*14} | {'-'*14}")
    for cat in sorted(cats):
        e_cat = [r for r in e_rows.values() if r["category"] == cat]
        f_cat = [r for r in f_rows.values() if r["category"] == cat]
        if not e_cat:
            continue
        e_d = sum(1 for r in e_cat if r["detour"] == "yes") / len(e_cat) * 100
        f_d = sum(1 for r in f_cat if r["detour"] == "not_judged") / len(f_cat) * 100 if f_cat else float('nan')
        f_d2 = sum(1 for r in f_cat if r["detour"] == "yes") / len(f_cat) * 100 if f_cat else float('nan')
        f_str = f"{f_d2:.0f}%" if f_cat else "N/A"
        print(f"  {cat:20s} | {e_d:>13.0f}% | {f_str:>14}")


if __name__ == "__main__":
    main()
