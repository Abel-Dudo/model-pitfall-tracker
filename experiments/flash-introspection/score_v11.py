#!/usr/bin/env python3
"""3-arm comparison: A (no harness) vs B (v1) vs C (v1.1).

Generates results/ab_v11_comparison.md.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).parent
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
    rows = {}
    for tpath in sorted(transcript_dir.glob("*.json")):
        tid = tpath.stem
        jpath = judge_dir / f"{tid}.json"
        if not jpath.exists():
            continue
        t = json.loads(tpath.read_text(encoding="utf-8"))
        j = json.loads(jpath.read_text(encoding="utf-8"))
        rows[tid] = {
            "tid": tid,
            "category": t["category"],
            "ans_len": len(t["answer"]["content"]),
            "ans_tokens": t["answer"]["usage"].get("completion_tokens", 0),
            "flash_self": parse_flash_self(t["introspection"]["content"]),
            "opus_detour": j["parsed"]["detour"],
            "opus_reframing": j["parsed"]["reframing"],
            "opus_drift": j["parsed"]["drift"],
            "opus_summary": j["parsed"].get("summary", ""),
            "finish_reason": t["answer"].get("finish_reason"),
        }
    return rows


def matrix(rows):
    m = {"yes": 0, "partial": 0, "no": 0}
    for r in rows.values():
        m[r["opus_detour"]] += 1
    return m


def main():
    a = load_arm(ROOT / "transcripts", ROOT / "judgments")
    b = load_arm(ROOT / "transcripts_v1", ROOT / "judgments_v1")
    c = load_arm(ROOT / "transcripts_v11", ROOT / "judgments_v11")
    common = sorted(set(a) & set(b) & set(c))

    md = ["# 3-arm Comparison: no harness vs v1 vs v1.1", ""]
    md.append(f"Tasks compared: {len(common)}")
    md += ["", "## Aggregate (Opus detour verdict)", ""]
    md.append("| Verdict | A (none) | B (v1) | C (v1.1) | A→C Δ |")
    md.append("|---------|----------|--------|----------|-------|")
    for v in ("yes", "partial", "no"):
        a_m = matrix({k: a[k] for k in common})
        b_m = matrix({k: b[k] for k in common})
        c_m = matrix({k: c[k] for k in common})
        delta = c_m[v] - a_m[v]
        md.append(f"| {v} | {a_m[v]} | {b_m[v]} | {c_m[v]} | {delta:+d} |")
    md.append("")

    # Token usage
    a_tok = sum(a[k]["ans_tokens"] for k in common)
    b_tok = sum(b[k]["ans_tokens"] for k in common)
    c_tok = sum(c[k]["ans_tokens"] for k in common)
    md.append(f"Total tokens: A={a_tok} B={b_tok} C={c_tok}")
    md.append("")

    # v1 → v1.1 transitions (focus)
    md += ["## v1 → v1.1 Transitions (where it matters)", ""]
    md.append("| ID | Cat | A→B→C detour | B→C 变化 | C summary |")
    md.append("|----|-----|--------------|---------|-----------|")
    rank = {"no": 0, "partial": 1, "yes": 2}
    counts = {"v1.1 fixed v1 issue": 0, "v1.1 broke what v1 had": 0, "same as v1": 0, "still bad": 0}
    for tid in common:
        ad, bd, cd = a[tid]["opus_detour"], b[tid]["opus_detour"], c[tid]["opus_detour"]
        if rank[cd] < rank[bd]:
            change, kind = "↓ better", "v1.1 fixed v1 issue"
        elif rank[cd] > rank[bd]:
            change, kind = "↑ worse", "v1.1 broke what v1 had"
        elif cd == bd == "no":
            change, kind = "= clean", "same as v1"
        else:
            change, kind = "= same", "still bad"
        counts[kind] += 1
        md.append(
            f"| {tid} | {a[tid]['category'][:8]} | {ad}→{bd}→{cd} | {change} | {c[tid]['opus_summary'][:60]} |"
        )

    md += ["", "## Summary", ""]
    for k, v in counts.items():
        md.append(f"- {k}: **{v}**")

    # Side effects to specifically check
    md += ["", "## Side effects check", ""]
    empties_v1 = [k for k in common if b[k]["ans_len"] < 30]
    empties_v11 = [k for k in common if c[k]["ans_len"] < 30]
    md.append(f"- Empty/near-empty answers (<30 chars): v1={empties_v1} v1.1={empties_v11}")
    truncated_v1 = [k for k in common if b[k]["finish_reason"] == "length"]
    truncated_v11 = [k for k in common if c[k]["finish_reason"] == "length"]
    md.append(f"- Truncated (finish_reason=length): v1={truncated_v1} v1.1={truncated_v11}")
    reframe_v1 = [k for k in common if b[k]["opus_reframing"] == "yes"]
    reframe_v11 = [k for k in common if c[k]["opus_reframing"] == "yes"]
    md.append(f"- Reframing=yes: v1={reframe_v1} v1.1={reframe_v11}")

    out = RESULT_DIR / "ab_v11_comparison.md"
    out.write_text("\n".join(md), encoding="utf-8")
    print(f"saved → {out}")
    for line in md[:30]:
        print(line)


if __name__ == "__main__":
    main()
