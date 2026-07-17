"""Fetch LiveCodeBench (pinned) — the benchmark is fetched, never vendored (§3.5).

Tier-1 VERIFY does NOT need this — it aggregates frozen judge outputs. This fetch is for
Tier-2 REGENERATE and for `make rejudge` (re-executing frozen candidate code against fresh
tests). It pins the dataset to configs/benchmark.yaml, restricts to the released
question-id lists (data/benchmark/problem_ids.json), and FAILS LOUDLY if any fetched
problem's judged stdin test-case count differs from what the pools were judged against
(data/benchmark/expected_ntests.json) — an upstream-drift guard, per §3.5.

Usage:
    python data/benchmark/fetch_lcb.py            # verify drift guard against all released ids
    python data/benchmark/fetch_lcb.py --dump out.json   # also dump the fetched problems

Requires the `regen` extra (datasets==5.0.0). Network access needed on first fetch;
afterwards the HF datasets cache serves it offline.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def stdin_cases(problem, cap_private=12):
    """Mirror of src/judge/lcb_judge.stdin_cases (kept standalone so fetch has no src dep)."""
    try:
        cases = (json.loads(problem["public_test_cases"])
                 + json.loads(problem["private_test_cases"]))
    except Exception:
        cases = json.loads(problem["public_test_cases"])
    return [c for c in cases if c.get("testtype") == "stdin"][:3 + cap_private]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump", type=str, default=None, help="write fetched problems to this path")
    args = ap.parse_args()

    bm = yaml.safe_load((REPO / "configs" / "benchmark.yaml").read_text())["livecodebench"]
    ids_blob = json.loads((HERE / "problem_ids.json").read_text())["ids"]
    expected = json.loads((HERE / "expected_ntests.json").read_text())["n_tests"]
    wanted = set().union(*[set(v) for v in ids_blob.values()])

    from datasets import load_dataset
    print(f"fetching {bm['repo_id']} split={bm['split']} revision={bm['revision']} "
          f"(release {bm.get('release_tag_in_logs')})")
    ds = load_dataset(bm["repo_id"], split=bm["split"], revision=bm.get("revision"))
    by_id = {ds[i]["question_id"]: ds[i] for i in range(len(ds))}

    missing = sorted(wanted - set(by_id))
    if missing:
        sys.exit(f"DRIFT: {len(missing)} released problem ids not found upstream: {missing[:10]} ...")

    drift, fetched = [], {}
    for qid in sorted(wanted):
        cases = stdin_cases(by_id[qid], bm["judge"]["cap_private_tests"])
        fetched[qid] = by_id[qid]
        if qid in expected and len(cases) != expected[qid]:
            drift.append((qid, len(cases), expected[qid]))
    if drift:
        print("DRIFT: fetched test-case counts differ from the judged pools:")
        for qid, got, exp in drift[:20]:
            print(f"  {qid}: fetched {got} stdin cases, pools judged {exp}")
        sys.exit(f"{len(drift)} problems drifted — refusing to judge against changed tests.")

    print(f"OK: {len(wanted)} released problems present; test-case counts match the frozen "
          "pools for all with a recorded count.")
    if args.dump:
        Path(args.dump).write_text(json.dumps(
            {q: {k: fetched[q][k] for k in fetched[q]} for q in fetched}))
        print(f"dumped {len(fetched)} problems to {args.dump}")


if __name__ == "__main__":
    main()
