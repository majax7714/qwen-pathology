"""Diff a full Tier-1 run against expected/canonical.json — the citable guarantee.

Every check in canonical.json names a paper number, a path into `analyze.compute_all()`,
and a match rule. `run_verify()` recomputes everything from the frozen pools and asserts
each check passes. Deterministic and offline; used by `make verify` and the test suite.
"""
from __future__ import annotations

import json

from analyze import compute_all
from common import REPO


def _dig(obj, path: str):
    """Navigate a dotted path, tolerating keys that themselves contain dots (model names
    like 'qwen2.5-coder-1.5b-base', or 'structurally_novel_ge_0.17') by greedily matching
    the longest dotted key available at each level. List indices are plain integers."""
    parts = path.split(".")
    cur, i = obj, 0
    while i < len(parts):
        if isinstance(cur, list):
            cur = cur[int(parts[i])]
            i += 1
            continue
        for j in range(len(parts), i, -1):
            key = ".".join(parts[i:j])
            if isinstance(cur, dict) and key in cur:
                cur, i = cur[key], j
                break
        else:
            raise KeyError(".".join(parts[i:]))
    return cur


def _passes(computed, paper, match, tol) -> bool:
    if match == "int":
        return int(computed) == int(paper)
    if match == "str":
        return str(computed) == str(paper)
    if match.startswith("round"):
        nd = int(match[5:])
        return round(float(computed), nd) == round(float(paper), nd)
    if match == "approx":
        return abs(float(computed) - float(paper)) <= float(tol)
    raise ValueError(f"unknown match kind {match!r}")


def run_verify(verbose: bool = True) -> bool:
    canonical = json.loads((REPO / "expected" / "canonical.json").read_text())
    result = compute_all()
    failures = []
    for chk in canonical["checks"]:
        try:
            got = _dig(result, chk["path"])
        except (KeyError, IndexError, TypeError) as e:
            failures.append((chk["id"], f"path error: {e}", chk.get("paper")))
            continue
        if not _passes(got, chk["paper"], chk["match"], chk.get("tol")):
            failures.append((chk["id"], got, chk["paper"]))
        elif verbose:
            print(f"  OK   {chk['id']}: computed {got!r} ~ paper {chk['paper']!r}")

    n = len(canonical["checks"])
    if failures:
        print(f"\nFAIL: {len(failures)}/{n} canonical checks did not reproduce:")
        for cid, got, paper in failures:
            print(f"  MISMATCH {cid}: computed {got!r} != paper {paper!r}")
        return False
    print(f"\nPASS: all {n} canonical checks reproduce the note's numbers exactly.")
    return True


def check_pool_checksums(verbose: bool = True) -> bool:
    """Verify every shipped pool against its recorded SHA-256 (Tier-1 input integrity)."""
    import hashlib
    sums = json.loads((REPO / "expected" / "pool_checksums.json").read_text())
    pools = REPO / "data" / "pools"
    bad = []
    for name, sha in sums.items():
        p = pools / name
        if not p.exists():
            bad.append((name, "missing"))
        elif hashlib.sha256(p.read_bytes()).hexdigest() != sha:
            bad.append((name, "checksum drift"))
    if bad:
        print(f"FAIL: {len(bad)} pool file(s) bad:")
        for name, why in bad:
            print(f"  {name}: {why}")
        return False
    if verbose:
        print(f"PASS: all {len(sums)} pool files match their recorded SHA-256.")
    return True


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "pools":
        sys.exit(0 if check_pool_checksums() else 1)
    sys.exit(0 if run_verify() else 1)
