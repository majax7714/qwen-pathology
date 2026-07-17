# qwen-pathology

Reproduction artifact for the note **"In-Context Conditioning Helps Code Models — Except
Qwen2.5-Coder: A Measured Double Dissociation."**

> Paper: **[paper link TK]** · Journal / research record:
> **https://github.com/majax7714/Ajax-composite** (the append-only record from which every
> number here is drawn verbatim, including all pre-registrations and falsified predictions).

The note reports a family-specific pathology: in-context conditioning that *helps* other
small code models (DeepSeek-Coder-1.3B, StarCoder2-3B) *degrades* Qwen2.5-Coder-1.5B,
across two unrelated channels (a partial-credit code artifact, and natural-language
strategy hints) — a measured double dissociation. This repository lets you reproduce every
number the note prints.

---

## Two tiers of reproduction

GPU sampling is **not** bitwise-deterministic across hardware, driver, and vLLM versions,
so we do not promise exact regeneration. We offer two explicit tiers:

**Tier 1 — VERIFY (deterministic, CPU-only, ~1 minute).** All released frozen pools
(persisted generations *and* judge outputs), the frozen hint set and grades, and the
analysis code. `make verify` re-runs scoring + statistics **from the frozen data** and
reproduces **every** note number *exactly* — every table cell, every p-value, the floor
predictions, the AST-novelty counts. **This is the citable guarantee.** No GPU, no model,
no network.

**Tier 2 — REGENERATE (GPU, hours, statistical).** Re-samples a cell from the pinned model
revisions with the frozen prompts, seeds, and configs, then runs the identical analysis.
Expected to reproduce the **signs and significance**, not the exact decimals. The observed
effect sizes are listed below so you can judge your run.

Every paper table maps to a Tier-1 target and a `-regen` Tier-2 target.

---

## Quickstart

```bash
git clone <this repo> && cd qwen-pathology
python3 -m venv .venv && . .venv/bin/activate
pip install -e .              # Tier-1 deps only: PyYAML (+ pytest for the test)
make fetch-pools              # verify the in-repo frozen pools' SHA-256 (no download needed)
make verify                   # ~1 min: reproduce EVERY note number from frozen data
```

Expected tail of `make verify`:

```
PASS: all 48 canonical checks reproduce the note's numbers exactly.
```

`make test` runs the same checks as pytest (per-number, plus pool-checksum integrity).
`make help` lists every target. A committed transcript of a clean-room run is in
[`docs/verify_run.md`](docs/verify_run.md).

Tier-1 needs only Python 3.10+. The pools ship **in the repo** (~37 MB), so `make
fetch-pools` is an integrity check, not a download — Tier-1 runs fully offline.

---

## Claims → targets map

This is the acceptance checklist. Every number is checked by `make verify` against
[`expected/canonical.json`](expected/canonical.json). "Tier-1 stat" names the exact test
(all deterministic; see [`src/stats.py`](src/stats.py), [`src/floor_model.py`](src/floor_model.py),
[`src/ast_distance.py`](src/ast_distance.py)).

### §4.1 Code channel — the same artifact sinks Qwen and lifts DeepSeek (`make table-code-cond`)

| family | i.i.d. frac | artifact frac | conditioned frac | significance |
|---|---|---|---|---|
| Qwen2.5-Coder-1.5B | 0.468 | 0.494 | **0.374** | ↓ below both; < copy **p ≈ 5×10⁻⁵** |
| DeepSeek-Coder-1.3B | 0.362 | 0.494 | **0.468** | ↑ above own i.i.d.; **p ≈ 0.003** |
| StarCoder2-3B | 0.358 | 0.494 | 0.405 | ↑ +0.046 (n.s.) |

Qwen copy-fidelity in this cell = **0.57**. StarCoder2's i.i.d./conditioned cells
(**0.358 → 0.405**) were `[TK]` in draft v1 and are now filled in the note (v2).
Stat: one-sided MC sign-flip Wilcoxon (trials=20000, seed=17). Pools: `d2c_*` (Qwen),
`h1_*_d2c_*` (others); artifacts in `data/frozen/artifacts_code_cell.json`.

