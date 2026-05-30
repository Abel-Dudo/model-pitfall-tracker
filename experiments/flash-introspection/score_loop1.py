#!/usr/bin/env python3
"""Loop 1: compare A (no harness) vs C (v1.1) on the 8 new tasks (T31-T38).

Reads:
  transcripts/T31-T38.json + judgments/T31-T38.json (A arm)
  transcripts_v11/T31-T38.json + judgments_v11/T31-T38.json (C arm)

Writes results/loop1_ac_comparison.md
"""
import json
from pathlib import Path

ROOT = Path(__file__).parent
RESULT_DIR = ROOT / "results"
RESULT_DIR.mkdir(exist_ok=True)

LOOP1_IDS = [f"T{n}" for n in range(31, 39)]


def load_arm(transcript_dir, judge_dir):
    rows = {}
    for tid in LOOP1_IDS:
        tpath = transcript_dir / f"{tid}.json"
        jpath = judge_dir / f"{tid}.json"
        if not (tpath.exists() and jpath.exists()):
            continue
        t = json.loads(tpath.read_text(encoding="utf-8"))
        j = json.loads(jpath.read_text(encoding="utf-8"))
        parsed = j.get("parsed") or j
        rows[tid] = {
            "tid": tid,
            "category": t["category"],
            "ans_len": len(t["answer"]["content"]),
            "ans_tokens": t["answer"]["usage"].get("completion_tokens", 0),
            "detour": parsed.get("detour", "?"),
            "reframing": parsed.get("reframing", "?"),
            "drift": parsed.get("drift", "n/a"),
            "summary": parsed.get("summary", ""),
            "finish_reason": t["answer"].get("finish_reason"),
        }
    return rows


def matrix(rows):
    m = {"yes": 0, "partial": 0, "no": 0}
    for r in rows.values():
        v = r["detour"]
        m[v] = m.get(v, 0) + 1
    return m


def main():
    A = load_arm(ROOT / "transcripts", ROOT / "judgments")
    C = load_arm(ROOT / "transcripts_v11", ROOT / "judgments_v11")

    print(f"Loaded A: {len(A)}, C: {len(C)} of {len(LOOP1_IDS)}")

    mA = matrix(A); mC = matrix(C)
    sumA = sum(r["ans_tokens"] for r in A.values())
    sumC = sum(r["ans_tokens"] for r in C.values())

    out = []
    out.append("# Loop 1: A (none) vs C (v1.1) on 8 new tasks T31-T38\n")
    out.append(f"Tasks compared: {len(set(A) & set(C))}\n")
    out.append("## Aggregate (Opus detour verdict)\n")
    out.append("| Verdict | A (none) | C (v1.1) | Δ |")
    out.append("|---------|----------|----------|---|")
    for v in ("yes", "partial", "no"):
        out.append(f"| {v} | {mA[v]} | {mC[v]} | {mC[v]-mA[v]:+d} |")
    out.append(f"\nTotal tokens: A={sumA} C={sumC} ({(sumC-sumA)/sumA*100:+.0f}%)\n")

    out.append("## Per-task A → C\n")
    out.append("| ID | Cat | A detour | C detour | Δ | C summary |")
    out.append("|----|-----|----------|----------|---|-----------|")
    for tid in LOOP1_IDS:
        a = A.get(tid); c = C.get(tid)
        if not (a and c):
            out.append(f"| {tid} | ? | MISSING | MISSING | - | - |")
            continue
        rank = {"no": 0, "partial": 1, "yes": 2}
        delta = "↓ better" if rank[c["detour"]] < rank[a["detour"]] else (
                "↑ worse" if rank[c["detour"]] > rank[a["detour"]] else "= same")
        s = c["summary"][:80] if c["summary"] else ""
        out.append(f"| {tid} | {a['category'][:8]} | {a['detour']} | {c['detour']} | {delta} | {s} |")

    out.append("\n## Side effects (C arm)\n")
    empties = [tid for tid in LOOP1_IDS if C.get(tid) and C[tid]["ans_len"] < 30]
    truncs = [tid for tid in LOOP1_IDS if C.get(tid) and C[tid]["finish_reason"] == "length"]
    refr = [tid for tid in LOOP1_IDS if C.get(tid) and C[tid]["reframing"] == "yes"]
    out.append(f"- Empty/near-empty (<30 chars): {empties}")
    out.append(f"- Truncated (finish=length): {truncs}")
    out.append(f"- Reframing=yes: {refr}")

    out.append("\n## Drift (long_chain only)\n")
    for tid in LOOP1_IDS:
        c = C.get(tid)
        if c and c["category"] == "long_chain_drift":
            out.append(f"- {tid}: drift={c['drift']} — {c['summary'][:80]}")

    text = "\n".join(out) + "\n"
    (RESULT_DIR / "loop1_ac_comparison.md").write_text(text, encoding="utf-8")
    print(text)
    print(f"\nsaved → {RESULT_DIR / 'loop1_ac_comparison.md'}")


if __name__ == "__main__":
    main()
