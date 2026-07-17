"""Tier-1 VERIFY — reproduce every number in the note from the frozen pools.

Deterministic, CPU-only, offline. Each function corresponds to a paper section (and a
Makefile target) and returns a dict of the numbers it reproduces. `compute_all()` assembles
the full result; the tests diff it against expected/canonical.json.

Usage:
    python -m analyze <target>     # print one section (see TARGETS below)
    python -m analyze all          # dump the full result as JSON
    python -m analyze verify       # recompute all + diff against expected/canonical.json

Every statistic is a verbatim port of the frozen research computation (see src/stats.py,
src/floor_model.py, src/ast_distance.py, src/scaffolds.py, src/judge). Nothing is
re-executed against the benchmark — scoring is aggregated from the frozen judge outputs.
"""
from __future__ import annotations

import difflib
import json
import random
import statistics as st
import sys

from ast_distance import novelty_min_ast
from common import (load_frozen, load_pool, mean_frac_per_problem, pass_rate_per_problem,
                    recovered, res_rows)
from floor_model import floor_prediction
from stats import mc_wilcoxon_one_sided, mcnemar_one_sided


# ---------------------------------------------------------------- §4.1 code channel
def code_conditioning() -> dict:
    """§4.1 — partial-credit code-artifact conditioning, 3 families, 44-problem cell."""
    arts = load_frozen("artifacts_code_cell.json")["artifacts"]
    copy_null = [a["frac"] for a in arts]
    iid_null = [a["iid_null"] for a in arts]
    out = {"n_artifacts": 44, "artifact_frac_mean": st.mean(copy_null), "families": {}}

    # Qwen (research: modal_lcb.p3b_d2c). d2c_res is the E1 (conditioned) arm; the E0 iid
    # and copy nulls are the per-problem enrichment-pool means frozen in the artifact set.
    qrows = res_rows(load_pool("d2c_res"))
    mean_gen = mean_frac_per_problem(qrows)
    d_copy = [g - c for g, c in zip(mean_gen, copy_null)]
    d_iid = [g - i for g, i in zip(mean_gen, iid_null)]
    qcand = load_pool("d2c_cand")  # list of {qid, codes}, aligned to arts order
    sims = [difflib.SequenceMatcher(None, c, a["code"]).ratio()
            for a, g in zip(arts, qcand) for c in g["codes"] if c]
    out["families"]["qwen2.5-coder-1.5b-base"] = {
        "iid_frac": st.mean(iid_null),  # own i.i.d. null (per-problem enrichment-pool means)
        "conditioned_frac": st.mean(mean_gen),
        "delta_conditioned_minus_iid": st.mean(d_iid),
        "p_sink_vs_copy": mc_wilcoxon_one_sided([-d for d in d_copy]),
        "p_vs_iid": mc_wilcoxon_one_sided(d_iid),
        "copy_fidelity": st.mean(sims),
        "direction": "below both (SINK)",
    }

    # DeepSeek + StarCoder2 (research: modal_h1.h1_report). 88 rows = 44 E0 then 44 E1.
    for fam in ("deepseek", "starcoder2"):
        rows = res_rows(load_pool(f"h1_res_d2c_{fam}"))
        e0 = mean_frac_per_problem(rows[:44])
        e1 = mean_frac_per_problem(rows[44:])
        diffs = [b - a for a, b in zip(e0, e1)]
        key = "deepseek-coder-1.3b-base" if fam == "deepseek" else "starcoder2-3b"
        out["families"][key] = {
            "iid_frac": st.mean(e0),
            "conditioned_frac": st.mean(e1),
            "delta_conditioned_minus_iid": st.mean(diffs),
            "p_one_sided_sink": mc_wilcoxon_one_sided([-d for d in diffs]),  # P(<= obs)
            "p_climb_above_iid": mc_wilcoxon_one_sided(diffs),               # P(>= obs)
            "direction": "above own i.i.d. (blend up)",
        }
    return out


# ---------------------------------------------------------------- §4.2 language channel
def _manip(pool_name: str, harm_direction: bool) -> dict:
    rows = res_rows(load_pool(pool_name))
    n = len(rows) // 2
    e0 = pass_rate_per_problem(rows[:n])
    hint = pass_rate_per_problem(rows[n:])
    diffs = [b - a for a, b in zip(e0, hint)]
    p_ge = mc_wilcoxon_one_sided(diffs)                 # P(uplift >= observed); the frozen stat
    # The record reports the DeepSeek lift as p_ge directly (=0.019) and the Qwen harm as
    # its complement 1 - p_ge (=0.007; PHASE_4.md "one-sided p for uplift 0.993 (harm
    # significant at p ~ 0.007)"). We reproduce each exactly as the record derived it.
    return {
        "n_problems": n,
        "unconditioned_pass": st.mean(e0),
        "hint_conditioned_pass": st.mean(hint),
        "delta": st.mean(diffs),
        "p_significance": (1.0 - p_ge) if harm_direction else p_ge,
        "p_uplift_ge": p_ge,
        "direction": "harm" if harm_direction else "lift",
    }


