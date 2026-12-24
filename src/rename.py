"""Renamed variant (PROTOCOL 5.3).

Rename only function parameters and local variables; never function names (nested ones too),
globals, imports, builtins, attributes or keyword-argument names.
New name = ``"v_" + md5(name)[:4]``. ONE mapping is built from, and applied to, both the buggy and
the correct program (both normalised, 5.1). If two new names collide (with each other or with a
name already in either program), the hash is lengthened for all names involved and logged.

How the mapping is built (one name-level mapping, so every scope is renamed consistently):
- candidate = a name bound as a parameter (def or lambda), assigned/deleted/loop/with/walrus
  target INSIDE a function, an ``except ... as`` name inside a function, or a comprehension target.
- protected = function and class names, names bound at module or class-body level (globals and
  class attributes), imported names, names declared ``global``, builtins, every keyword-argument
  name used in a call (so ``f(key=...)`` keeps matching ``def f(key)``), and match-pattern names.
- renamed = candidates - protected, over BOTH programs. Attributes (``x.attr``) are never touched.
"""
from __future__ import annotations

import ast
import builtins
from typing import Dict, Iterable, List, Set, Tuple

from src.common import md5_hex
from src.normalize import normalize_code

BUILTIN_NAMES: Set[str] = set(dir(builtins))


class _Collector(ast.NodeVisitor):
    """Collect candidate (local/param) and protected names of one program."""

    def __init__(self) -> None:
        self.candidates: Set[str] = set()
        self.protected: Set[str] = set()
        self.all_names: Set[str] = set()
        self._in_func = False

    # scopes ---------------------------------------------------------------
    def _params(self, args: ast.arguments) -> None:
        for a in [*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg]:
            if a is not None:
                self.candidates.add(a.arg)
                self.all_names.add(a.arg)

    def _function(self, node: ast.AST, body: Iterable[ast.AST]) -> None:
        args: ast.arguments = node.args  # type: ignore[attr-defined]
        for d in [*getattr(node, "decorator_list", []), *args.defaults,
                  *[d for d in args.kw_defaults if d is not None]]:
            self.visit(d)
        self._params(args)
        outer, self._in_func = self._in_func, True
        for stmt in body:
            self.visit(stmt)
        self._in_func = outer

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self.protected.add(node.name)
        self.all_names.add(node.name)
        self._function(node, node.body)

    visit_AsyncFunctionDef = visit_FunctionDef  # type: ignore[assignment]

    def visit_Lambda(self, node: ast.Lambda) -> None:
        self._function(node, [node.body])

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.protected.add(node.name)
        self.all_names.add(node.name)
        for d in [*node.decorator_list, *node.bases, *node.keywords]:
            self.visit(d)
        outer, self._in_func = self._in_func, False  # class body names are attributes
        for stmt in node.body:
            self.visit(stmt)
        self._in_func = outer

    # bindings -------------------------------------------------------------
    def visit_Name(self, node: ast.Name) -> None:
        self.all_names.add(node.id)
        if isinstance(node.ctx, (ast.Store, ast.Del)):
            (self.candidates if self._in_func else self.protected).add(node.id)

    def visit_comprehension(self, node: ast.comprehension) -> None:
        for n in ast.walk(node.target):
            if isinstance(n, ast.Name):
                self.candidates.add(n.id)
                self.all_names.add(n.id)
        self.visit(node.iter)
        for cond in node.ifs:
            self.visit(cond)

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        if node.name:
            self.all_names.add(node.name)
            (self.candidates if self._in_func else self.protected).add(node.name)
        self.generic_visit(node)

    def visit_Import(self, node: ast.Import) -> None:
        for a in node.names:
            name = a.asname or a.name.split(".")[0]
            self.protected.add(name)
            self.all_names.add(name)

    visit_ImportFrom = visit_Import  # type: ignore[assignment]

    def visit_Global(self, node: ast.Global) -> None:
        self.protected.update(node.names)
        self.all_names.update(node.names)

    def visit_keyword(self, node: ast.keyword) -> None:
        if node.arg:
            self.protected.add(node.arg)
            self.all_names.add(node.arg)
        self.visit(node.value)

    def generic_visit(self, node: ast.AST) -> None:
        for attr in ("name", "rest"):  # MatchAs / MatchStar / MatchMapping bindings
            v = getattr(node, attr, None)
            if type(node).__name__.startswith("Match") and isinstance(v, str):
                self.protected.add(v)
                self.all_names.add(v)
        super().generic_visit(node)


def collect(code: str) -> _Collector:
    """Run the collector on (already normalised) code."""
    c = _Collector()
    c.visit(ast.parse(code))
    return c


def new_name(name: str, length: int = 4) -> str:
    """``"v_" + md5(name)[:length]``."""
    return "v_" + md5_hex(name)[:length]


