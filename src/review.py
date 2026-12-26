"""Manual review (Phase 9): blinded export of passing-but-not-reference patches, and Cohen's kappa.

  python -m src.review export [--max-items 60] [--out-dir outputs/review] [--force]
  python -m src.review kappa  [--a outputs/review/review_sheet_A.csv] [--b outputs/review/review_sheet_B.csv]
  python -m src.review export-wide [--max-items 60] [--force]      (second study: outputs/v2/review/)
  python -m src.review kappa --a outputs/v2/review/review_sheet_wide_A.csv --b outputs/v2/review/review_sheet_wide_B.csv \
      --key outputs/v2/review/review_key_wide.csv --out-dir outputs/v2/review

Export
- Candidates: every sample with ``needs_review`` (pass and not ast_equal_ref, 5.8) in metrics.csv, with
  its code from the latest complete sample set in raw_outputs.jsonl (as in metrics.py).
- Unique patch = (program, variant, normalised code (5.1), i.e. ``ast.unparse`` of the normalised AST).
  Identical patches from other samples, models or conditions are one item; every occurrence is kept
  in the key file, so one verdict covers all of them.
- Selection, at most ``max_items``, stratified by condition: each condition gets an equal quota
  (max_items // 4, remainder to C0, C1, ... in order). Within a condition, items in which that
  condition occurs are taken in seeded md5 order (md5(seed | program | variant | code)). A condition
  with fewer items than its quota gives its unused slots to the others, round-robin. Shortfalls are
  logged and reported.
- Blinding: the sheets show program, variant, the buggy program, the reference fix, the patch and a
  diff, but never the condition, the model, the evidence or the sample id. Items are ordered by
  md5(seed | item key), not by condition, and numbered R01, R02, ...
- Two IDENTICAL sheets (review_sheet_A.csv, review_sheet_B.csv) with EMPTY ``verdict`` and
  ``notes`` columns. Allowed verdicts: correct / wrong / unclear. ``review_items.md`` shows the same
  items in a readable form. ``review_key.csv`` maps review_id -> occurrences (model, condition,
  sample) and must not be opened by the reviewers before both sheets are done.

Kappa
- Cohen's kappa = (p_o - p_e) / (1 - p_e) over the three verdict categories, with p_o the share of
  items with the same verdict and p_e = sum over categories of p_A(c) * p_B(c). NaN if p_e == 1.
- Refuses to run if a verdict is empty or invalid, or if the two sheets do not hold the same items.
- Also reports raw agreement, the 3x3 confusion table and, from the key file, the verdict counts per
  condition for items on which both reviewers agree (counts only, no new metric).
"""
from __future__ import annotations

import argparse
import csv
import difflib
import io
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from src.common import OUTPUTS, get_logger, md5_hex, read_jsonl, start_script, write_json
from src.generate import load_complete_sets
from src.normalize import normalize_code

LOG = get_logger("esapr.review")
REVIEW_DIR = OUTPUTS / "review"
CONDITIONS = ("C0", "C1", "C2", "C3")
VERDICTS = ("correct", "wrong", "unclear")
SHEET_COLUMNS = ("review_id", "program", "variant", "verdict", "notes",
                 "patch_diff", "patch_code", "buggy_code", "reference_code")
SEED = 42


# =========================================================================== candidates

def _truthy(v: Any) -> bool:
    return str(v).strip().lower() == "true"


def load_candidates(metrics_path: Path, raw_path: Path, tasks_path: Path) -> List[Dict[str, Any]]:
    """One dict per needs_review sample: model, program, variant, condition, sample_idx, task_id,
    code, normalised code, plus the task's buggy and reference code."""
    tasks = {t["task_id"]: t for t in read_jsonl(tasks_path)}
    with open(metrics_path, encoding="utf-8", newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if _truthy(r["needs_review"])]
    by_model: Dict[str, Dict[str, List[Dict[str, Any]]]] = {}
    out = []
    for r in rows:
        model = r["model"]
        if model not in by_model:
            by_model[model] = load_complete_sets(raw_path, model)
        task_id = f"{r['program']}|{r['variant']}|{r['condition']}"
        sample = by_model[model][task_id][int(r["sample_idx"])]
        assert int(sample["sample_idx"]) == int(r["sample_idx"])
        t = tasks[task_id]
        out.append({"model": model, "program": r["program"], "variant": r["variant"],
                    "condition": r["condition"], "sample_idx": int(r["sample_idx"]), "task_id": task_id,
                    "code": sample["code"], "norm": normalize_code(sample["code"]),
                    "buggy_code": t["buggy_code"], "reference_code": t["reference_code"]})
    return out


