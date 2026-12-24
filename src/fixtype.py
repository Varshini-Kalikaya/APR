"""Fix-type classifier (PROTOCOL 5.2) and ``data/fixtypes.csv``.

Definition, as implemented:
- Both programs are NORMALISED first (5.1).
- Each program is flattened, in source order (pre-order), into statement units. A compound
  statement (def, class, if, while, for, with, try, except-handler, match) is represented by its
  HEADER only: its statement lists (body, orelse, finalbody, handlers, cases) are emptied, and its
  child statements become units of their own. A unit's alignment key is ``(depth, ast.dump(header))``,
  so a statement that moves into or out of a block counts as changed.
- Units are aligned in order with ``difflib.SequenceMatcher`` (autojunk off).
  * an ``insert`` block (units only added)   -> insert
  * a ``delete`` block (units only removed)  -> delete
  * a ``replace`` block: units are paired in order; each pair gets the FIRST label that applies:
      operator          every difference is an operator node field: BinOp.op, BoolOp.op,
                        UnaryOp.op, Compare.ops, AugAssign.op
      constant          every difference is a Constant value
      condition         some difference lies inside an If or While test, a ternary (IfExp) test,
                        or a For iterable (For/AsyncFor statement ``iter``)
      call_or_argument  some difference lies inside a Call's function or its (keyword) arguments,
                        or the statement's multiset of calls (function + arguments) changed,
                        i.e. a call was added, removed or replaced
      other             otherwise
    If a replace block has more units on one side, the leftover units count as insert or delete.
- ``all_types`` = sorted set of all labels found. ``primary`` = first of
  insert, delete, operator, constant, condition, call_or_argument, other.
- Identical normalised programs give primary ``no_change`` (used for model patches, 5.8).

Usage: python -m src.fixtype     (writes data/fixtypes.csv for all programs included by sanity)
"""
from __future__ import annotations

import ast
import copy
import csv
import difflib
import json
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from src.common import DATA, OUTPUTS, get_logger, quixbugs_dir, start_script
from src.normalize import normalize_code

LOG = get_logger("fixtype")

PRIORITY: Tuple[str, ...] = ("insert", "delete", "operator", "constant", "condition",
                             "call_or_argument", "other")
FIXTYPES_CSV = DATA / "fixtypes.csv"
OVERRIDE_CSV = DATA / "fixtypes_override.csv"

_STMT_LIST_FIELDS = ("body", "orelse", "finalbody", "handlers", "cases")
_OPERATOR_FIELDS = {(ast.BinOp, "op"), (ast.BoolOp, "op"), (ast.UnaryOp, "op"),
                    (ast.Compare, "ops"), (ast.AugAssign, "op")}
_CONDITION_FIELDS = ((ast.If, "test"), (ast.While, "test"), (ast.IfExp, "test"),
                     (ast.For, "iter"), (ast.AsyncFor, "iter"))
_CALL_FIELDS = ("func", "args", "keywords")

PathT = List[Tuple[ast.AST, str]]  # (node, field) steps from the unit root to a difference


# --------------------------------------------------------------------------- statement units

@dataclass
class Unit:
    """One statement (header only for compound statements) at a nesting depth."""
    depth: int
    node: ast.AST
    key: str = field(init=False)

    def __post_init__(self) -> None:
        self.key = f"{self.depth}:{ast.dump(self.node)}"

    def text(self) -> str:
        """Source text of the unit (headers print without their body)."""
        try:
            return ast.unparse(self.node).strip().replace("\n", " ")
        except Exception:  # pragma: no cover - unparse of an odd header
            return ast.dump(self.node)


def _is_unit(node: ast.AST) -> bool:
    return isinstance(node, (ast.stmt, ast.ExceptHandler, getattr(ast, "match_case", ())))


def header(node: ast.AST) -> ast.AST:
    """Copy of ``node`` with every statement-list field emptied (its header only)."""
    h = copy.copy(node)
    for f in _STMT_LIST_FIELDS:
        if isinstance(getattr(h, f, None), list):
            setattr(h, f, [])
    return h


