"""Wide donors (PROTOCOL_V2 5.3).

Definitions, exactly:
- Rewrites are applied to a whole normalised program (5.1 of the first study), in this order, to
  EVERY match; nothing else is changed:
  1. ``x += y`` becomes ``x = x + y`` when the target is a plain name (any augmented operator:
     ``x op= y`` becomes ``x = x op y``).
  2. A comparison with exactly one operator from ``< > <= >=`` is flipped: ``a < b`` becomes
     ``b > a`` (``<=`` <-> ``>=``, ``<`` <-> ``>``). Chained comparisons and ``== != is in`` are
     left alone (user's decision, 25 Dec 2026).
  3. ``return <expression>`` becomes ``<name> = <expression>`` followed by ``return <name>``, in every
     statement list (nested functions included). ``<name>`` is ``result``, or ``result_1``,
     ``result_2``, ... if that name already occurs in the donor's buggy OR fixed program, so the
     buggy and fixed rewrites use the same name.
- Wide version = rewrites applied to the donor's FIXED program; style version = the same rewrites
  applied to the donor's BUGGY program.
- A program is a VALID donor iff all hold (edit size = ``edit_scope.edit_size`` in the program's own
  function): buggy -> fixed size is 1; buggy -> wide-fixed size >= 4 (S_WIDE); style-buggy ->
  wide-fixed size is 1 (S_STYLE); the wide-fixed program passes the program's tests; the
  style-buggy program does not pass them (sandbox runs, cached in outputs/v2/donor_runs.jsonl).
- N1 (descriptive only, PROTOCOL_V2 5.9): middle version = rule 1 alone applied to the donor's
  FIXED program. It is AVAILABLE for a donor iff buggy -> middle-fixed size is 2 or 3 and the
  middle-fixed program passes the tests. S_MID is built only for targets whose donor has it.
- Donor of a target = the most similar OTHER program (first-study retriever, ``evidence.ranking``
  over the original normalised buggy programs) whose reference primary fix type differs from the
  target's AND that is a valid donor. Chosen once per program and reused for both variants.

CLI:  python -m src.donors   (writes outputs/v2/donors.csv and outputs/v2/donor_validity.csv)
"""
from __future__ import annotations

import ast
import csv
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from src.common import OUTPUTS, append_jsonl, get_logger, md5_hex, read_jsonl, start_script
from src.edit_scope import edit_size
from src.evidence import ranking, similarity_matrix
from src.normalize import normalize_code

LOG = get_logger("esapr.donors")
V2 = OUTPUTS / "v2"
DONORS_CSV = V2 / "donors.csv"
VALIDITY_CSV = V2 / "donor_validity.csv"
DONOR_RUNS = V2 / "donor_runs.jsonl"
FLIPS = {ast.Lt: ast.Gt, ast.Gt: ast.Lt, ast.LtE: ast.GtE, ast.GtE: ast.LtE}
RULES = (1, 2, 3)
WIDE_MIN = 4
MID_SIZES = (2, 3)
MID_RULES = (1,)
TEST_TIMEOUT_S = 30.0


# =========================================================================== rewrites

def names_in(code: str) -> set:
    """Every identifier bound or used in ``code``: Name ids, arguments, function and class names."""
    out = set()
    for n in ast.walk(ast.parse(code)):
        if isinstance(n, ast.Name):
            out.add(n.id)
        elif isinstance(n, ast.arg):
            out.add(n.arg)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(n.name)
    return out


def fresh_name(*codes: str) -> str:
    """``result`` or the first of ``result_1``, ``result_2``, ... that occurs in none of ``codes``."""
    used = set().union(*(names_in(c) for c in codes))
    name, k = "result", 1
    while name in used:
        name, k = f"result_{k}", k + 1
    return name


class _AugToAssign(ast.NodeTransformer):
    """Rule 1: ``x op= y`` -> ``x = x op y`` for a plain-name target."""

    def visit_AugAssign(self, node: ast.AugAssign) -> ast.AST:
        self.generic_visit(node)
        if not isinstance(node.target, ast.Name):
            return node
        name = node.target.id
        return ast.Assign(targets=[ast.Name(name, ast.Store())],
                          value=ast.BinOp(ast.Name(name, ast.Load()), node.op, node.value))


def _flip_comparisons(tree: ast.AST) -> None:
    """Rule 2: flip every single-operator ``< > <= >=`` comparison in place."""
    for n in ast.walk(tree):
        if isinstance(n, ast.Compare) and len(n.ops) == 1 and type(n.ops[0]) in FLIPS:
            n.left, n.comparators = n.comparators[0], [n.left]
            n.ops = [FLIPS[type(n.ops[0])]()]