### §4.2 Language channel — the dissociation replicates on hints (`make table-hint-cond`)

| family | unconditioned | hint-conditioned | Δ | significance |
|---|---|---|---|---|
| Qwen2.5-Coder-1.5B | 0.540 | **0.444** | −0.096 | harm **p ≈ 0.007** |
| DeepSeek-Coder-1.3B | 0.306 | **0.394** | +0.088 | lift **p = 0.019** |

Double dissociation: **Qwen −0.095 / −0.096 ; DeepSeek +0.107 / +0.088** (code Δ / hint Δ).
Stat: one-sided MC Wilcoxon on paired per-problem uplift. The DeepSeek lift p is the
upper-tail statistic (0.019); the Qwen harm p is its complement 1 − 0.993 = 0.007 (exactly
as the record derives it). Pools: `h2_manip_*`.

### §4.3 Imitation-prediction contrast (`make analysis-imitation`)

Register-matching predicts a move *toward* the artifact quality (0.494). Qwen's own quality
(0.468) ≈ the artifact's, so imitation predicts **≈ no change** — yet Qwen drops to 0.374.
DeepSeek (0.362) is predicted to climb toward 0.494 — observed 0.468. Derived from §4.1.

### §4.4 Qwen stratum — per-sample harm, coverage intact (`make table-qwen-stratum`, `make analysis-floor`)

- 68-problem pass@50=0 stratum; false-zero **floor = 2.01 → observed 2**.
- Hint channel recovers **13/68** (vs B1 = 2), paired exact McNemar **p = 4.9×10⁻⁴**.
- **13/13** rerun-stable; **11/13** structurally novel at ≥ 0.17 normalized-AST distance.
- Self-hints **0/68** production-adequate (blind anchored grading).

Stat: paired exact one-sided McNemar (recoveries); floor = two-component false-zero model;
novelty = canonicalized Zhang-Shasha TED. Pools: `h2a_*`, screen `lcb_*_medium_T08`;
grades in `data/frozen/grades/`.

### §4.5 Four-arm — scoping the trace null cross-family (`make table-four-arm`, `make analysis-selfhint-grades`)

| arm (matched compute) | Qwen (n=68, floor 2) | DeepSeek (n=76, floor 0–1) |
|---|---|---|
| i.i.d. control | 2 | 1 |
| execution trace | 1 | 2 |
| oracle strategy hint | **13** | **9** (p = 0.0039) |
| self-generated hint | 3 | 3 |

DeepSeek floor: point **0.00**, pure-Beta upper **0.35**, observed B1 = 1 (in band).
Self-hint production-adequate: **0/68** (Qwen) and **1/76** (DeepSeek). DeepSeek HINT
recoveries all structurally novel (min AST 0.162). The floor model is **3-for-3**
(2.01→2, 2.01→2, 0.00→1-in-band).

> **Provenance note on the Qwen column.** The Qwen `execution trace` (=1) and its paired
> i.i.d. control (=2) come from the R3 medium four-arm run (`r3_*_medium_{B1,TRACE}`); the
> `oracle hint` (=13) and `self hint` (=3) rows come from the H2a-amended and J3 runs
> (`h2a_*`, `j3_*`), whose i.i.d. control is *also* 2 — the two controls agree, and all
> arms are on the same 68-problem stratum. `make table-qwen-stratum` recomputes all four.

---

## What will and won't match

- **Tier 1 (VERIFY): exact.** All 48 canonical checks reproduce bit-for-bit from the frozen
  judge outputs — no code is re-executed, so there is no nondeterminism. This is the
  guarantee the note cites.
