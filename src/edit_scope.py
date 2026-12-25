"""Edit size and edit labels (PROTOCOL_V2 5.1), and the Stage 0 recheck on the first study.

Definitions (5.1), exactly:
- Edit size = number of statements changed inside the TARGET function (the function named after the
  program), including its nested functions. Both programs are normalised (5.1 of the first study),
  the LAST top-level function with the target's name is taken from each, ``fixtype.flatten`` turns it
  into statement units (headers only for compound statements, keyed by depth and ``ast.dump``), the
  two unit lists are aligned with ``SequenceMatcher(autojunk=False)``, and the size is the sum of
  ``max(old units, new units)`` over all non-equal blocks.
- Labels, assigned in this order, exactly one per sample (asserted):
  invalid   - the patch does not parse (``patch_fixtype`` = "unparseable") or has no top-level
              function with the target's name
  unchanged - ``patch_fixtype`` = "no_change" (normalised patch equals the normalised base program)
  outside   - changed, but edit size 0 (only code outside the target function changed)
  narrow    - edit size 1
  wide      - edit size 2 or more
  "Base program" = the program shown to the model: the buggy program, or the correct one for a
  correct target (it is passed first to ``patch_fixtype``, trap 6).
- W = share of ALL samples labelled wide; U = share labelled unchanged. W among changed samples =
  wide / (all - unchanged) is always reported beside it.

Stage 0 (CLI): apply the labels to the first study (outputs/metrics.csv + raw_outputs.jsonl, read
only) and write outputs/v2/stage0/: per-sample labels, label shares per cell with counts and pass
split, the C3-C0 contrasts of the section 2 table (program level: average samples within a task,
then the two variants; paired bootstrap 10,000 / seed 42 and Wilcoxon from src.analyze), and one
figure. ``python -m src.edit_scope stage0``.
"""
from __future__ import annotations

import argparse
import ast
import csv
import difflib
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from src.common import OUTPUTS, get_logger, read_jsonl, start_script, write_json
from src.fixtype import flatten, patch_fixtype
from src.normalize import normalize_code

LOG = get_logger("esapr.edit_scope")
LABELS = ("wide", "narrow", "unchanged", "outside", "invalid")
STAGE0 = OUTPUTS / "v2" / "stage0"


# =========================================================================== definition (5.1)

def target_function(code: str, name: str) -> Optional[ast.AST]:
    """The LAST top-level (Async)FunctionDef called ``name`` in the normalised ``code``, or None.
    Raises SyntaxError if ``code`` does not parse."""
    tree = ast.parse(normalize_code(code))
    hits = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name]
    return hits[-1] if hits else None


def function_units(func: ast.AST) -> List[str]:
    """Unit keys of one function (its own header included), via ``fixtype.flatten``."""
    return [u.key for u in flatten(ast.Module(body=[func], type_ignores=[]))]


def edit_size(base_code: str, patch_code: str, name: str) -> int:
    """5.1 edit size: sum of max(old, new) units over the non-equal blocks of the alignment of the
    target function in base and patch. Raises ValueError if either lacks the target function."""
    fb, fp = target_function(base_code, name), target_function(patch_code, name)
    if fb is None or fp is None:
        raise ValueError(f"target function {name!r} missing")
    sm = difflib.SequenceMatcher(a=function_units(fb), b=function_units(fp), autojunk=False)
    return sum(max(i2 - i1, j2 - j1) for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != "equal")


def edit_label(base_code: str, patch_code: Optional[str], name: str) -> Tuple[str, Optional[int]]:
    """(label, edit size or None) for one sample, in the order given in the module docstring."""
    ft = patch_fixtype(base_code, patch_code)
    if ft == "unparseable":
        label, size = "invalid", None
    elif ft == "no_change":
        label, size = "unchanged", 0
    elif target_function(patch_code or "", name) is None:
        label, size = "invalid", None
    else:
        size = edit_size(base_code, patch_code or "", name)
        label = "outside" if size == 0 else "narrow" if size == 1 else "wide"
    flags = [label == x for x in LABELS]
    assert sum(flags) == 1, f"label must be exactly one of {LABELS}, got {label}"
    return label, size


# =========================================================================== program-level shares

