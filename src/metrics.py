"""Per-sample metrics (PROTOCOL 5.7, 5.8, 5.9) -> outputs/metrics.csv.

All code is NORMALISED (5.1) before entities, tokens or fix types are computed.

Entities (5.7): multiset of ``ast.Name`` ids, ``ast.Attribute`` attrs, called-function names (the
``id`` of a Name callee or the ``attr`` of an Attribute callee, counted in addition to the Name or
Attribute itself), operator class names (every operator node: e.g. "Lt", "Add", "And", "USub") and
Constant values as ``repr()``.
- E_B    = set(entities(buggy))
- E_retr = set(entities(evidence_buggy)) | set(entities(evidence_fixed))
- E_mod  = keys of the positive part of Counter(patch) - Counter(buggy)
- G = |E_mod & E_retr| / |E_mod| ;  H = |E_mod - (E_B | E_retr)| / |E_mod|
- E_mod empty -> G = H = NaN, emod_empty = True. No evidence (C0) -> G = H = NaN.
Per-sample (5.8):
- pass, ast_equal_ref from test_results.jsonl; needs_review = pass and not ast_equal_ref
- patch_fixtype = primary fix type buggy -> patch ("unparseable" / "no_change" special values)
- follow = (patch_fixtype == evidence_fixtype), defined only if evidence_fixtype != reference_fixtype
- misled = follow and not pass (defined where follow is)
- copy = Jaccard(added tokens of patch vs buggy, added tokens of evidence_fixed vs evidence_buggy);
  tokens = the retriever's analyzer (same token_pattern, default lower-casing); added tokens = keys
  of the positive part of the Counter difference; NaN if either set is empty.
Counterfactual (5.9): for C0 rows, follow/misled/copy/G/H computed against the program's C2 and C3
evidence (same variant), suffixes _cf_c2 and _cf_c3.
An unparseable patch has no normalised code: its G, H, copy and emod_empty are NaN (undefined).

Usage: python -m src.metrics [--raw ...] [--results ...] [--out outputs/metrics.csv]
"""
from __future__ import annotations

import argparse
import ast
import math
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from src.common import OUTPUTS, get_logger, read_jsonl, start_script, write_json
from src.evidence import TOKEN_PATTERN
from src.fixtype import patch_fixtype
from src.generate import load_complete_sets
from src.normalize import normalize_code

LOG = get_logger("metrics")
NAN = float("nan")
_OPERATOR_TYPES = (ast.operator, ast.boolop, ast.unaryop, ast.cmpop)


# --------------------------------------------------------------------------- 5.7 entities, G, H

@lru_cache(maxsize=None)
def _normalized(code: str) -> Optional[str]:
    """Normalised code, or None if it does not parse."""
    try:
        return normalize_code(code)
    except (SyntaxError, ValueError, RecursionError):
        return None


@lru_cache(maxsize=None)
def entities(code: str) -> Counter:
    """5.7 entity multiset of (normalised) ``code``. Raises ValueError if it does not parse."""
    norm = _normalized(code)
    if norm is None:
        raise ValueError("unparseable code has no entities")
    c: Counter = Counter()
    for node in ast.walk(ast.parse(norm)):
        if isinstance(node, ast.Name):
            c[node.id] += 1
        elif isinstance(node, ast.Attribute):
            c[node.attr] += 1
        elif isinstance(node, _OPERATOR_TYPES):
            c[type(node).__name__] += 1
        elif isinstance(node, ast.Constant):
            c[repr(node.value)] += 1
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                c[node.func.id] += 1
            elif isinstance(node.func, ast.Attribute):
                c[node.func.attr] += 1
    return c


def positive_keys(a: Counter, b: Counter) -> set:
    """Keys of the positive part of Counter(a) - Counter(b)."""
    return set((a - b).keys())  # Counter subtraction keeps only positive counts


def g_h(patch: str, buggy: str, ev_buggy: Optional[str], ev_fixed: Optional[str]) -> Tuple[float, float, Any]:
    """(G, H, emod_empty) of a patch. NaN, NaN, None if the patch does not parse;
    NaN, NaN, emod_empty if there is no evidence or E_mod is empty."""
    try:
        e_patch = entities(patch)
    except ValueError:
        return NAN, NAN, None
    e_b = entities(buggy)
    e_mod = positive_keys(e_patch, e_b)
    if not e_mod:
        return NAN, NAN, True
    if ev_buggy is None or ev_fixed is None:
        return NAN, NAN, False
    e_retr = set(entities(ev_buggy)) | set(entities(ev_fixed))
    g = len(e_mod & e_retr) / len(e_mod)
    h = len(e_mod - (set(e_b) | e_retr)) / len(e_mod)
    return g, h, False