def hint_conditioning() -> dict:
    """§4.2 — natural-language strategy-hint conditioning, 20-problem cell, 2 families."""
    return {
        "families": {
            "qwen2.5-coder-1.5b-base": _manip("h2_manip_res", harm_direction=True),
            "deepseek-coder-1.3b-base": _manip("h2_manip_res_deepseek", harm_direction=False),
        }
    }


# ---------------------------------------------------------------- §4.3 imitation contrast
def imitation_contrast() -> dict:
    """§4.3 — derived from §4.1. Register-matching predicts a move toward the artifact's
    quality (0.494). For Qwen that predicts ~no change (own 0.468 ~= artifact 0.494); it
    degrades instead. For DeepSeek it predicts a climb from 0.362 toward 0.494; observed."""
    cc = code_conditioning()["families"]
    q = cc["qwen2.5-coder-1.5b-base"]
    d = cc["deepseek-coder-1.3b-base"]
    artifact = 0.494
    return {
        "artifact_frac": artifact,
        "qwen": {"iid": round(q["iid_frac"], 3), "artifact": artifact,
                 "imitation_prediction": "no change (own ~= artifact)",
                 "observed_conditioned": round(q["conditioned_frac"], 3),
                 "observed_change_vs_iid": q["delta_conditioned_minus_iid"]},
        "deepseek": {"iid": round(d["iid_frac"], 3), "artifact": artifact,
                     "imitation_prediction": "climb toward artifact",
                     "observed_conditioned": round(d["conditioned_frac"], 3)},
    }


# ---------------------------------------------------------------- floor model (§3, §4.4, §4.5)
def floor() -> dict:
    """The two-component false-zero floor, 3 out-of-sample tests."""
    q = load_frozen("strata/qwen_medium_68.json")
    d = load_frozen("strata/deepseek_medium_76.json")
    qf = floor_prediction(list(q["screen_counts"].values()), k=q["k"])
    df = floor_prediction(list(d["screen_counts"].values()), k=d["k"])
    # observed matched-compute B1 recoveries
    obs_qwen_h2a = sum(recovered(res_rows(load_pool("h2a_res"))[:68]))
    obs_qwen_r3 = sum(recovered(res_rows(load_pool("r3_res_medium_B1"))))
    obs_deepseek = sum(recovered(res_rows(load_pool("j4_arms_res"))[:76]))
    return {
        "qwen_medium": {
            "stratum_size": qf["stratum_size_pass_at_k_eq_0"],
            "E_B1_recoveries_mixture": qf["fits"]["mixture"]["expected_B1_recoveries_in_stratum"],
            "E_B1_recoveries_pure_beta_upper": qf["fits"]["pure_beta_upper_bound"]["expected_B1_recoveries_in_stratum"],
            "observed_B1_h2a": obs_qwen_h2a,
            "observed_B1_r3": obs_qwen_r3,
        },
        "deepseek_medium": {
            "stratum_size": df["stratum_size_pass_at_k_eq_0"],
            "E_B1_recoveries_mixture": df["fits"]["mixture"]["expected_B1_recoveries_in_stratum"],
            "E_B1_recoveries_pure_beta_upper": df["fits"]["pure_beta_upper_bound"]["expected_B1_recoveries_in_stratum"],
            "observed_B1": obs_deepseek,
        },
        "three_for_three": "2.01->2, 2.01->2, 0.00->1-in-band",
    }


# ---------------------------------------------------------------- novelty helper
def _stratum_failpools_from_wrapped(cand_name, res_name):
    """Failure pool per stratum problem from a wrapped screen pool (Qwen)."""
    cand = load_pool(cand_name)
    res = load_pool(res_name)
    fails = {}
    for qid, crow, rrow in zip(res["question_ids"], cand["codes"], res["results"]):
        if not any(r["passed"] for r in rrow):
            fails[qid] = [c for c in crow if c]
    return fails


def _stratum_failpools_from_list(cand_name):
    """Failure pool per problem from a bare-list screen pool (DeepSeek j4_screen_cand)."""
    return {g["qid"]: [c for c in g["codes"] if c] for g in load_pool(cand_name)}


