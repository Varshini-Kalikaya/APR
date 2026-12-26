"""Analysis of the second study (PROTOCOL_V2 5.5, 5.6) and the pre-registration simulation.

Unit = program. A value is averaged over the samples of a task, then over the two variants
(``edit_scope.program_means``); contrasts a - b are paired over programs, in percentage points,
with a percentile bootstrap CI (10,000 resamples, seed 42) and Wilcoxon p (``analyze.paired_row``
via ``edit_scope.contrast``), plus programs up / down / equal. "Cell" = condition, with
``_correct`` appended for correct targets.

Primary (``qwen7b`` only, metric W): H1 = W(B_C3) - W(B_C0) < 0; H2 = W(B_C3) - W(B_NT) < 0;
H3 = W(S_WIDE) - W(S_ONE) > 0 AND W(S_WIDE) - W(S_STYLE) > 0. "Holds" = the CI lies entirely on the
hypothesised side of 0. ``decide`` applies the decision table of 5.6 (pure function).
Secondary (Holm-corrected together, ``analyze.holm`` on the Wilcoxon p): ``SECONDARY``.
Sensitivity, descriptive tables, the seed replication and qwen1_5b are reported, never decisive.

Usage:
  python -m src.analyze_v2 run [--metrics ...] [--replication ...] [--out ...]
  python -m src.analyze_v2 simulate                     (Stage 1: outputs/v2/simulation.csv)
  python -m src.analyze_v2 stage3 [--family ...] [--t02 ...] [--must ...]   (outputs/v2/stage3/analysis)
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

from src.analyze import N_BOOT, SEED, bootstrap_ci, holm
from src.common import OUTPUTS, start_script
from src.edit_scope import contrast, program_means

V2 = OUTPUTS / "v2"
PRIMARY_MODEL = "qwen7b"
LABELS = ("wide", "narrow", "unchanged", "outside", "invalid")
Value = Callable[[Dict[str, Any]], Optional[float]]

# --------------------------------------------------------------------------- values per sample
W: Value = lambda r: float(r["edit_label"] == "wide")
U: Value = lambda r: float(r["edit_label"] == "unchanged")
PASS: Value = lambda r: float(r["pass"])
CORRECT: Value = lambda r: float(r["correct"])
W_CHANGED: Value = lambda r: None if r["edit_label"] == "unchanged" else float(r["edit_label"] == "wide")
W3: Value = lambda r: float(r["wide3"])
METRICS: Dict[str, Value] = {"W": W, "U": U, "pass": PASS, "correct": CORRECT, "W_changed": W_CHANGED, "W3": W3}

HYPOTHESES = (("H1", "W", "B_C3", "B_C0", -1), ("H2", "W", "B_C3", "B_NT", -1),
              ("H3a", "W", "S_WIDE", "S_ONE", +1), ("H3b", "W", "S_WIDE", "S_STYLE", +1))
SECONDARY = (
    ("correct", "S_WIDE", "S_ONE", "does a wide example win back lost fixes?"),
    ("W", "B_C3", "B_KEEP", "is an example any better than one sentence of instruction? (W)"),
    ("correct", "B_C3", "B_KEEP", "is an example any better than one sentence of instruction? (correct)"),
    ("U", "S_ZERO", "S_ONE", "does a no-change example teach the model to change nothing?"),
    ("W", "B_C3", "B_C1", "does matching the fix type matter?"),
    ("W", "A_C3_correct", "A_C0_correct", "does the example restrain editing when there is no bug?"),
    ("W", "S_WIDE", "B_KEEP", "N2: can a wide example cancel the preservation clause?"),
    ("W", "S_ZERO", "S_STYLE", "N3: does the example's style alone, without a visible edit, move W?"),
)
DECISIONS = ("GO-STRONG", "GO-WEAK", "REVERSED", "STOP", "INCONCLUSIVE")


# =========================================================================== decision (5.6)

def holds(row: Dict[str, float], direction: int) -> bool:
    """The CI lies entirely on the hypothesised side of 0 (direction -1: below, +1: above)."""
    return row["ci_high"] < 0 if direction < 0 else row["ci_low"] > 0


def includes_zero(row: Dict[str, float]) -> bool:
    return row["ci_low"] <= 0 <= row["ci_high"]


def decide(h1: Dict[str, float], h2: Dict[str, float], h3a: Dict[str, float], h3b: Dict[str, float]) -> str:
    """5.6 decision table, in this order (the first three need H1 and H2 to hold):
    GO-STRONG: H1, H2, H3a and H3b hold.
    REVERSED:  H1 and H2 hold, and the CI of H3a or H3b lies entirely below 0.
    GO-WEAK:   H1 and H2 hold otherwise (H3 not supported, not reversed).
    STOP:      H1's CI includes 0 and its size is under 4 points; OR H2's size is under half of
               H1's and H2's CI includes 0. "Size" = the mean difference in the hypothesised
               direction (-mean for H1 and H2), so an effect in the wrong direction has a size < 0.
    INCONCLUSIVE: anything else.
    Rows need mean_diff, ci_low, ci_high (percentage points)."""
    if holds(h1, -1) and holds(h2, -1):
        if holds(h3a, +1) and holds(h3b, +1):
            return "GO-STRONG"
        if h3a["ci_high"] < 0 or h3b["ci_high"] < 0:
            return "REVERSED"
        return "GO-WEAK"
    size1, size2 = -h1["mean_diff"], -h2["mean_diff"]
    if (includes_zero(h1) and size1 < 4) or (size2 < 0.5 * size1 and includes_zero(h2)):
        return "STOP"
    return "INCONCLUSIVE"


# =========================================================================== contrasts

def as_cells(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Rows with ``condition`` replaced by ``cell`` (the unit ``program_means`` groups by)."""
    return [{**r, "condition": r["cell"]} for r in rows]