- **Tier 2 (REGENERATE): signs and significance, not decimals.** Re-sampling on different
  GPU/driver/vLLM will not reproduce exact fractions. Judge for yourself against the
  observed effect sizes: code channel **Qwen −0.095 (below both), DeepSeek +0.107,
  StarCoder2 +0.046**; hint channel **Qwen −0.096, DeepSeek +0.088**; stratum **Qwen HINT
  13 vs B1 2, DeepSeek HINT 9 vs B1 1**. The *direction* (Qwen degrades, DeepSeek improves)
  and the *significance* are the reproducible claims; a run that flips a sign is a real
  disagreement, a run that shifts a decimal is expected.
- Re-executing frozen candidates against the tests (`make rejudge`) is **also** not
  bitwise-deterministic — a timeout-class problem can flip on faster/slower hardware — so
  it is a validation aid, not part of the Tier-1 guarantee.

---

## Tier-2 cost (hardware it was measured on)

Measured on **Modal, one NVIDIA L4 (24 GB), bfloat16, vLLM 0.11.0 / transformers 4.57.0 /
datasets 5.0.0, Python 3.12.** Generation counts are exact; dollar/time figures are
order-of-magnitude from the ops records (per-cell wall-clock was not logged individually —
[flag for Ajax: exact per-cell timings are in the Modal dashboard]).

| cell (Tier-2 target) | generations | judge | rough L4 cost |
|---|---|---|---|
| §4.1 code, per family (`-regen`) | 44 × 8 × 2 arms ≈ 700 | all-cases | minutes, < $1 |
| §4.2 hint, per family (`table-hint-cond-regen`) | 20 × 25 × 2 ≈ 1,000 | short-circuit | minutes, < $1 (cheapest smoke) |
| medium screen (k=50), per family | 78 × 50 ≈ 3,900 | all-cases | ~$1–3 (judge-bound) |
| §4.4 Qwen stratum arms (`-regen`) | 68 × 50 × 2 ≈ 6,800 | short-circuit | ~$1–2 |
| §4.5 DeepSeek four-arm (`-regen`) | 76 × 50 × 4 ≈ 15,200 | short-circuit | ~$2–4 |

Recorded phase totals: the full Phase-4 cross-family battery (H1 + H2, the §4.1/§4.2/§4.4
cells) cost **≈ $10–15** on L4; the note's own framing is that a **second-family battery
costs about one GPU-day.** The 7B persistence cells (§5, out of the §4 map) were costed at
**≈ $15–25**.

---

## Model revision pins

Pinned in [`configs/models.yaml`](configs/models.yaml). **Provenance (honest):** the
research runs called `snapshot_download(repo_id)` *without* an explicit revision, resolving
to each repo's `main` on the run date; exact run-time hashes were not captured. The pins
below are the **current `main` commit** of each repo, resolved from the HF Hub API on
2026-07-17 — best-effort, since these are stable 2024 checkpoints, but not verified against
the run-time snapshot. Tier-1 does not use models at all.

| model | repo | revision (main @ 2026-07-17) |
|---|---|---|
| Qwen2.5-Coder-1.5B (base) | `Qwen/Qwen2.5-Coder-1.5B` | `df3ce67c0e24480f20468b6ef2894622d69eb73b` |
| Qwen2.5-Coder-1.5B-Instruct | `Qwen/Qwen2.5-Coder-1.5B-Instruct` | `2e1fd397ee46e1388853d2af2c993145b0f1098a` |
| DeepSeek-Coder-1.3B (base) | `deepseek-ai/deepseek-coder-1.3b-base` | `c919139c3a9b4070729c8b2cca4847ab29ca8d94` |
| DeepSeek-Coder-1.3B-Instruct | `deepseek-ai/deepseek-coder-1.3b-instruct` | `e063262dac8366fc1f28a4da0ff3c50ea66259ca` |
| StarCoder2-3B | `bigcode/starcoder2-3b` | `733247c55e3f73af49ce8e9c7949bf14af205928` |

(7B checkpoints, referenced only by §5/§6, are pinned in `models.yaml` too.)

## Benchmark pin