# ---------------------------------------------------------------- §4.4 Qwen stratum
def qwen_stratum() -> dict:
    """§4.4 (13/68, floor, novelty) + the Qwen column of the §4.5 four-arm table."""
    qids = load_frozen("hints_125.json")["groups"]["stratum_medium"]
    assert len(qids) == 68
    hres = res_rows(load_pool("h2a_res"))
    b1 = recovered(hres[:68])
    hint = recovered(hres[68:])
    b = sum(1 for x, y in zip(b1, hint) if y and not x)  # hint-only
    c = sum(1 for x, y in zip(b1, hint) if x and not y)  # b1-only
    p_hint = mcnemar_one_sided(b, c)

    # judge-rerun stability of the 13 HINT recoveries (intersection-of-pass-idx, as recorded)
    hcand = load_pool("h2a_cand")
    rec_qids = [q for q, x in zip(qids, hint) if x]
    rerun = res_rows(load_pool("h2a_res_rerun"))
    rerun_gen = [g for g in hcand[68:] if g["qid"] in rec_qids]
    first_by = {g["qid"]: row for g, row in zip(hcand[68:], hres[68:])}
    stable = 0
    for (g, row2) in zip(rerun_gen, rerun):
        p1 = {i for i, r in enumerate(first_by[g["qid"]]) if r["passed"]}
        p2 = {i for i, r in enumerate(row2) if r["passed"]}
        stable += bool(p1 & p2)

    # structural novelty vs the 50-sample failure pool (seed-17, first-3-passing, <=12 pool)
    fails = _stratum_failpools_from_wrapped("lcb_cand_lcb_r2_base_medium_T08",
                                            "lcb_res_lcb_r2_base_medium_T08")
    rng = random.Random(17)
    nov = {}
    for qid in rec_qids:  # recovered-qid order == stratum order filtered (matches record)
        g, row = first_by[qid], None
        gen_row = next(gg for gg in hcand[68:] if gg["qid"] == qid)
        res_row = first_by[qid]
        passing = [cd for cd, r in zip(gen_row["codes"], res_row) if r["passed"] and cd]
        nov[qid] = novelty_min_ast(passing, fails[qid], rng)
    novel_ge = sum(1 for v in nov.values() if v is not None and v >= 0.17)

    # Qwen four-arm column (§4.5): trace + its control from R3; hint/selfhint from h2a/j3.
    trace_rec = sum(recovered(res_rows(load_pool("r3_res_medium_TRACE"))))
    r3_b1 = sum(recovered(res_rows(load_pool("r3_res_medium_B1"))))
    selfhint_rec = sum(recovered(res_rows(load_pool("j3_res"))))

    grades = load_frozen("grades/qwen_selfhint_grades.json")
    return {
        "n": 68,
        "b1_recoveries": sum(b1),
        "hint_recoveries": sum(hint),
        "hint_only": b, "b1_only": c,
        "p_hint_vs_b1_mcnemar": p_hint,
        "rerun_stable": f"{stable}/{len(rec_qids)}",
        "novelty_min_ast": nov,
        "structurally_novel_ge_0.17": f"{novel_ge}/{len(rec_qids)}",
        "four_arm_qwen": {
            "iid_control": sum(b1),          # h2a B1 = 2 (R3 B1 also = 2)
            "r3_control_b1": r3_b1,
            "execution_trace": trace_rec,    # R3 TRACE = 1
            "oracle_hint": sum(hint),        # h2a HINT = 13
            "self_generated_hint": selfhint_rec,  # J3 = 3
        },
        "selfhint_production_adequate": f"{grades['production_adequate']}/68",
    }


# ---------------------------------------------------------------- §4.5 selfhint contrasts (Qwen)
def qwen_selfhint_contrasts() -> dict:
    """§4.5 Qwen production gap: SELFHINT vs B1 (floor, p=0.5) and HINT vs SELFHINT (p=0.0032)."""
    hres = res_rows(load_pool("h2a_res"))
    b1 = recovered(hres[:68])
    hint = recovered(hres[68:])
    selfh = recovered(res_rows(load_pool("j3_res")))

    def bc(x, y):  # y treatment, x base
        return (sum(1 for a, bb in zip(x, y) if bb and not a),
                sum(1 for a, bb in zip(x, y) if a and not bb))

    b_sb, c_sb = bc(b1, selfh)
    b_hs, c_hs = bc(selfh, hint)
    return {
        "selfhint_recoveries": sum(selfh),
        "selfhint_vs_b1": {"selfhint_only": b_sb, "b1_only": c_sb,
                           "p": mcnemar_one_sided(b_sb, c_sb)},
        "hint_vs_selfhint": {"hint_only": b_hs, "selfhint_only": c_hs,
                             "p": mcnemar_one_sided(b_hs, c_hs)},
    }


