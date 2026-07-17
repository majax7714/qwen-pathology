"""Tier-2 REGENERATE — re-sample a cell from pinned model revisions, then judge it.

GPU + vLLM (pinned to the version in pyproject `regen` extra). Uses the byte-exact frozen
scaffolds (src/scaffolds.py), the frozen hint set, and the frozen judge (src/judge). The
output pool has the SAME schema as data/pools/, so src/analyze.py runs on it unchanged.

Tier-2 is STATISTICAL, not bitwise: GPU sampling is not deterministic across hardware /
driver / vLLM versions, so expect the SIGNS and SIGNIFICANCE to reproduce, not the exact
decimals (see README "What will and won't match" for the observed effect sizes to compare
against). Tier-2 REUSES the frozen hint set — regenerating hints is a different instrument
and voids comparison (§3.4).

Cheapest smoke (§7): the 20-problem hint-manipulation cell (`hint_manipulation`), ~20x2x25
generations on two 1.3-1.5B models.

    python -m generate hint_manipulation --family qwen     # Qwen manip cell
    python -m generate hint_manipulation --family deepseek  # DeepSeek manip cell

This module imports vLLM lazily, so `--help` / import works without a GPU. Full per-cell
GPU cost is in the README cost table; running all cells is documented but not required.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from common import FROZEN, REPO, load_frozen
from scaffolds import SAMPLING, base_prompt, hint_context

CONFIGS = REPO / "configs"
OUT = REPO / "data" / "pools_regen"


def _models():
    return yaml.safe_load((CONFIGS / "models.yaml").read_text())["models"]


def _lcb_questions():
    """Fetch LCB question_content by id (Tier-2 only; pinned in configs/benchmark.yaml)."""
    from datasets import load_dataset
    bm = yaml.safe_load((CONFIGS / "benchmark.yaml").read_text())["livecodebench"]
    ds = load_dataset(bm["repo_id"], split=bm["split"], revision=bm.get("revision"))
    return ({ds[i]["question_id"]: ds[i]["question_content"] for i in range(len(ds))},
            {ds[i]["question_id"]: ds[i] for i in range(len(ds))})


def _generate(model_repo, revision, prompts, n):
    """vLLM generation with the frozen sampling config (bfloat16, seed 17, top_p 1.0)."""
    from vllm import LLM, SamplingParams
    llm = LLM(model=model_repo, revision=revision, dtype=SAMPLING["dtype"],
              gpu_memory_utilization=SAMPLING["gpu_memory_utilization"],
              max_model_len=SAMPLING["max_model_len"], seed=SAMPLING["seed"])
    sp = SamplingParams(n=n, temperature=SAMPLING["temperature"], top_p=SAMPLING["top_p"],
                        max_tokens=SAMPLING["max_tokens"], seed=SAMPLING["seed"],
                        stop=SAMPLING["stop"])
    outs = llm.generate(prompts, sp)
    return [[(o.text.strip() or None) for o in req.outputs] for req in outs]


def regen_hint_manipulation(family: str) -> Path:
    """Re-run the §4.2 hint cell for one family: 20 problems x {E0, HINT} x k=25."""
    from judge import judge_pool
    cfg = yaml.safe_load((CONFIGS / "cells" / "hint_manipulation.yaml").read_text())
    hints_blob = load_frozen("hints_125.json")
    qids = hints_blob["groups"]["manip_check"]
    hints = hints_blob["hints"]
    models = _models()
    key = "qwen2.5-coder-1.5b-base" if family == "qwen" else "deepseek-coder-1.3b-base"
    m = models[key]

    qcontent, qrows = _lcb_questions()
    prompts = ([base_prompt(qcontent[q], None) for q in qids]
               + [base_prompt(qcontent[q], hint_context(hints[q])) for q in qids])
    codes = _generate(m["repo_id"], m["revision"], prompts, cfg["sampling"]["n"])
    all_qids = qids + qids
    res = judge_pool(all_qids, codes, qrows, short_circuit=True)

    OUT.mkdir(parents=True, exist_ok=True)
    suf = "" if family == "qwen" else f"_{family}"
    (OUT / f"h2_manip_cand{suf}.json").write_text(
        json.dumps([{"qid": q, "codes": c} for q, c in zip(all_qids, codes)]))
    (OUT / f"h2_manip_res{suf}.json").write_text(json.dumps(res))
    print(f"wrote regenerated pool to {OUT}/h2_manip_res{suf}.json — point analyze.py at it "
          "(or copy into data/pools/) and compare signs/significance to the note.")
    return OUT / f"h2_manip_res{suf}.json"


CELLS = {"hint_manipulation": regen_hint_manipulation}


def main():
    ap = argparse.ArgumentParser(description="Tier-2 regeneration (GPU, statistical).")
    ap.add_argument("cell", choices=sorted(CELLS), help="cell to regenerate")
    ap.add_argument("--family", default="qwen", choices=["qwen", "deepseek"])
    args = ap.parse_args()
    CELLS[args.cell](args.family)


if __name__ == "__main__":
    main()