def cell_contrast(rows: Sequence[Dict[str, Any]], metric: str, model: str, a: str, b: str,
                  label: str = "") -> Dict[str, Any]:
    """Program-level contrast a - b of ``metric`` (percentage points) for one model."""
    out = contrast(as_cells(rows), METRICS[metric], model, a, b, label or f"{metric} {a} - {b}")
    out["metric"] = metric
    return out


def primary(rows: Sequence[Dict[str, Any]], model: str = PRIMARY_MODEL, metric: str = "W") -> Dict[str, Any]:
    """H1, H2, H3a, H3b rows and the decision for one model (decisive only for qwen7b, main run)."""
    hs = {}
    for h, _, a, b, d in HYPOTHESES:
        r = cell_contrast(rows, metric, model, a, b, f"{h}: {metric} {a} - {b}")
        hs[h] = dict(r, hypothesis=h, holds=holds(r, d))
    return {"rows": list(hs.values()), "decision": decide(hs["H1"], hs["H2"], hs["H3a"], hs["H3b"])}


def secondary(rows: Sequence[Dict[str, Any]], model: str = PRIMARY_MODEL,
              family: Sequence[Tuple[str, str, str, str]] = SECONDARY) -> List[Dict[str, Any]]:
    """The secondary family (default: all of ``SECONDARY``) with Holm-adjusted Wilcoxon p."""
    out = [dict(cell_contrast(rows, m, model, a, b), question=q) for m, a, b, q in family]
    for r, p in zip(out, holm([r["wilcoxon_p"] for r in out])):
        r["holm_p"] = p
    return out


# =========================================================================== descriptive

