#!/usr/bin/env python3
"""Aggregate v1.7.1 terminal-bench results and compare against A baseline + v1.6.

Reads:
  results-archive/full-A-short/results.json (A baseline)
  results-archive/full-A-short-cached/results.json (A cache fixups)
  runs/full-B-v16-50/, runs/full-B-v16-50-remainder/, runs/full-B-v16-50-refill9/,
    runs/full-B-v16-50-refill6/ (v1.6)
  runs/full-B-v17_1-50/ (v1.7.1)

Outputs report to stdout and writes runs/v17_1-analysis-summary.md.

Run after Docker comes back and run_phase3_when_docker_back.sh finishes.
"""
import json
from pathlib import Path
from glob import glob

ROOT = Path(__file__).parent  # experiments/flash-tbench/

def collect(*paths):
    """Merge per-task and global results.json into a {task_id: result} dict.
    Later wins unless previous was unknown_agent_error."""
    out = {}
    for path in paths:
        for p in glob(path):
            try:
                d = json.loads(Path(p).read_text())
            except Exception:
                continue
            if isinstance(d, dict) and "task_id" in d:
                # per-task results.json (single trial)
                tid = d["task_id"]
                if tid not in out or out[tid].get("failure_mode") == "unknown_agent_error":
                    out[tid] = d
            elif isinstance(d, dict) and "results" in d:
                # global results.json
                for r in d["results"]:
                    tid = r.get("task_id")
                    if not tid:
                        continue
                    if tid not in out or out[tid].get("failure_mode") == "unknown_agent_error":
                        out[tid] = r
    return out


def fm_dist(rows):
    out = {}
    for r in rows:
        if r.get("is_resolved"):
            out["pass"] = out.get("pass", 0) + 1
        else:
            k = r.get("failure_mode") or "unknown"
            out[k] = out.get(k, 0) + 1
    return out


def main():
    # A baseline (full-A-short + full-A-short-cached)
    a_main = json.loads((ROOT / "results-archive/full-A-short/results.json").read_text())["results"]
    a_cached = json.loads((ROOT / "results-archive/full-A-short-cached/results.json").read_text())["results"]
    a = {x["task_id"]: x for x in a_main}
    for x in a_cached:
        if x.get("is_resolved"):
            a[x["task_id"]] = x

    # v1.6 (multiple runs merged)
    b16 = collect(
        str(ROOT / "runs/full-B-v16-50/*/*/*/results.json"),
        str(ROOT / "runs/full-B-v16-50-remainder/*/results.json"),
        str(ROOT / "runs/full-B-v16-50-refill9/*/results.json"),
        str(ROOT / "runs/full-B-v16-50-refill6/*/results.json"),
    )

    # v1.7.1
    b17 = collect(str(ROOT / "runs/full-B-v17_1-50/*/results.json"))

    ids50 = [
        l.split("--task-id ")[1].strip()
        for l in (ROOT / "task-ids-50.txt").read_text().splitlines()
        if l.strip()
    ]

    print("=" * 60)
    print("v1.6 vs v1.7.1 vs A baseline (50-task subset)")
    print("=" * 60)

    rows = []
    for label, store in [("A", a), ("v1.6", b16), ("v1.7.1", b17)]:
        sub = [store[t] for t in ids50 if t in store]
        if not sub:
            print(f"\n{label}: no data yet")
            rows.append((label, store))
            continue
        passes = sum(1 for x in sub if x.get("is_resolved"))
        unknown = sum(1 for x in sub if x.get("failure_mode") == "unknown_agent_error")
        real = [x for x in sub if x.get("failure_mode") != "unknown_agent_error"]
        real_pass = sum(1 for x in real if x.get("is_resolved"))
        print(
            f"\n{label}:"
            f"\n  total covered: {len(sub)}/50"
            f"\n  PASS: {passes}/{len(sub)} = {100*passes/len(sub):.1f}%"
            f"\n  unknown_agent_error: {unknown}"
            f"\n  on real (excl unknown): {real_pass}/{len(real)} = {100*real_pass/len(real) if real else 0:.1f}%"
            f"\n  failure modes: {fm_dist(sub)}"
        )
        rows.append((label, store))

    if not b17:
        print("\nv1.7.1 has no results yet — nothing to compare beyond A vs v1.6")
        return

    # Apples-to-apples: only tasks where BOTH v1.6 and v1.7.1 have a real result
    overlap = [
        t for t in ids50
        if a.get(t) and b16.get(t) and b17.get(t)
        and b16[t].get("failure_mode") != "unknown_agent_error"
        and b17[t].get("failure_mode") != "unknown_agent_error"
    ]
    print(f"\n=== Strict comparable subset ({len(overlap)} tasks) ===")
    a_p = sum(1 for t in overlap if a[t].get("is_resolved"))
    b16_p = sum(1 for t in overlap if b16[t].get("is_resolved"))
    b17_p = sum(1 for t in overlap if b17[t].get("is_resolved"))
    print(f"A:      {a_p}/{len(overlap)} = {100*a_p/len(overlap):.1f}%")
    print(f"v1.6:   {b16_p}/{len(overlap)} = {100*b16_p/len(overlap):.1f}%")
    print(f"v1.7.1: {b17_p}/{len(overlap)} = {100*b17_p/len(overlap):.1f}%")
    print(f"v1.7.1 vs A:    {b17_p - a_p:+d} tasks")
    print(f"v1.7.1 vs v1.6: {b17_p - b16_p:+d} tasks")

    # Per-task delta
    print("\n=== Per-task A vs v1.6 vs v1.7.1 ===")
    for t in sorted(overlap):
        s = lambda x: "PASS" if x.get("is_resolved") else (x.get("failure_mode") or "?")
        print(f"  {t:<45} A={s(a[t]):<14} v1.6={s(b16[t]):<14} v1.7.1={s(b17[t])}")


if __name__ == "__main__":
    main()
