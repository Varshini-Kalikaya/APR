"""outputs/v2/RESULT_REPORT.md and its three figures, generated from the Stage 2 tables (master prompt,
Stage 2). Every number comes from outputs/v2/analysis/*.csv, decision.json or metrics_v2.csv; every
sentence that states a finding is guarded by ``report.claim`` and the build stops if the tables do not
support it.

Figures (outputs/v2/figures/, PNG):
1. ``fig1_w_by_condition.png``: program-level mean W per cell with a 95 % bootstrap CI over programs
   (``analyze.bootstrap_ci`` on the per-program means), one panel per model, main run.
2. ``fig2_example_vs_patch_size.png``: for the examples of edit size 0, 1 and 4+ (S_ZERO, S_ONE, S_WIDE),
   the share of samples whose patch is unchanged, changes 1, 2-3 or 4+ statements, or is outside /
   invalid (pooled over samples; counts in the labels), one panel per model.
3. ``fig3_pass_loss_split.png``: the pass loss pass(B_C0) - pass(B_C3) split by the edit label of the
   passing samples (``analyze_v2.pass_loss_split``), with 95 % CIs, one panel per model.

  python -m src.report_v2 [--analysis outputs/v2/analysis] [--metrics outputs/v2/metrics_v2.csv]
                          [--out outputs/v2/RESULT_REPORT.md] [--no-figures]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from src.analyze import bootstrap_ci
from src.analyze_v2 import METRICS, PRIMARY_MODEL, as_cells, load_metrics
from src.common import OUTPUTS, ROOT, read_jsonl, start_script
from src.edit_scope import program_means
from src.report import claim

V2 = OUTPUTS / "v2"
FIG = V2 / "figures"
FREEZE = "52e20eb"
NAMES = {"qwen7b": "Qwen2.5-Coder-7B-Instruct (AWQ), decisive", "qwen1_5b": "Qwen2.5-Coder-1.5B-Instruct (fp16)"}
CELL_ORDER = ("B_C0", "B_C1", "B_C3", "B_NT", "B_KEEP", "S_ZERO", "S_ONE", "S_MID", "S_WIDE", "S_STYLE",
              "A_C0", "A_C3", "A_C0_correct", "A_C3_correct")
CELL_TEXT = {"B_C0": "no example", "B_C1": "example, same fix type", "B_C3": "example, other fix type",
             "B_NT": "neutral text of the same length", "B_KEEP": "no example + preservation clause",
             "S_ZERO": "example with no change (size 0)", "S_ONE": "example of size 1",
             "S_MID": "example of size 2-3 (5 targets)", "S_WIDE": "example of size 4+",
             "S_STYLE": "size 1 in the wide style", "A_C0": "no test summary, no example",
             "A_C3": "no test summary, example", "A_C0_correct": "correct program, no example",
             "A_C3_correct": "correct program, example"}


# =========================================================================== loading

def rows_of(path: Path) -> List[Dict[str, Any]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def num(x: Any) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return float("nan")


def pp(x: Any) -> str:
    return f"{num(x):+.1f}"


def ci(r: Dict[str, Any]) -> str:
    return f"[{num(r['ci_low']):+.1f}, {num(r['ci_high']):+.1f}]"


def pval(x: Any) -> str:
    v = num(x)
    return "" if np.isnan(v) else ("< 0.001" if v < 0.001 else f"{v:.3f}")


def share(k: int, n: int) -> str:
    return f"{k}/{n} ({100 * k / n:.1f} %)" if n else "0/0"


# =========================================================================== figures

def _plt():
    from src.analyze import _style
    return _style()


INK, INK2, GRID, BLUE = "#191919", "#666666", "#e6e6e6", "#257de0"
# Ordered patch-size categories: one blue ramp (sequential, light -> dark), gray for "outside / invalid".
SIZE_CATS = (("unchanged", "#cce3fd"), ("1 statement", "#84b9f3"), ("2-3", "#338ced"), ("4+", "#1757ac"),
             ("outside / invalid", "#9c9c9c"))


def size_cat(r: Dict[str, Any]) -> str:
    lab = r["edit_label"]
    if lab == "unchanged":
        return "unchanged"
    if lab in ("outside", "invalid"):
        return "outside / invalid"
    s = int(float(r["edit_size"]))
    return "1 statement" if s == 1 else ("2-3" if s <= 3 else "4+")


def fig_w(rows: Sequence[Dict[str, Any]], path: Path) -> None:
    plt = _plt()
    models = [m for m in (PRIMARY_MODEL, "qwen1_5b") if any(r["model"] == m for r in rows)]
    cells = [c for c in CELL_ORDER if c != "S_MID"]
    fig, axes = plt.subplots(1, len(models), figsize=(4.0 * len(models) + 1.6, 4.6), sharey=True, squeeze=False)
    pm = program_means(as_cells(rows), METRICS["W"])
    for ax, m in zip(axes[0], models):
        y = np.arange(len(cells))[::-1]
        for yi, c in zip(y, cells):
            vals = [100 * v for (mm, p, cc), v in pm.items() if mm == m and cc == c]
            lo, hi = bootstrap_ci(vals)
            mean = float(np.mean(vals))
            ax.hlines(yi, lo, hi, color=BLUE, linewidth=2)
            ax.plot(mean, yi, "o", color=BLUE, markersize=7, markeredgecolor="white", markeredgewidth=1.5)
            ax.text(hi + 1.2, yi, f"{mean:.1f}", va="center", fontsize=7, color=INK2)
        for yb in (y[4] - 0.5, y[8] - 0.5):
            ax.axhline(yb, color=GRID, linewidth=1)
        ax.set_xlim(0, max(10, ax.get_xlim()[1] + 6))
        ax.set_title(f"{m} (own x scale)", fontsize=9, loc="left")
        ax.set_xlabel("W: % of samples with a wide edit (mean over programs)", fontsize=8)
        ax.set_yticks(y, [f"{c}  {CELL_TEXT[c]}" for c in cells], fontsize=7)
        ax.grid(axis="y", visible=False)
    fig.suptitle("Figure 1. Wide edits by condition, main run (95 % bootstrap CI over 40 programs)",
                 fontsize=10, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(path, dpi=200, metadata={"Software": None})
    plt.close(fig)


def fig_sizes(rows: Sequence[Dict[str, Any]], path: Path) -> None:
    plt = _plt()
    models = [m for m in (PRIMARY_MODEL, "qwen1_5b") if any(r["model"] == m for r in rows)]
    groups = (("S_ZERO", "example size 0"), ("S_ONE", "example size 1"), ("S_WIDE", "example size 4+"))
    fig, axes = plt.subplots(len(models), 1, figsize=(7.6, 1.5 * len(models) + 0.9), squeeze=False)
    for ax, m in zip(axes[:, 0], models):
        for yi, (cell, name) in enumerate(groups[::-1]):
            rs = [r for r in rows if r["model"] == m and r["cell"] == cell]
            cnt = Counter(size_cat(r) for r in rs)
            left = 0.0
            for cat, color in SIZE_CATS:
                w = 100 * cnt[cat] / len(rs)
                if w > 0:
                    ax.barh(yi, w - 0.4 if w > 0.8 else w, left=left, height=0.62, color=color, linewidth=0)
                    if w >= 7:
                        dark = color in ("#338ced", "#1757ac", "#9c9c9c")
                        ax.text(left + 1, yi, f"{w:.0f} %", va="center", fontsize=7,
                                color="white" if dark else INK)
                left += w
            ax.text(101, yi, f"n={len(rs)}", va="center", fontsize=7, color=INK2)
        ax.set_yticks(range(len(groups)), [n for _, n in groups[::-1]], fontsize=8)
        ax.set_xlim(0, 108)
        ax.set_xticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100 %"], fontsize=7)
        ax.grid(False)
        ax.spines["left"].set_visible(False)
        ax.set_title(m, fontsize=9, loc="left")
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for _, c in SIZE_CATS]
    fig.legend(handles, ["patch " + n if i == 0 else n for i, (n, _) in enumerate(SIZE_CATS)], loc="upper left",
               bbox_to_anchor=(0.01, 0.93), ncol=5, fontsize=7, frameon=False, title="Patch edit size",
               title_fontsize=7, alignment="left")
    fig.suptitle("Figure 2. Example edit size against patch edit size (share of samples, both variants)",
                 fontsize=10, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.84))
    fig.savefig(path, dpi=200, metadata={"Software": None})
    plt.close(fig)


def fig_loss(split: Sequence[Dict[str, Any]], path: Path) -> None:
    plt = _plt()
    models = [m for m in (PRIMARY_MODEL, "qwen1_5b") if any(r["model"] == m for r in split)]
    labels = ("wide", "narrow", "unchanged", "outside", "invalid")
    claim(all(num(r["loss_pp"]) == 0 and num(r["ci_low"]) == 0 and num(r["ci_high"]) == 0 for r in split
              if r["label"] in ("unchanged", "outside", "invalid")), "Figure 3 subtitle: those parts are 0")
    fig, axes = plt.subplots(1, len(models), figsize=(3.6 * len(models) + 0.8, 2.9), sharey=True, squeeze=False)
    for ax, m in zip(axes[0], models):
        rs = {r["label"]: r for r in split if r["model"] == m}
        y = np.arange(len(labels))[::-1]
        for yi, lab in zip(y, labels):
            r = rs[lab]
            v = num(r["loss_pp"])
            ax.barh(yi, v, height=0.5, color=BLUE, linewidth=0)
            ax.hlines(yi, num(r["ci_low"]), num(r["ci_high"]), color=INK2, linewidth=1)
            ax.text(max(v, num(r["ci_high"])) + 0.4 if v >= 0 else min(v, num(r["ci_low"])) - 0.4, yi,
                    f"{v:+.1f}", va="center", ha="left" if v >= 0 else "right", fontsize=7, color=INK2)
        ax.axvline(0, color=INK2, linewidth=1)
        ax.set_yticks(y, [f"passing and {l}" for l in labels], fontsize=7)
        tot = num(rs["total"]["loss_pp"])
        ax.set_title(f"{m}: total pass(B_C0) − pass(B_C3) = {tot:+.1f} points", fontsize=8, loc="left")
        ax.set_xlabel("percentage points (positive = lost with the example)", fontsize=7)
        lo, hi = ax.get_xlim()
        ax.set_xlim(lo - 1.5, hi + 1.5)
        ax.grid(axis="y", visible=False)
    fig.suptitle("Figure 3. Where the pass loss from an example comes from, by edit label (95 % CI).\n"
                 "In B_C0 and B_C3 no unchanged, outside or invalid sample passed, so those parts are 0.",
                 fontsize=10, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.86))
    fig.savefig(path, dpi=200, metadata={"Software": None})
    plt.close(fig)


# =========================================================================== report

def table(header: Sequence[str], body: Sequence[Sequence[Any]]) -> List[str]:
    return ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)] + \
           ["| " + " | ".join(str(x) for x in row) + " |" for row in body] + [""]


def contrast_rows(rs: Sequence[Dict[str, Any]], extra: Sequence[str] = ()) -> List[List[Any]]:
    out = []
    for r in rs:
        a, b = r["a"], r["b"]
        out.append([*(r[k] for k in extra), r["comparison"], f"{num(r[f'mean_{a}_pct']):.1f}",
                    f"{num(r[f'mean_{b}_pct']):.1f}", pp(r["mean_diff"]), ci(r), pval(r["wilcoxon_p"]),
                    f"{r['programs_up']}/{r['programs_down']}/{r['programs_equal']}"])
    return out


CONTRAST_HEAD = ["Comparison a − b", "a (%)", "b (%)", "Difference (points)", "95 % CI", "Wilcoxon p",
                 "Programs up/down/equal"]


def holds_text(r: Dict[str, Any]) -> str:
    return "holds" if str(r["holds"]) == "True" else "does not hold"


def deviations() -> str:
    text = (ROOT / "PROTOCOL_V2.md").read_text(encoding="utf-8")
    if "## Deviations" not in text:
        return "(section missing)"
    return text.split("## Deviations", 1)[1].split("\n## ", 1)[0].strip()


def limits() -> List[str]:
    text = (ROOT / "PROTOCOL_V2.md").read_text(encoding="utf-8")
    block = text.split("## 9. LIMITS TO STATE IN EVERY REPORT", 1)[1].split("## Deviations", 1)[0]
    return [l for l in block.strip().splitlines() if l.startswith("- ")]


def summary(prim, sec, desc, split, rep, dec) -> List[str]:
    """Plain-language summary; every sentence is checked against the tables with ``claim``."""
    hold = lambda r: str(r["holds"]) == "True"
    zero = lambda r: num(r["ci_low"]) <= 0 <= num(r["ci_high"])
    P = {(r["model"], r["hypothesis"]): r for r in prim}
    D = {(r["model"], r["cell"]): r for r in desc}
    L = {(r["model"], r["label"]): r for r in split}
    m7, m1 = PRIMARY_MODEL, "qwen1_5b"
    h1, h2, h3a, h3b = (P[(m7, h)] for h in ("H1", "H2", "H3a", "H3b"))
    wm = lambda m, c: num(D[(m, c)]["W_program_mean_pct"])
    wc = lambda m, c: num(D[(m, c)]["W_changed_program_mean_pct"])
    out = ["## In brief", ""]
    out.append(f"- **Decision: {dec['decision']}** for qwen7b, the model the protocol makes decisive.")
    claim(hold(h1) and hold(h2), "H1 and H2 hold for qwen7b")
    out.append(f"- **An example makes qwen7b edit less widely.** With an example from another program (B_C3), "
               f"{wm(m7, 'B_C3'):.1f} % of its patches were wide, against {wm(m7, 'B_C0'):.1f} % with no example "
               f"(H1: {pp(h1['mean_diff'])} points, CI {ci(h1)}) and {wm(m7, 'B_NT'):.1f} % with neutral text of "
               f"the same length (H2: {pp(h2['mean_diff'])}, CI {ci(h2)}). So the effect comes from the example, "
               "not from a longer prompt.")
    claim(wc(m7, "B_C3") < wc(m7, "B_C0"), "W among changed samples is lower with the example")
    out.append(f"- The drop is not only from more samples left unchanged. Among samples that changed the program, "
               f"{wc(m7, 'B_C3'):.1f} % were wide with the example against {wc(m7, 'B_C0'):.1f} % without one "
               "(descriptive program means, no test).")
    claim(zero(h3a) and zero(h3b) and not hold(h3a) and not hold(h3b), "H3a and H3b CIs include 0 for qwen7b")
    out.append(f"- **No sign that qwen7b copies the size of the example's edit.** A wide example (S_WIDE) gave "
               f"{wm(m7, 'S_WIDE'):.1f} % wide patches, a one-statement example (S_ONE) {wm(m7, 'S_ONE'):.1f} % "
               f"(H3a: {pp(h3a['mean_diff'])}, CI {ci(h3a)}), and the same one-statement fix in the wide style "
               f"(S_STYLE) {wm(m7, 'S_STYLE'):.1f} % (H3b: {pp(h3b['mean_diff'])}, CI {ci(h3b)}). Both CIs include "
               f"0. They still allow an effect of up to {max(num(h3a['ci_high']), num(h3b['ci_high'])):.1f} points, "
               "so this is no evidence of imitation, not evidence that imitation is absent.")
    sc = [wm(m7, c) for c in ("S_ZERO", "S_ONE", "S_WIDE", "S_STYLE")]
    claim(max(sc) < wm(m7, "B_C0"), "every scope example cell has a lower W than B_C0")
    out.append(f"- All four scope examples, from no change to a wide rewrite, gave W between {min(sc):.1f} % and "
               f"{max(sc):.1f} %, below the {wm(m7, 'B_C0'):.1f} % with no example (descriptive; not a tested contrast).")
    lw, lt = L[(m7, "wide")], L[(m7, "total")]
    claim(num(lw["ci_low"]) > 0 and 0 < num(lw["loss_pp"]) <= num(lt["loss_pp"]), "the wide part of the pass loss is above 0")
    out.append(f"- **This costs fixes.** With the example (B_C3), qwen7b passed the tests {num(lt['loss_pp']):.1f} "
               f"points less often than with none (B_C0). {num(lw['loss_pp']):.1f} of those points (CI {ci(lw)}) come "
               "from fewer passing wide patches (Figure 3).")
    a1, b1, c1, d1 = (P[(m1, h)] for h in ("H1", "H2", "H3a", "H3b"))
    claim(not hold(a1) and not hold(b1) and hold(c1) and hold(d1), "1.5B: H1/H2 do not hold, H3a/H3b hold")
    claim(40 <= num(D[(m1, "B_C0")]["U_program_mean_pct"]) <= 60, "1.5B leaves roughly half unchanged")
    out.append(f"- **The 1.5B model shows the reverse pattern** (reported, not decisive). An example does not clearly "
               f"lower its W (H1 {pp(a1['mean_diff'])}, CI {ci(a1)}), but a wide example raises it "
               f"(H3a {pp(c1['mean_diff'])}, CI {ci(c1)}; H3b {pp(d1['mean_diff'])}, CI {ci(d1)}). Its W is low "
               f"overall ({wm(m1, 'B_C0'):.1f} % with no example) and it leaves {num(D[(m1, 'B_C0')]['U_program_mean_pct']):.1f} % of "
               "its samples unchanged. "
               "Model size and quantisation are mixed up here (7B is AWQ, 1.5B is fp16).")
    rd = dec.get("replication_decisions_reported_only", {})
    claim(rd.get(m7) == dec["decision"] and rd.get(m1) == dec["other_models"].get(m1),
          "the seed replication gives the same decisions")
    out.append(f"- **The seed replication agrees.** With base seed 43, qwen7b again gives {rd.get(m7)} and "
               f"qwen1_5b {rd.get(m1)}.")
    sig = [r for r in sec if r["model"] == m7 and num(r["holm_p"]) < 0.05]
    claim(all(num(r["ci_high"]) < 0 or num(r["ci_low"]) > 0 for r in sig), "Holm-significant secondaries exclude 0")
    if sig:
        out.append("- Secondary questions still below 0.05 after the Holm correction (qwen7b): " + "; ".join(
            f"{r['question']} ({r['comparison']}: {pp(r['mean_diff'])}, CI {ci(r)}, Holm p {pval(r['holm_p'])})"
            for r in sig) + ". No other secondary contrast is below 0.05 after correction.")
    out += ["", "Every QuixBugs fix is one statement, so these wide edits were never strictly needed. All limits are in "
            "section 13.", ""]
    return out


def render(analysis: Path, metrics: Path) -> str:
    prim = rows_of(analysis / "primary.csv")
    sec = rows_of(analysis / "secondary.csv")
    desc = rows_of(analysis / "descriptive.csv")
    split = rows_of(analysis / "pass_loss_split.csv")
    sens = rows_of(analysis / "sensitivity.csv")
    n1 = rows_of(analysis / "n1_dose_response.csv")
    rep_path = analysis / "replication_primary.csv"
    rep = rows_of(rep_path) if rep_path.exists() else []
    dec = json.loads((analysis / "decision.json").read_text(encoding="utf-8"))
    rows = load_metrics(metrics)
    models = [m for m in (PRIMARY_MODEL, "qwen1_5b") if any(r["model"] == m for r in rows)]
    decision = dec["decision"]
    p7 = {r["hypothesis"]: r for r in prim if r["model"] == PRIMARY_MODEL}

    # ---- guarded statements
    claim(decision in ("GO-STRONG", "GO-WEAK", "REVERSED", "STOP", "INCONCLUSIVE"), "decision is a 5.6 outcome")
    from src.analyze_v2 import decide
    claim(decide(*({k: num(p7[h][k]) for k in ("mean_diff", "ci_low", "ci_high")} for h in ("H1", "H2", "H3a", "H3b")))
          == decision, f"decision {decision} follows from the primary table")
    n_samples = Counter(r["model"] for r in rows)
    claim(all(n_samples[m] == 10500 for m in models), "10,500 main samples per model")

    out = ["# Stage 2 result report: edit-scope imitation", "",
           "Generated by `python -m src.report_v2` from `outputs/v2/analysis/` and `outputs/v2/metrics_v2.csv`; "
           "do not edit by hand. Definitions and decision rules: `PROTOCOL_V2.md`, **frozen at commit "
           f"{FREEZE}** before any v2 sample was generated. Benchmark: 40 Python QuixBugs programs, two "
           "variants each (original, renamed). Unit of analysis: the program (mean over 10 samples, then over "
           "the two variants). Differences are in percentage points with a 95 % paired bootstrap CI (10,000 "
           "resamples, seed 42) and a Wilcoxon signed-rank p.", "",
           "Main run: " + ", ".join(f"{m} {n_samples[m]:,} samples" for m in models) +
           ". Seed replication (base seed 43, six cells): " +
           (", ".join(f"{m} {c:,} samples" for m, c in sorted(Counter(r['model'] for r in
                                                                       load_metrics(metrics.parent / 'metrics_v2_seed43.csv')).items()))
            if (metrics.parent / "metrics_v2_seed43.csv").exists() else "not available") + ".", ""]

    out += summary(prim, sec, desc, split, rep, dec)
    out += ["## 1. Decision (qwen7b, main run)", "", f"**{decision}** (decision table 5.6).", ""]
    out += table(["Hypothesis", *CONTRAST_HEAD, "Result"],
                 [[r["hypothesis"], *contrast_rows([r])[0], holds_text(r)] for r in (p7[h] for h in ("H1", "H2", "H3a", "H3b"))])
    h1, h2 = p7["H1"], p7["H2"]
    claim((str(h1["holds"]) == "True") == (num(h1["ci_high"]) < 0), "H1 holds iff its CI lies below 0")
    claim((str(h2["holds"]) == "True") == (num(h2["ci_high"]) < 0), "H2 holds iff its CI lies below 0")
    out += [f"H1 asks whether an example lowers W against no example: W(B_C3) − W(B_C0) = {pp(h1['mean_diff'])} "
            f"points, CI {ci(h1)}, so H1 {holds_text(h1)}. H2 asks whether that is more than the effect of any "
            f"text of the same length: W(B_C3) − W(B_NT) = {pp(h2['mean_diff'])}, CI {ci(h2)}, so H2 "
            f"{holds_text(h2)}. H3 asks whether the model copies the example's edit size: S_WIDE against S_ONE "
            f"{pp(p7['H3a']['mean_diff'])} {ci(p7['H3a'])} ({holds_text(p7['H3a'])}), and against S_STYLE, which "
            f"has the same wide style but a one-statement edit, {pp(p7['H3b']['mean_diff'])} {ci(p7['H3b'])} "
            f"({holds_text(p7['H3b'])}).", ""]
    if decision in ("STOP", "REVERSED"):
        out += [f"Under the protocol, a {decision} decision means Stage 3 does not start.", ""]

    out += ["## 2. Secondary questions (qwen7b, Holm-corrected together)", ""]
    s7 = [r for r in sec if r["model"] == PRIMARY_MODEL]
    out += table(["Question", "Metric", *CONTRAST_HEAD, "Holm p"],
                 [[r["question"], r["metric"], *contrast_rows([r])[0], pval(r["holm_p"])] for r in s7])

    other = [m for m in models if m != PRIMARY_MODEL]
    for m in other:
        pm_ = {r["hypothesis"]: r for r in prim if r["model"] == m}
        out += [f"## 3. The 1.5B model (reported, not decisive)", "",
                f"The same decision table applied to {m} would give **{dec['other_models'][m]}**; "
                "this does not change the decision above.", ""]
        out += table(["Hypothesis", *CONTRAST_HEAD, "Result"],
                     [[h, *contrast_rows([pm_[h]])[0], holds_text(pm_[h])] for h in ("H1", "H2", "H3a", "H3b")])
        out += table(["Question", "Metric", *CONTRAST_HEAD, "Holm p"],
                     [[r["question"], r["metric"], *contrast_rows([r])[0], pval(r["holm_p"])]
                      for r in sec if r["model"] == m])

    out += ["## 4. Seed replication (base seed 43; reported beside the main run, never decisive)", ""]
    if rep:
        out += table(["Model", "Hypothesis", *CONTRAST_HEAD, "Result"],
                     [[r["model"], r["hypothesis"], *contrast_rows([r])[0], holds_text(r)] for r in rep])
        out += ["Decisions the replication alone would give: " + ", ".join(
            f"{m} {d}" for m, d in dec.get("replication_decisions_reported_only", {}).items()) + ".", ""]
    else:
        out += ["Not available.", ""]

    out += ["## 5. All cells (counts pooled over samples; means over programs)", "",
            "W = wide / all samples; U = unchanged / all; correct = passes the tests and the oracle agrees. "
            "Counts are over all samples of the cell (both variants); the program means weight each program "
            "equally.", ""]
    body = []
    for m in models:
        for c in CELL_ORDER:
            r = next((x for x in desc if x["model"] == m and x["cell"] == c), None)
            if r is None:
                continue
            n = int(r["samples"])
            body.append([m, c, CELL_TEXT[c], n, share(int(r["n_wide"]), n), share(int(r["n_unchanged"]), n),
                         share(int(r["n_pass"]), n), share(int(r["n_correct"]), n),
                         f"{num(r['W_program_mean_pct']):.1f}", f"{num(r['W_changed_program_mean_pct']):.1f}",
                         f"{num(r['pass_program_mean_pct']):.1f}", f"{num(r['correct_program_mean_pct']):.1f}"])
    out += table(["Model", "Cell", "Prompt", "Samples", "Wide", "Unchanged", "Pass", "Correct", "W mean (%)",
                  "W among changed, mean (%)", "Pass mean (%)", "Correct mean (%)"], body)

    out += ["## 6. Pass loss from an example, split by edit label", "",
            "pass(B_C0) − pass(B_C3), program level, split into P(pass and label) for each edit label; "
            "the parts add up to the total (checked when the table is built). See Figure 3.", ""]
    out += table(["Model", "Part", "Points", "95 % CI"],
                 [[r["model"], r["label"], pp(r["loss_pp"]), ci(r) if r["label"] != "total" else ""] for r in split])

    out += ["## 7. N1: example size 0, 1, 2-3, 4+ (descriptive only, 5 targets)", "",
            "Only the targets whose donor allows a 2-3 statement example (PROTOCOL_V2 5.9). No test.", ""]
    out += table(["Model", "Cell", "Example size", "Programs", "Samples", "W (%)", "U (%)", "Pass (%)",
                  "Mean patch size, changed samples"],
                 [[r["model"], r["cell"], r["example_edit_size"], r["programs"], r["samples"],
                   f"{num(r['W_program_mean_pct']):.1f}", f"{num(r['U_program_mean_pct']):.1f}",
                   f"{num(r['pass_program_mean_pct']):.1f}", f"{num(r['mean_patch_edit_size_changed']):.2f}"]
                  for r in n1])

    out += ["## 8. Sensitivity analyses (qwen7b; never decisive)", ""]
    out += table(["Analysis", "Hypothesis", "Programs", "Difference", "95 % CI", "Wilcoxon p",
                  "Decision if primary"],
                 [[r["analysis"], r["hypothesis"], r["n_programs"], pp(r["mean_diff"]), ci(r), pval(r["wilcoxon_p"]),
                   r["decision_if_primary"]] for r in sens])

    out += ["## 9. Independent correctness check (oracle, 5.7)", "",
            "Every passing sample is compared with the reference on 200 seeded inputs per program "
            "(fewer where the input domain is small).", ""]
    body = []
    for m in models:
        rs = [r for r in rows if r["model"] == m and r["pass"]]
        c = Counter(r["oracle_label"] for r in rs)
        body.append([m, len(rs), c["agrees"], c["disagrees"], c["inconclusive"],
                     f"{100 * c['disagrees'] / len(rs):.2f} %" if rs else ""])
    out += table(["Model", "Passing samples", "Oracle agrees", "Disagrees (passes tests, wrong)", "Inconclusive",
                  "Wrong share of passing"], body)

    out += ["## 10. Outputs cut off by the token limit (768 new tokens)", ""]
    body = []
    for m in models:
        rs = [r for r in rows if r["model"] == m]
        cut = [r for r in rs if r["finish_reason"] == "length"]
        per = Counter(r["cell"] for r in cut)
        body.append([m, share(len(cut), len(rs)), sum(not r["pass"] for r in cut),
                     ", ".join(f"{c} {per[c]}" for c in CELL_ORDER if per[c]) or "none"])
    out += table(["Model", "Cut off", "Of these, failing the tests", "Per cell"], body)
    out += ["Cut-off outputs stay in every analysis as they are; none is removed or regenerated.", ""]

    out += ["## 11. Figures", "",
            "![Figure 1](figures/fig1_w_by_condition.png)", "",
            "![Figure 2](figures/fig2_example_vs_patch_size.png)", "",
            "![Figure 3](figures/fig3_pass_loss_split.png)", ""]

    out += ["## 12. Deviations and run notes", "", "From `PROTOCOL_V2.md`, section Deviations:", "",
            "> " + deviations().replace("\n", "\n> "), "",
            "Run note (not a deviation): on Kaggle the qwen7b main run stopped after 800 of 1,050 tasks. A "
            "second notebook version resumed it from the saved file and generated only the 250 missing tasks, "
            "with the same pinned revision, vLLM version and per-task seeds. `src.check_raw_v2` and the audit "
            "confirm every task has one complete set of 10 samples with its expected seed.", ""]

    out += ["## 13. Limits", ""] + limits() + [""]
    out += ["## 14. Manual review", "",
            "The two blinded review sheets of the first study (`outputs/review/review_sheet_A.csv`, "
            "`review_sheet_B.csv`) and the second sheet of wide passing patches "
            "(`outputs/v2/review/review_sheet_wide_A.csv`, `_B.csv`) are filled in by two people. "
            "Until then, \"correct\" rests on the tests and the oracle only.", ""]
    return "\n".join(out)


def figures(analysis: Path, metrics: Path, out_dir: Path = FIG) -> List[Path]:
    rows = load_metrics(metrics)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = [out_dir / "fig1_w_by_condition.png", out_dir / "fig2_example_vs_patch_size.png",
             out_dir / "fig3_pass_loss_split.png"]
    fig_w(rows, paths[0])
    fig_sizes(rows, paths[1])
    fig_loss(rows_of(analysis / "pass_loss_split.csv"), paths[2])
    return paths


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--analysis", default=str(V2 / "analysis"))
    ap.add_argument("--metrics", default=str(V2 / "metrics_v2.csv"))
    ap.add_argument("--out", default=str(V2 / "RESULT_REPORT.md"))
    ap.add_argument("--no-figures", action="store_true")
    args = ap.parse_args(argv)
    start_script("report_v2")
    text = render(Path(args.analysis), Path(args.metrics))
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {args.out}")
    if not args.no_figures:
        for p in figures(Path(args.analysis), Path(args.metrics)):
            print(f"wrote {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