def build_mapping(codes: Iterable[str]) -> Tuple[Dict[str, str], List[str]]:
    """One mapping old -> new for all given programs, and a log of collision fixes.

    Collisions (two old names with the same new name, or a new name equal to an existing name)
    are fixed by lengthening the hash of every name involved by one hex digit, repeatedly.
    """
    cols = [collect(c) for c in codes]
    candidates = set().union(*(c.candidates for c in cols))
    protected = set().union(*(c.protected for c in cols)) | BUILTIN_NAMES
    existing = set().union(*(c.all_names for c in cols))
    names = sorted(candidates - protected)
    length = {n: 4 for n in names}
    log: List[str] = []
    while True:
        mapping = {n: new_name(n, length[n]) for n in names}
        by_new: Dict[str, List[str]] = {}
        for old, new in mapping.items():
            by_new.setdefault(new, []).append(old)
        clashes = {new: olds for new, olds in by_new.items() if len(olds) > 1 or new in existing}
        if not clashes:
            return mapping, log
        for new, olds in sorted(clashes.items()):
            log.append(f"collision on {new}: {sorted(olds)}"
                       + (" (already a name in the program)" if new in existing else "")
                       + f" -> hash length {length[olds[0]] + 1}")
            for o in olds:
                length[o] += 1
            if any(length[o] > 32 for o in olds):
                raise RuntimeError(f"cannot resolve rename collision for {olds}")


class _Renamer(ast.NodeTransformer):
    """Apply a mapping to Name ids, parameter names, except names and nonlocal declarations."""

    def __init__(self, mapping: Dict[str, str]) -> None:
        self.m = mapping

    def visit_Name(self, node: ast.Name) -> ast.AST:
        node.id = self.m.get(node.id, node.id)
        return node

    def visit_arg(self, node: ast.arg) -> ast.AST:
        node.arg = self.m.get(node.arg, node.arg)
        self.generic_visit(node)
        return node

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> ast.AST:
        if node.name:
            node.name = self.m.get(node.name, node.name)
        self.generic_visit(node)
        return node

    def visit_Nonlocal(self, node: ast.Nonlocal) -> ast.AST:
        node.names = [self.m.get(n, n) for n in node.names]
        return node


def apply_mapping(code: str, mapping: Dict[str, str]) -> str:
    """Rename ``code`` (normalised) with ``mapping`` and ``ast.unparse`` it."""
    tree = _Renamer(mapping).visit(ast.parse(code))
    return ast.unparse(ast.fix_missing_locations(tree))


class _FirstAppearance(ast.NodeVisitor):
    """Names in order of first appearance (depth-first, fields in source order)."""

    def __init__(self, wanted: Set[str]) -> None:
        self.wanted = wanted
        self.order: List[str] = []

    def _see(self, name: str) -> None:
        if name in self.wanted and name not in self.order:
            self.order.append(name)

    def visit_Name(self, node: ast.Name) -> None:
        self._see(node.id)

    def visit_arg(self, node: ast.arg) -> None:
        self._see(node.arg)
        self.generic_visit(node)

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        if node.type is not None:
            self.visit(node.type)
        if node.name:
            self._see(node.name)
        for s in node.body:
            self.visit(s)

    def visit_comprehension(self, node: ast.comprehension) -> None:
        # Source order of a comprehension is "elt for target in iter if cond"; the element is
        # visited by the enclosing node first, which matches the text order of the code.
        self.visit(node.target)
        self.visit(node.iter)
        for c in node.ifs:
            self.visit(c)


def alpha_normalize(code: str) -> str:
    """5.8 alpha-normalisation: drop docstrings (normalised code, 5.1), then rename parameters and
    local variables (the same names the renamer would rename) to ``_a0, _a1, ...`` in order of
    first appearance, and return ``ast.dump`` of the result. Raises SyntaxError if unparseable."""
    norm = normalize_code(code)
    col = collect(norm)
    wanted = col.candidates - col.protected - BUILTIN_NAMES
    tree = ast.parse(norm)
    fa = _FirstAppearance(wanted)
    fa.visit(tree)
    mapping = {n: f"_a{i}" for i, n in enumerate(fa.order)}
    return ast.dump(_Renamer(mapping).visit(tree))


def ast_equal(code_a: str, code_b: str) -> bool:
    """True iff both parse and their alpha-normalised ASTs are equal (5.8 ``ast_equal_ref``)."""
    try:
        return alpha_normalize(code_a) == alpha_normalize(code_b)
    except (SyntaxError, ValueError, RecursionError):
        return False


def rename_pair(buggy: str, correct: str) -> Tuple[str, str, Dict[str, str], List[str]]:
    """Renamed (buggy, correct), the shared mapping and the collision log. Inputs are normalised
    here first (5.1), so raw or normalised source both work."""
    b, c = normalize_code(buggy), normalize_code(correct)
    mapping, log = build_mapping([b, c])
    return apply_mapping(b, mapping), apply_mapping(c, mapping), mapping, log
