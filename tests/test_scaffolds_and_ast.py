"""Guard the 'verbatim scaffold' and 'validated TED' claims."""
from ast_distance import flatten, ted_py, validate
from scaffolds import base_prompt, d2c_context, hint_context, trace_context


def test_ast_kernel_validates():
    # classic Zhang-Shasha example == 2, identity == 0
    assert validate()


def test_ted_classic_example():
    def mk(s):
        s = s.replace(" ", ""); pos = [0]
        def parse():
            lab = ""
            while pos[0] < len(s) and s[pos[0]] not in "(),":
                lab += s[pos[0]]; pos[0] += 1
            ch = []
            if pos[0] < len(s) and s[pos[0]] == "(":
                pos[0] += 1
                while True:
                    ch.append(parse())
                    if s[pos[0]] == ",": pos[0] += 1
                    else: break
                pos[0] += 1
            return (lab, ch)
        return parse()
    assert ted_py(flatten(mk("f(d(a,c(b)),e)")), flatten(mk("f(c(d(a,b)),e)"))) == 2


def test_base_prompt_verbatim():
    assert base_prompt("STMT", None) == (
        "Problem:\nSTMT\n\nA complete Python 3 program that reads from standard input and "
        "writes the answer to standard output:\n\n```python\n")
    assert base_prompt("STMT", "CTX") == (
        "Problem:\nSTMT\n\nCTX\n\nA complete Python 3 program that reads from standard input "
        "and writes the answer to standard output:\n\n```python\n")


def test_conditioning_contexts_verbatim():
    assert d2c_context("CODE", 7, 15) == (
        "A previous attempt:\n```python\nCODE\n```\nThis attempt passed 7 of 15 tests.\n"
        "Improve it so that all tests pass.")
    assert hint_context("HINT") == "Approach hint: HINT\nWrite a correct complete program."
    assert trace_context(3, 15, "IN", "EXP", "ACT") == (
        "A previous attempt failed 3 of 15 tests.\nFirst failing test:\ninput:\nIN\n"
        "expected output:\nEXP\nactual output:\nACT\nWrite a correct complete program.")
