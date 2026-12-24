"""Analysis (Phase 8). The unit of analysis is the PROGRAM, never the sample.

  python -m src.analyze checkpoint                C0 pass rate per (model, variant) only
  python -m src.analyze all [--metrics M] [--out-dir D]
                                                  every table and figure below, from metrics.csv

For each (model, variant):
- Pass rate per program = mean(pass) over its samples.
- Paired comparisons across programs: C1-C0, C2-C0, C3-C0, C3-C1. Mean difference, 95 % CI by paired
  bootstrap over programs (10,000 resamples, seed 42), Wilcoxon signed-rank p (zero_method="wilcox",
  p = 1 if every difference is zero), Holm correction over the four. C3-C1 carries the similarity
  gap (mean over programs of sim(C3 evidence) - sim(C1 evidence)).
- Standard RAG: per program the C1 or C3 row whose evidence is the top-1, against C0 (descriptive:
  mean difference and bootstrap CI, no test).
- Evidence effect on follow, misled, copy and G for C2 and C3: per program, mean in that condition
  minus mean of the C0 counterfactual (``*_cf_c2`` / ``*_cf_c3``); programs where both are defined;
  mean and bootstrap CI.
- Mean G and H by (condition, pass): program means, then the mean over programs.
- In C3: G for misled (follow and not pass), follow and pass, and neither (not follow).
- AUC of G for predicting pass within C3 (samples with defined G), with a cluster bootstrap CI over
  programs; samples lost to emod_empty / unparseable are counted.
- Original vs renamed: per model and condition, paired by program (bootstrap CI, Wilcoxon p).
- Sensitivity: the paired table again without programs whose reference fix type or any of whose
  C1-C3 evidence fix types is "other".
Outputs: CSV tables in <out-dir>/tables/, 3 vector PDF figures in <out-dir>/figures/.
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from src.common import OUTPUTS, read_jsonl, start_script

TABLES = OUTPUTS / "tables"
N_BOOT = 10_000
SEED = 42
COMPARISONS: Tuple[Tuple[str, str], ...] = (("C1", "C0"), ("C2", "C0"), ("C3", "C0"), ("C3", "C1"))


# =========================================================================== checkpoint (C0 only)

def c0_rows(results_path: Path, tasks_path: Path) -> List[Dict[str, Any]]:
    """Test-result rows of condition C0 only, joined with program and variant from the tasks."""
    tasks = {t["task_id"]: t for t in read_jsonl(tasks_path)}
    rows = []
    for r in read_jsonl(results_path):
        t = tasks[r["task_id"]]
        if t["condition"] != "C0":
            continue
        rows.append({**r, "program": t["program"], "variant": t["variant"]})
    return rows


def checkpoint(results_path: Path, tasks_path: Path, out_csv: Path) -> List[Dict[str, Any]]:
    """C0 pass rate per (model, variant): mean over programs of the per-program mean(pass)."""
    rows = c0_rows(results_path, tasks_path)
    per_prog: Dict[tuple, List[bool]] = defaultdict(list)
    status: Dict[tuple, Counter] = defaultdict(Counter)
    for r in rows:
        per_prog[(r["model"], r["variant"], r["program"])].append(bool(r["passed"]))
        status[(r["model"], r["variant"])][r["status"]] += 1
    table = []
    for (model, variant) in sorted({(m, v) for m, v, _ in per_prog}):
        rates = [sum(v) / len(v) for (m, va, _), v in sorted(per_prog.items()) if (m, va) == (model, variant)]
        n_samples = sum(len(v) for (m, va, _), v in per_prog.items() if (m, va) == (model, variant))
        mean = sum(rates) / len(rates)
        table.append({
            "model": model, "variant": variant, "programs": len(rates), "samples": n_samples,
            "pass_rate": round(mean, 4),
            "programs_all_pass": sum(x == 1.0 for x in rates),
            "programs_none_pass": sum(x == 0.0 for x in rates),
            "statuses": dict(sorted(status[(model, variant)].items())),
            "decision": "STOP and discuss" if (mean > 0.90 or mean < 0.05) else "ok (5 % to 90 %)",
        })
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(table[0]), lineterminator="\n")
        w.writeheader()
        w.writerows({**t, "statuses": ";".join(f"{k}={v}" for k, v in t["statuses"].items())} for t in table)
    return table


# =========================================================================== statistics

def bootstrap_ci(values: Sequence[float], n_boot: int = N_BOOT, seed: int = SEED) -> Tuple[float, float]:
    """95 % percentile CI of the mean, resampling the given (per-program) values with replacement.
    A fresh generator with ``seed`` is used for every call, so results do not depend on call order."""
    v = np.asarray([x for x in values if not np.isnan(x)], dtype=float)
    if len(v) == 0:
        return float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(v), size=(n_boot, len(v)))
    means = v[idx].mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def wilcoxon_p(diffs: Sequence[float]) -> float:
    """Two-sided Wilcoxon signed-rank p (zero_method="wilcox"); 1.0 if every difference is zero."""
    from scipy.stats import wilcoxon
    d = np.asarray([x for x in diffs if not np.isnan(x)], dtype=float)
    if len(d) == 0 or np.all(d == 0):
        return 1.0
    return float(wilcoxon(d, zero_method="wilcox").pvalue)


def holm(pvalues: Sequence[float]) -> List[float]:
    """Holm step-down adjusted p-values, in the input order."""
    p = np.asarray(pvalues, dtype=float)
    m = len(p)
    order = np.argsort(p, kind="stable")
    adj = np.empty(m)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * p[i]))
        adj[i] = running
    return adj.tolist()


def auc(scores: Sequence[float], labels: Sequence[bool]) -> float:
    """ROC AUC via the Mann-Whitney rank formula (ties get average ranks); NaN if one class is empty."""
    from scipy.stats import rankdata
    s = np.asarray(scores, dtype=float)
    y = np.asarray(labels, dtype=bool)
    n1, n0 = int(y.sum()), int((~y).sum())
    if n1 == 0 or n0 == 0:
        return float("nan")
    r = rankdata(s)
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def cluster_bootstrap_auc(df, score: str, label: str, cluster: str = "program",
                          n_boot: int = N_BOOT, seed: int = SEED) -> Tuple[float, float, int]:
    """95 % CI of the AUC, resampling clusters (programs) with replacement. Returns
    (low, high, number of resamples in which both classes were present)."""
    groups = [g for _, g in df.groupby(cluster)]
    if not groups:
        return float("nan"), float("nan"), 0
    s = [g[score].to_numpy(dtype=float) for g in groups]
    y = [g[label].to_numpy(dtype=bool) for g in groups]
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n_boot):
        pick = rng.integers(0, len(groups), size=len(groups))
        a = auc(np.concatenate([s[i] for i in pick]), np.concatenate([y[i] for i in pick]))
        if not np.isnan(a):
            vals.append(a)
    if not vals:
        return float("nan"), float("nan"), 0
    return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)), len(vals)


# =========================================================================== data

def load_metrics(path: Path):
    """metrics.csv as a DataFrame with proper booleans (follow/misled keep None where undefined)."""
    import pandas as pd
    df = pd.read_csv(path)
    for col in ("pass", "parse_ok", "ast_equal_ref", "needs_review", "is_top1"):
        df[col] = df[col].astype(str).str.lower().eq("true")

    def tri(v):
        if isinstance(v, bool):
            return v
        if isinstance(v, str) and v.lower() in ("true", "false"):
            return v.lower() == "true"
        return None
    for col in [c for c in df.columns if c.startswith(("follow", "misled", "emod_empty"))]:
        df[col] = df[col].map(tri)
    return df


def as_float(series):
    """True/False/None -> 1.0/0.0/NaN."""
    return series.map(lambda v: float("nan") if v is None else float(v)).astype(float)


def program_pass_rates(df):
    """programs x conditions table of pass rates for one (model, variant) slice."""
    return df.groupby(["program", "condition"])["pass"].mean().unstack("condition")


def paired_row(diffs, label: str, extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    d = [float(x) for x in diffs if not np.isnan(x)]
    lo, hi = bootstrap_ci(d)
    row = {"comparison": label, "n_programs": len(d), "n_nonzero": int(sum(x != 0 for x in d)),
           "mean_diff": float(np.mean(d)) if d else float("nan"), "ci_low": lo, "ci_high": hi,
           "wilcoxon_p": wilcoxon_p(d)}
    row.update(extra or {})
    return row


def similarity_gap(df, a: str = "C3", b: str = "C1") -> float:
    """Mean over programs of sim(a evidence) - sim(b evidence)."""
    s = df[df.condition.isin([a, b])].groupby(["program", "condition"])["evidence_similarity"].first().unstack()
    return float((s[a] - s[b]).mean())


# =========================================================================== tables

def paired_table(df, programs: Optional[Sequence[str]] = None) -> List[Dict[str, Any]]:
    """Main table: the four paired comparisons per (model, variant), with Holm over the four."""
    rows = []
    for (model, variant), g in df.groupby(["model", "variant"]):
        if programs is not None:
            g = g[g.program.isin(programs)]
        pr = program_pass_rates(g)
        block = []
        for a, b in COMPARISONS:
            if a not in pr or b not in pr:
                continue
            extra = {"model": model, "variant": variant,
                     f"mean_{a}": float(pr[a].mean()), f"mean_{b}": float(pr[b].mean())}
            if (a, b) == ("C3", "C1"):
                extra["similarity_gap_C3_minus_C1"] = similarity_gap(g)
            block.append(paired_row((pr[a] - pr[b]).to_numpy(), f"{a}-{b}", extra))
        for r, ph in zip(block, holm([r["wilcoxon_p"] for r in block])):
            r["holm_p"] = ph
        rows += block
    return rows


def pass_rate_summary(df) -> List[Dict[str, Any]]:
    """Mean pass rate over programs per (model, variant, condition), with bootstrap CI."""
    rows = []
    for (model, variant), g in df.groupby(["model", "variant"]):
        pr = program_pass_rates(g)
        for c in sorted(pr.columns):
            lo, hi = bootstrap_ci(pr[c].to_numpy())
            rows.append({"model": model, "variant": variant, "condition": c, "n_programs": int(pr[c].notna().sum()),
                         "pass_rate": float(pr[c].mean()), "ci_low": lo, "ci_high": hi})
    return rows


def standard_rag(df) -> List[Dict[str, Any]]:
    """Descriptive: per program the top-1 evidence row (C1 or C3) against C0."""
    rows = []
    for (model, variant), g in df.groupby(["model", "variant"]):
        pr = program_pass_rates(g)
        top = g[g.condition.isin(["C1", "C3"]) & g.is_top1].groupby("program")["condition"].first()
        rag = np.array([pr.loc[p, c] for p, c in top.items()])
        c0 = np.array([pr.loc[p, "C0"] for p in top.index])
        lo, hi = bootstrap_ci(rag - c0)
        rows.append({"model": model, "variant": variant, "comparison": "RAG(top-1)-C0", "n_programs": len(top),
                     "top1_is_C1": int((top == "C1").sum()), "top1_is_C3": int((top == "C3").sum()),
                     "mean_rag": float(rag.mean()) if len(rag) else float("nan"),
                     "mean_C0": float(c0.mean()) if len(c0) else float("nan"),
                     "mean_diff": float((rag - c0).mean()) if len(rag) else float("nan"),
                     "ci_low": lo, "ci_high": hi})
    return rows


def evidence_effect(df) -> List[Dict[str, Any]]:
    """5.9: metric in C2/C3 minus the C0 counterfactual against the same (unseen) evidence."""
    rows = []
    for (model, variant), g in df.groupby(["model", "variant"]):
        c0 = g[g.condition == "C0"]
        for cond in ("C2", "C3"):
            gc = g[g.condition == cond]
            for metric in ("follow", "misled", "copy", "G"):
                shown_col = gc[metric] if metric in ("copy", "G") else as_float(gc[metric])
                cf_name = f"{metric}_cf_{cond.lower()}"
                cf_col = c0[cf_name] if metric in ("copy", "G") else as_float(c0[cf_name])
                shown = shown_col.groupby(gc.program).mean()
                base = cf_col.groupby(c0.program).mean()
                both = shown.index.intersection(base.index)
                both = [p for p in both if not np.isnan(shown[p]) and not np.isnan(base[p])]
                d = np.array([shown[p] - base[p] for p in both])
                lo, hi = bootstrap_ci(d)
                rows.append({"model": model, "variant": variant, "condition": cond, "metric": metric,
                             "n_programs": len(both),
                             "mean_shown": float(np.mean([shown[p] for p in both])) if both else float("nan"),
                             "mean_c0_counterfactual": float(np.mean([base[p] for p in both])) if both else float("nan"),
                             "effect": float(d.mean()) if len(d) else float("nan"), "ci_low": lo, "ci_high": hi})
    return rows


def _program_mean(values, programs) -> Tuple[float, int, int]:
    """Mean over programs of per-program means (NaN ignored); (mean, n_programs, n_samples)."""
    import pandas as pd
    s = pd.Series(values.to_numpy(dtype=float), index=programs.to_numpy())
    s = s[~np.isnan(s.to_numpy())]
    if s.empty:
        return float("nan"), 0, 0
    per = s.groupby(level=0).mean()
    return float(per.mean()), int(len(per)), int(len(s))


def g_h_by_condition_pass(df) -> List[Dict[str, Any]]:
    """Mean G and H by (condition, pass); C0 uses its counterfactual columns."""
    rows = []
    for (model, variant), g in df.groupby(["model", "variant"]):
        groups = [(c, g[g.condition == c], "G", "H") for c in ("C1", "C2", "C3")]
        c0 = g[g.condition == "C0"]
        groups += [("C0 cf vs C2 evidence", c0, "G_cf_c2", "H_cf_c2"), ("C0 cf vs C3 evidence", c0, "G_cf_c3", "H_cf_c3")]
        for label, sub, gcol, hcol in groups:
            for passed in (True, False):
                part = sub[sub["pass"] == passed]
                mg, npg, nsg = _program_mean(part[gcol], part.program)
                mh, _, _ = _program_mean(part[hcol], part.program)
                rows.append({"model": model, "variant": variant, "condition": label, "pass": passed,
                             "mean_G": mg, "mean_H": mh, "n_programs": npg, "n_samples_with_G": nsg})
    return rows


def g_groups_c3(df) -> List[Dict[str, Any]]:
    """In C3: G for misled, follow-and-pass, and neither (not follow), with bootstrap CIs."""
    rows = []
    for (model, variant), g in df.groupby(["model", "variant"]):
        c3 = g[g.condition == "C3"]
        groups = {"misled": c3[c3.misled == True], "follow_and_pass": c3[(c3.follow == True) & c3["pass"]],  # noqa: E712
                  "neither": c3[c3.follow == False]}  # noqa: E712
        for name, part in groups.items():
            part = part[~np.isnan(part["G"].to_numpy(dtype=float))]
            per = part.groupby("program")["G"].mean()
            lo, hi = bootstrap_ci(per.to_numpy())
            rows.append({"model": model, "variant": variant, "group": name, "n_programs": int(len(per)),
                         "n_samples": int(len(part)), "mean_G": float(per.mean()) if len(per) else float("nan"),
                         "ci_low": lo, "ci_high": hi})
    return rows


def auc_table(df) -> List[Dict[str, Any]]:
    """AUC of G for predicting pass within C3, cluster bootstrap CI over programs."""
    rows = []
    for (model, variant), g in df.groupby(["model", "variant"]):
        c3 = g[g.condition == "C3"]
        ok = c3[~np.isnan(c3["G"].to_numpy(dtype=float))]
        lo, hi, valid = cluster_bootstrap_auc(ok, "G", "pass")
        rows.append({"model": model, "variant": variant, "n_samples_C3": int(len(c3)),
                     "n_samples_with_G": int(len(ok)), "lost_emod_empty": int((c3.emod_empty == True).sum()),  # noqa: E712
                     "lost_unparseable": int(c3.emod_empty.isna().sum()),
                     "n_programs": int(ok.program.nunique()), "n_pass": int(ok["pass"].sum()),
                     "auc": auc(ok["G"].to_numpy(), ok["pass"].to_numpy()), "ci_low": lo, "ci_high": hi,
                     "valid_resamples": valid})
    return rows


def original_vs_renamed(df) -> List[Dict[str, Any]]:
    """Per model and condition: pass rate original - renamed, paired by program."""
    rows = []
    for model, g in df.groupby("model"):
        for cond, gc in g.groupby("condition"):
            pr = gc.groupby(["program", "variant"])["pass"].mean().unstack("variant")
            if not {"original", "renamed"} <= set(pr.columns):
                continue
            rows.append(paired_row((pr["original"] - pr["renamed"]).to_numpy(), "original-renamed",
                                   {"model": model, "condition": cond,
                                    "mean_original": float(pr["original"].mean()),
                                    "mean_renamed": float(pr["renamed"].mean())}))
    return rows


def no_other_programs(df) -> Tuple[List[str], List[str]]:
    """(kept, excluded): exclude a program if its reference fix type or any C1-C3 evidence type is "other"."""
    excl = set(df.loc[df.reference_fixtype == "other", "program"])
    excl |= set(df.loc[df.condition.isin(["C1", "C2", "C3"]) & (df.evidence_fixtype == "other"), "program"])
    progs = sorted(set(df.program))
    return [p for p in progs if p not in excl], sorted(excl)


# =========================================================================== figures

INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE = "#257de0", "#f47230"


def _style():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"pdf.fonttype": 42, "ps.fonttype": 42, "font.size": 9, "axes.edgecolor": GRID,
                         "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2, "text.color": INK,
                         "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                         "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True})
    return plt


def _panels(plt, keys, nrows=1, height=2.6):
    fig, axes = plt.subplots(nrows, len(keys), figsize=(max(2.6 * len(keys), 5.8), height * nrows), sharey="row", squeeze=False)
    return fig, axes


def fig_pass_rate(summary: List[Dict[str, Any]], path: Path) -> None:
    """Pass rate (mean over programs) by condition, 95 % bootstrap CI; one panel per model x variant."""
    plt = _style()
    keys = sorted({(r["model"], r["variant"]) for r in summary})
    fig, axes = _panels(plt, keys)
    for ax, key in zip(axes[0], keys):
        rs = sorted([r for r in summary if (r["model"], r["variant"]) == key], key=lambda r: r["condition"])
        x = np.arange(len(rs))
        y = [r["pass_rate"] for r in rs]
        ax.vlines(x, [r["ci_low"] for r in rs], [r["ci_high"] for r in rs], color=BLUE, linewidth=2)
        ax.plot(x, y, "o", color=BLUE, markersize=7, markeredgecolor="white", markeredgewidth=1.5)
        for xi, yi in zip(x, y):
            ax.annotate(f"{yi:.2f}", (xi, yi), xytext=(7, 0), textcoords="offset points", va="center",
                        fontsize=7.5, color=INK2)
        ax.set_xticks(x, [r["condition"] for r in rs])
        ax.set_xlim(-0.5, len(rs) - 0.3)
        ax.set_ylim(-0.04, 1.04)
        ax.set_title(f"{key[0]} · {key[1]}", fontsize=9, color=INK)
    axes[0][0].set_ylabel("Pass rate (mean over programs)")
    fig.suptitle("Pass rate by condition (95 % bootstrap CI over programs)", fontsize=10, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(path, metadata={"CreationDate": None})  # no timestamp: byte-reproducible
    plt.close(fig)


def fig_follow_misled(effects: List[Dict[str, Any]], path: Path) -> None:
    """Follow and misled rate with the evidence shown (C2, C3) vs the C0 counterfactual baseline."""
    plt = _style()
    keys = sorted({(r["model"], r["variant"]) for r in effects})
    fig, axes = _panels(plt, keys, nrows=2, height=2.9)
    vals = [r[k] for r in effects if r["metric"] in ("follow", "misled")
            for k in ("mean_shown", "mean_c0_counterfactual") if r[k] == r[k]]
    top = min(1.0, max(0.2, 1.15 * max(vals, default=0.0)))  # data-scaled shared y-axis; rates are often small
    for row_i, metric in enumerate(("follow", "misled")):
        for ax, key in zip(axes[row_i], keys):
            rs = {r["condition"]: r for r in effects
                  if (r["model"], r["variant"]) == key and r["metric"] == metric}
            conds = [c for c in ("C2", "C3") if c in rs]
            x = np.arange(len(conds))
            base = [rs[c]["mean_c0_counterfactual"] for c in conds]
            shown = [rs[c]["mean_shown"] for c in conds]
            ax.vlines(x, base, shown, color=GRID, linewidth=2)
            ax.plot(x, base, "o", color=ORANGE, markersize=7, markeredgecolor="white", markeredgewidth=1.5,
                    label="C0 baseline (evidence not shown)")
            ax.plot(x, shown, "o", color=BLUE, markersize=7, markeredgecolor="white", markeredgewidth=1.5,
                    label="Evidence shown")
            ticks = [f"{c}\nΔ {rs[c]['effect']:+.2f}\n[{rs[c]['ci_low']:+.2f}, {rs[c]['ci_high']:+.2f}]"
                     for c in conds]
            ax.set_xticks(x, ticks, fontsize=7)
            ax.set_xlim(-0.5, len(conds) - 0.1)
            ax.set_ylim(-0.01 * top, top)
            if row_i == 0:
                ax.set_title(f"{key[0]} · {key[1]}", fontsize=9)
        axes[row_i][0].set_ylabel(f"{metric} rate")
    fig.suptitle("Follow / misled rate: shown vs C0 counterfactual (Δ, 95 % CI)",
                 fontsize=10, x=0.01, ha="left")
    handles, names = axes[0][0].get_legend_handles_labels()
    fig.legend(handles, names, loc="upper left", bbox_to_anchor=(0.01, 0.955), ncol=2, fontsize=7.5, frameon=False)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(path, metadata={"CreationDate": None})  # no timestamp: byte-reproducible
    plt.close(fig)


def fig_g_groups(groups: List[Dict[str, Any]], path: Path) -> None:
    """G in C3 for misled / follow-and-pass / neither, 95 % bootstrap CI over programs."""
    plt = _style()
    keys = sorted({(r["model"], r["variant"]) for r in groups})
    order = ["misled", "follow_and_pass", "neither"]
    labels = {"misled": "misled\n(follow, fail)", "follow_and_pass": "follow,\npass", "neither": "did not\nfollow"}
    fig, axes = _panels(plt, keys)
    for ax, key in zip(axes[0], keys):
        rs = {r["group"]: r for r in groups if (r["model"], r["variant"]) == key}
        x = np.arange(len(order))
        y = [rs[g]["mean_G"] for g in order]
        ax.vlines(x, [rs[g]["ci_low"] for g in order], [rs[g]["ci_high"] for g in order], color=BLUE, linewidth=2)
        ax.plot(x, y, "o", color=BLUE, markersize=7, markeredgecolor="white", markeredgewidth=1.5)
        ax.set_xticks(x, [f"{labels[g]}\nn={rs[g]['n_programs']}" for g in order], fontsize=7)
        ax.set_xlim(-0.6, len(order) - 0.4)
        ax.set_ylim(-0.04, 1.04)
        ax.set_title(f"{key[0]} · {key[1]}", fontsize=9)
    axes[0][0].set_ylabel("G (mean over programs)")
    fig.suptitle("G in C3 by outcome (95 % CI; n = programs)", fontsize=10, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(path, metadata={"CreationDate": None})  # no timestamp: byte-reproducible
    plt.close(fig)


# =========================================================================== driver

def write_csv(rows: List[Dict[str, Any]], path: Path) -> None:
    """Write rows (union of keys, first-seen order) as CSV with LF line ends."""
    path.parent.mkdir(parents=True, exist_ok=True)
    cols: List[str] = []
    for r in rows:
        cols += [k for k in r if k not in cols]
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in r.items()})


def run_all(metrics_path: Path, out_dir: Path) -> Dict[str, Any]:
    """Build every table and figure from metrics.csv. Returns the main results for printing."""
    df = load_metrics(metrics_path)
    tables, figures = out_dir / "tables", out_dir / "figures"
    figures.mkdir(parents=True, exist_ok=True)
    res: Dict[str, Any] = {}
    res["pass_rate_summary"] = pass_rate_summary(df)
    res["paired_comparisons"] = paired_table(df)
    res["standard_rag"] = standard_rag(df)
    res["evidence_effect"] = evidence_effect(df)
    res["g_h_by_condition_pass"] = g_h_by_condition_pass(df)
    res["g_groups_c3"] = g_groups_c3(df)
    res["auc_g_c3"] = auc_table(df)
    res["original_vs_renamed"] = original_vs_renamed(df)
    kept, excluded = no_other_programs(df)
    res["sensitivity_no_other"] = [{**r, "n_programs_kept": len(kept), "excluded": ";".join(excluded)}
                                   for r in paired_table(df, kept)]
    pr_rows = []
    for (model, variant), g in df.groupby(["model", "variant"]):
        for (p, c), v in g.groupby(["program", "condition"])["pass"].agg(["mean", "size"]).iterrows():
            pr_rows.append({"model": model, "variant": variant, "program": p, "condition": c,
                            "pass_rate": float(v["mean"]), "n_samples": int(v["size"])})
    res["pass_rates_by_program"] = pr_rows
    for name, rows in res.items():
        write_csv(rows, tables / f"{name}.csv")
    fig_pass_rate(res["pass_rate_summary"], figures / "fig1_pass_rate_by_condition.pdf")
    fig_follow_misled(res["evidence_effect"], figures / "fig2_follow_misled_vs_counterfactual.pdf")
    fig_g_groups(res["g_groups_c3"], figures / "fig3_g_by_outcome_c3.pdf")
    res["_kept_excluded"] = (kept, excluded)
    return res


def print_main(res: Dict[str, Any]) -> None:
    """Short console view of the main results (every number is also in the CSV tables)."""
    f = lambda v: "nan" if v != v else f"{v:+.3f}"  # noqa: E731
    print("\nPaired comparisons of pass rate (per program; mean diff [95% CI], Wilcoxon p, Holm p):")
    for r in res["paired_comparisons"]:
        gap = f"  similarity gap C3-C1 {r['similarity_gap_C3_minus_C1']:+.3f}" if "similarity_gap_C3_minus_C1" in r else ""
        print(f"  {r['model']:9s} {r['variant']:9s} {r['comparison']:6s} {f(r['mean_diff'])} "
              f"[{f(r['ci_low'])}, {f(r['ci_high'])}]  p={r['wilcoxon_p']:.4f}  holm={r['holm_p']:.4f}  "
              f"n={r['n_programs']}{gap}")
    print("\nEvidence effect vs C0 counterfactual (shown - baseline [95% CI]):")
    for r in res["evidence_effect"]:
        print(f"  {r['model']:9s} {r['variant']:9s} {r['condition']} {r['metric']:7s} "
              f"shown={r['mean_shown']:.3f} baseline={r['mean_c0_counterfactual']:.3f} "
              f"effect={f(r['effect'])} [{f(r['ci_low'])}, {f(r['ci_high'])}] n={r['n_programs']}")
    kept, excluded = res["_kept_excluded"]
    print(f"\nSensitivity without 'other': {len(kept)} programs kept, {len(excluded)} excluded")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["checkpoint", "all"])
    ap.add_argument("--results", default=str(OUTPUTS / "test_results.jsonl"))
    ap.add_argument("--tasks", default=str(OUTPUTS / "tasks.jsonl"))
    ap.add_argument("--metrics", default=str(OUTPUTS / "metrics.csv"))
    ap.add_argument("--out-dir", default=str(OUTPUTS))
    args = ap.parse_args(argv)
    start_script("analyze")
    if args.step == "checkpoint":
        out = TABLES / "checkpoint_c0.csv"
        table = checkpoint(Path(args.results), Path(args.tasks), out)
        print(f"C0 pass rate (mean over programs of per-program mean pass) -> {out}")
        for t in table:
            print(f"  {t['model']:9s} {t['variant']:9s} programs={t['programs']} samples={t['samples']} "
                  f"pass_rate={t['pass_rate']:.3f}  all-pass programs={t['programs_all_pass']} "
                  f"zero-pass programs={t['programs_none_pass']}  [{t['decision']}]  {t['statuses']}")
    else:
        res = run_all(Path(args.metrics), Path(args.out_dir))
        print(f"wrote tables to {Path(args.out_dir) / 'tables'} and 3 PDF figures to {Path(args.out_dir) / 'figures'}")
        print_main(res)
    return 0


if __name__ == "__main__":
    sys.exit(main())
