"""The exact significance tests behind each printed p-value.

Both tests are DETERMINISTIC (the MC Wilcoxon is seeded), so Tier-1 reproduces every
p-value in the note bit-for-bit from the frozen judge outputs. Verbatim ports of:

  mcnemar_one_sided     <- scripts/modal_h1.py :: _mcnemar_one_sided
  mc_wilcoxon_one_sided <- scripts/modal_h1.py :: _wilcoxon_mc_one_sided

Which test backs which number (see README claims->targets map):
  * paired exact McNemar, one-sided  -> every recovery contrast:
        §4.4 Qwen HINT vs B1  (p = 4.9e-4)
        §4.5 DeepSeek HINT vs B1 (p = 0.0039), TRACE/SELFHINT contrasts, cross-arm
        §4.5 Qwen production gap HINT vs SELFHINT (p = 0.0032), SELFHINT vs B1 (p = 0.5)
  * one-sided MC sign-flip Wilcoxon (trials=20000, seed=17) -> every frac/pass contrast:
        §4.1 SINK vs copy (p ~ 5e-5), DeepSeek climb vs iid (p ~ 0.003)
        §4.2 Qwen hint harm (p ~ 0.007), DeepSeek hint lift (p = 0.019)
"""
from __future__ import annotations

import random
from math import comb

WILCOXON_TRIALS = 20000
WILCOXON_SEED = 17


def mcnemar_one_sided(b: int, c: int) -> float:
    """One-sided exact McNemar on discordant pairs.

    b = cases where the treatment arm covers and the base does not (the hoped-for wins);
    c = the reverse. Under H0 each discordant pair is a fair coin, so the one-sided p is
    the upper-tail binomial P(X >= b) with X ~ Binom(b + c, 1/2).
    """
    m = b + c
    if m == 0:
        return 1.0
    return sum(comb(m, k) for k in range(b, m + 1)) / 2 ** m


def mc_wilcoxon_one_sided(diffs, trials: int = WILCOXON_TRIALS, seed: int = WILCOXON_SEED) -> float:
    """P(mean signed diff >= observed) under the sign-flip null (paired permutation).

    Returns (hits + 1) / (trials + 1). To test the OTHER tail (treatment below reference),
    pass the negated diffs, exactly as the research code does for the SINK/harm p-values
    (e.g. p_sink = mc_wilcoxon_one_sided([-d for d in diffs])).
    """
    diffs = list(diffs)
    rng = random.Random(seed)
    obs = sum(diffs) / len(diffs)
    hits = 0
    for _ in range(trials):
        s = sum(d if rng.random() < 0.5 else -d for d in diffs) / len(diffs)
        if s >= obs:
            hits += 1
    return (hits + 1) / (trials + 1)


def mcnemar_bc(covered_treatment, covered_base, universe=None):
    """Discordant counts (b, c) for a paired coverage contrast over a problem universe.

    `covered_*` are dict[qid -> bool] (or aligned lists). b = treatment-only recoveries,
    c = base-only. `universe` restricts the paired set (e.g. the TRACE arm's smaller set).
    """
    if isinstance(covered_treatment, dict):
        if universe is None:
            universe = sorted(set(covered_treatment) & set(covered_base))
        b = sum(1 for q in universe if covered_treatment.get(q) and not covered_base.get(q))
        c = sum(1 for q in universe if covered_base.get(q) and not covered_treatment.get(q))
    else:
        b = sum(1 for t, base in zip(covered_treatment, covered_base) if t and not base)
        c = sum(1 for t, base in zip(covered_treatment, covered_base) if base and not t)
    return b, c
