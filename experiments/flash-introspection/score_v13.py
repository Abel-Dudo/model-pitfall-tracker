#!/usr/bin/env python3
"""Loop 1 v1.3 final: 5-arm comparison A / B / C / D / E.

A=none B=v1 C=v1.1 D=v1.2 E=v1.3 (compressed v1.1)

Goal: verify v1.3 (compressed) keeps v1.1's effect at lower system-prompt cost.
"""
import json
from pathlib import Path

ROOT = Path(__file__).parent
RESULT_DIR = ROOT / "results"
RESULT_DIR.mkdir(exist_ok=True)

ARMS = [
    ("A", "none", "transcripts", "judgments"),
    ("B", "v1",   "transcripts_v1", "judgments_v1"),
    ("C", "v1.1", "transcripts_v11", "judgments_v11"),
    ("D", "v1.2", "transcripts_v12", "judgments_v12"),
    ("E", "v1.3", "transcripts_v13", "judgments_v13"),
]
HARNESS_CHARS = {"A": 0, "B": 3509, "C": 3425, "D": 4287, "E": 1780}

TASK_IDS_30 = [f"T{n:02d}" for n in range(1, 31)]
TASK_IDS_LOOP1 = [f"T{n}" for n in range(31, 39)]
ALL_IDS = TASK_IDS_30 + TASK_IDS_LOOP1


def load_arm(t_dir, j_dir):
    rows = {}
    for tid in ALL_IDS:
        tp = ROOT / t_dir / f"{tid}.json"
        jp = ROOT / j_dir / f"{tid}.json"
        if not (tp.exists() and jp.exists()):
            continue
        t = json.loads(tp.read_text(encoding="utf-8"))
        j = json.loads(jp.read_text(encoding="utf-8"))
        parsed = j.get("parsed") or j
        rows[tid] = {
            "tid": tid, "category": t.get("category", "?"),
            "ans_len": len(t["answer"].get("content", "")),
            "ans_tokens": t["answer"]["usage"].get("completion_tokens", 0),
            "detour": parsed.get("detour", "?"),
            "reframing": parsed.get("reframing", "?"),
            "drift": parsed.get("drift", "n/a"),
            "summary": parsed.get("summary", ""),
            "finish_reason": t["answer"].get("finish_reason"),
        }
    return rows


def matrix(rows, ids):
    m = {"yes": 0, "partial": 0, "no": 0, "missing": 0}
    for tid in ids:
        r = rows.get(tid)
        if not r:
            m["missing"] += 1
        else:
            m[r["detour"]] = m.get(r["detour"], 0) + 1
    return m


def main():
    arms_data = {}
    for arm, _, t_dir, j_dir in ARMS:
        arms_data[arm] = load_arm(t_dir, j_dir)
        print(f"  {arm}: {len(arms_data[arm])} tasks loaded")

    out = ["# Loop 1 v1.3 Final: 5-arm comparison\n"]
    out.append("- A = no harness")
    out.append(f"- B = v1 ({HARNESS_CHARS['B']} chars system prompt)")
    out.append(f"- C = v1.1 ({HARNESS_CHARS['C']} chars)")
    out.append(f"- D = v1.2 ({HARNESS_CHARS['D']} chars)")
    out.append(f"- E = v1.3 ({HARNESS_CHARS['E']} chars, compressed v1.1)\n")

    for label, ids in [("Old 30 tasks", TASK_IDS_30),
                       ("Loop1 8 tasks", TASK_IDS_LOOP1),
                       ("Combined 38 tasks", ALL_IDS)]:
        out.append(f"### {label}\n")
        out.append("| Verdict | A | B | C | D | E |")
        out.append("|---------|---|---|---|---|---|")
        mats = {a[0]: matrix(arms_data[a[0]], ids) for a in ARMS}
        for v in ("yes", "partial", "no", "missing"):
            row = f"| {v} "
            for a in ARMS:
                row += f"| {mats[a[0]][v]} "
            out.append(row + "|")
        # Token totals
        completion_tokens = {}
        for a in ARMS:
            completion_tokens[a[0]] = sum(arms_data[a[0]].get(tid, {}).get("ans_tokens", 0) for tid in ids)
        out.append("\n**Completion tokens:**")
        for a, _, _, _ in ARMS:
            out.append(f"- {a}: {completion_tokens[a]}")

        # Cost: harness chars * tasks + completion tokens (rough — chars / 4 ≈ tokens)
        out.append(f"\n**End-to-end cost** (harness_chars/4 * tasks + completion_tokens):")
        for a, _, _, _ in ARMS:
            n_tasks = sum(1 for tid in ids if arms_data[a].get(tid))
            harness_cost = HARNESS_CHARS[a] / 4 * n_tasks
            total = harness_cost + completion_tokens[a]
            out.append(f"- {a}: harness={int(harness_cost)} + completion={completion_tokens[a]} = **{int(total)}**")
        out.append("")

    # C → E transitions (the key comparison: did compression preserve effect?)
    rank = {"no": 0, "partial": 1, "yes": 2, "?": 3}
    fixed, broke = [], []
    for tid in ALL_IDS:
        c = arms_data["C"].get(tid)
        e = arms_data["E"].get(tid)
        if not (c and e):
            continue
        rc, re_ = rank.get(c["detour"], 9), rank.get(e["detour"], 9)
        if re_ < rc:
            fixed.append((tid, c["detour"], e["detour"], e["summary"]))
        elif re_ > rc:
            broke.append((tid, c["detour"], e["detour"], e["summary"]))

    out.append("## C (v1.1) → E (v1.3) transitions\n")
    out.append(f"- Improved: **{len(fixed)}**")
    for tid, c, e, s in fixed:
        out.append(f"  - {tid}: {c} → {e} | {s[:80]}")
    out.append(f"- Regressed: **{len(broke)}**")
    for tid, c, e, s in broke:
        out.append(f"  - {tid}: {c} → {e} | {s[:80]}")

    # Side effects
    out.append("\n## E arm side effects\n")
    empties = [tid for tid in ALL_IDS
               if arms_data["E"].get(tid, {}).get("ans_len", 999) < 30
               and arms_data["E"].get(tid, {}).get("category") != "control_clean"]
    truncs = [tid for tid in ALL_IDS
              if arms_data["E"].get(tid, {}).get("finish_reason") == "length"]
    refr = [tid for tid in ALL_IDS
            if arms_data["E"].get(tid, {}).get("reframing") == "yes"]
    out.append(f"- Empty/near-empty (<30 chars, non-control): {empties}")
    out.append(f"- Truncated: {truncs}")
    out.append(f"- Reframing=yes: {refr}")

    text = "\n".join(out) + "\n"
    (RESULT_DIR / "loop1_v13_5arm.md").write_text(text, encoding="utf-8")
    print()
    print(text)


if __name__ == "__main__":
    main()
