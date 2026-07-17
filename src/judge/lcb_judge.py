"""The hardened, all-cases LiveCodeBench stdin/stdout judge — exactly as used.

Verbatim port of the frozen judge scripts/modal_h1.py :: h1_lcb_exec (itself duplicated
from modal_lcb.lcb_exec) and h2_trace_capture. This is the implementation that produced
every frozen `*_res` pool.

TWO MODES, and the distinction is load-bearing (§3.6, README):
  * all-cases (short_circuit=False): run every test case; `frac` = n_passed / n_tests is
    meaningful. REQUIRED for every cell where partial credit is analyzed (the code-channel
    frac cells, the screens that feed artifact selection + the floor).
  * short-circuit (short_circuit=True): stop at the first failing case. pass/fail is
    IDENTICAL to all-cases; `frac` is only a prefix and MUST NOT be used. A pure cost
    optimization for recovery/coverage cells where only any-pass matters.

Determinism caveat: code execution against tests is NOT bitwise-deterministic across
machines — a timeout-class problem can flip on faster/slower hardware. This judge is used
for Tier-2 regeneration and for `make rejudge` (re-validating the frozen outputs). The
Tier-1 VERIFY guarantee does NOT re-execute; it aggregates the frozen `*_res` outputs.

Linux-only: relies on `resource` rlimits and POSIX process groups. Executes untrusted
model-generated code in a subprocess with CPU/address-space limits — run it sandboxed.
"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CAP_PRIVATE = 12   # first 3 public + up to 12 private stdin cases = up to 15 per problem
TIMEOUT_S = 8
TRACE_CAP = 512


def _pre(timeout_s: int) -> str:
    return ("import resource as _rs\n"
            f"try: _rs.setrlimit(_rs.RLIMIT_CPU, ({timeout_s}, {timeout_s})); "
            "_rs.setrlimit(_rs.RLIMIT_AS, (3*1024**3//2, 3*1024**3//2))\n"
            "except Exception: pass\n")


def norm(s: str) -> str:
    """Output normalization: per-line rstrip, then drop trailing blank lines."""
    return "\n".join(l.rstrip() for l in s.strip("\n").split("\n")).rstrip()


def stdin_cases(problem: dict, cap_private: int = CAP_PRIVATE) -> list:
    """Extract the judged stdin test cases for a problem, matching the frozen selection.

    `problem` must carry `public_test_cases` and `private_test_cases` as JSON strings (the
    LiveCodeBench schema). Only testtype == 'stdin' cases are used; capped at 3 + cap_private.
    """
    try:
        cases = (json.loads(problem["public_test_cases"])
                 + json.loads(problem["private_test_cases"]))
    except Exception:
        cases = json.loads(problem["public_test_cases"])
    return [c for c in cases if c.get("testtype") == "stdin"][:3 + cap_private]


def _run_case(code: str, stdin_str: str, timeout_s: int):
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "s.py").write_text(_pre(timeout_s) + code)
        (Path(d) / "in.txt").write_text(stdin_str)
        outf, errf = Path(d) / "o.txt", Path(d) / "e.txt"
        with open(d + "/in.txt") as fin, open(outf, "wb") as fout, open(errf, "wb") as ferr:
            try:
                p = subprocess.Popen([sys.executable, "s.py"], stdin=fin, stdout=fout,
                                     stderr=ferr, cwd=d, start_new_session=True)
            except Exception:
                return "runtime", "", ""
            try:
                p.wait(timeout=timeout_s)
                status = "ok" if p.returncode == 0 else "runtime"
            except subprocess.TimeoutExpired:
                status = "timeout"
            try:
                os.killpg(os.getpgid(p.pid), signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
            try:
                p.wait(timeout=5)
            except Exception:
                pass
        out = outf.read_text(errors="replace")
        elines = [l for l in errf.read_text(errors="replace").strip().splitlines() if l.strip()]
    return status, out, (elines[-1][:200] if elines else "")


def judge_one(code, cases, timeout_s: int = TIMEOUT_S, short_circuit: bool = False) -> dict:
    """Judge one candidate against one problem's stdin cases -> the frozen result schema."""
    base = {"passed": False, "n_tests": 0, "n_passed": 0, "frac": 0.0,
            "failing": [], "err": "no_code", "exc": ""}
    if code is None:
        return base
    if not cases:
        return {**base, "err": "no_tests"}
    n_passed, failing, first_err, first_exc = 0, [], "", ""
    for i, c in enumerate(cases):
        status, out, exc = _run_case(code, c["input"], timeout_s)
        if status != "ok":
            failing.append(i)
            first_err = first_err or status
            first_exc = first_exc or exc
        elif norm(out) != norm(c["output"]):
            failing.append(i)
            first_err = first_err or "wrong_answer"
        else:
            n_passed += 1
        if short_circuit and failing:
            break
    return {"passed": not failing, "n_tests": len(cases), "n_passed": n_passed,
            "frac": n_passed / len(cases) if cases else 0.0,
            "failing": failing, "err": first_err, "exc": first_exc}


def judge_pool(question_ids, codes, problems_by_id, timeout_s: int = TIMEOUT_S,
               cap_private: int = CAP_PRIVATE, short_circuit: bool = False,
               max_workers: int = 8) -> list:
    """Judge a full pool: `codes[i]` is the list of candidates for question_ids[i].

    Returns list-of-lists of result dicts (the frozen `*_res` schema). `problems_by_id`
    maps question_id -> the LiveCodeBench problem row (with public/private_test_cases).
    """
    cases_by_id = {q: stdin_cases(problems_by_id[q], cap_private) for q in set(question_ids)}
    out = []
    with ThreadPoolExecutor(max_workers=max_workers) as tp:
        for qid, row in zip(question_ids, codes):
            cases = cases_by_id.get(qid, [])
            out.append(list(tp.map(
                lambda c: judge_one(c, cases, timeout_s, short_circuit), row)))
    return out


def trace_capture(question_ids, codes, problems_by_id, cap_private: int = CAP_PRIVATE,
                  timeout_s: int = TIMEOUT_S) -> list:
    """First-failing-case capture for the TRACE channel (512-char caps), verbatim."""
    out = []
    for qid, code in zip(question_ids, codes):
        cases = stdin_cases(problems_by_id[qid], cap_private) if qid in problems_by_id else []
        rec = {"qid": qid, "n_tests": len(cases), "n_failed": 0, "case_idx": None,
               "stdin": "", "expected": "", "actual": "", "err": ""}
        if not code or not cases:
            rec["err"] = "no_code" if not code else "no_tests"
            out.append(rec)
            continue
        first = None
        for i, c in enumerate(cases):
            status, o, exc = _run_case(code, c["input"], timeout_s)
            bad = status != "ok" or norm(o) != norm(c["output"])
            if bad:
                rec["n_failed"] += 1
                if first is None:
                    first = (i, c, status, o, exc)
        if first:
            i, c, status, o, exc = first
            actual = (exc or status) if status != "ok" else o
            rec.update({"case_idx": i, "stdin": c["input"][:TRACE_CAP],
                        "expected": c["output"][:TRACE_CAP], "actual": actual[:TRACE_CAP],
                        "err": "wrong_answer" if status == "ok" else status})
        out.append(rec)
    return out
