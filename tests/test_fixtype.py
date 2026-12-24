"""Phase 2: fix-type classifier (PROTOCOL 5.2), one toy case per type plus edge cases."""
from __future__ import annotations

import pytest

from src.fixtype import classify_fix, patch_fixtype, reference_fixtypes

BASE = """
def f(xs, n):
    total = 0
    for x in xs:
        if x > n:
            total += x
    return total
"""


def _ft(buggy: str, fixed: str):
    return classify_fix(buggy, fixed)


def test_operator():
    ft = _ft(BASE, BASE.replace("x > n", "x >= n"))
    # x > n is an If test, but "operator" comes first in the rule order.
    assert ft.primary == "operator" and ft.all_types == ["operator"]


def test_operator_augassign():
    assert _ft(BASE, BASE.replace("total += x", "total -= x")).primary == "operator"


def test_constant():
    ft = _ft(BASE, BASE.replace("total = 0", "total = 1"))
    assert ft.primary == "constant"


def test_condition_if_test():
    assert _ft(BASE, BASE.replace("if x > n:", "if x > n and x:")).primary == "condition"


def test_condition_while_test():
    b = "def g(q):\n    while True:\n        q.pop()\n"
    assert _ft(b, b.replace("while True:", "while q:")).primary == "condition"


def test_condition_ternary_test():
    b = "def g(a, b):\n    return a if a > b else b\n"
    assert _ft(b, b.replace("if a > b", "if a > b + 1")).primary == "condition"


def test_condition_for_iterable():
    ft = _ft(BASE, BASE.replace("for x in xs:", "for x in xs[1:]:"))
    assert ft.primary == "condition"


def test_call_or_argument_changed_argument():
    b = "def g(a, b):\n    return h(a, b)\n"
    assert _ft(b, b.replace("h(a, b)", "h(b, a)")).primary == "call_or_argument"


def test_call_or_argument_added_call():
    b = "def g(a, b):\n    m = a + b\n    return m\n"
    assert _ft(b, b.replace("m = a + b", "m = max(a, a + b)")).primary == "call_or_argument"


def test_other():
    b = "def g(a, b):\n    return a + b\n"
    assert _ft(b, b.replace("return a + b", "return [a]")).primary == "other"


def test_insert():
    ft = _ft(BASE, BASE.replace("    return total", "    total = abs(total)\n    return total"))
    assert ft.primary == "insert" and ft.all_types == ["insert"]
    assert ft.buggy_statements == [] and ft.fixed_statements == ["total = abs(total)"]


def test_delete():
    ft = _ft(BASE, BASE.replace("            total += x\n", "            pass\n").replace(
        "    total = 0\n", ""))
    assert "delete" in ft.all_types and ft.primary == "delete"


def test_no_change_and_docstrings_ignored():
    with_doc = BASE + '\n"""A docstring that differs."""\n'
    ft = _ft(BASE, with_doc)
    assert ft.primary == "no_change" and ft.all_types == []


def test_header_only_body_change_does_not_mark_header():
    b = "def g(x):\n    if x:\n        y = 1\n        return y\n    return 0\n"
    ft = _ft(b, b.replace("y = 1", "y = 2"))
    assert ft.primary == "constant"
    assert ft.buggy_statements == ["y = 1"]


def test_priority_and_all_types():
    fixed = BASE.replace("total = 0", "total = 1").replace("    return total", "    print(1)\n    return total")
    ft = _ft(BASE, fixed)
    assert ft.all_types == ["insert", "constant"]
    assert ft.primary == "insert"


def test_dedent_is_a_change():
    b = "def g(xs):\n    for x in xs:\n        r = x\n        return r\n"
    f = "def g(xs):\n    for x in xs:\n        r = x\n    return r\n"
    assert _ft(b, f).primary != "no_change"


def test_patch_fixtype_special_values():
    assert patch_fixtype(BASE, "def f(:\n") == "unparseable"
    assert patch_fixtype(BASE, "") == "unparseable"
    assert patch_fixtype(BASE, BASE + "\n# comment only\n") == "no_change"
    assert patch_fixtype(BASE, BASE.replace("x > n", "x < n")) == "operator"


def test_overrides_apply_and_are_counted(tmp_path):
    fx = tmp_path / "fixtypes.csv"
    fx.write_text("program,primary,all_types,buggy_statement,fixed_statement\n"
                  "a,other,other,x,y\nb,operator,operator,x,y\n", encoding="utf-8")
    ov = tmp_path / "override.csv"
    ov.write_text("program,primary,reason\na,call_or_argument,checked by hand\n", encoding="utf-8")
    labels, changed = reference_fixtypes(fx, ov)
    assert labels == {"a": "call_or_argument", "b": "operator"} and changed == 1
    ov.write_text("program,primary,reason\nzzz,other,typo\n", encoding="utf-8")
    with pytest.raises(ValueError):
        reference_fixtypes(fx, ov)
