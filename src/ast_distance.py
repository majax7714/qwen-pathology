"""Canonicalized Zhang-Shasha tree-edit distance -> normalized AST-PULL and the
structural-novelty counts of §4.4 / §4.5.

Verbatim port of scripts/h0a_ast_distance.py (canon_tree / flatten / ted) and the novelty
routine of scripts/h2a_struct_validation.py + j4_struct_validation.py.

  AST-PULL(gen, art) = ZS-TED(canon(gen), canon(art)) / (|canon(gen)| + |canon(art)|)  in [0,1]
  novelty(recovered) = min AST-PULL of the recovered solution vs the problem's failure pool

Canonicalization (structure, not surface): every Name/arg id, function/class/def name and
import alias -> "_v"; every Constant -> its type name; Attribute.attr and imported module
names are KEPT (API surface is structure). Node label = AST class name (+ kept attr/name).
Unit edit costs. Parse failures and trees > 3000 nodes are excluded and counted.

Pure Python by default (deterministic, no compiler needed). A C kernel (identical results,
validated on the classic ZS example and 200 random tree pairs) can be enabled with
QWEN_PATHOLOGY_AST_C=1 for speed; Tier-1 does not require it.
"""
from __future__ import annotations

import ast
import difflib
import os
import random
import sys

NODE_CAP = 3000
sys.setrecursionlimit(100000)


# ------------------------------------------------------------------ canonical AST
def canon_tree(code):
    """-> (label, children) tree, or None on parse failure."""
    try:
        t = ast.parse(code)
    except (SyntaxError, ValueError, MemoryError, RecursionError):
        return None

    def build(node):
        label = type(node).__name__
        if isinstance(node, ast.Attribute):
            label += ":" + node.attr
        elif isinstance(node, (ast.Name, ast.arg)):
            label += ":_v"
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            label += ":_v"
        elif isinstance(node, ast.Constant):
            label += ":" + type(node.value).__name__
        elif isinstance(node, ast.alias):
            label += ":" + node.name  # module/symbol name kept; asname dropped
        return (label, [build(c) for c in ast.iter_child_nodes(node)])

    try:
        return build(t)
    except RecursionError:
        return None


def flatten(tree):
    """Postorder (labels, lmld, keyroots). Iterative to dodge recursion limits."""
    labels, lmld = [], []
    result_stack = []
    stack = [(tree, False)]
    while stack:
        node, visited = stack.pop()
        label, children = node
        if not visited:
            stack.append((node, True))
            for c in reversed(children):
                stack.append((c, False))
        else:
            if children:
                child_lmls = result_stack[-len(children):]
                del result_stack[-len(children):]
                my_lml = child_lmls[0]
            else:
                my_lml = len(labels)
            labels.append(label)
            lmld.append(my_lml)
            result_stack.append(my_lml)
    last = {}
    for i, l in enumerate(lmld):
        last[l] = i
    keyroots = sorted(last.values())
    return labels, lmld, keyroots


# ------------------------------------------------------------------ ZS-TED (pure python)
def ted_py(fa, fb):
    la, ma, ka = fa
    lb, mb, kb = fb
    an, bn = len(la), len(lb)
    TD = [[0] * bn for _ in range(an)]
    for i in ka:
        for j in kb:
            m, n = i - ma[i] + 2, j - mb[j] + 2
            fd = [[0] * n for _ in range(m)]
            for x in range(1, m):
                fd[x][0] = x
            for y in range(1, n):
                fd[0][y] = y
            for x in range(1, m):
                xi = x + ma[i] - 1
                for y in range(1, n):
                    yj = y + mb[j] - 1
                    if ma[xi] == ma[i] and mb[yj] == mb[j]:
                        cost = 0 if la[xi] == lb[yj] else 1
                        fd[x][y] = min(fd[x - 1][y] + 1, fd[x][y - 1] + 1,
                                       fd[x - 1][y - 1] + cost)
                        TD[xi][yj] = fd[x][y]
                    else:
                        p, q = ma[xi] - ma[i], mb[yj] - mb[j]
                        fd[x][y] = min(fd[x - 1][y] + 1, fd[x][y - 1] + 1,
                                       fd[p][q] + TD[xi][yj])
    return TD[an - 1][bn - 1]


