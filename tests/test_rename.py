"""Phase 3: renamer (PROTOCOL 5.3). The toy programs here are our own code, so exec is safe."""
from __future__ import annotations

import ast
import itertools

from src.common import md5_hex
from src.rename import apply_mapping, build_mapping, new_name, rename_pair


def _names(code: str) -> set:
    tree = ast.parse(code)
    return ({n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
            | {a.arg for a in ast.walk(tree) if isinstance(a, ast.arg)})


def _run(code: str, fn: str, *args):
    ns: dict = {}
    exec(compile(code, "<toy>", "exec"), ns)  # our own toy code, not model output
    return ns[fn](*args)


TOY = """
LIMIT = 10

def toy(arr, k):
    total = 0
    for x in arr:
        if x < LIMIT:
            total += max(x, k)
    return total
"""


def test_toy_function():
    rb, rc, mapping, log = rename_pair(TOY, TOY)
    assert set(mapping) == {"arr", "k", "total", "x"}
    assert mapping["arr"] == "v_" + md5_hex("arr")[:4] == new_name("arr")
    names = _names(rb)
    assert "toy" in rb and "LIMIT" in names and "max" in names  # function, global, builtin kept
    assert not {"arr", "k", "total", "x"} & names
    assert rb == rc and not log
    assert _run(rb, "toy", [1, 5, 20], 3) == _run(TOY, "toy", [1, 5, 20], 3) == 8


NESTED = """
def outer(arr):
    def helper(lo, hi):
        if lo >= hi:
            return lo
        mid = (lo + hi) // 2
        return helper(lo, mid)
    count = len(arr)
    return helper(0, count)
"""


def test_nested_function():
    rb, _, mapping, _ = rename_pair(NESTED, NESTED)
    assert "helper" not in mapping and "outer" not in mapping
    assert {"arr", "lo", "hi", "mid", "count"} == set(mapping)
    assert "def helper(" in rb and "helper(" in rb.split("def helper")[1]
    assert _run(rb, "outer", [1, 2, 3, 4]) == _run(NESTED, "outer", [1, 2, 3, 4])


COMP = """
def squares(n):
    return [i * i for i in range(n) if i % 2 == 0] + list({j for j in range(n)})
"""


def test_comprehension_variable():
    rb, _, mapping, _ = rename_pair(COMP, COMP)
    assert {"n", "i", "j"} == set(mapping)
    assert not {"i", "j", "n"} & _names(rb)
    assert _run(rb, "squares", 5) == _run(COMP, "squares", 5)


KW = """
def pick(items, key):
    return sorted(items, key=key, reverse=True)

def main(xs):
    return pick(xs, key=abs)
"""


def test_keyword_argument_names_kept():
    rb, _, mapping, _ = rename_pair(KW, KW)
    # 'key' is a keyword-argument name, so the parameter 'key' is protected too:
    # renaming it would break the call pick(xs, key=abs).
    assert "key" not in mapping and "reverse" not in mapping
    assert "key=" in rb and "reverse=True" in rb
    assert {"items", "xs"} == set(mapping)
    assert _run(rb, "main", [-3, 1, 2]) == _run(KW, "main", [-3, 1, 2]) == [-3, 2, 1]


def test_attributes_imports_and_globals_kept():
    code = ("import math\nfrom collections import deque as dq\nseen = set()\n"
            "def f(node):\n    q = dq([node])\n    node.successor = math.pi\n    seen.add(q)\n    return node.value\n")
    rb, _, mapping, _ = rename_pair(code, code)
    assert set(mapping) == {"node", "q"}
    assert ".successor" in rb and ".value" in rb and "math.pi" in rb and "dq(" in rb and "seen.add" in rb


def test_one_mapping_for_buggy_and_correct():
    buggy = "def f(a, b):\n    return a - b\n"
    correct = "def f(a, b):\n    tmp = b\n    return a - tmp\n"
    rb, rc, mapping, _ = rename_pair(buggy, correct)
    assert set(mapping) == {"a", "b", "tmp"}
    assert mapping["a"] in rb and mapping["a"] in rc and mapping["tmp"] in rc


def test_collision_lengthens_hash_for_both():
    # Find two identifiers whose md5 prefixes collide at 4 hex digits (birthday search).
    seen = {}
    pair = None
    for i in itertools.count():
        name = f"n{i}"
        h = md5_hex(name)[:4]
        if h in seen:
            pair = (seen[h], name)
            break
        seen[h] = name
    a, b = pair
    code = f"def f({a}, {b}):\n    return {a} - {b}\n"
    mapping, log = build_mapping([code])
    assert len(mapping[a]) > 6 and len(mapping[b]) > 6
    assert mapping[a] != mapping[b]
    assert log and "collision" in log[0]
    renamed = apply_mapping(code, mapping)
    assert _run(renamed, "f", 5, 3) == 2