def _split_returns(tree: ast.AST, var: str) -> None:
    """Rule 3: ``return e`` -> ``var = e`` + ``return var`` in every statement list."""
    for n in ast.walk(tree):
        for field in ("body", "orelse", "finalbody"):
            stmts = getattr(n, field, None)
            if not (isinstance(stmts, list) and stmts and isinstance(stmts[0], ast.stmt)):
                continue
            new: List[ast.stmt] = []
            for s in stmts:
                if isinstance(s, ast.Return) and s.value is not None:
                    new.append(ast.Assign(targets=[ast.Name(var, ast.Store())], value=s.value))
                    new.append(ast.Return(ast.Name(var, ast.Load())))
                else:
                    new.append(s)
            setattr(n, field, new)


def rewrite(code: str, var: str, rules: Sequence[int] = RULES) -> str:
    """Apply the chosen rewrite rules (1, 2, 3 in that order) to ``code``; normalised output."""
    tree = ast.parse(code)
    if 1 in rules:
        tree = _AugToAssign().visit(tree)
    if 2 in rules:
        _flip_comparisons(tree)
    if 3 in rules:
        _split_returns(tree, var)
    ast.fix_missing_locations(tree)
    return normalize_code(ast.unparse(tree))


# =========================================================================== validity

def first_study_programs(tasks_path: Path = OUTPUTS / "tasks.jsonl") -> Dict[str, Dict[str, str]]:
    """program -> original normalised buggy / fixed code and reference fix type (frozen tasks)."""
    out = {}
    for t in read_jsonl(tasks_path):
        if t["variant"] == "original" and t["condition"] == "C0":
            out[t["program"]] = {"buggy": t["buggy_code"], "fixed": t["reference_code"],
                                 "fixtype": t["reference_fixtype"]}
    return dict(sorted(out.items()))


def _run_job(job: Tuple[str, str, str]) -> Dict[str, Any]:
    key, program, code = job
    from src.run_tests import run_program_tests
    res = run_program_tests(program, code, timeout_s=TEST_TIMEOUT_S)
    return {"key": key, "program": program, "status": res["status"], "runtime_s": res["runtime_s"]}


def test_status(jobs: Sequence[Tuple[str, str]], workers: int = 3,
                runs_path: Path = DONOR_RUNS) -> Dict[str, str]:
    """Sandbox test status of each (program, code), keyed md5(program + newline + code); resumable."""
    done = {r["key"]: r["status"] for r in read_jsonl(runs_path)} if runs_path.exists() else {}
    todo = {}
    for program, code in jobs:
        key = md5_hex(program + "\n" + code)
        if key not in done:
            todo[key] = (key, program, code)
    if todo:
        LOG.info("%d donor test runs to do (%d cached)", len(todo), len(done))
        with ProcessPoolExecutor(max_workers=workers) as ex:
            for res in ex.map(_run_job, list(todo.values())):
                append_jsonl(runs_path, [res])
                done[res["key"]] = res["status"]
    return {md5_hex(p + "\n" + c): done[md5_hex(p + "\n" + c)] for p, c in jobs}


def donor_versions(programs: Dict[str, Dict[str, str]]) -> Dict[str, Dict[str, Any]]:
    """Per program: rewrite name, wide-fixed and style-buggy code, and the three edit sizes."""
    out = {}
    for p, v in programs.items():
        var = fresh_name(v["buggy"], v["fixed"])
        wide, style = rewrite(v["fixed"], var), rewrite(v["buggy"], var)
        mid = rewrite(v["fixed"], var, MID_RULES)
        out[p] = {"var": var, "wide_fixed": wide, "style_buggy": style, "mid_fixed": mid,
                  "size_mid": edit_size(v["buggy"], mid, p),
                  "size_one": edit_size(v["buggy"], v["fixed"], p),
                  "size_wide": edit_size(v["buggy"], wide, p),
                  "size_style": edit_size(style, wide, p)}
    return out


def validity(programs: Dict[str, Dict[str, str]], workers: int = 3,
             runs_path: Path = DONOR_RUNS) -> Dict[str, Dict[str, Any]]:
    """``donor_versions`` plus test statuses and the ``valid`` flag of 5.3."""
    vers = donor_versions(programs)
    jobs = [(p, v[k]) for p, v in vers.items() for k in ("wide_fixed", "style_buggy", "mid_fixed")]
    status = test_status(jobs, workers, runs_path)
    for p, v in vers.items():
        v["wide_fixed_status"] = status[md5_hex(p + "\n" + v["wide_fixed"])]
        v["style_buggy_status"] = status[md5_hex(p + "\n" + v["style_buggy"])]
        v["valid"] = (v["size_one"] == 1 and v["size_wide"] >= WIDE_MIN and v["size_style"] == 1
                      and v["wide_fixed_status"] == "pass" and v["style_buggy_status"] != "pass")
        v["mid_fixed_status"] = status[md5_hex(p + "\n" + v["mid_fixed"])]
        v["mid_available"] = v["valid"] and v["size_mid"] in MID_SIZES and v["mid_fixed_status"] == "pass"
    return vers