def unique_items(cands: Sequence[Dict[str, Any]], seed: int = SEED) -> List[Dict[str, Any]]:
    """Group candidates by (program, variant, normalised code). Each item keeps all occurrences and
    the set of conditions it occurs in. ``order`` = md5(seed | program | variant | normalised code)."""
    groups: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = defaultdict(list)
    for c in cands:
        groups[(c["program"], c["variant"], c["norm"])].append(c)
    items = []
    for (program, variant, norm), occ in groups.items():
        occ = sorted(occ, key=lambda c: (c["condition"], c["model"], c["sample_idx"]))
        items.append({"program": program, "variant": variant, "norm": norm, "occurrences": occ,
                      "conditions": sorted({c["condition"] for c in occ}),
                      "buggy_code": occ[0]["buggy_code"], "reference_code": occ[0]["reference_code"],
                      "order": md5_hex(f"{seed}|{program}|{variant}|{norm}")})
    return sorted(items, key=lambda it: it["order"])


def quotas(max_items: int, conditions: Sequence[str] = CONDITIONS) -> Dict[str, int]:
    """Equal quota per condition; the remainder goes to the first conditions in order."""
    base, extra = divmod(max_items, len(conditions))
    return {c: base + (1 if i < extra else 0) for i, c in enumerate(conditions)}