def program_means(rows: Sequence[Dict[str, Any]], value) -> Dict[Tuple[str, str, str], float]:
    """(model, program, condition) -> mean over variants of the per-task mean of value(row).
    Tasks are (model, program, variant, condition). Rows where value(row) is None are skipped."""
    task: Dict[Tuple[str, str, str, str], List[float]] = defaultdict(list)
    for r in rows:
        v = value(r)
        if v is not None:
            task[(r["model"], r["program"], r["variant"], r["condition"])].append(float(v))
    per_var: Dict[Tuple[str, str, str], List[float]] = defaultdict(list)
    for (m, p, var, c), vals in task.items():
        per_var[(m, p, c)].append(float(np.mean(vals)))
    return {k: float(np.mean(v)) for k, v in per_var.items()}


def contrast(rows, value, model: str, a: str, b: str, label: str) -> Dict[str, Any]:
    """Program-level paired contrast a - b for one model, in percentage points, via analyze.paired_row
    (bootstrap CI, Wilcoxon p), plus programs up / down / equal."""
    from src.analyze import paired_row
    pm = program_means([r for r in rows if r["model"] == model], value)
    progs = sorted({p for (m, p, c) in pm if (m, p, a) in pm and (m, p, b) in pm})
    d = np.array([pm[(model, p, a)] - pm[(model, p, b)] for p in progs]) * 100
    out = paired_row(d, label, {"model": model, "a": a, "b": b,
                                f"mean_{a}_pct": 100 * float(np.mean([pm[(model, p, a)] for p in progs])),
                                f"mean_{b}_pct": 100 * float(np.mean([pm[(model, p, b)] for p in progs])),
                                "programs_up": int((d > 0).sum()), "programs_down": int((d < 0).sum()),
                                "programs_equal": int((d == 0).sum())})
    out["unit"] = "percentage points"
    return out


# =========================================================================== stage 0

def label_first_study(metrics_path: Path, raw_path: Path, tasks_path: Path) -> List[Dict[str, Any]]:
    """One row per first-study sample with its edit label and size (base = the buggy program)."""
    from src.generate import load_complete_sets
    tasks = {t["task_id"]: t for t in read_jsonl(tasks_path)}
    with open(metrics_path, encoding="utf-8", newline="") as fh:
        metrics = list(csv.DictReader(fh))
    sets = {m: load_complete_sets(raw_path, m) for m in sorted({r["model"] for r in metrics})}
    out = []
    for r in metrics:
        tid = f"{r['program']}|{r['variant']}|{r['condition']}"
        s = sets[r["model"]][tid][int(r["sample_idx"])]
        label, size = edit_label(tasks[tid]["buggy_code"], s["code"], r["program"])
        out.append({"model": r["model"], "program": r["program"], "variant": r["variant"],
                    "condition": r["condition"], "sample_idx": int(r["sample_idx"]),
                    "pass": r["pass"].lower() == "true", "label": label, "edit_size": size,
                    "patch_fixtype": r["patch_fixtype"]})
    return out


