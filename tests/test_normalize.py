"""Phase 1: normalised code (PROTOCOL 5.1)."""
from __future__ import annotations

import ast

from src.normalize import ends_with_docstring, normalize_code


SRC = '''"""module doc"""
# a comment
def f(x):
    """function doc"""
    "another bare string"
    y = "kept, not bare"
    return x + 1  # trailing comment

class C:
    """class doc"""

"""trailing docstring with an alternative solution: def f(x): return x"""
'''


def test_strings_and_comments_removed():
    out = normalize_code(SRC)
    assert "doc" not in out
    assert "bare string" not in out
    assert "comment" not in out
    assert "alternative" not in out
    assert "'kept, not bare'" in out
    ast.parse(out)


def test_empty_body_gets_pass():
    out = normalize_code(SRC)
    tree = ast.parse(out)
    cls = [n for n in tree.body if isinstance(n, ast.ClassDef)][0]
    assert isinstance(cls.body[0], ast.Pass)


def test_nested_bare_strings_removed_and_idempotent():
    src = "def g(n):\n    for i in range(n):\n        'loop note'\n        n -= 1\n    return n\n"
    out = normalize_code(src)
    assert "loop note" not in out
    assert normalize_code(out) == out


def test_ends_with_docstring():
    assert ends_with_docstring(SRC)
    assert not ends_with_docstring("x = 1\n")