def select_stratified(items: Sequence[Dict[str, Any]], max_items: int,
                      conditions: Sequence[str] = CONDITIONS) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Pick up to ``max_items`` unique items, stratified by condition (see module docstring).
    Returns (selected items, each with ``stratum``; a report of quotas, picks and shortfalls)."""
    pools = {c: [it for it in items if c in it["conditions"]] for c in conditions}
    q = quotas(min(max_items, len(items)), conditions)
    taken: set = set()
    picked: Dict[str, List[Dict[str, Any]]] = {c: [] for c in conditions}

    def take(c: str) -> bool:
        for it in pools[c]:
            if it["order"] not in taken:
                taken.add(it["order"])
                picked[c].append({**it, "stratum": c})
                return True
        return False

    for c in conditions:
        while len(picked[c]) < q[c] and take(c):
            pass
    shortfall = {c: q[c] - len(picked[c]) for c in conditions if len(picked[c]) < q[c]}
    target = min(max_items, len(items))
    progress = True
    while sum(len(v) for v in picked.values()) < target and progress:
        progress = False
        for c in conditions:
            if sum(len(v) for v in picked.values()) >= target:
                break
            if take(c):
                progress = True
    selected = [it for c in conditions for it in picked[c]]
    report = {"unique_items": len(items), "pool_per_condition": {c: len(pools[c]) for c in conditions},
              "quota_per_condition": q, "selected_per_condition": {c: len(picked[c]) for c in conditions},
              "shortfall_before_refill": shortfall, "selected": len(selected)}
    return selected, report


# =========================================================================== sheets

def patch_diff(buggy: str, patch_norm: str) -> str:
    """Unified diff (normalised buggy -> normalised patch), without the file header lines."""
    lines = list(difflib.unified_diff(buggy.splitlines(), patch_norm.splitlines(), lineterm="", n=2))
    return "\n".join(lines[2:])


def sheet_rows(selected: Sequence[Dict[str, Any]], seed: int = SEED) -> Tuple[List[Dict[str, str]], List[Dict[str, Any]]]:
    """(blinded sheet rows, key rows). Display order = md5(seed | 'sheet' | item order)."""
    ordered = sorted(selected, key=lambda it: md5_hex(f"{seed}|sheet|{it['order']}"))
    width = max(2, len(str(len(ordered))))
    sheet, key = [], []
    for i, it in enumerate(ordered, 1):
        rid = f"R{i:0{width}d}"
        sheet.append({"review_id": rid, "program": it["program"], "variant": it["variant"], "verdict": "",
                      "notes": "", "patch_diff": patch_diff(it["buggy_code"], it["norm"]),
                      "patch_code": it["norm"], "buggy_code": it["buggy_code"],
                      "reference_code": it["reference_code"]})
        for o in it["occurrences"]:
            key.append({"review_id": rid, "stratum": it["stratum"], "program": it["program"],
                        "variant": it["variant"], "model": o["model"], "condition": o["condition"],
                        "sample_idx": o["sample_idx"], "task_id": o["task_id"], "item_md5": it["order"]})
    return sheet, key


def sheet_text(rows: Sequence[Dict[str, Any]], columns: Sequence[str]) -> str:
    """CSV text (LF line ends, every field quoted)."""
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, fieldnames=list(columns), quoting=csv.QUOTE_ALL, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def items_markdown(sheet: Sequence[Dict[str, str]]) -> str:
    """Readable view of the sheet items (same content, same ids)."""
    out = ["# Manual review items", "",
           "Judge each PATCH: is it a correct fix of the buggy program (same behaviour as the reference",
           "for all valid inputs)? It passes the provided tests but differs from the reference. Write",
           "`correct`, `wrong` or `unclear` in the `verdict` column of YOUR sheet. Do not discuss items",
           "with the other reviewer and do not open review_key.csv until both sheets are done.", ""]
    for r in sheet:
        out += [f"## {r['review_id']}: {r['program']} ({r['variant']})", "",
                "Diff, buggy -> patch:", "```diff", r["patch_diff"], "```", "",
                "Patch:", "```python", r["patch_code"], "```", "",
                "Reference fix:", "```python", r["reference_code"], "```", "",
                "Buggy program:", "```python", r["buggy_code"], "```", ""]
    return "\n".join(out)


def _write_text(path: Path, text: str, force: bool, bom: bool = False) -> None:
    """Write text (UTF-8, LF). Refuses to replace a different existing file unless ``force``."""
    data = ("\ufeff" if bom else "") + text
    if path.exists() and not force:
        if path.read_text(encoding="utf-8") != data:
            raise SystemExit(f"{path} exists and differs (a filled-in sheet?). Use --force to replace it.")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(data)


def export(metrics_path: Path, raw_path: Path, tasks_path: Path, out_dir: Path,
           max_items: int = 60, force: bool = False) -> Dict[str, Any]:
    """Write review_sheet_A.csv, review_sheet_B.csv (identical, empty verdicts), review_items.md,
    review_key.csv and review_export.json. Returns the export report."""
    cands = load_candidates(metrics_path, raw_path, tasks_path)
    items = unique_items(cands)
    selected, report = select_stratified(items, max_items)
    sheet, key = sheet_rows(selected)
    text = sheet_text(sheet, SHEET_COLUMNS)
    for name in ("review_sheet_A.csv", "review_sheet_B.csv"):
        _write_text(out_dir / name, text, force, bom=True)   # BOM so Excel reads UTF-8
    _write_text(out_dir / "review_items.md", items_markdown(sheet), force)
    _write_text(out_dir / "review_key.csv", sheet_text(key, list(key[0].keys()) if key else ["review_id"]), force)
    report.update({"needs_review_samples": len(cands),
                   "samples_per_condition": dict(sorted(Counter(c["condition"] for c in cands).items())),
                   "selected_programs": len({it["program"] for it in selected}),
                   "selected_per_variant": dict(sorted(Counter(it["variant"] for it in selected).items())),
                   "occurrences_covered": len(key), "max_items": max_items, "seed": SEED})
    write_json(out_dir / "review_export.json", report)
    return report


# =========================================================================== second study: wide passing patches

V2_REVIEW_DIR = OUTPUTS / "v2" / "review"
V2_WIDE_CELLS = ("A_C0", "A_C3", "B_C0", "B_C1", "B_C3", "B_KEEP", "B_NT",
                 "S_MID", "S_ONE", "S_STYLE", "S_WIDE", "S_ZERO")


def load_wide_candidates(metrics_path: Path, raw_path: Path, tasks_path: Path) -> List[Dict[str, Any]]:
    """Second study: one dict per sample that PASSES and has edit_label ``wide`` on a BUGGY target
    (metrics_v2.csv), with its code from the latest complete set in raw_outputs_v2.jsonl. The item's
    ``condition`` is the cell (all buggy-target cells, V2_WIDE_CELLS). Correct targets are left out:
    there the program shown is the reference itself, so "is this a correct fix?" has no buggy program."""
    tasks = {t["task_id"]: t for t in read_jsonl(tasks_path)}
    with open(metrics_path, encoding="utf-8", newline="") as fh:
        rows = [r for r in csv.DictReader(fh)
                if _truthy(r["pass"]) and r["edit_label"] == "wide" and r["target_state"] == "buggy"]
    sets: Dict[str, Dict[str, List[Dict[str, Any]]]] = {}
    out = []
    for r in rows:
        m = r["model"]
        if m not in sets:
            sets[m] = load_complete_sets(raw_path, m)
        sample = sets[m][r["task_id"]][int(r["sample_idx"])]
        assert int(sample["sample_idx"]) == int(r["sample_idx"])
        t = tasks[r["task_id"]]
        out.append({"model": m, "program": r["program"], "variant": r["variant"], "condition": r["cell"],
                    "sample_idx": int(r["sample_idx"]), "task_id": r["task_id"], "code": sample["code"],
                    "norm": normalize_code(sample["code"]), "buggy_code": t["shown_code"],
                    "reference_code": t["reference_code"]})
    return out


def export_wide(metrics_path: Path, raw_path: Path, tasks_path: Path, out_dir: Path = V2_REVIEW_DIR,
                max_items: int = 60, force: bool = False) -> Dict[str, Any]:
    """Second blinded sheet (master prompt section 8): up to ``max_items`` unique wide passing
    patches, stratified over the buggy-target cells with the same rules, blinding and files as
    ``export`` (``*_wide`` names). The key file is gitignored and must not be opened by reviewers."""
    cands = load_wide_candidates(metrics_path, raw_path, tasks_path)
    items = unique_items(cands)
    selected, report = select_stratified(items, max_items, V2_WIDE_CELLS)
    sheet, key = sheet_rows(selected)
    text = sheet_text(sheet, SHEET_COLUMNS)
    for name in ("review_sheet_wide_A.csv", "review_sheet_wide_B.csv"):
        _write_text(out_dir / name, text, force, bom=True)
    _write_text(out_dir / "review_items_wide.md", items_markdown(sheet), force)
    _write_text(out_dir / "review_key_wide.csv", sheet_text(key, list(key[0].keys()) if key else ["review_id"]), force)
    report.update({"wide_passing_samples": len(cands),
                   "samples_per_model_cell": dict(sorted(Counter(f"{c['model']}|{c['condition']}" for c in cands).items())),
                   "selected_programs": len({it["program"] for it in selected}),
                   "selected_per_variant": dict(sorted(Counter(it["variant"] for it in selected).items())),
                   "occurrences_covered": len(key), "max_items": max_items, "seed": SEED})
    write_json(out_dir / "review_export_wide.json", report)
    return report


# =========================================================================== kappa

def read_sheet(path: Path) -> List[Dict[str, str]]:
    """Read a (possibly Excel-saved) sheet: UTF-8 with or without BOM, comma or semicolon."""
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
        LOG.warning("%s is not UTF-8; read as cp1252", path)
    for delim in (",", ";", "\t"):
        rows = list(csv.DictReader(io.StringIO(text, newline=""), delimiter=delim))
        if rows and "review_id" in rows[0] and "verdict" in rows[0]:
            return rows
    raise SystemExit(f"{path}: no review_id/verdict columns found")


def cohen_kappa(a: Sequence[str], b: Sequence[str], categories: Sequence[str] = VERDICTS) -> float:
    """Cohen's kappa = (p_o - p_e) / (1 - p_e); NaN if p_e == 1 (both raters use one category)."""
    n = len(a)
    if n == 0 or n != len(b):
        raise ValueError("need two equally long, non-empty verdict lists")
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[c] / n * cb[c] / n for c in categories)
    if pe == 1:
        return float("nan")
    return (po - pe) / (1 - pe)


