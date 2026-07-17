# qwen-pathology — reproduction targets.
#
# TIER 1 (VERIFY): deterministic, CPU-only, offline, ~1 min. Aggregates the frozen judge
#   outputs in data/pools/ and must reproduce every note number exactly. `make verify` is
#   the citable guarantee.
# TIER 2 (REGENERATE): GPU + vLLM, hours, STATISTICAL (signs/significance, not decimals).
#   Needs `pip install -e .[regen]` and pinned model revisions.
#
# Every paper table maps to a Tier-1 target and a `-regen` Tier-2 target (see README).

PY := PYTHONPATH=src python3

.PHONY: help verify test fetch-pools rejudge clean install install-regen \
        table-code-cond table-hint-cond analysis-imitation analysis-floor \
        table-qwen-stratum table-four-arm analysis-selfhint-grades \
        table-code-cond-regen table-hint-cond-regen table-qwen-stratum-regen \
        table-four-arm-regen

help:
	@echo "Tier-1 (VERIFY, CPU, offline, ~1 min):"
	@echo "  make verify                 # reproduce EVERY note number; diff vs expected/canonical.json"
	@echo "  make test                   # pytest: per-number checks + pool checksums"
	@echo "  make fetch-pools            # verify the in-repo frozen pools against their SHA-256"
	@echo "  make table-code-cond        # §4.1 code channel"
	@echo "  make table-hint-cond        # §4.2 language channel"
	@echo "  make analysis-imitation     # §4.3 imitation-prediction contrast"
	@echo "  make table-qwen-stratum     # §4.4 Qwen stratum (13/68, novelty, floor)"
	@echo "  make table-four-arm         # §4.5 DeepSeek four-arm + Qwen column"
	@echo "  make analysis-floor         # §3 false-zero floor (3-for-3)"
	@echo "  make analysis-selfhint-grades  # §4.5 0/68 and 1/76 production-adequate"
	@echo "Tier-2 (REGENERATE, GPU, statistical):"
	@echo "  make table-hint-cond-regen  # cheapest smoke: 20-problem hint cell"
	@echo "  make table-code-cond-regen / table-qwen-stratum-regen / table-four-arm-regen"
	@echo "  make rejudge                # re-execute frozen candidates vs freshly fetched LCB"

# ---- the guarantee ---------------------------------------------------------------
verify:            ; $(PY) -m verify
test:              ; $(PY) -m pytest -q
# Pools ship in-repo (~37 MB); "fetch" here means verify their integrity. If a future
# release moves them to Git-LFS or release assets, this target becomes the pull step.
fetch-pools:       ; $(PY) -m verify pools

# ---- Tier-1: one target per paper table/figure -----------------------------------
table-code-cond:          ; $(PY) -m analyze code-cond
table-hint-cond:          ; $(PY) -m analyze hint-cond
analysis-imitation:       ; $(PY) -m analyze imitation
table-qwen-stratum:       ; $(PY) -m analyze qwen-stratum
table-four-arm:           ; $(PY) -m analyze four-arm
analysis-floor:           ; $(PY) -m analyze floor
analysis-selfhint-grades: ; $(PY) -m analyze qwen-selfhint

# ---- Tier-2: regenerate then re-analyze (GPU; needs .[regen]) --------------------
table-hint-cond-regen:
	$(PY) -m generate hint_manipulation --family qwen
	$(PY) -m generate hint_manipulation --family deepseek
table-code-cond-regen table-qwen-stratum-regen table-four-arm-regen:
	@echo "Tier-2 regeneration of this cell is GPU-heavy; see README cost table and src/generate.py."
	@echo "The 20-problem hint cell (make table-hint-cond-regen) is the cheapest smoke."

rejudge:
	$(PY) data/benchmark/fetch_lcb.py
	@echo "drift guard passed; re-execution harness: src/judge (Linux, sandboxed)."

install:        ; pip install -e .
install-regen:  ; pip install -e .[regen]
clean:          ; find . -name __pycache__ -type d -prune -exec rm -rf {} + ; rm -rf .pytest_cache