def choose_donors(programs: Dict[str, Dict[str, str]], valid: set) -> Dict[str, Optional[Tuple[str, float]]]:
    """target -> (donor, similarity): best-ranked other program with a different reference primary
    fix type that is a valid donor; None if there is none."""
    names = list(programs)
    sims = similarity_matrix(names, [programs[p]["buggy"] for p in names])
    out: Dict[str, Optional[Tuple[str, float]]] = {}
    for t in names:
        out[t] = next(((n, s) for n, s in ranking(t, names, sims)
                       if programs[n]["fixtype"] != programs[t]["fixtype"] and n in valid), None)
        assert out[t] is None or out[t][0] != t, f"donor of {t} is itself"
    return out


# =========================================================================== table

def donor_table(programs: Dict[str, Dict[str, str]], vers: Dict[str, Dict[str, Any]],
                donors: Dict[str, Optional[Tuple[str, float]]]) -> List[Dict[str, Any]]:
    """One row per target: donor, similarity, edit sizes, token length of the four example blocks
    (S_ZERO, S_ONE, S_WIDE, S_STYLE), the length gaps and the rewritten code."""
    from src.prompts_v2 import scope_halves, token_len, evidence_block
    rows = []
    for t, d in donors.items():
        if d is None:
            rows.append({"target": t, "donor": ""})
            continue
        donor, sim = d
        lens = {}
        for cond in ("S_ZERO", "S_ONE", "S_WIDE", "S_STYLE") + (("S_MID",) if vers[donor]["mid_available"] else ()):
            eb, ef = scope_halves(cond, programs[donor], vers[donor])
            lens[cond] = token_len(evidence_block(eb, ef))
        rows.append({
            "target": t, "target_fixtype": programs[t]["fixtype"], "donor": donor,
            "donor_fixtype": programs[donor]["fixtype"], "similarity": round(sim, 6),
            "size_one": vers[donor]["size_one"], "size_wide": vers[donor]["size_wide"],
            "size_style": vers[donor]["size_style"],
            "mid_available": vers[donor]["mid_available"],
            "size_mid": vers[donor]["size_mid"] if vers[donor]["mid_available"] else "",
            **{f"tokens_{c}": n for c, n in lens.items()},
            "gap_wide_vs_one_pct": round(100 * (lens["S_WIDE"] - lens["S_ONE"]) / lens["S_ONE"], 2),
            "gap_wide_vs_style_pct": round(100 * (lens["S_WIDE"] - lens["S_STYLE"]) / lens["S_STYLE"], 2),
            "rewrite_name": vers[donor]["var"],
            "wide_fixed_code": vers[donor]["wide_fixed"], "style_buggy_code": vers[donor]["style_buggy"],
            "mid_fixed_code": vers[donor]["mid_fixed"] if vers[donor]["mid_available"] else "",
        })
    return rows


def write_csv(rows: Sequence[Dict[str, Any]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    cols: List[str] = []
    for r in rows:
        cols += [k for k in r if k not in cols]
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def build(workers: int = 3) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Validity of every program, donor choice, donors.csv and donor_validity.csv. Raises
    SystemExit if a target has no donor (5.3: stop and report)."""
    programs = first_study_programs()
    vers = validity(programs, workers)
    valid = {p for p, v in vers.items() if v["valid"]}
    donors = choose_donors(programs, valid)
    missing = [t for t, d in donors.items() if d is None]
    write_csv([{"program": p, "fixtype": programs[p]["fixtype"],
                **{k: v[k] for k in ("size_one", "size_wide", "size_style", "wide_fixed_status",
                                     "style_buggy_status", "valid", "size_mid", "mid_fixed_status",
                                     "mid_available", "var")}} for p, v in vers.items()],
              VALIDITY_CSV)
    if missing:
        raise SystemExit(f"no valid donor for {missing}")
    rows = donor_table(programs, vers, donors)
    write_csv(rows, DONORS_CSV)
    load = Counter(r["donor"] for r in rows)
    summary = {"programs": len(programs), "valid_donors": len(valid), "targets_with_donor": len(rows),
               "distinct_donors_used": len(load), "max_targets_per_donor": load.most_common(1)[0],
               "n1_targets": [r["target"] for r in rows if r["mid_available"]]}
    return rows, summary


def main(argv: Optional[List[str]] = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workers", type=int, default=3)
    args = ap.parse_args(argv)
    start_script("donors")
    rows, summary = build(args.workers)
    print(summary)
    print(f"wrote {DONORS_CSV} and {VALIDITY_CSV}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
