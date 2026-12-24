"""Normalised code (PROTOCOL 5.1).

Definition: parse the program, remove module, class and function docstrings and every other
bare string statement (an expression statement whose value is a ``str`` constant, at any depth),
then ``ast.unparse``. Comments disappear because the AST does not keep them.

If removing strings leaves a block that Python requires to be non-empty, a single ``pass`` is
inserted there so the result still parses (logged in ASSUMPTIONS.md).
"""
from __future__ import annotations

import ast
from typing import List


def is_bare_string(stmt: ast.stmt) -> bool:
    """True if ``stmt`` is an expression statement holding only a ``str`` constant."""
    return (
        isinstance(stmt, ast.Expr)
        and isinstance(stmt.value, ast.Constant)
        and isinstance(stmt.value.value, str)
    )


class _StringStripper(ast.NodeTransformer):
    """Remove bare string statements from every statement list in the tree."""

    def generic_visit(self, node: ast.AST) -> ast.AST:
        super().generic_visit(node)
        for field, value in ast.iter_fields(node):
            if isinstance(value, list) and value and all(isinstance(v, ast.stmt) for v in value):
                kept: List[ast.stmt] = [s for s in value if not is_bare_string(s)]
                if not kept and field == "body" and not isinstance(node, ast.Module):
                    kept = [ast.Pass()]
                setattr(node, field, kept)
        # A try with no handlers needs a non-empty finally block.
        if isinstance(node, ast.Try) and not node.handlers and not node.finalbody:
            node.finalbody = [ast.Pass()]
        return node


def strip_strings(tree: ast.AST) -> ast.AST:
    """Return ``tree`` with all bare string statements removed (mutates and returns it)."""
    tree = _StringStripper().visit(tree)
    return ast.fix_missing_locations(tree)


def normalize_code(source: str) -> str:
    """Normalised code: parse, drop all bare string statements, ``ast.unparse``.

    Raises ``SyntaxError`` if ``source`` does not parse.
    """
    tree = ast.parse(source)
    return ast.unparse(strip_strings(tree))


def count_module_strings(source: str) -> int:
    """Number of bare string statements at module level (used for the section 4 facts)."""
    return sum(1 for s in ast.parse(source).body if is_bare_string(s))


def ends_with_docstring(source: str) -> bool:
    """True if the last module-level statement is a bare string."""
    body = ast.parse(source).body
    return bool(body) and is_bare_string(body[-1])
