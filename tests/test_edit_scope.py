"""Edit size and labels (PROTOCOL_V2 5.1) on hand-made programs."""
import pytest

from src.edit_scope import LABELS, edit_label, edit_size

BASE = '''def f(xs):
    """doc"""
    total = 0
    for x in xs:
        if x > 0:
            total += x
    return total
'''


def test_no_change_even_with_new_docstring_and_comment():
    patch = BASE.replace('"""doc"""', '"""other doc"""') + "# comment\n"
    assert edit_label(BASE, patch, "f") == ("unchanged", 0)


def test_one_operator_is_narrow():
    assert edit_label(BASE, BASE.replace("x > 0", "x >= 0"), "f") == ("narrow", 1)


def test_two_separate_statements_are_wide():
    patch = BASE.replace("total = 0", "total = 1").replace("return total", "return total + 1")
    assert edit_size(BASE, patch, "f") == 2
    assert edit_label(BASE, patch, "f")[0] == "wide"


def test_inserted_guard_counts_inserted_units():
    patch = BASE.replace("    total = 0\n", "    if not xs:\n        return 0\n    total = 0\n")
    assert edit_label(BASE, patch, "f") == ("wide", 2)    # `if not xs:` header + `return 0`


def test_body_change_does_not_mark_header():
    patch = BASE.replace("total += x", "total += 2 * x")
    assert edit_label(BASE, patch, "f") == ("narrow", 1)


def test_added_helper_class_and_demo_do_not_count():
    patch = "class Helper:\n    pass\n\n" + BASE + "\nprint(f([1, 2]))\n"
    assert edit_label(BASE, patch, "f") == ("outside", 0)


def test_example_function_pasted_outside_does_not_count():
    patch = BASE + "\ndef g(a, b):\n    return a + b\n"
    assert edit_label(BASE, patch, "f") == ("outside", 0)


def test_nested_function_counts():
    base = "def f(n):\n    def g(k):\n        return k + 1\n    return g(n)\n"
    patch = base.replace("k + 1", "k - 1")
    assert edit_label(base, patch, "f") == ("narrow", 1)


def test_last_top_level_definition_is_used():
    patch = BASE.replace("x > 0", "x >= 0") + "\n" + BASE    # a second, unchanged copy comes last
    assert edit_label(BASE, patch, "f")[0] == "outside"


def test_missing_function_and_unparseable_are_invalid():
    assert edit_label(BASE, "def g(xs):\n    return 0\n", "f") == ("invalid", None)
    assert edit_label(BASE, "def f(:\n", "f") == ("invalid", None)
    assert edit_label(BASE, "", "f") == ("invalid", None)
    with pytest.raises(ValueError):
        edit_size(BASE, "def g():\n    pass\n", "f")


def test_labels_are_exhaustive():
    assert set(LABELS) == {"wide", "narrow", "unchanged", "outside", "invalid"}