LiveCodeBench, `livecodebench/code_generation`, split `test`, revision
`bb83f1c3c643a772b7a2a8f07bd62c2aab76be8f` (release `release_v5` per the run logs; resolved
2026-07-17). Loaded unpinned/offline in the runs, so this is the best-effort pin. Problems
are AtCoder ABC 301–343 and Codeforces sets (2023–2024 contest window). The **problems and
tests are fetched, never vendored** ([`data/benchmark/fetch_lcb.py`](data/benchmark/fetch_lcb.py));
the exact question-id lists we release are in `data/benchmark/problem_ids.json`, and the
fetch script **fails loudly** if any fetched problem's judged test-case count differs from
what the pools were judged against. **Tier-1 needs none of this** (it aggregates frozen
judge outputs).

## The two recorded hint defects

The oracle hint set is frozen and its imperfections are kept, not edited out (see
[`data/frozen/hint_audit_log.md`](data/frozen/hint_audit_log.md)):

- **`abc321_c`** — the hint mechanically includes the zero subset (rank off-by-one hazard).
- **`abc334_c`** — the hint leaves the pairing-parity DP uninstantiated.

(`abc341_a` was a drafting error caught by the hand audit and corrected *before* the freeze.)
Regenerating hints produces a different instrument and voids comparison — Tier-2 reuses the
frozen set (§3.4).

## Limitations (mirroring the note)

- **Sampling nondeterminism / vLLM version sensitivity.** Tier-2 will not reproduce exact
  decimals across hardware/driver/vLLM; only signs and significance are claimed. The judge's
  timeout class is hardware-sensitive.
- Two families with full batteries plus one partial third; scale 1.3–3B. The pathology is a
  small-Qwen phenomenon — at 7B it vanishes into ordinary imitation (§5; out of the §4 map).
- The hint set grades at ceiling (all complete-strategy), so hint dose-response is unmeasured.
- No mechanistic/internals evidence; the training-data hypothesis is inference from corpus
  documentation.

## Scope: §6 retraction numbers

The note's §6 worked retractions print BigCodeBench in-band headroom (DeepSeek **+0.177**,
StarCoder2 **+0.252**, Qwen cap **≈0.10**). These are a **different benchmark** and are
**not** in the §4 acceptance map, so `make verify` does not check them; they are carried,
from the frozen H1 record, under `_section_6_context` in `expected/canonical.json`.
**[Flag for Ajax:** decide whether the public repo should also ship a BigCodeBench verify
target — it would add a separate fetch, judge, and ~40 MB of BCB pools. Recommendation:
leave §6 as context-only unless a reviewer asks.**]**

---

## Repository layout

```
README.md                    this file
configs/models.yaml          model repos + revision pins (+ provenance)
configs/benchmark.yaml        LiveCodeBench pin + judge params
configs/cells/*.yaml          per-cell sampling params (seeds, T, top_p, n, k, max_tokens)
prompts/                      every scaffold VERBATIM (+ provenance headers)
data/frozen/                  hints_125 (+ audit log), 44 artifacts, strata, blind grades
data/pools/                   persisted generations + judge outputs — the Tier-1 inputs
data/benchmark/               FETCH scripts + released id lists (LCB never vendored)
src/analyze.py                Tier-1 entrypoint: pools -> every table
src/verify.py                 diff a full Tier-1 run against expected/canonical.json
src/generate.py               Tier-2 entrypoint (vLLM, pinned revisions)
src/judge/                    the hardened all-cases LCB judge, exactly as used
src/floor_model.py            two-component false-zero floor
src/ast_distance.py           canonicalized Zhang-Shasha TED + novelty
src/stats.py                  the exact tests (McNemar / MC Wilcoxon), named
expected/canonical.json       every paper number, machine-readable (the acceptance map)
expected/pool_checksums.json  SHA-256 of every pool
tests/test_tier1_exact.py     CI: full Tier-1 run must match canonical exactly
docs/verify_run.md            committed clean-room verify transcript
```

## License / citation

**MIT** (see [`LICENSE`](LICENSE)). `CITATION.cff` still has the paper-URL/repo-URL/date
placeholders to fill at submission. LiveCodeBench and the model weights
carry their own upstream licenses (not redistributed / pinned-and-fetched).
