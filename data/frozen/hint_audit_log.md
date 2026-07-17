# Hint set — leakage audit log

The oracle hint set (`hints_125.json`, 125 hints across the `manip_check` (20),
`stratum_medium` (68), and `near_miss` (39) groups, with 2 overlaps) was drafted by a
frontier model from LiveCodeBench problem statements alone, hand-audited, and **frozen by
commit before any family results were known** (research commit `48987b8`; PHASE_4.md H2a).
See `../../prompts/selfhint_generation/frontier_hint_drafting.md`.

## Leakage protocol (binding, verbatim from the frozen set)

> words only; no identifiers; no numerals or code tokens (automated screen: 125/125
> clean); problem-intrinsic small quantities in word form allowed; ~2 sentences; states
> the idea, never the implementation.

Automated screen result: **125/125 clean**. Hand audit performed on top of the screen.

## Recorded corrections and defects (frozen in, never edited out)

The set is FROZEN. The following are known imperfections that stand on the page as measured
properties of the instrument — they are documented, not fixed:

1. **`abc341_a` — drafting error caught pre-freeze and corrected.** The initial hint was
   written from memory and did not match the problem statement. The hand audit caught it
   and it was corrected *before* the freeze. (The audit protocol exists for exactly this.)

2. **`abc321_c` — defect, retained.** The hint mechanically includes the zero subset,
   creating a rank off-by-one hazard.

3. **`abc334_c` — defect, retained.** The hint leaves the pairing-parity DP uninstantiated.

Defects (2) and (3) surfaced during the J2 informativeness grading (PHASE_5.md J2) and were
recorded, not edited. The J2 blind anchored grader scored the set 123 COMPLETE / 2 PARTIAL
/ 0 NUDGE — a **true ceiling** (the drafter wrote complete strategies essentially
everywhere), which is why the hint dose-response question is unmeasurable on this set and
why what "crossed the boundary" in §4.4 is specifically *complete-strategy-grade* direction.

## Consequence for reproduction (§3.4)

Regenerating hints — with any model — produces a **different instrument** and **voids
comparison** to the note's numbers. Tier-2 REGENERATE reuses this frozen set; it does not
redraft.