def descriptive(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Per model and cell: sample counts and shares (pooled over samples, with denominators) and
    program-level means of W, U, pass, correct; label x pass split; tokens; cut-off outputs."""
    groups: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
    for r in rows:
        groups[(r["model"], r["cell"])].append(r)
    out = []
    for (m, cell), rs in sorted(groups.items()):
        n = len(rs)
        changed = [r for r in rs if r["edit_label"] != "unchanged"]
        row: Dict[str, Any] = {"model": m, "cell": cell, "samples": n,
                               "programs": len({r["program"] for r in rs})}
        for lab in LABELS:
            row[f"n_{lab}"] = sum(r["edit_label"] == lab for r in rs)
            row[f"n_{lab}_pass"] = sum(r["edit_label"] == lab and r["pass"] for r in rs)
        row.update({"n_pass": sum(r["pass"] for r in rs), "n_correct": sum(r["correct"] for r in rs),
                    "n_changed": len(changed), "n_wide_changed": sum(r["edit_label"] == "wide" for r in changed),
                    "n_cut_by_token_limit": sum(r["finish_reason"] == "length" for r in rs),
                    "n_broke_correct": sum(r["broke_correct"] for r in rs),
                    "programs_broken": len({r["program"] for r in rs if r["broke_correct"]}),
                    "mean_prompt_tokens": float(np.mean([float(r["prompt_tokens"]) for r in rs])),
                    "mean_output_tokens": float(np.mean([float(r["n_new_tokens"]) for r in rs]))})
        cells = as_cells(rs)
        for name in ("W", "U", "pass", "correct", "W_changed"):
            pm = program_means(cells, METRICS[name])
            row[f"{name}_program_mean_pct"] = 100 * float(np.mean(list(pm.values()))) if pm else float("nan")
        out.append(row)
    return out


def pass_loss_split(rows: Sequence[Dict[str, Any]], model: str, a: str = "B_C0", b: str = "B_C3") -> List[Dict[str, Any]]:
    """Pass loss pass(a) - pass(b) split by edit label: for each label L the program-level
    difference of P(pass and label L). The parts add up to the total (asserted)."""
    cells = [r for r in as_cells(rows) if r["model"] == model]
    total = contrast(cells, PASS, model, a, b, "pass")["mean_diff"]
    out, s = [], 0.0
    for lab in LABELS:
        part = contrast(cells, lambda r, lab=lab: float(r["pass"] and r["edit_label"] == lab), model, a, b,
                        f"pass and {lab}")
        out.append({"model": model, "a": a, "b": b, "label": lab, "loss_pp": part["mean_diff"],
                    "ci_low": part["ci_low"], "ci_high": part["ci_high"]})
        s += part["mean_diff"]
    assert abs(s - total) < 1e-9, f"pass-loss parts {s} do not add up to {total}"
    out.append({"model": model, "a": a, "b": b, "label": "total", "loss_pp": total})
    return out


# =========================================================================== N1 (descriptive only)

N1_CELLS = (("S_ZERO", "0"), ("S_ONE", "1"), ("S_MID", "2-3"), ("S_WIDE", "4+"))


def n1_dose_response(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """N1 (PROTOCOL_V2 5.9), descriptive only, no test: for the targets that have S_MID, per model
    and example size, the program-level mean W, U and pass (%) and the sample-pooled mean patch
    edit size among changed samples, with counts."""
    targets = {r["program"] for r in rows if r["cell"] == "S_MID"}
    out = []
    for m in sorted({r["model"] for r in rows}):
        sel = [r for r in as_cells(rows) if r["model"] == m and r["program"] in targets]
        for cell, size in N1_CELLS:
            rs = [r for r in sel if r["condition"] == cell]
            if not rs:
                continue
            row: Dict[str, Any] = {"model": m, "cell": cell, "example_edit_size": size,
                                   "programs": len({r["program"] for r in rs}), "samples": len(rs)}
            for name in ("W", "U", "pass"):
                pm = program_means(rs, METRICS[name])
                row[f"{name}_program_mean_pct"] = 100 * float(np.mean(list(pm.values())))
            sizes = [float(r["edit_size"]) for r in rs if r["edit_label"] in ("narrow", "wide", "outside")]
            row["n_changed_in_target"] = len(sizes)
            row["mean_patch_edit_size_changed"] = float(np.mean(sizes)) if sizes else float("nan")
            out.append(row)
    return out


# =========================================================================== sensitivity

def donor_cluster_ci(diffs: Dict[str, float], donor_of: Dict[str, str], n_boot: int = N_BOOT,
                     seed: int = SEED) -> Tuple[float, float]:
    """95 % percentile CI of the mean target difference, resampling DONORS with replacement and
    taking all targets of each drawn donor (targets share donors)."""
    donors = sorted({donor_of[t] for t in diffs})
    by = {d: [diffs[t] for t in diffs if donor_of[t] == d] for d in donors}
    sums = np.array([sum(by[d]) for d in donors])
    counts = np.array([len(by[d]) for d in donors])
    idx = np.random.default_rng(seed).integers(0, len(donors), size=(n_boot, len(donors)))
    means = sums[idx].sum(axis=1) / counts[idx].sum(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def program_diffs(rows, metric: str, model: str, a: str, b: str) -> Dict[str, float]:
    pm = program_means([r for r in as_cells(rows) if r["model"] == model], METRICS[metric])
    progs = sorted({p for (m, p, c) in pm if (m, p, a) in pm and (m, p, b) in pm})
    return {p: 100 * (pm[(model, p, a)] - pm[(model, p, b)]) for p in progs}


def sensitivity(rows: Sequence[Dict[str, Any]], donors: Dict[str, Dict[str, str]],
                model: str = PRIMARY_MODEL) -> List[Dict[str, Any]]:
    """H1-H3 under each sensitivity analysis of 5.5, with the decision each would give."""
    rows = [r for r in rows if r["model"] == model]
    variants: List[Tuple[str, List[Dict[str, Any]], str]] = [
        ("original variant only", [r for r in rows if r["variant"] == "original"], "W"),
        ("renamed variant only", [r for r in rows if r["variant"] == "renamed"], "W"),
        ("without fix type other", [r for r in rows if r["reference_fixtype"] != "other"], "W"),
        ("without samples pasting the example's function", [r for r in rows if not r["pastes_example_fn"]], "W"),
        ("wide = 3 or more", list(rows), "W3"),
    ]
    small_gap = {t for t, d in donors.items()
                 if abs(float(d["gap_wide_vs_one_pct"])) < 10 and abs(float(d["gap_wide_vs_style_pct"])) < 10}
    variants.append(("H3 for donors with a length gap under 10 %", [r for r in rows if r["program"] in small_gap], "W"))
    out = []
    for name, rs, metric in variants:
        res = primary(rs, model, metric)
        for r in res["rows"]:
            out.append({"analysis": name, **{k: r[k] for k in ("hypothesis", "comparison", "n_programs",
                                                                "mean_diff", "ci_low", "ci_high", "wilcoxon_p")},
                        "decision_if_primary": res["decision"]})
    donor_of = {t: d["donor"] for t, d in donors.items()}
    for h, metric, a, b, _ in HYPOTHESES[2:]:
        diffs = program_diffs(rows, metric, model, a, b)
        lo, hi = donor_cluster_ci(diffs, donor_of)
        out.append({"analysis": "H3 with a bootstrap over donors", "hypothesis": h,
                    "comparison": f"{metric} {a} - {b}", "n_programs": len(diffs),
                    "mean_diff": float(np.mean(list(diffs.values()))), "ci_low": lo, "ci_high": hi,
                    "wilcoxon_p": "", "decision_if_primary": ""})
    return out


# =========================================================================== simulation (5.6)

def first_study_w_diffs(labels_csv: Path = V2 / "stage0" / "edit_labels_first_study.csv",
                        model: str = PRIMARY_MODEL) -> np.ndarray:
    """Per-program W(C3) - W(C0) of the first study, percentage points (the spread used below)."""
    with labels_csv.open(encoding="utf-8", newline="") as fh:
        rows = [{**r, "cell": r["condition"], "edit_label": r["label"]} for r in csv.DictReader(fh)
                if r["model"] == model]
    return np.array(list(program_diffs(rows, "W", model, "C3", "C0").values()))


def _ci_batch(samples: np.ndarray, n_boot: int, rng: np.random.Generator) -> Tuple[np.ndarray, np.ndarray]:
    """Percentile 95 % CIs of the mean for each row of ``samples`` (n_sims x n_programs)."""
    n_sims, n = samples.shape
    lo, hi = np.empty(n_sims), np.empty(n_sims)
    for i in range(n_sims):
        means = samples[i][rng.integers(0, n, size=(n_boot, n))].mean(axis=1)
        lo[i], hi[i] = np.percentile(means, 2.5), np.percentile(means, 97.5)
    return lo, hi


def simulate(diffs: np.ndarray, scenarios: Sequence[Tuple[str, float, float, float]], n_sims: int = 1000,
             n_boot: int = 2000, seed: int = SEED) -> List[Dict[str, Any]]:
    """Chance of each decision. Each contrast's 40 per-program differences are drawn with
    replacement from the CENTRED first-study differences plus a true effect: -H1 for H1, -H2 for H2,
    +H3 for both H3 parts; the four contrasts are drawn independently. CIs: percentile bootstrap
    with ``n_boot`` resamples (fewer than the analysis's 10,000, for speed). Scenarios are
    (name, true H1, true H2, true H3) in percentage points."""
    centred = diffs - diffs.mean()
    n = len(centred)
    out = []
    for name, e1, e2, e3 in scenarios:
        rng = np.random.default_rng(seed)
        res = {}
        for h, eff in (("H1", -e1), ("H2", -e2), ("H3a", e3), ("H3b", e3)):
            s = centred[rng.integers(0, n, size=(n_sims, n))] + eff
            lo, hi = _ci_batch(s, n_boot, rng)
            res[h] = [{"mean_diff": float(m), "ci_low": float(a), "ci_high": float(b)}
                      for m, a, b in zip(s.mean(axis=1), lo, hi)]
        dec = Counter(decide(res["H1"][i], res["H2"][i], res["H3a"][i], res["H3b"][i]) for i in range(n_sims))
        row = {"scenario": name, "true_H1_pp": e1, "true_H2_pp": e2, "true_H3_pp": e3, "n_sims": n_sims,
               "P_H1_holds": float(np.mean([holds(r, -1) for r in res["H1"]])),
               "P_H1_H2_H3_all_hold": float(np.mean([holds(res["H1"][i], -1) and holds(res["H2"][i], -1)
                                                     and holds(res["H3a"][i], 1) and holds(res["H3b"][i], 1)
                                                     for i in range(n_sims)]))}
        row.update({f"P_{d}": dec[d] / n_sims for d in DECISIONS})
        out.append(row)
    return out


SCENARIOS = tuple([(f"all effects {e} pp", e, e, e) for e in (10.6, 7.0, 5.0)]
                  + [(f"H1 = H2 = {e} pp, no scope imitation", e, e, 0.0) for e in (10.6, 7.0, 5.0)]
                  + [("no effect at all", 0.0, 0.0, 0.0)])


# =========================================================================== Stage 3

FAMILY_MODELS = ("deepseek1_3b", "deepseek6_7b")
FAMILY_LARGE = "deepseek6_7b"
FAMILY_CELLS = ("B_C0", "B_C3", "B_NT", "B_KEEP", "S_ONE", "S_WIDE", "S_STYLE")
T02_CELLS = ("B_C0", "B_C3", "S_WIDE", "S_STYLE")
T02_CONTRASTS = (("H1", "W", "B_C3", "B_C0", -1), ("H3b", "W", "S_WIDE", "S_STYLE", +1))
QWEN_MODELS = ("qwen7b", "qwen1_5b")
MUST_CELLS = ("B_C0_MUST", "B_C3_MUST")
# (raw file under outputs/v2/stage3, task file under outputs/v2, models, conditions, temperature field)
STAGE3_RUNS = (("raw_family.jsonl", "tasks_v2.jsonl", FAMILY_MODELS, FAMILY_CELLS, None),
               ("raw_t02.jsonl", "tasks_v2.jsonl", QWEN_MODELS, T02_CELLS, 0.2),
               ("raw_must.jsonl", "tasks_v2_stage3.jsonl", QWEN_MODELS, MUST_CELLS, None))


def family_secondary() -> Tuple[Tuple[str, str, str, str], ...]:
    """The secondary contrasts whose two cells are both in FAMILY_CELLS (Holm over these only)."""
    return tuple(x for x in SECONDARY if x[1] in FAMILY_CELLS and x[2] in FAMILY_CELLS)


def stage3_family(rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Second model family: H1-H3b and the 5.6 decision per model (reported as if primary; the Stage 2
    decision is unchanged), and the available secondary contrasts, Holm-corrected per model.
    Pre-registered reading: the narrowing effect is seen in the second family iff H1 and H2 hold for
    FAMILY_LARGE."""
    models = [m for m in FAMILY_MODELS if any(r["model"] == m for r in rows)]
    prim = {m: primary(rows, m) for m in models}
    big = {r["hypothesis"]: r for r in prim.get(FAMILY_LARGE, {"rows": []})["rows"]}
    return {"primary": [dict(r, model=m) for m in models for r in prim[m]["rows"]],
            "secondary": [dict(r, model=m) for m in models for r in secondary(rows, m, family_secondary())],
            "decisions_as_if_primary": {m: prim[m]["decision"] for m in models},
            "narrowing_seen_in_family": bool(big) and bool(big["H1"]["holds"] and big["H2"]["holds"])}


def stage3_temperature(rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Temperature 0.2: H1 and H3b per Qwen model (H3a needs S_ONE, not run). Pre-registered reading:
    consistent iff H1 holds for qwen7b at temperature 0.2."""
    out = []
    for m in [m for m in QWEN_MODELS if any(r["model"] == m for r in rows)]:
        for h, metric, a, b, d in T02_CONTRASTS:
            r = cell_contrast(rows, metric, m, a, b, f"{h} at T=0.2: {metric} {a} - {b}")
            out.append(dict(r, model=m, hypothesis=h, holds=holds(r, d)))
    h1 = next((r for r in out if r["model"] == PRIMARY_MODEL and r["hypothesis"] == "H1"), None)
    return {"rows": out, "h1_holds_qwen7b": bool(h1 and h1["holds"])}


def stage3_must(must_rows: Sequence[Dict[str, Any]], main_rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Must-change prompt, per Qwen model: W(B_C3_MUST) - W(B_C0_MUST) (the H1 contrast under the
    sentence), the interaction = per program [W(B_C3_MUST) - W(B_C0_MUST)] - [W(B_C3) - W(B_C0)]
    (main run), and the same for U and pass. Pre-registered reading: the sentence removes the effect
    iff for qwen7b the CI of W(B_C3_MUST) - W(B_C0_MUST) is not entirely below 0."""
    from src.analyze import paired_row
    out = []
    for m in [m for m in QWEN_MODELS if any(r["model"] == m for r in must_rows)]:
        for metric in ("W", "U", "pass"):
            r = cell_contrast(must_rows, metric, m, "B_C3_MUST", "B_C0_MUST", f"{metric} B_C3_MUST - B_C0_MUST")
            out.append(dict(r, model=m, kind="contrast under the sentence", holds=holds(r, -1) if metric == "W" else ""))
            dm = program_diffs(must_rows, metric, m, "B_C3_MUST", "B_C0_MUST")
            db = program_diffs(main_rows, metric, m, "B_C3", "B_C0")
            progs = sorted(set(dm) & set(db))
            inter = paired_row([dm[p] - db[p] for p in progs],
                               f"interaction {metric}: (B_C3_MUST - B_C0_MUST) - (B_C3 - B_C0)",
                               {"model": m, "a": "B_C3_MUST-B_C0_MUST", "b": "B_C3-B_C0"})
            out.append(dict(inter, kind="interaction", metric=metric, holds=""))
            for c in ("B_C0", "B_C3"):
                d = program_diffs(must_rows + [dict(r, cell=r["cell"] + "_MAIN") for r in main_rows if r["model"] == m
                                               and r["cell"] == c], metric, m, c + "_MUST", c + "_MAIN")
                pr = paired_row(list(d.values()), f"{metric} {c}_MUST - {c} (main run)", {"model": m, "a": c + "_MUST", "b": c})
                out.append(dict(pr, kind="sentence effect within a cell", metric=metric, holds=""))
    w7 = next((r for r in out if r["model"] == PRIMARY_MODEL and r.get("metric") == "W"
               and r["kind"] == "contrast under the sentence"), None)
    return {"rows": out, "effect_removed_qwen7b": (None if w7 is None else not w7["holds"])}


def run_stage3(out: Path, family: Optional[Path], t02: Optional[Path], must: Optional[Path],
               main: Path) -> Dict[str, Any]:
    """Every Stage 3 table into ``out`` (parts whose metrics file is missing are skipped and named)."""
    res: Dict[str, Any] = {"skipped": []}
    if family is not None and family.exists():
        rows = load_metrics(family)
        f = stage3_family(rows)
        write_csv(f["primary"], out / "family_primary.csv")
        write_csv(f["secondary"], out / "family_secondary.csv")
        write_csv(descriptive(rows), out / "family_descriptive.csv")
        write_csv([r for m in FAMILY_MODELS if any(x["model"] == m for x in rows) for r in pass_loss_split(rows, m)],
                  out / "family_pass_loss_split.csv")
        res["family"] = {k: f[k] for k in ("decisions_as_if_primary", "narrowing_seen_in_family")}
    else:
        res["skipped"].append("family")
    if t02 is not None and t02.exists():
        rows = load_metrics(t02)
        t = stage3_temperature(rows)
        write_csv(t["rows"], out / "temperature_02.csv")
        write_csv(descriptive(rows), out / "temperature_02_descriptive.csv")
        res["temperature_02"] = {"h1_holds_qwen7b": t["h1_holds_qwen7b"]}
    else:
        res["skipped"].append("temperature_02")
    if must is not None and must.exists():
        rows = load_metrics(must)
        mm = stage3_must(rows, load_metrics(main))
        write_csv(mm["rows"], out / "must_change.csv")
        write_csv(descriptive(rows), out / "must_change_descriptive.csv")
        res["must_change"] = {"effect_removed_qwen7b": mm["effect_removed_qwen7b"]}
    else:
        res["skipped"].append("must_change")
    (out / "stage3_summary.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8", newline="\n")
    return res


# =========================================================================== I/O

def load_metrics(path: Path) -> List[Dict[str, Any]]:
    """metrics_v2.csv rows with booleans and numbers parsed."""
    with path.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        for k in ("pass", "correct", "wide3", "broke_correct", "pastes_example_fn", "parse_ok"):
            r[k] = str(r[k]).lower() == "true"
    return rows


def load_donors(path: Path = V2 / "donors.csv") -> Dict[str, Dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return {r["target"]: r for r in csv.DictReader(fh)}


def write_csv(rows: Sequence[Dict[str, Any]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    cols: List[str] = []
    for r in rows:
        cols += [k for k in r if k not in cols]
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def run_all(metrics: Path, out: Path, replication: Optional[Path] = None) -> Dict[str, Any]:
    """Every table of 5.5 into ``out``; returns the decision (main run, qwen7b)."""
    rows = load_metrics(metrics)
    models = sorted({r["model"] for r in rows})
    prim = {m: primary(rows, m) for m in models}
    write_csv([dict(r, model=m, decisive=(m == PRIMARY_MODEL)) for m in models for r in prim[m]["rows"]],
              out / "primary.csv")
    write_csv([dict(r, model=m) for m in models for r in secondary(rows, m)], out / "secondary.csv")
    write_csv(descriptive(rows), out / "descriptive.csv")
    write_csv([r for m in models for r in pass_loss_split(rows, m)], out / "pass_loss_split.csv")
    write_csv(sensitivity(rows, load_donors()), out / "sensitivity.csv")
    write_csv(n1_dose_response(rows), out / "n1_dose_response.csv")
    result = {"decision": prim.get(PRIMARY_MODEL, {}).get("decision"),
              "other_models": {m: prim[m]["decision"] for m in models if m != PRIMARY_MODEL}}
    if replication is not None and replication.exists():
        rep = load_metrics(replication)
        rp = {m: primary(rep, m) for m in sorted({r["model"] for r in rep})}
        write_csv([dict(r, model=m) for m, v in rp.items() for r in v["rows"]], out / "replication_primary.csv")
        result["replication_decisions_reported_only"] = {m: v["decision"] for m, v in rp.items()}
    (out / "decision.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["run", "simulate", "stage3"])
    ap.add_argument("--metrics", default=str(V2 / "metrics_v2.csv"))
    ap.add_argument("--replication", default=str(V2 / "metrics_v2_seed43.csv"))
    ap.add_argument("--out", default=None, help="default: outputs/v2/analysis (stage3: outputs/v2/stage3/analysis)")
    ap.add_argument("--family", default=str(V2 / "stage3" / "metrics_family.csv"))
    ap.add_argument("--t02", default=str(V2 / "stage3" / "metrics_t02.csv"))
    ap.add_argument("--must", default=str(V2 / "stage3" / "metrics_must.csv"))
    args = ap.parse_args(argv)
    start_script("analyze_v2")
    if args.step == "simulate":
        diffs = first_study_w_diffs()
        rows = simulate(diffs, SCENARIOS)
        write_csv(rows, V2 / "simulation.csv")
        print(f"first-study W(C3) - W(C0), qwen7b: mean {diffs.mean():.2f} pp, SD {diffs.std(ddof=1):.2f} pp, "
              f"{len(diffs)} programs")
        for r in rows:
            print(r)
    elif args.step == "stage3":
        print(run_stage3(Path(args.out or V2 / "stage3" / "analysis"), Path(args.family), Path(args.t02),
                         Path(args.must), Path(args.metrics)))
    else:
        print(run_all(Path(args.metrics), Path(args.out or V2 / "analysis"), Path(args.replication)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