# Optional C kernel (opt-in; identical results). Falls back silently to pure python.
_C_TED = None
if os.environ.get("QWEN_PATHOLOGY_AST_C") == "1":
    try:
        from _ast_c_kernel import ted_c as _C_TED  # provided by an opt-in build step
    except Exception:
        _C_TED = None


def ted(fa, fb):
    return _C_TED(fa, fb) if _C_TED is not None else ted_py(fa, fb)


def validate() -> bool:
    """Classic Zhang-Shasha example == 2, identity == 0, and (if enabled) C == python."""
    def mk(s):
        s = s.replace(" ", "")
        pos = [0]

        def parse():
            lab = ""
            while pos[0] < len(s) and s[pos[0]] not in "(),":
                lab += s[pos[0]]; pos[0] += 1
            ch = []
            if pos[0] < len(s) and s[pos[0]] == "(":
                pos[0] += 1
                while True:
                    ch.append(parse())
                    if s[pos[0]] == ",":
                        pos[0] += 1
                    else:
                        break
                assert s[pos[0]] == ")"; pos[0] += 1
            return (lab, ch)
        return parse()

    f1, f2 = flatten(mk("f(d(a,c(b)),e)")), flatten(mk("f(c(d(a,b)),e)"))
    assert ted_py(f1, f2) == 2
    assert ted_py(f1, f1) == 0
    if _C_TED is not None:
        rng = random.Random(17)

        def rand_tree(depth=0):
            lab = rng.choice("abcdef")
            n = 0 if depth > 3 or rng.random() < 0.3 else rng.randint(1, 3)
            return (lab, [rand_tree(depth + 1) for _ in range(n)])
        for _ in range(200):
            fa, fb = flatten(rand_tree()), flatten(rand_tree())
            assert _C_TED(fa, fb) == ted_py(fa, fb)
    return True


# ------------------------------------------------------------------ AST-PULL / novelty
def ast_pull(gen_code: str, art_code: str):
    """Normalized AST distance of one generation vs one artifact, or None if uncomputable.

    Also returns the lexical PULL (1 - difflib ratio) for side-by-side reporting.
    """
    lex = 1.0 - difflib.SequenceMatcher(None, gen_code, art_code).ratio()
    ta, tb = canon_tree(art_code), canon_tree(gen_code)
    if ta is None or tb is None:
        return None, lex
    fa, fb = flatten(ta), flatten(tb)
    if len(fa[0]) > NODE_CAP or len(fb[0]) > NODE_CAP:
        return None, lex
    d = ted(fa, fb)
    return d / (len(fa[0]) + len(fb[0])), lex


def novelty_min_ast(passing_codes, failure_pool, rng: random.Random,
                    subsample: int = 12, max_passing: int = 3):
    """Min AST-PULL of a recovered problem's passing solutions vs its failure pool.

    Replicates the frozen validation routine exactly: the failure pool is subsampled to
    <= `subsample` with the SHARED, seed-17 rng (call order matters, so pass one rng across
    all recovered problems in the recovered-qid order); only the first `max_passing`
    passing solutions are considered; the reported novelty is the minimum over all
    (passing solution x pooled failure) AST distances, rounded to 3 decimals.
    """
    fl = [c for c in failure_pool if c]
    if len(fl) > subsample:
        fl = rng.sample(fl, subsample)
    ds = []
    for pc in [c for c in passing_codes if c][:max_passing]:
        for fc in fl:
            d, _lex = ast_pull(pc, fc)
            if d is not None:
                ds.append(d)
    return round(min(ds), 3) if ds else None