def flatten(tree: ast.AST) -> List[Unit]:
    """Pre-order list of statement units of a module (see module docstring)."""
    units: List[Unit] = []

    def visit(stmts: Sequence[ast.AST], depth: int) -> None:
        for s in stmts:
            if not _is_unit(s):
                continue
            units.append(Unit(depth, header(s)))
            for f in _STMT_LIST_FIELDS:
                child = getattr(s, f, None)
                if isinstance(child, list):
                    visit(child, depth + 1)

    visit(tree.body, 0)
    return units


# --------------------------------------------------------------------------- pair classification

def diff_paths(a: Any, b: Any, path: Optional[PathT] = None) -> List[PathT]:
    """Every location where two ASTs differ, as (node, field) paths from the root.

    Location attributes (lineno, ...) and ``ctx`` are ignored. A type mismatch or a list-length
    mismatch is reported at the enclosing field; a primitive mismatch at its own field.
    """
    path = path or []
    if type(a) is not type(b):
        return [path]
    if isinstance(a, ast.AST):
        out: List[PathT] = []
        for f in a._fields:
            if f in ("ctx", "type_comment", "kind"):
                continue
            va, vb = getattr(a, f, None), getattr(b, f, None)
            step = path + [(a, f)]
            if isinstance(va, list) and isinstance(vb, list):
                if len(va) != len(vb):
                    out.append(step)
                else:
                    for xa, xb in zip(va, vb):
                        out.extend(diff_paths(xa, xb, step))
            elif isinstance(va, ast.AST) or isinstance(vb, ast.AST):
                out.extend(diff_paths(va, vb, step))
            elif va != vb or type(va) is not type(vb):
                out.append(step)
        return out
    if isinstance(a, list):
        if len(a) != len(b):
            return [path]
        return [p for xa, xb in zip(a, b) for p in diff_paths(xa, xb, path)]
    return [] if (a == b and type(a) is type(b)) else [path]


def _last_is(p: PathT, fields: set) -> bool:
    return bool(p) and any(isinstance(p[-1][0], t) and p[-1][1] == f for t, f in fields)


def _inside(p: PathT, fields: Sequence[Tuple[type, str]]) -> bool:
    return any(isinstance(n, t) and f == ff for n, f in p for t, ff in fields)


def _inside_call(p: PathT) -> bool:
    return any(isinstance(n, ast.Call) and f in _CALL_FIELDS for n, f in p)


def calls_of(node: ast.AST) -> Counter:
    """Multiset of the Call nodes (function + arguments, as ``ast.dump``) in a unit."""
    return Counter(ast.dump(c) for c in ast.walk(node) if isinstance(c, ast.Call))


def calls_differ(buggy: ast.AST, fixed: ast.AST, paths: List[PathT]) -> bool:
    """A Call's function or arguments differ: some difference lies inside a Call's func/args,
    or the multiset of calls changed (a call was added, removed or replaced)."""
    return any(_inside_call(p) for p in paths) or calls_of(buggy) != calls_of(fixed)


def classify_pair(buggy: ast.AST, fixed: ast.AST) -> str:
    """Label for one replaced statement pair: first of operator, constant, condition,
    call_or_argument, other (see module docstring)."""
    paths = diff_paths(buggy, fixed)
    if not paths:  # same node, different depth (moved in or out of a block)
        return "other"
    if all(_last_is(p, _OPERATOR_FIELDS) for p in paths):
        return "operator"
    if all(_last_is(p, {(ast.Constant, "value")}) for p in paths):
        return "constant"
    if any(_inside(p, _CONDITION_FIELDS) for p in paths):
        return "condition"
    if calls_differ(buggy, fixed, paths):
        return "call_or_argument"
    return "other"


# --------------------------------------------------------------------------- program classification

@dataclass
class FixType:
    primary: str
    all_types: List[str]
    buggy_statements: List[str]
    fixed_statements: List[str]


def primary_of(types: Sequence[str]) -> str:
    """First label of ``types`` in PRIORITY order."""
    for t in PRIORITY:
        if t in types:
            return t
    raise ValueError(f"no known fix type in {types}")


