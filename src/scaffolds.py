"""Verbatim conditioning scaffolds — the manipulated variable of this study.

Every function here is a byte-for-byte port of the frozen research builders. The scaffold
IS the experiment, so these are reproduced exactly, not paraphrased:

  base_prompt        <- scripts/modal_h1.py :: h1_gen_lcb.prompt()
  d2c_context        <- scripts/modal_lcb.py :: _p3b_context("D2C") == modal_h1._d2c_context
  hint_context       <- scripts/modal_h1.py :: _hint_context
  trace_context      <- scripts/modal_lcb.py :: _p3b_context("TRACE") == modal_h1._trace_context
  selfhint_user_prompt <- scripts/modal_h1.py :: h5_selfhint_gen.prompt()

The plain-text mirrors of these strings live under prompts/ for human inspection; the
functions here are the authoritative source used by Tier-2 generation.
"""
from __future__ import annotations

CODE_TRUNC = 3000   # artifact code is truncated to this many chars before conditioning
TRACE_CAP = 512     # each trace field (stdin/expected/actual) capped at 512 chars
STATEMENT_TRUNC = 2500  # self-hint prompt truncates the statement to this many chars


def base_prompt(question_content: str, context: str | None = None) -> str:
    """The frozen fenced base-completion scaffold. `context` (a conditioning block) is
    inserted between the statement and the instruction line; None = i.i.d./smoke."""
    head = "Problem:\n" + question_content.strip()
    if context:
        head += "\n\n" + context.rstrip()
    return (head + "\n\nA complete Python 3 program that reads from standard "
            "input and writes the answer to standard output:\n\n```python\n")


def d2c_context(code: str, n_passed: int, n_tests: int) -> str:
    """Partial-credit code-conditioning block (D2c)."""
    code = (code or "")[:CODE_TRUNC]
    return (f"A previous attempt:\n```python\n{code}\n```\n"
            f"This attempt passed {n_passed} of {n_tests} tests.\n"
            "Improve it so that all tests pass.")


def hint_context(hint: str) -> str:
    """Natural-language approach-hint conditioning block (also used for self-hints)."""
    return f"Approach hint: {hint}\nWrite a correct complete program."


def trace_context(n_failed: int, n_tests: int, stdin: str, expected: str, actual: str) -> str:
    """Verbatim execution-trace conditioning block."""
    return (f"A previous attempt failed {n_failed} of {n_tests} tests.\n"
            f"First failing test:\ninput:\n{stdin}\n"
            f"expected output:\n{expected}\nactual output:\n{actual}\n"
            "Write a correct complete program.")


def selfhint_user_prompt(statement: str) -> str:
    """User message for the self-hint producer (applied via the instruct chat template)."""
    return (f"Problem:\n{statement[:STATEMENT_TRUNC]}\n\nIn at most two sentences, state "
            "the algorithmic approach a correct solution must take. "
            "Describe the idea only — no code, no variable names.")


# Sampling defaults shared by every LCB cell (verbatim from h1_gen_lcb).
SAMPLING = {
    "temperature": 0.8,
    "top_p": 1.0,
    "seed": 17,
    "max_tokens": 1536,
    "stop": ["```", "\nProblem:"],
    "dtype": "bfloat16",
    "gpu_memory_utilization": 0.90,
    "max_model_len": 8192,
}
SELFHINT_SAMPLING = {"temperature": 0.0, "max_tokens": 120, "seed": 17, "n": 1}