def share_table(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Per (model, variant, condition): sample counts per label, split by pass/fail, and W, U and W
    among changed (pooled over samples, with numerators and denominators)."""
    groups: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = defaultdict(list)
    for r in rows:
        groups[(r["model"], r["variant"], r["condition"])].append(r)
        groups[(r["model"], "both", r["condition"])].append(r)
    out = []
    for (m, v, c), rs in sorted(groups.items()):
        n = len(rs)
        cnt = Counter(r["label"] for r in rs)
        row: Dict[str, Any] = {"model": m, "variant": v, "condition": c, "n_samples": n}
        for lab in LABELS:
            row[f"n_{lab}"] = cnt[lab]
            row[f"n_{lab}_pass"] = sum(1 for r in rs if r["label"] == lab and r["pass"])
            row[f"n_{lab}_fail"] = cnt[lab] - row[f"n_{lab}_pass"]
        changed = n - cnt["unchanged"]
        row.update({"W_pct": 100 * cnt["wide"] / n, "U_pct": 100 * cnt["unchanged"] / n,
                    "n_changed": changed, "W_among_changed_pct": 100 * cnt["wide"] / changed if changed else float("nan")})
        out.append(row)
    return out


def section2_contrasts(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The section 2 table: C3 - C0 for wide, wide-and-pass, unchanged (both models), and W among
    changed; program level as defined in 5.5."""
    specs = [("wide", lambda r: r["label"] == "wide"),
             ("wide_and_pass", lambda r: r["label"] == "wide" and r["pass"]),
             ("unchanged", lambda r: r["label"] == "unchanged"),
             ("wide_among_changed", lambda r: None if r["label"] == "unchanged" else r["label"] == "wide")]
    out = []
    for model in sorted({r["model"] for r in rows}):
        for name, fn in specs:
            out.append(contrast(rows, fn, model, "C3", "C0", f"{name}: C3-C0"))
    return out


def figure(table: Sequence[Dict[str, Any]], path: Path) -> None:
    """W and U by condition per model (both variants pooled over samples), with counts."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from src.analyze import BLUE, GRID, INK, INK2, ORANGE, _style
    plt = _style()
    rows = [r for r in table if r["variant"] == "both"]
    models = sorted({r["model"] for r in rows})
    fig, axes = plt.subplots(1, len(models), figsize=(max(2.9 * len(models), 5.8), 2.8), sharey=True, squeeze=False)
    for ax, m in zip(axes[0], models):
        rs = sorted([r for r in rows if r["model"] == m], key=lambda r: r["condition"])
        x = np.arange(len(rs))
        for key, color, name, dx in (("W_pct", BLUE, "wide (W)", -0.08), ("U_pct", ORANGE, "unchanged (U)", 0.08)):
            y = [r[key] for r in rs]
            ax.plot(x + dx, y, "o", color=color, markersize=7, markeredgecolor="white", markeredgewidth=1.5, label=name)
        ax.set_xticks(x, [f"{r['condition']}\nn={r['n_samples']}" for r in rs], fontsize=7)
        ax.set_ylim(0, max(60, max(max(r["W_pct"], r["U_pct"]) for r in rows) * 1.1))
        ax.set_title(m, fontsize=9)
    axes[0][0].set_ylabel("% of all samples")
    handles, names = axes[0][0].get_legend_handles_labels()
    fig.legend(handles, names, loc="upper left", bbox_to_anchor=(0.01, 0.93), ncol=2, fontsize=7.5, frameon=False)
    fig.suptitle("First study: wide edits and unchanged code by condition (pooled over samples)",
                 fontsize=10, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.88))
    fig.savefig(path, metadata={"CreationDate": None})
    plt.close(fig)


def write_csv(rows: Sequence[Dict[str, Any]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    keys: List[str] = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def stage0(out_dir: Path = STAGE0) -> Dict[str, Any]:
    """Write the Stage 0 edit-scope outputs; return the section 2 contrasts."""
    rows = label_first_study(OUTPUTS / "metrics.csv", OUTPUTS / "raw_outputs.jsonl", OUTPUTS / "tasks.jsonl")
    table = share_table(rows)
    con = section2_contrasts(rows)
    write_csv(rows, out_dir / "edit_labels_first_study.csv")
    write_csv(table, out_dir / "edit_label_shares.csv")
    write_csv(con, out_dir / "section2_contrasts.csv")
    (out_dir / "figures").mkdir(parents=True, exist_ok=True)
    figure(table, out_dir / "figures" / "stage0_wide_unchanged_by_condition.pdf")
    ref = []
    for t in read_jsonl(OUTPUTS / "tasks.jsonl"):
        if t["condition"] == "C0":
            lab, size = edit_label(t["buggy_code"], t["reference_code"], t["program"])
            ref.append({"program": t["program"], "variant": t["variant"], "label": lab, "edit_size": size})
    write_csv(ref, out_dir / "reference_fix_edit_size.csv")
    summary = {"samples": len(rows), "labels": dict(Counter(r["label"] for r in rows)),
               "reference_fix_edit_sizes": dict(Counter(str(r["edit_size"]) for r in ref))}
    write_json(out_dir / "stage0_summary.json", summary)
    return {"contrasts": con, "summary": summary, "table": table}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["stage0"])
    ap.add_argument("--out-dir", default=str(STAGE0))
    args = ap.parse_args(argv)
    start_script("edit_scope")
    res = stage0(Path(args.out_dir))
    print("summary:", res["summary"])
    print("\nSection 2 contrasts, C3 - C0, program level (percentage points):")
    for r in res["contrasts"]:
        print(f"  {r['model']:9s} {r['comparison']:32s} C0={r['mean_C0_pct']:5.1f}% C3={r['mean_C3_pct']:5.1f}% "
              f"diff={r['mean_diff']:+6.2f} [{r['ci_low']:+6.2f}, {r['ci_high']:+6.2f}] p={r['wilcoxon_p']:.4f} "
              f"up/down/eq={r['programs_up']}/{r['programs_down']}/{r['programs_equal']} n={r['n_programs']}")
    for r in res["table"]:
        if r["variant"] == "both" and r["condition"] in ("C0", "C3"):
            print(f"  pooled samples {r['model']:9s} {r['condition']}: W={r['W_pct']:.1f}% ({r['n_wide']}/{r['n_samples']}) "
                  f"U={r['U_pct']:.1f}% ({r['n_unchanged']}/{r['n_samples']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