def check_sheets(rows_a: Sequence[Dict[str, str]], rows_b: Sequence[Dict[str, str]]) -> Tuple[List[str], List[str], List[str]]:
    """Validate both sheets; return (review_ids, verdicts A, verdicts B) in review_id order.
    Raises SystemExit listing every empty or invalid verdict and every mismatched item."""
    errors = []
    va = {r["review_id"].strip(): r["verdict"].strip().lower() for r in rows_a}
    vb = {r["review_id"].strip(): r["verdict"].strip().lower() for r in rows_b}
    if set(va) != set(vb):
        errors.append(f"different items: only in A {sorted(set(va) - set(vb))}, only in B {sorted(set(vb) - set(va))}")
    for name, v in (("A", va), ("B", vb)):
        bad = sorted(k for k, x in v.items() if x not in VERDICTS)
        if bad:
            errors.append(f"sheet {name}: empty or invalid verdict for {bad} (allowed: {', '.join(VERDICTS)})")
    ra = {r["review_id"].strip(): r for r in rows_a}
    rb = {r["review_id"].strip(): r for r in rows_b}
    for k in sorted(set(ra) & set(rb)):
        if (ra[k].get("program"), ra[k].get("variant")) != (rb[k].get("program"), rb[k].get("variant")):
            errors.append(f"{k}: program/variant differ between the sheets")
    if errors:
        raise SystemExit("cannot compute kappa:\n  " + "\n  ".join(errors))
    ids = sorted(va)
    return ids, [va[i] for i in ids], [vb[i] for i in ids]


