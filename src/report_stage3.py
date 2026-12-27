"""outputs/v2/stage3/STAGE3_REPORT.md, generated from the Stage 3 tables (PROTOCOL_V2.md, section
"Stage 3", parts S3.1-S3.4). Every number comes from outputs/v2/stage3/analysis/*.csv,
stage3_summary.json, the Stage 3 metrics files or the Stage 2 tables in outputs/v2/analysis/; every
sentence that states a finding is guarded by ``report.claim`` and the build stops if the tables do not
support it. A part whose metrics file is missing is reported as pending, never filled in.

The three pre-registered readings, recomputed here from the tables and compared with
stage3_summary.json:
- S3.1 family: the narrowing effect is seen in the second family iff H1 and H2 hold for deepseek6_7b.
- S3.2 temperature 0.2: the result is consistent iff H1 holds for qwen7b at temperature 0.2.
- S3.3 must-change: the sentence removes the effect iff, for qwen7b, the CI of
  W(B_C3_MUST) - W(B_C0_MUST) is not entirely below 0.

  python -m src.report_stage3 [--analysis outputs/v2/stage3/analysis] [--stage3 outputs/v2/stage3]
                              [--stage2 outputs/v2/analysis] [--out outputs/v2/stage3/STAGE3_REPORT.md]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from src.analyze_v2 import (FAMILY_CELLS, FAMILY_LARGE, FAMILY_MODELS, MUST_CELLS, PRIMARY_MODEL, QWEN_MODELS,
                            T02_CELLS, decide, load_metrics)
from src.common import start_script
from src.report import claim
from src.report_v2 import (CONTRAST_HEAD, FREEZE, V2, ci, contrast_rows, deviations, holds_text, limits, num, pp,
                           pval, rows_of, share, table)

S3 = V2 / "stage3"
STAGE3_COMMIT = "7d325fe"   # first commit holding the Stage 3 protocol section (checked against git)
NAMES = {"deepseek1_3b": "DeepSeek-Coder-1.3B-Instruct (fp16)", "deepseek6_7b": "DeepSeek-Coder-6.7B-Instruct (fp16)",
         "qwen7b": "Qwen2.5-Coder-7B-Instruct (AWQ)", "qwen1_5b": "Qwen2.5-Coder-1.5B-Instruct (fp16)"}
# (part, metrics file, models, cells, samples expected per model)
PARTS = (("family", "metrics_family.csv", FAMILY_MODELS, FAMILY_CELLS, 5600),
         ("temperature_02", "metrics_t02.csv", QWEN_MODELS, T02_CELLS, 3200),
         ("must_change", "metrics_must.csv", QWEN_MODELS, MUST_CELLS, 1600))
# Words that need the user's approval (master prompt, hard constraints).
GUARDED_WORDS = ("proves", "proven", "necessary", "always", "generalises", "generalizes", "generalise")


def is_true(x: Any) -> bool:
    return str(x) == "True"


def below0(r: Dict[str, Any]) -> bool:
    return num(r["ci_high"]) < 0


# =========================================================================== parts

def data_status(metrics: Dict[str, Optional[List[Dict[str, Any]]]]) -> List[str]:
    """Sample counts per part and model against the counts S3.4 requires."""
    body, complete = [], True
    for part, fname, models, _, expected in PARTS:
        rows = metrics[part]
        for m in models:
            n = 0 if rows is None else sum(r["model"] == m for r in rows)
            ok = n == expected
            complete &= ok
            body.append([part, m, f"{n:,}", f"{expected:,}", "complete" if ok else "**pending**"])
    out = ["## Data", "", "Samples with tests, oracle and metrics, against the counts PROTOCOL_V2 S3.4 requires.", ""]
    out += table(["Part", "Model", "Samples", "Required", "Status"], body)
    out += ["All Stage 3 data is in." if complete else
            "**Draft: some Stage 3 data is not in yet.** Parts marked pending are not reported; no reading below "
            "uses them.", ""]
    return out


def family_section(prim: List[Dict[str, Any]], sec: List[Dict[str, Any]], split: List[Dict[str, Any]],
                   summ: Dict[str, Any], paste: List[Dict[str, Any]]) -> List[str]:
    out = ["## 1. Second model family (S3.1)", "",
           "DeepSeek-Coder-Instruct at 1.3B and 6.7B, both unquantised fp16, on the seven Stage 2 cells it shares "
           "(B_C0, B_C3, B_NT, B_KEEP, S_ONE, S_WIDE, S_STYLE). H1-H3b and the decision table are applied "
           "\"as if primary\"; this changes no Stage 2 decision.", ""]
    models = [m for m in FAMILY_MODELS if any(r["model"] == m for r in prim)]
    for m in models:
        pm = {r["hypothesis"]: r for r in prim if r["model"] == m}
        dec = decide(*({k: num(pm[h][k]) for k in ("mean_diff", "ci_low", "ci_high")} for h in ("H1", "H2", "H3a", "H3b")))
        claim(dec == summ["decisions_as_if_primary"][m], f"{m}: decision recomputed from the table")
        out += [f"### {NAMES[m]}", "", f"Decision table 5.6, as if primary: **{dec}**.", ""]
        out += table(["Hypothesis", *CONTRAST_HEAD, "Result"],
                     [[h, *contrast_rows([pm[h]])[0], holds_text(pm[h])] for h in ("H1", "H2", "H3a", "H3b")])
        out += table(["Question", "Metric", *CONTRAST_HEAD, "Holm p"],
                     [[r["question"], r["metric"], *contrast_rows([r])[0], pval(r["holm_p"])]
                      for r in sec if r["model"] == m])
        out += table(["Pass loss pass(B_C0) − pass(B_C3), part", "Points", "95 % CI"],
                     [[r["label"], pp(r["loss_pp"]), ci(r) if r["label"] != "total" else ""]
                      for r in split if r["model"] == m])
    big = {r["hypothesis"]: r for r in prim if r["model"] == FAMILY_LARGE}
    if big:
        seen = is_true(big["H1"]["holds"]) and is_true(big["H2"]["holds"])
        claim(seen == bool(summ["narrowing_seen_in_family"]), "family reading recomputed from the table")
        claim(is_true(big["H1"]["holds"]) == below0(big["H1"]) and is_true(big["H2"]["holds"]) == below0(big["H2"]),
              "H1/H2 hold iff their CIs lie below 0")
        h1, h2 = big["H1"], big["H2"]
        out += ["**Pre-registered reading.** " + (
            f"The narrowing effect **is seen** in the second family: for DeepSeek-Coder-6.7B an example lowers W "
            f"against no example (H1 {pp(h1['mean_diff'])} points, CI {ci(h1)}) and against neutral text of the "
            f"same length (H2 {pp(h2['mean_diff'])}, CI {ci(h2)})." if seen else
            f"The narrowing effect **is not seen** in the second family: for DeepSeek-Coder-6.7B, H1 "
            f"{holds_text(h1)} ({pp(h1['mean_diff'])} points, CI {ci(h1)}) and H2 {holds_text(h2)} "
            f"({pp(h2['mean_diff'])}, CI {ci(h2)}); the reading needs both."), ""]
    else:
        out += ["**Pre-registered reading: pending** (no DeepSeek-Coder-6.7B data).", ""]
    if paste:
        out += ["### Paste sensitivity (deviation D1, added after the 6.7B data were seen)", "",
                "H1-H3b without the samples that return the example's function instead of the target "
                "(`pastes_example_fn`), the Stage 2 sensitivity variant applied unchanged. Reported beside the "
                "pre-registered reading above, which stays on all samples; it does not replace it.", ""]
        body = []
        for r in paste:
            claim(is_true(r["holds"]) == (below0(r) if r["hypothesis"] in ("H1", "H2") else num(r["ci_low"]) > 0),
                  f"{r['model']} {r['hypothesis']} (paste sensitivity): holds matches its CI")
            body.append([r["model"], r["hypothesis"], r["samples_removed"], r["n_programs"], pp(r["mean_diff"]), ci(r),
                         pval(r["wilcoxon_p"]), holds_text(r), r["decision_if_primary"]])
        out += table(["Model", "Hypothesis", "Samples removed", "Programs", "Difference (points)", "95 % CI",
                      "Wilcoxon p", "Result", "Decision if primary"], body)
        full = {(r["model"], r["hypothesis"]): r for r in prim}
        changed = [f"{r['model']} {r['hypothesis']}" for r in paste
                   if (r["model"], r["hypothesis"]) in full and r["holds"] != full[(r["model"], r["hypothesis"])]["holds"]]
        out += [("Without these samples, the result changes for: " + ", ".join(changed) + "." if changed else
                 "Without these samples, every hypothesis keeps the result it has on all samples."), ""]
    return out


def temperature_section(t02: List[Dict[str, Any]], stage2: List[Dict[str, Any]], summ: Dict[str, Any]) -> List[str]:
    out = ["## 2. Decoding sensitivity: temperature 0.2 (S3.2)", "",
           "qwen7b and qwen1_5b, cells B_C0, B_C3, S_WIDE, S_STYLE at temperature 0.2 (Stage 2: 0.7), same per-task "
           "seeds. H3a needs S_ONE, which was not run. The Stage 2 value (temperature 0.7, main run) is beside "
           "each row.", ""]
    s2 = {(r["model"], r["hypothesis"]): r for r in stage2}
    body = []
    for r in t02:
        b = s2.get((r["model"], r["hypothesis"]))
        claim(is_true(r["holds"]) == (below0(r) if r["hypothesis"] == "H1" else num(r["ci_low"]) > 0),
              f"{r['model']} {r['hypothesis']}: holds matches its CI")
        body.append([r["model"], r["hypothesis"], *contrast_rows([r])[0], holds_text(r),
                     f"{pp(b['mean_diff'])} {ci(b)}" if b else ""])
    out += table(["Model", "Hypothesis", *CONTRAST_HEAD, "Result at 0.2", "Stage 2 at 0.7: difference, CI"], body)
    h1 = next((r for r in t02 if r["model"] == PRIMARY_MODEL and r["hypothesis"] == "H1"), None)
    if h1 is None:
        return out + ["**Pre-registered reading: pending** (no qwen7b data).", ""]
    ok = is_true(h1["holds"])
    claim(ok == bool(summ["h1_holds_qwen7b"]), "temperature reading recomputed from the table")
    out += ["**Pre-registered reading.** " + (
        f"The result **is consistent** at temperature 0.2: for qwen7b an example lowers W against no example "
        f"(H1 {pp(h1['mean_diff'])} points, CI {ci(h1)})." if ok else
        f"The result **is not consistent** at temperature 0.2: for qwen7b, H1 does not hold "
        f"({pp(h1['mean_diff'])} points, CI {ci(h1)})."), ""]
    return out


def must_section(must: List[Dict[str, Any]], summ: Dict[str, Any]) -> List[str]:
    out = ["## 3. Must-change prompt (S3.3)", "",
           "B_C0_MUST and B_C3_MUST are the frozen B_C0 and B_C3 prompts with one added line, \"The program "
           "definitely contains a bug. You must change it.\", just before the return instruction. The question is "
           "whether the narrowing effect is only a side effect of leaving more programs unchanged.", ""]
    for m in [m for m in QWEN_MODELS if any(r["model"] == m for r in must)]:
        rs = [r for r in must if r["model"] == m]
        out += [f"### {NAMES[m]}", ""]
        body = [[r["kind"], r.get("metric", ""), r["comparison"], r["n_programs"], pp(r["mean_diff"]), ci(r),
                 pval(r["wilcoxon_p"])] for r in rs]
        out += table(["Kind", "Metric", "Comparison", "Programs", "Difference (points)", "95 % CI", "Wilcoxon p"], body)
    w7 = next((r for r in must if r["model"] == PRIMARY_MODEL and r.get("metric") == "W"
               and r["kind"] == "contrast under the sentence"), None)
    if w7 is None:
        return out + ["**Pre-registered reading: pending** (no qwen7b data).", ""]
    removed = not below0(w7)
    claim(removed == bool(summ["effect_removed_qwen7b"]), "must-change reading recomputed from the table")
    claim(is_true(w7["holds"]) == below0(w7), "the W contrast holds iff its CI lies below 0")
    out += ["**Pre-registered reading.** " + (
        f"**The must-change sentence removes the effect.** With the sentence, W(B_C3_MUST) − W(B_C0_MUST) for "
        f"qwen7b is {pp(w7['mean_diff'])} points, CI {ci(w7)}, which is not entirely below 0. So the Stage 2 "
        "narrowing is not seen once the prompt says a change is required." if removed else
        f"**The must-change sentence does not remove the effect.** With the sentence, an example still lowers W "
        f"for qwen7b: W(B_C3_MUST) − W(B_C0_MUST) = {pp(w7['mean_diff'])} points, CI {ci(w7)}, entirely below 0."), ""]
    return out


def counts_section(metrics: Dict[str, Optional[List[Dict[str, Any]]]]) -> List[str]:
    """Per part and model: oracle verdicts on passing samples, cut-off outputs, invalid samples."""
    out = ["## 4. Checks per run: oracle, cut-off outputs, invalid samples", "",
           "Oracle: every passing sample is compared with the reference on seeded inputs (5.7). Cut off = stopped "
           "by the 768-token limit. Invalid = unparseable, or the target function is missing (5.1). Nothing is "
           "removed or regenerated.", ""]
    body = []
    for part, _, models, _, _ in PARTS:
        rows = metrics[part]
        if rows is None:
            continue
        for m in models:
            rs = [r for r in rows if r["model"] == m]
            if not rs:
                continue
            ps = [r for r in rs if r["pass"]]
            c = Counter(r["oracle_label"] for r in ps)
            body.append([part, m, len(rs), len(ps), c["agrees"], c["disagrees"], c["inconclusive"],
                         share(sum(r["finish_reason"] == "length" for r in rs), len(rs)),
                         share(sum(r["edit_label"] == "invalid" for r in rs), len(rs))])
    out += table(["Part", "Model", "Samples", "Passing", "Oracle agrees", "Disagrees", "Inconclusive", "Cut off",
                  "Invalid"], body)
    out += ["Invalid samples by cell: unparseable, or parseable with the target function missing; of the latter, "
            "how many define a top-level function with the example program's name (`pastes_example_fn`, the field "
            "behind the Stage 2 sensitivity analysis \"samples that paste in the example's function\"). Counts only; "
            "these samples stay in every analysis, where they count as not wide.", ""]
    body = []
    for part, _, models, cells, _ in PARTS:
        rows = metrics[part]
        if rows is None:
            continue
        for m in models:
            for c in cells:
                rs = [r for r in rows if r["model"] == m and r["cell"] == c]
                inv = [r for r in rs if r["edit_label"] == "invalid"]
                if not rs:
                    continue
                miss = [r for r in inv if r["parse_ok"]]
                body.append([part, m, c, len(rs), len(inv), len(inv) - len(miss), len(miss),
                             share(sum(r["pastes_example_fn"] for r in miss), len(rs))])
    out += table(["Part", "Model", "Cell", "Samples", "Invalid", "Unparseable", "Target function missing",
                  "Of these, the example's function (share of all samples)"], body)
    return out


def descriptive_section(analysis: Path) -> List[str]:
    out = ["## 5. All cells (counts pooled over samples; means over programs)", ""]
    body = []
    for part, fname in (("family", "family_descriptive.csv"), ("temperature 0.2", "temperature_02_descriptive.csv"),
                        ("must-change", "must_change_descriptive.csv")):
        p = analysis / fname
        if not p.exists():
            continue
        for r in rows_of(p):
            n = int(r["samples"])
            body.append([part, r["model"], r["cell"], n, share(int(r["n_wide"]), n), share(int(r["n_unchanged"]), n),
                         share(int(r["n_pass"]), n), f"{num(r['W_program_mean_pct']):.1f}",
                         f"{num(r['W_changed_program_mean_pct']):.1f}", f"{num(r['U_program_mean_pct']):.1f}",
                         f"{num(r['pass_program_mean_pct']):.1f}"])
    out += table(["Part", "Model", "Cell", "Samples", "Wide", "Unchanged", "Pass", "W mean (%)",
                  "W among changed (%)", "U mean (%)", "Pass mean (%)"], body)
    return out


def stage3_deviations() -> str:
    """The 'Stage 3 deviations' subsection of PROTOCOL_V2.md, verbatim."""
    from src.common import ROOT
    text = (ROOT / "PROTOCOL_V2.md").read_text(encoding="utf-8")
    mark = "### Stage 3 deviations"
    return text.split(mark, 1)[1].split("\n## ", 1)[0].strip() if mark in text else "None."


# =========================================================================== report

def render(analysis: Path = S3 / "analysis", stage3: Path = S3, stage2: Path = V2 / "analysis") -> str:
    summ_path = analysis / "stage3_summary.json"
    summ = json.loads(summ_path.read_text(encoding="utf-8")) if summ_path.exists() else {"skipped": []}
    metrics = {part: (load_metrics(stage3 / fname) if (stage3 / fname).exists() else None)
               for part, fname, *_ in PARTS}
    from src.audit import _stage3_commit
    found = _stage3_commit()        # None without git (the release rebuild folder)
    claim(found is None or found.startswith(STAGE3_COMMIT), f"Stage 3 protocol commit is {STAGE3_COMMIT}")
    n13 = 0 if metrics["family"] is None else sum(r["model"] == "deepseek1_3b" for r in metrics["family"])
    out = ["# Stage 3 report: is the edit-scope result general and useful?", "",
           "Generated by `python -m src.report_stage3` from `outputs/v2/stage3/`; do not edit by hand. Definitions: "
           f"`PROTOCOL_V2.md`, frozen at commit {FREEZE}; the Stage 3 section was committed at {STAGE3_COMMIT}, before "
           "any Stage 3 sample. Stage 3 is exploratory: it changes no Stage 2 decision, its three readings carry no "
           "multiplicity correction across them, and none is confirmatory. Unit of analysis: the program; "
           "differences in percentage points with a 95 % paired bootstrap CI (10,000 resamples, seed 42) and a "
           "Wilcoxon signed-rank p.", ""]
    out += data_status(metrics)

    readings = []
    if "family" in summ and metrics["family"] is not None and any(r["model"] == FAMILY_LARGE for r in metrics["family"]):
        readings.append(f"- Second family (S3.1): narrowing **{'seen' if summ['family']['narrowing_seen_in_family'] else 'not seen'}** "
                        "for DeepSeek-Coder-6.7B.")
    if "temperature_02" in summ:
        readings.append(f"- Temperature 0.2 (S3.2): **{'consistent' if summ['temperature_02']['h1_holds_qwen7b'] else 'not consistent'}** "
                        "for qwen7b.")
    if "must_change" in summ and summ["must_change"]["effect_removed_qwen7b"] is not None:
        readings.append("- Must-change sentence (S3.3): **" + ("removes" if summ["must_change"]["effect_removed_qwen7b"]
                                                               else "does not remove") + "** the effect for qwen7b.")
    out += ["## In brief: the three pre-registered readings", ""] + (readings or ["- None available yet."])
    out += ["", "Each reading is recomputed from its table below and checked against `stage3_summary.json`.", ""]

    if "family" in summ and (analysis / "family_primary.csv").exists():
        out += family_section(rows_of(analysis / "family_primary.csv"), rows_of(analysis / "family_secondary.csv"),
                              rows_of(analysis / "family_pass_loss_split.csv"), summ["family"],
                              rows_of(analysis / "family_paste_sensitivity.csv")
                              if (analysis / "family_paste_sensitivity.csv").exists() else [])
    else:
        out += ["## 1. Second model family (S3.1)", "", "Pending.", ""]
    if "temperature_02" in summ and (analysis / "temperature_02.csv").exists():
        out += temperature_section(rows_of(analysis / "temperature_02.csv"), rows_of(stage2 / "primary.csv"),
                                   summ["temperature_02"])
    else:
        out += ["## 2. Decoding sensitivity: temperature 0.2 (S3.2)", "", "Pending.", ""]
    if "must_change" in summ and (analysis / "must_change.csv").exists():
        out += must_section(rows_of(analysis / "must_change.csv"), summ["must_change"])
    else:
        out += ["## 3. Must-change prompt (S3.3)", "", "Pending.", ""]

    out += counts_section(metrics)
    out += descriptive_section(analysis)
    out += ["## 6. Deviations and run notes", "", "From `PROTOCOL_V2.md`, section Deviations:", "",
            "> " + deviations().replace("\n", "\n> "), "", "From `PROTOCOL_V2.md`, section Stage 3 deviations:", "",
            "> " + stage3_deviations().replace("\n", "\n> "), "",
            "Run notes (not deviations): the first Kaggle family run completed DeepSeek-Coder-6.7B (5,600 samples) but "
            "stopped DeepSeek-Coder-1.3B after 80 of 560 tasks without a summary line. Those 800 partial samples are "
            "kept in `raw_family_deepseek1_3b_partial_run1.jsonl` and not used. " + (
            "DeepSeek-Coder-1.3B was generated again in full in a later notebook version with the same revision and "
            "per-task seeds, and its rows were added to `raw_family.jsonl` (ASSUMPTIONS.md)." if n13 == 5600 else
            "DeepSeek-Coder-1.3B is being generated again in full (pending)."), ""]
    out += ["## 7. Limits", ""] + limits() + [
        "- Stage 3 limits: DeepSeek prompts reuse the B_NT text length-matched with the Qwen tokenizer; the two "
        "families differ in quantisation (Qwen 7B is AWQ, DeepSeek is fp16 at both sizes), so a family difference "
        "is not a size or quantisation effect; temperature 0.2 covers only four cells.", ""]
    out += ["## 8. Manual review", "",
            "The four blinded review sheets (`outputs/review/review_sheet_A.csv`, `review_sheet_B.csv`, "
            "`outputs/v2/review/review_sheet_wide_A.csv`, `_B.csv`) are not filled in yet. Until then, \"correct\" "
            "rests on the tests and the oracle only.", ""]
    text = "\n".join(out)
    bad = [w for w in GUARDED_WORDS if re.search(rf"\b{w}\b", text, flags=re.IGNORECASE)]
    claim(not bad, f"no word that needs the user's approval ({bad})")
    return text


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--analysis", default=str(S3 / "analysis"))
    ap.add_argument("--stage3", default=str(S3), help="folder with metrics_{family,t02,must}.csv")
    ap.add_argument("--stage2", default=str(V2 / "analysis"), help="Stage 2 tables (primary.csv)")
    ap.add_argument("--out", default=str(S3 / "STAGE3_REPORT.md"))
    args = ap.parse_args(argv)
    start_script("report_stage3")
    text = render(Path(args.analysis), Path(args.stage3), Path(args.stage2))
    Path(args.out).write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
