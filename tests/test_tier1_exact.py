"""CI gate: a full Tier-1 run must reproduce every number in expected/canonical.json.

Deterministic, CPU-only, offline. This is the citable reproducibility guarantee.
"""
import json
from pathlib import Path

import pytest

from analyze import compute_all
from common import REPO
from verify import _dig, _passes

CANON = json.loads((REPO / "expected" / "canonical.json").read_text())
RESULT = compute_all()


@pytest.mark.parametrize("chk", CANON["checks"], ids=lambda c: c["id"])
def test_canonical_number(chk):
    got = _dig(RESULT, chk["path"])
    assert _passes(got, chk["paper"], chk["match"], chk.get("tol")), (
        f"{chk['id']}: computed {got!r} does not match paper {chk['paper']!r} "
        f"(match={chk['match']}, tol={chk.get('tol')})")


def test_all_checks_present():
    # Guard against a silently-truncated acceptance map.
    assert len(CANON["checks"]) >= 40, "canonical.json lost checks"


def test_pool_checksums():
    """Every shipped pool matches its recorded SHA-256 (frozen Tier-1 inputs)."""
    import hashlib
    sums = json.loads((REPO / "expected" / "pool_checksums.json").read_text())
    pools = REPO / "data" / "pools"
    assert sums, "no checksums recorded"
    for name, sha in sums.items():
        p = pools / name
        assert p.exists(), f"missing pool {name}"
        got = hashlib.sha256(p.read_bytes()).hexdigest()
        assert got == sha, f"checksum drift for {name}: {got} != {sha}"