def kappa_report(sheet_a: Path, sheet_b: Path, key_path: Optional[Path]) -> Dict[str, Any]:
    """Kappa, raw agreement, confusion table and agreed verdicts per condition (from the key)."""
    ids, a, b = check_sheets(read_sheet(sheet_a), read_sheet(sheet_b))
    confusion = {x: {y: sum(1 for p, q in zip(a, b) if p == x and q == y) for y in VERDICTS} for x in VERDICTS}
    rep: Dict[str, Any] = {"items": len(ids), "cohen_kappa": cohen_kappa(a, b),
                           "raw_agreement": sum(x == y for x, y in zip(a, b)) / len(ids),
                           "verdicts_A": dict(Counter(a)), "verdicts_B": dict(Counter(b)),
                           "confusion_rows_A_cols_B": confusion}
    if key_path is not None and key_path.exists():
        with open(key_path, encoding="utf-8", newline="") as fh:
            key = list(csv.DictReader(fh))
        agreed = {i: x for i, x, y in zip(ids, a, b) if x == y}
        per: Dict[str, Counter] = defaultdict(Counter)
        for k in key:          # every occurrence of an item counts in its own condition
            if k["review_id"] in agreed:
                per[f"{k['model']}|{k['condition']}"][agreed[k["review_id"]]] += 1
        rep["agreed_verdict_occurrences_by_model_condition"] = {k: dict(v) for k, v in sorted(per.items())}
        rep["disagreed_items"] = sorted(i for i, x, y in zip(ids, a, b) if x != y)
    return rep


# =========================================================================== CLI

def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["export", "export-wide", "kappa"])
    ap.add_argument("--metrics", default=str(OUTPUTS / "metrics.csv"))
    ap.add_argument("--raw", default=str(OUTPUTS / "raw_outputs.jsonl"))
    ap.add_argument("--tasks", default=str(OUTPUTS / "tasks.jsonl"))
    ap.add_argument("--out-dir", default=str(REVIEW_DIR))
    ap.add_argument("--max-items", type=int, default=60)
    ap.add_argument("--force", action="store_true", help="export: replace existing (possibly filled) sheets")
    ap.add_argument("--a", default=str(REVIEW_DIR / "review_sheet_A.csv"))
    ap.add_argument("--b", default=str(REVIEW_DIR / "review_sheet_B.csv"))
    ap.add_argument("--key", default=str(REVIEW_DIR / "review_key.csv"))
    args = ap.parse_args(argv)
    start_script("review")
    if args.step == "export":
        rep = export(Path(args.metrics), Path(args.raw), Path(args.tasks), Path(args.out_dir),
                     args.max_items, args.force)
        print(json.dumps(rep, indent=2))
        print(f"wrote 2 identical sheets, review_items.md and review_key.csv to {args.out_dir}")
    elif args.step == "export-wide":
        v2 = OUTPUTS / "v2"
        rep = export_wide(v2 / "metrics_v2.csv", v2 / "raw_outputs_v2.jsonl", v2 / "tasks_v2.jsonl",
                          V2_REVIEW_DIR, args.max_items, args.force)
        print(json.dumps(rep, indent=2))
        print(f"wrote 2 identical sheets, review_items_wide.md and review_key_wide.csv to {V2_REVIEW_DIR}")
    else:
        rep = kappa_report(Path(args.a), Path(args.b), Path(args.key))
        write_json(Path(args.out_dir) / "kappa.json", rep)
        print(json.dumps(rep, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
