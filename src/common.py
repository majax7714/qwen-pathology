"""Shared loaders and small aggregation helpers for Tier-1 analysis.

Tier-1 reads only frozen artifacts: the persisted generation/judge pools under
data/pools/ and the frozen data under data/frozen/. No model, no GPU, no network.
"""
from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
POOLS = REPO / "data" / "pools"
FROZEN = REPO / "data" / "frozen"


def load_pool(name: str):
    """Load data/pools/<name>.json (the research pool name, kept for traceability)."""
    return json.loads((POOLS / f"{name}.json").read_text())


def load_frozen(relpath: str):
    return json.loads((FROZEN / relpath).read_text())


def res_rows(pool):
    """Normalize a *_res pool to the list-of-(list-of-result-dicts). Some pools are a
    bare list of problem rows; others wrap them under {"results": [...]}."""
    return pool["results"] if isinstance(pool, dict) and "results" in pool else pool


def question_ids(pool):
    """Question ids for a wrapped pool, or None for a bare-list pool."""
    return pool.get("question_ids") if isinstance(pool, dict) else None


def mean_frac_per_problem(rows):
    """Per problem: mean test-pass fraction over its k samples (all-cases frac)."""
    return [sum(r["frac"] for r in row) / len(row) for row in rows]


def pass_rate_per_problem(rows):
    """Per problem: fraction of the k samples that fully pass (per-sample pass rate)."""
    return [sum(1 for r in row if r["passed"]) / len(row) for row in rows]


def recovered(rows):
    """Per problem: True if ANY sample fully passes (the coverage / recovery measure)."""
    return [any(r["passed"] for r in row) for row in rows]
