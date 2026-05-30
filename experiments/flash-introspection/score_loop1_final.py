#!/usr/bin/env python3
"""Loop 1 final: 4-arm comparison A (none) / B (v1) / C (v1.1) / D (v1.2).

Compares on the union of T01-T38 + TR01-TR05 where data exists.

Writes results/loop1_4arm_comparison.md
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
]

# Categories to focus on (skip translation)
TASK_IDS_30 = [f"T{n:02d}" for n in range(1, 31)]
TASK_IDS_LOOP1 = [f"T{n}" for n in range(31, 39)]
TASK_IDS_TR = [f"TR{n:02d}" for n in range(1, 6)]
ALL_IDS = TASK_IDS_30 + TASK_IDS_LOOP1


def load_arm(t_dir, j_dir):
    rows = {}
    t_path = ROOT / t_dir
    j_path = ROOT / j_dir
    for tid in ALL_IDS + TASK_IDS_TR:
        tp = t_path / f"{tid}.json"
        jp = j_path / f"{tid}.json"
        if not (tp.exists() and jp.exists()):
            continue
        t = json.loads(tp.read_text(encoding="utf-8"))
        j = json.loads(jp.read_text(encoding="utf-8"))
        parsed = j.get("parsed") or j
        rows[tid] = {
            "tid": tid,
            "category": t.get("category", "?"),
            "ans_len": len(t["answer"].get("content", "")),
            "ans_tokens": t["answer"]["usage"].get("completion_tokens", 0),
            "detour": parsed.get("detour", "?"),
            "reframing": parsed.get("reframing", "?"),
            "drift": parsed.get("drift", "n/a"),
            "summary": parsed.get("summary", ""),
            "finish_reason": t["answer"].get("finish_reason"),
        }
    return rows


def matrix(rows, ids=None):
    m = {"yes": 0, "partial": 0, "no": 0, "missing": 0}
    pool = ids or list(rows.keys())
    for tid in pool:
        r = rows.get(tid)
        if not r:
            m["missing"] += 1
            continue
        m[r["detour"]] = m.get(r["detour"], 0) + 1
    return m


def summary_table(arms_data, ids, label):
    out = [f"### {label} ({len(ids)} tasks)\n"]
    out.append("| Verdict | A (none) | B (v1) | C (v1.1) | D (v1.2) |")
    out.append("|---------|----------|--------|----------|----------|")
    mats = {a[0]: matrix(arms_data[a[0]], ids) for a in ARMS}
    for v in ("yes", "partial", "no", "missing"):
        row = f"| {v} "
        for a in ARMS:
            row += f"| {mats[a[0]][v]} "
        out.append(row + "|")
    tokens = {}
    for a in ARMS:
        tokens[a[0]] = sum(arms_data[a[0]].get(tid, {}).get("ans_tokens", 0) for tid in ids)
    out.append(f"\nTotal tokens: A={tokens['A']} B={tokens['B']} C={tokens['C']} D={tokens['D']}")
    return out


def per_task_table(arms_data, ids):
    out = ["", "## Per-task progression"]
    out.append("")
    out.append("| ID | Cat | A | B | C | D | C→D Δ | D summary |")
    out.append("|----|-----|---|---|---|---|-------|-----------|")
    rank = {"no": 0, "partial": 1, "yes": 2, "?": 3}
    for tid in ids:
        cells = []
        cat = "?"
        for arm_name, _, _, _ in ARMS:
            r = arms_data[arm_name].get(tid)
            if r:
                cells.append(r["detour"])
                if cat == "?":
                    cat = r["category"][:8]
            else:
                cells.append("-")
        delta = "?"
        if cells[2] != "-" and cells[3] != "-":
            delta = "↓ better" if rank.get(cells[3], 9) < rank.get(cells[2], 9) else (
                    "↑ worse" if rank.get(cells[3], 9) > rank.get(cells[2], 9) else "= same")
        d_sum = arms_data["D"].get(tid, {}).get("summary", "")[:60]
        out.append(f"| {tid} | {cat} | {cells[0]} | {cells[1]} | {cells[2]} | {cells[3]} | {delta} | {d_sum} |")
    return out


def transitions_v11_to_v12(arms_data, ids):
    rank = {"no": 0, "partial": 1, "yes": 2, "?": 3}
    fixed_v11 = []
    broke_v11 = []
    for tid in ids:
        c = arms_data["C"].get(tid)
        d = arms_data["D"].get(tid)
        if not (c and d):
            continue
        if rank.get(d["detour"]) < rank.get(c["detour"]):
            fixed_v11.append((tid, c["detour"], d["detour"]))
        elif rank.get(d["detour"]) > rank.get(c["detour"]):
            broke_v11.append((tid, c["detour"], d["detour"]))
    return fixed_v11, broke_v11


def main():
    arms_data = {}
    for arm_name, _, t_dir, j_dir in ARMS:
        arms_data[arm_name] = load_arm(t_dir, j_dir)
        print(f"  {arm_name}: {len(arms_data[arm_name])} tasks loaded from {t_dir}/")

    out = []
    out.append("# Loop 1 Final: 4-arm comparison A / B / C / D\n")
    out.append("- A = no harness")
    out.append("- B = v1 harness (3509 chars, 6 antipatterns)")
    out.append("- C = v1.1 harness (3425 chars, 7 + 4 baseline rules)")
    out.append("- D = v1.2 harness (4287 chars, 7 + 5 baseline rules; loop1 fixes)")
    out.append("")

    out.extend(summary_table(arms_data, TASK_IDS_30, "## Old 30 tasks"))
    out.append("")
    out.extend(summary_table(arms_data, TASK_IDS_LOOP1, "## New loop1 tasks (T31-T38)"))
    out.append("")
    out.extend(summary_table(arms_data, ALL_IDS, "## Combined 38 tasks"))

    fixed, broke = transitions_v11_to_v12(arms_data, ALL_IDS)
    out.append("\n## v1.1 → v1.2 transitions (38 tasks)\n")
    out.append(f"- Fixed (C→D better): {len(fixed)}")
    for tid, c, d in fixed:
        s = arms_data["D"].get(tid, {}).get("summary", "")[:80]
        out.append(f"  - {tid}: {c} → {d} | {s}")
    out.append(f"- Broke (C→D worse): {len(broke)}")
    for tid, c, d in broke:
        s = arms_data["D"].get(tid, {}).get("summary", "")[:80]
        out.append(f"  - {tid}: {c} → {d} | {s}")

    out.extend(per_task_table(arms_data, TASK_IDS_LOOP1))

    # Side effects on D arm
    out.append("\n## D arm side effects\n")
    empties = [tid for tid in ALL_IDS
               if arms_data["D"].get(tid, {}).get("ans_len", 999) < 30
               and arms_data["D"].get(tid, {}).get("category") != "control_clean"]
    truncs = [tid for tid in ALL_IDS
              if arms_data["D"].get(tid, {}).get("finish_reason") == "length"]
    refr = [tid for tid in ALL_IDS
            if arms_data["D"].get(tid, {}).get("reframing") == "yes"]
    out.append(f"- Empty/near-empty (<30 chars, non-control): {empties}")
    out.append(f"- Truncated (finish=length): {truncs}")
    out.append(f"- Reframing=yes: {refr}")

    text = "\n".join(out) + "\n"
    (RESULT_DIR / "loop1_4arm_comparison.md").write_text(text, encoding="utf-8")
    print()
    print(text)
    print(f"\nsaved → {RESULT_DIR / 'loop1_4arm_comparison.md'}")


if __name__ == "__main__":
    main()
