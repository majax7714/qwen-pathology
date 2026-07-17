# Frontier hint-drafting protocol (the oracle HINT instrument)

The 125 oracle hints in `data/frozen/hints_125.json` were **drafted by a frontier model**
from the LiveCodeBench problem statements alone, then **hand-audited**, and **frozen by
commit before any family results were known** (PHASE_4.md H2a; frozen at research commit
`48987b8`). This document exists for transparency. It is NOT a runnable, reusable prompt.

## Why there is no single reusable drafting prompt string

The drafting was an **interactive frontier-model session**, item by item, under the
protocol below — not a single templated call. The research record froze the *outputs*
(the 125 hints) and the *protocol*, not a one-shot drafting prompt. We do not reconstruct
a prompt string we did not record.

## The frozen protocol (verbatim from data/frozen/hints_125.json)

- **Provenance.** No reference solutions exist in the LiveCodeBench dataset (metadata
  empty; a recorded deviation from the charter's "oracle-derived from the reference
  solution"). Each hint is a frontier-model worked approach derived from the problem
  statement alone.
- **Leakage protocol (binding).** Words only; no identifiers; no numerals or code tokens
  (automated screen: 125/125 clean); problem-intrinsic small quantities in word form
  allowed; ~2 sentences; states the idea, never the implementation.
- **Audit.** Hand audit on top of the automated screen. One drafting error was caught and
  corrected *before* freeze (`abc341_a`, written from memory, did not match the statement
  — the audit protocol exists for exactly this).

## Regeneration voids comparison (§3.4)

Redrafting hints — with any model, including the same frontier family — produces a
**different instrument** and **voids comparison to the note's numbers**. Tier-2
REGENERATE therefore **reuses the frozen hint set**; it does not redraft. The two-sentence
grade ceiling (J2: 123/125 COMPLETE) is a property *of this frozen set*.

## Two recorded hint defects (frozen in, not edited out)

Both stand on the page as measured properties of the instrument (PHASE_5.md J2):

- **`abc321_c`** — the hint mechanically includes the zero subset (a rank off-by-one hazard).
- **`abc334_c`** — the hint leaves the pairing-parity DP uninstantiated.

The frozen set stays frozen; both defects are retained. See
`data/frozen/hint_audit_log.md`.