# --------------------------------------------------------------------------- 5.8 copy

@lru_cache(maxsize=1)
def _analyzer():
    from sklearn.feature_extraction.text import TfidfVectorizer
    return TfidfVectorizer(token_pattern=TOKEN_PATTERN).build_analyzer()


@lru_cache(maxsize=None)
def tokens(code: str) -> Counter:
    """Retriever tokens of (normalised) ``code`` as a multiset. ValueError if unparseable."""
    norm = _normalized(code)
    if norm is None:
        raise ValueError("unparseable code has no tokens")
    return Counter(_analyzer()(norm))


def copy_score(patch: str, buggy: str, ev_buggy: Optional[str], ev_fixed: Optional[str]) -> float:
    """5.8 copy: Jaccard of tokens added by the patch and tokens added by the evidence fix."""
    if ev_buggy is None or ev_fixed is None:
        return NAN
    try:
        added_patch = positive_keys(tokens(patch), tokens(buggy))
    except ValueError:
        return NAN
    added_ev = positive_keys(tokens(ev_fixed), tokens(ev_buggy))
    if not added_patch or not added_ev:
        return NAN
    return len(added_patch & added_ev) / len(added_patch | added_ev)


# --------------------------------------------------------------------------- 5.8 follow / misled

def follow_misled(patch_ft: str, evidence_ft: Optional[str], reference_ft: str,
                  passed: bool) -> Tuple[Any, Any]:
    """(follow, misled); both None (undefined) without evidence or when the evidence has the
    reference's fix type."""
    if evidence_ft is None or evidence_ft == reference_ft:
        return None, None
    follow = patch_ft == evidence_ft
    return follow, (follow and not passed)


def evidence_metrics(patch: str, patch_ft: str, buggy: str, reference_ft: str, passed: bool,
                     ev_buggy: Optional[str], ev_fixed: Optional[str], ev_ft: Optional[str]) -> Dict[str, Any]:
    """follow, misled, copy, G, H (and emod_empty) of one patch against one evidence pair."""
    follow, misled = follow_misled(patch_ft, ev_ft, reference_ft, passed)
    g, h, emod_empty = g_h(patch, buggy, ev_buggy, ev_fixed)
    return {"follow": follow, "misled": misled, "copy": copy_score(patch, buggy, ev_buggy, ev_fixed),
            "G": g, "H": h, "emod_empty": emod_empty}


# --------------------------------------------------------------------------- table

CF_COLS = ("follow", "misled", "copy", "G", "H")


def build_rows(raw_path: Path, results_path: Path, tasks_path: Path) -> List[Dict[str, Any]]:
    """One metrics row per sample of the latest complete sets (all models in ``raw_path``)."""
    tasks = {t["task_id"]: t for t in read_jsonl(tasks_path)}
    results = {(r["task_id"], r["model"], int(r["attempt"]), int(r["sample_idx"])): r
               for r in read_jsonl(results_path)}
    models = sorted({r["model"] for r in read_jsonl(raw_path)})
    out: List[Dict[str, Any]] = []
    missing = 0
    for model in models:
        for task_id, samples in sorted(load_complete_sets(raw_path, model).items()):
            t = tasks[task_id]
            cf = {c: tasks[f"{t['program']}|{t['variant']}|{c}"] for c in ("C2", "C3")} \
                if t["condition"] == "C0" else {}
            for s in samples:
                res = results.get((task_id, model, int(s.get("attempt", 0)), int(s["sample_idx"])))
                if res is None:
                    missing += 1
                    continue
                passed = bool(res["passed"])
                pft = patch_fixtype(t["buggy_code"], s["code"])
                row = {
                    "model": model, "backend": s["backend"], "program": t["program"],
                    "variant": t["variant"], "condition": t["condition"], "sample_idx": int(s["sample_idx"]),
                    "parse_ok": bool(s["parse_ok"]), "status": res["status"], "pass": passed,
                    "ast_equal_ref": bool(res["ast_equal_ref"]),
                    "needs_review": passed and not bool(res["ast_equal_ref"]),
                    "patch_fixtype": pft, "reference_fixtype": t["reference_fixtype"],
                    "evidence_fixtype": t["evidence_fixtype"], "evidence_similarity": t["evidence_similarity"],
                    "is_top1": bool(t["is_top1"]),
                }
                row.update(evidence_metrics(s["code"], pft, t["buggy_code"], t["reference_fixtype"], passed,
                                            t["evidence_buggy"], t["evidence_fixed"], t["evidence_fixtype"]))
                if t["condition"] == "C0":
                    # emod_empty is a property of the patch, not of the evidence: keep it for C0 too.
                    for c, ct in cf.items():
                        m = evidence_metrics(s["code"], pft, t["buggy_code"], t["reference_fixtype"], passed,
                                             ct["evidence_buggy"], ct["evidence_fixed"], ct["evidence_fixtype"])
                        for k in CF_COLS:
                            row[f"{k}_cf_{c.lower()}"] = m[k]
                out.append(row)
    if missing:
        raise SystemExit(f"{missing} samples have no test result yet; run `python -m src.run_tests run` first")
    return out


