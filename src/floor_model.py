"""Two-component false-zero floor model (W0c).

Reproduces the paper's floor predictions from the k=50 screen pools:
    Qwen medium stratum  -> E[fresh B1-50 recoveries] = 2.01  (observed 2, twice)
    DeepSeek medium stratum -> 0.00 (mixture), pure-Beta upper bound 0.35 (observed 1, in band)
"3-for-3": (2.01->2, 2.01->2, 0.00->1-in-band).

The stratum label is pass@50 = 0. Some of those problems are genuinely unreachable; others
have a tiny true per-sample rate and survived 50 draws by luck (a "false zero": p=0.01
survives 50 draws ~60% of the time). We model the per-problem solve counts x/50 as a
mixture  pi0 * delta(p=0) + (1-pi0) * BetaBinomial(50; a, b), fit by ML on a deterministic
coarse-to-fine grid (no randomness -> exact reproduction), and compute the expected number
of recoveries a fresh i.i.d. batch of 50 would produce from the zero stratum. The pure-Beta
fit (pi0 = 0) is reported as the upper bound on the false-zero rate. All recovery contrasts
in the note are paired against a matched-compute B1 control, never against zero — the floor
is the calibration for that control.

Verbatim port of scripts/w0_recomputes.py :: _fit_mixture / w0c.
"""
from __future__ import annotations

import math
from collections import defaultdict


def _log_beta(a: float, b: float) -> float:
    return math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)


def _bb_logpmf_table(n: int, a: float, b: float):
    """log BetaBinomial(x; n, a, b) for x = 0..n."""
    lb = _log_beta(a, b)
    return [math.lgamma(n + 1) - math.lgamma(x + 1) - math.lgamma(n - x + 1)
            + _log_beta(x + a, n - x + b) - lb for x in range(n + 1)]


def fit_mixture(counts, n: int, with_point_mass: bool = True) -> dict:
    """ML fit of pi0*delta(p=0) + (1-pi0)*BetaBinomial over a fixed coarse-to-fine grid."""
    hist = defaultdict(int)
    for x in counts:
        hist[x] += 1

    def profile_ll(a, b):
        tab = _bb_logpmf_table(n, a, b)
        best = (-1e18, 0.0)
        pis = [i / 200 for i in range(199)] if with_point_mass else [0.0]
        for pi0 in pis:
            ll = 0.0
            for x, c in hist.items():
                if x == 0:
                    ll += c * math.log(pi0 + (1 - pi0) * math.exp(tab[0]))
                else:
                    ll += c * (math.log(1 - pi0) + tab[x])
            if ll > best[0]:
                best = (ll, pi0)
        return best

    grid = [math.exp(math.log(0.01) + i * (math.log(200) - math.log(0.01)) / 29)
            for i in range(30)]
    best = (-1e18, None)
    for a in grid:
        for b in grid:
            ll, pi0 = profile_ll(a, b)
            if ll > best[0]:
                best = (ll, (a, b, pi0))
    a0, b0, _ = best[1]
    fine_a = [a0 * math.exp(d / 10) for d in range(-10, 11)]
    fine_b = [b0 * math.exp(d / 10) for d in range(-10, 11)]
    for a in fine_a:
        for b in fine_b:
            ll, pi0 = profile_ll(a, b)
            if ll > best[0]:
                best = (ll, (a, b, pi0))
    ll, (a, b, pi0) = best
    return {"loglik": ll, "alpha": a, "beta": b, "pi0": pi0}


def floor_prediction(counts, k: int = 50) -> dict:
    """Full W0c floor characterization from per-problem solve counts (x/k).

    Returns stratum size and, for both the mixture fit and the pure-Beta upper bound:
    P(reachable | observed 0/k), per-problem fresh-k recovery probability, and the
    expected number of B1-k recoveries across the zero stratum.
    """
    counts = list(counts)
    n_zero = sum(1 for x in counts if x == 0)
    out = {"n_problems": len(counts), "stratum_size_pass_at_k_eq_0": n_zero,
           "n_at_1_of_k": sum(1 for x in counts if x == 1),
           "n_at_2_of_k": sum(1 for x in counts if x == 2),
           "fits": {}}
    for tag, wpm in (("mixture", True), ("pure_beta_upper_bound", False)):
        f = fit_mixture(counts, k, with_point_mass=wpm)
        a, b, pi0 = f["alpha"], f["beta"], f["pi0"]
        bb0 = math.exp(_log_beta(a, b + k) - _log_beta(a, b))          # P(x=0 | reachable)
        p_reach = (1 - pi0) * bb0 / (pi0 + (1 - pi0) * bb0)
        rec_if_reach = 1.0 - math.exp(_log_beta(a, b + 2 * k) - _log_beta(a, b + k))
        per_prob = p_reach * rec_if_reach
        out["fits"][tag] = {
            **f,
            "P_reachable_given_zero": p_reach,
            "fresh_k_recovery_prob_per_zero_problem": per_prob,
            "expected_B1_recoveries_in_stratum": per_prob * n_zero,
        }
    return out