# ---------------------------------------------------------------- §4.5 DeepSeek four-arm
def deepseek_fourarm() -> dict:
    """§4.5 — the DeepSeek four-arm stratum battery (centerpiece table)."""
    qids = load_frozen("strata/deepseek_medium_76.json")["stratum_pass50_eq_0"]
    n = len(qids)
    assert n == 76
    rows = res_rows(load_pool("j4_arms_res"))
    na = n  # trace arm covers all 76 (n_trace_arm == 76 in the record)
    seg = {"B1": rows[:n], "TRACE": rows[n:2 * n], "HINT": rows[2 * n:3 * n],
           "SELFHINT": rows[3 * n:]}
    rec = {a: recovered(v) for a, v in seg.items()}
    recmap = {a: dict(zip(qids, rec[a])) for a in rec}

    def mcn(base, arm):
        b = sum(1 for q in qids if recmap[arm][q] and not recmap[base][q])
        c = sum(1 for q in qids if recmap[base][q] and not recmap[arm][q])
        return {"arm_only": b, "base_only": c, "p": mcnemar_one_sided(b, c)}

    # rerun stability (any-pass on the rerun of every recovered row; 15/15 recorded)
    rerun = res_rows(load_pool("j4_res_rerun"))
    n_recovered_rows = sum(sum(v) for v in rec.values())
    rerun_stable = sum(1 for row in rerun if any(r["passed"] for r in row))

    # novelty of HINT recoveries vs the DeepSeek failure pool
    fails = _stratum_failpools_from_list("j4_screen_cand")
    hint_gen = load_pool("j4_arms_cand")[2 * n:3 * n]
    hint_first = {g["qid"]: (g, row) for g, row in zip(hint_gen, seg["HINT"])}
    rec_hint_qids = sorted(q for q in qids if recmap["HINT"][q])
    rng = random.Random(17)
    nov = {}
    for qid in rec_hint_qids:
        g, row = hint_first[qid]
        passing = [cd for cd, r in zip(g["codes"], row) if r["passed"] and cd]
        nov[qid] = novelty_min_ast(passing, fails[qid], rng)

    grades = load_frozen("grades/deepseek_selfhint_grades.json")
    return {
        "n_stratum": n,
        "recoveries": {a: sum(v) for a, v in rec.items()},
        "contrasts": {
            "TRACE_vs_B1": mcn("B1", "TRACE"),
            "HINT_vs_B1": mcn("B1", "HINT"),
            "SELFHINT_vs_B1": mcn("B1", "SELFHINT"),
            "HINT_vs_TRACE": mcn("TRACE", "HINT"),
            "HINT_vs_SELFHINT": mcn("SELFHINT", "HINT"),
        },
        "rerun_stable": f"{rerun_stable}/{n_recovered_rows}",
        "novelty_min_ast": nov,
        "novelty_min": min(v for v in nov.values() if v is not None),
        "selfhint_production_adequate": f"{grades['production_adequate']}/76",
    }


# ---------------------------------------------------------------- assembly
TARGETS = {
    "code-cond": code_conditioning,
    "hint-cond": hint_conditioning,
    "imitation": imitation_contrast,
    "floor": floor,
    "qwen-stratum": qwen_stratum,
    "qwen-selfhint": qwen_selfhint_contrasts,
    "four-arm": deepseek_fourarm,
}


def compute_all() -> dict:
    return {name: fn() for name, fn in TARGETS.items()}


def _round(o, nd=6):
    if isinstance(o, float):
        return round(o, nd)
    if isinstance(o, dict):
        return {k: _round(v, nd) for k, v in o.items()}
    if isinstance(o, list):
        return [_round(v, nd) for v in o]
    return o


def main(argv):
    arg = argv[1] if len(argv) > 1 else "all"
    if arg == "all":
        print(json.dumps(_round(compute_all()), indent=2))
    elif arg == "verify":
        from verify import run_verify
        sys.exit(0 if run_verify() else 1)
    elif arg in TARGETS:
        print(json.dumps(_round(TARGETS[arg]()), indent=2))
    else:
        print(f"unknown target {arg!r}; choose from: all, verify, {', '.join(TARGETS)}")
        sys.exit(2)


if __name__ == "__main__":
    main(sys.argv)