def reference_emod_empty(tasks_path: Path) -> Dict[str, Any]:
    """How many REFERENCE fixes (original variant) have an empty E_mod, i.e. G cannot score them."""
    progs = sorted({(t["program"], t["buggy_code"], t["reference_code"])
                    for t in read_jsonl(tasks_path) if t["variant"] == "original"})
    empty = [p for p, b, r in progs if g_h(r, b, None, None)[2] is True]
    return {"n_reference_fixes": len(progs), "n_emod_empty": len(empty), "programs": empty}


def summary(rows: List[Dict[str, Any]], tasks_path: Path) -> Dict[str, Any]:
    """Counts that the protocol asks to report (all read from the rows just built)."""
    def frac_nan(key: str, sub: List[Dict[str, Any]]) -> Dict[str, Any]:
        n = sum(1 for r in sub if isinstance(r.get(key), float) and math.isnan(r[key]))
        return {"nan": n, "of": len(sub)}
    ev = [r for r in rows if r["condition"] != "C0"]
    return {
        "rows": len(rows),
        "rows_by_model_condition": dict(sorted(Counter(f"{r['model']}|{r['condition']}" for r in rows).items())),
        "reference_fixes_emod_empty": reference_emod_empty(tasks_path),
        "copy_nan_in_C1_C3": frac_nan("copy", ev),
        "emod_empty_samples": dict(Counter(str(r["emod_empty"]) for r in rows)),
        "unparseable_patches": sum(r["patch_fixtype"] == "unparseable" for r in rows),
        "no_change_patches": sum(r["patch_fixtype"] == "no_change" for r in rows),
        "needs_review_samples": sum(r["needs_review"] for r in rows),
        "follow_defined_in_C1_C3": dict(Counter(f"{r['condition']}:{r['follow'] is not None}" for r in ev)),
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw", default=str(OUTPUTS / "raw_outputs.jsonl"))
    ap.add_argument("--results", default=str(OUTPUTS / "test_results.jsonl"))
    ap.add_argument("--tasks", default=str(OUTPUTS / "tasks.jsonl"))
    ap.add_argument("--out", default=str(OUTPUTS / "metrics.csv"))
    args = ap.parse_args(argv)
    start_script("metrics")
    import pandas as pd
    rows = build_rows(Path(args.raw), Path(args.results), Path(args.tasks))
    cols = ["model", "backend", "program", "variant", "condition", "sample_idx", "parse_ok", "status", "pass",
            "ast_equal_ref", "needs_review", "patch_fixtype", "reference_fixtype", "evidence_fixtype",
            "evidence_similarity", "is_top1", "follow", "misled", "copy", "G", "H", "emod_empty"]
    cols += [f"{k}_cf_{c}" for c in ("c2", "c3") for k in CF_COLS]
    df = pd.DataFrame(rows).reindex(columns=cols)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.out, index=False, lineterminator="\n")
    s = summary(rows, Path(args.tasks))
    out_json = Path(args.out).with_name(Path(args.out).stem + "_summary.json")
    write_json(out_json, s)
    print(f"wrote {args.out} ({len(df)} rows) and {out_json}")
    for k, v in s.items():
        print(f"  {k}: {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