def classify_fix(buggy_code: str, fixed_code: str) -> FixType:
    """Fix type of buggy -> fixed. Both are normalised here first. Raises SyntaxError."""
    bu = flatten(ast.parse(normalize_code(buggy_code)))
    fu = flatten(ast.parse(normalize_code(fixed_code)))
    sm = difflib.SequenceMatcher(a=[u.key for u in bu], b=[u.key for u in fu], autojunk=False)
    types: List[str] = []
    b_txt: List[str] = []
    f_txt: List[str] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        b_txt += [u.text() for u in bu[i1:i2]]
        f_txt += [u.text() for u in fu[j1:j2]]
        if tag == "insert":
            types.append("insert")
        elif tag == "delete":
            types.append("delete")
        else:
            n = min(i2 - i1, j2 - j1)
            for k in range(n):
                ub, uf = bu[i1 + k], fu[j1 + k]
                types.append(classify_pair(ub.node, uf.node))
            if i2 - i1 > n:
                types.append("delete")
            if j2 - j1 > n:
                types.append("insert")
    if not types:
        return FixType("no_change", [], [], [])
    return FixType(primary_of(types), sorted(set(types), key=PRIORITY.index), b_txt, f_txt)


def patch_fixtype(buggy_code: str, patch_code: Optional[str]) -> str:
    """5.8 ``patch_fixtype``: 'unparseable' if the patch does not parse, 'no_change' if its
    normalised form equals the buggy one, else the primary fix type of buggy -> patch."""
    try:
        ast.parse(patch_code or "")
        if not (patch_code or "").strip():
            return "unparseable"
    except (SyntaxError, ValueError):
        return "unparseable"
    return classify_fix(buggy_code, patch_code).primary


# --------------------------------------------------------------------------- reference labels

def load_overrides(path: Path = OVERRIDE_CSV) -> Dict[str, Dict[str, str]]:
    """Manual corrections: program -> {primary, reason}. Empty if the file has no rows."""
    if not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if r.get("program", "").strip()]
    out = {}
    for r in rows:
        if r["primary"] not in PRIORITY:
            raise ValueError(f"override for {r['program']}: unknown type {r['primary']!r}")
        out[r["program"].strip()] = {"primary": r["primary"], "reason": r.get("reason", "")}
    return out


def reference_fixtypes(fixtypes_csv: Path = FIXTYPES_CSV,
                       override_csv: Path = OVERRIDE_CSV) -> Tuple[Dict[str, str], int]:
    """Reference primary fix type per program with overrides applied, and the override count.
    Overrides apply to reference fixes only; model patches keep the automatic label."""
    with fixtypes_csv.open(encoding="utf-8", newline="") as fh:
        labels = {r["program"]: r["primary"] for r in csv.DictReader(fh)}
    overrides = load_overrides(override_csv)
    unknown = set(overrides) - set(labels)
    if unknown:
        raise ValueError(f"overrides for unknown programs: {sorted(unknown)}")
    changed = 0
    for prog, o in overrides.items():
        if labels[prog] != o["primary"]:
            changed += 1
        labels[prog] = o["primary"]
    return labels, changed


def included_programs() -> List[str]:
    """Programs with ``included`` true in outputs/sanity_report.json."""
    rep = json.loads((OUTPUTS / "sanity_report.json").read_text(encoding="utf-8"))
    return [r["program"] for r in rep["programs"] if r["included"]]


def main() -> int:
    cfg = start_script("fixtype")
    q = quixbugs_dir(cfg)
    programs = included_programs()
    rows = []
    for p in programs:
        b = (q / "python_programs" / f"{p}.py").read_text(encoding="utf-8")
        c = (q / "correct_python_programs" / f"{p}.py").read_text(encoding="utf-8")
        ft = classify_fix(b, c)
        rows.append({"program": p, "primary": ft.primary, "all_types": ";".join(ft.all_types),
                     "buggy_statement": " || ".join(ft.buggy_statements),
                     "fixed_statement": " || ".join(ft.fixed_statements)})
    FIXTYPES_CSV.parent.mkdir(parents=True, exist_ok=True)
    with FIXTYPES_CSV.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    if not OVERRIDE_CSV.exists():
        OVERRIDE_CSV.write_text("program,primary,reason\n", encoding="utf-8", newline="\n")
    labels, n_changed = reference_fixtypes()
    print(f"wrote {FIXTYPES_CSV} ({len(rows)} programs)")
    print("automatic primary counts:", dict(Counter(r["primary"] for r in rows).most_common()))
    print(f"overrides in {OVERRIDE_CSV.name}: {len(load_overrides())} rows, {n_changed} change a label")
    print("primary counts after overrides:", dict(Counter(labels.values()).most_common()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
