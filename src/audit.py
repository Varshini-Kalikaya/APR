"""Reviewer-requirement audit (second study, section 7). Writes REVIEWER_MATRIX.md from the checks.

  python -m src.audit         exit 1 if any AUTO check FAILS

Status per row: PASS (an AUTO check passed; its evidence file is named), FAIL (an AUTO check found a
problem), PENDING (the evidence does not exist yet at this stage, e.g. no v2 generation), OPEN (not
solved; needs people or a later stage), MANUAL (checked by reading, not by code). A row is never PASS
without a file that proves it. This study does not repair the HAKG-APR paper and uses none of its numbers.
"""
from __future__ import annotations

import ast
import csv
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from src.common import OUTPUTS, ROOT, read_jsonl, start_script

V2 = OUTPUTS / "v2"
BANNED = ("proves", "proven", "necessary", "always", "generalises", "generalizes", "generalise", "generalize")
APPROVED_WORDS = ROOT / "data" / "approved_claim_words.txt"
Result = Tuple[str, str, str]  # status, evidence file(s), detail


def _csv(path: Path) -> List[Dict[str, str]]:
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _f(x: Any) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return float("nan")


def _rel(p: Path) -> str:
    return p.relative_to(ROOT).as_posix()


# =========================================================================== checks

def check_recompute() -> Result:
    """Recompute table values from the sample rows: first-study pass rates, Stage 0 label counts,
    oracle summary counts."""
    problems, evidence = [], []
    m = OUTPUTS / "metrics.csv"
    t = OUTPUTS / "tables" / "pass_rate_summary.csv"
    if m.exists() and t.exists():
        per = defaultdict(list)
        for r in _csv(m):
            per[(r["model"], r["variant"], r["condition"], r["program"])].append(r["pass"].lower() == "true")
        means = defaultdict(list)
        for (mo, v, c, p), xs in per.items():
            means[(mo, v, c)].append(sum(xs) / len(xs))
        for r in _csv(t):
            vals = means[(r["model"], r["variant"], r["condition"])]
            if abs(sum(vals) / len(vals) - _f(r["pass_rate"])) > 1e-9 or len(vals) != int(_f(r["n_programs"])):
                problems.append(f"pass_rate_summary {r['model']} {r['variant']} {r['condition']}")
        evidence.append(_rel(t))
    lab = V2 / "stage0" / "edit_labels_first_study.csv"
    shares = V2 / "stage0" / "edit_label_shares.csv"
    if lab.exists() and shares.exists():
        rows = _csv(lab)
        for r in _csv(shares):
            sel = [x for x in rows if x["model"] == r["model"] and x["condition"] == r["condition"]
                   and (r["variant"] == "both" or x["variant"] == r["variant"])]
            wide = sum(x["label"] == "wide" for x in sel)
            if len(sel) != int(r["n_samples"]) or wide != int(r["n_wide"]) or \
                    abs(100 * wide / len(sel) - _f(r["W_pct"])) > 1e-9:
                problems.append(f"edit_label_shares {r['model']} {r['variant']} {r['condition']}")
        evidence.append(_rel(shares))
    osamp = V2 / "oracle" / "first_study_oracle_samples.csv"
    osum = V2 / "oracle" / "first_study_oracle_summary.csv"
    if osamp.exists() and osum.exists():
        rows = _csv(osamp)
        for r in _csv(osum):
            sel = [x for x in rows if x["model"] == r["model"]
                   and (r["variant"] == "both" or x["variant"] == r["variant"])
                   and (r["condition"] == "all" or x["condition"] == r["condition"])]
            for lab_ in ("agrees", "disagrees", "inconclusive"):
                if sum(x["oracle"] == lab_ for x in sel) != int(r[lab_]):
                    problems.append(f"oracle summary {r['model']} {r['variant']} {r['condition']} {lab_}")
            if len(sel) != int(r["passing_samples"]):
                problems.append(f"oracle summary {r['model']} {r['variant']} {r['condition']} n")
        evidence.append(_rel(osum))
    desc = V2 / "analysis" / "descriptive.csv"
    met = V2 / "metrics_v2.csv"
    if desc.exists() and met.exists():
        groups = defaultdict(list)
        for r in _csv(met):
            groups[(r["model"], r["cell"])].append(r)
        for r in _csv(desc):
            rs = groups[(r["model"], r["cell"])]
            want = {"samples": len(rs), "n_pass": sum(x["pass"] == "True" for x in rs),
                    "n_correct": sum(x["correct"] == "True" for x in rs),
                    "n_cut_by_token_limit": sum(x["finish_reason"] == "length" for x in rs),
                    **{f"n_{lab}": sum(x["edit_label"] == lab for x in rs)
                       for lab in ("wide", "narrow", "unchanged", "outside", "invalid")}}
            for k, v in want.items():
                if int(_f(r[k])) != v:
                    problems.append(f"descriptive {r['model']} {r['cell']} {k}: table {r[k]}, samples {v}")
        evidence.append(_rel(desc))
        prim, dec = V2 / "analysis" / "primary.csv", V2 / "analysis" / "decision.json"
        if prim.exists() and dec.exists():
            from src.analyze_v2 import PRIMARY_MODEL, decide
            hs = {r["hypothesis"]: {k: _f(r[k]) for k in ("mean_diff", "ci_low", "ci_high")}
                  for r in _csv(prim) if r["model"] == PRIMARY_MODEL}
            stored = json.loads(dec.read_text(encoding="utf-8"))["decision"]
            if decide(hs["H1"], hs["H2"], hs["H3a"], hs["H3b"]) != stored:
                problems.append(f"decision.json says {stored}, the primary table gives another decision")
            evidence.append(_rel(dec))
    if not evidence:
        return "PENDING", "", "no tables yet"
    return ("FAIL" if problems else "PASS"), ", ".join(evidence), "; ".join(problems[:5]) or "all recomputed values match"


EST_COLS = ("mean_diff", "pass_rate", "effect", "mean_G", "auc", "mean_shown")


def check_estimate_in_ci() -> Result:
    """Every CSV row with an estimate and ci_low/ci_high has the estimate inside its CI."""
    files = sorted((OUTPUTS / "tables").glob("*.csv")) + sorted(V2.rglob("*.csv")) if V2.exists() else \
        sorted((OUTPUTS / "tables").glob("*.csv"))
    bad, n = [], 0
    for f in files:
        rows = _csv(f)
        if not rows or "ci_low" not in rows[0]:
            continue
        est = next((c for c in EST_COLS if c in rows[0]), None)
        if est is None:
            continue
        for i, r in enumerate(rows):
            e, lo, hi = _f(r[est]), _f(r["ci_low"]), _f(r["ci_high"])
            if any(math.isnan(x) for x in (e, lo, hi)):
                continue
            n += 1
            if not lo - 1e-12 <= e <= hi + 1e-12:
                bad.append(f"{_rel(f)} row {i + 2}: {est}={e:.4f} outside [{lo:.4f}, {hi:.4f}]")
    return ("FAIL" if bad else "PASS"), f"{len(files)} CSV files under outputs/tables and outputs/v2", \
        "; ".join(bad[:5]) or f"{n} rows checked"


def _v2_sources() -> List[Path]:
    names = ["edit_scope", "oracle", "donors", "prompts_v2", "build_tasks_v2", "metrics_v2", "analyze_v2", "audit"]
    return [ROOT / "src" / f"{n}.py" for n in names if (ROOT / "src" / f"{n}.py").exists()]


def check_effect_size() -> Result:
    """No effect size other than 5.5's (mean paired difference + programs up/down/equal) in v2 code or outputs."""
    pat = re.compile(r"cliff|cohen'?s[ _]d\b|hedges|eta[ _]squared|odds[ _]ratio", re.I)
    hits = []
    for f in _v2_sources() + ([p for p in V2.rglob("*") if p.suffix in (".csv", ".md", ".json")] if V2.exists() else []):
        if f.name == "audit.py":
            continue
        if pat.search(f.read_text(encoding="utf-8", errors="replace")):
            hits.append(_rel(f))
    return ("FAIL" if hits else "PASS"), "src/*_v2, outputs/v2", ", ".join(hits) or "none found"


def check_no_g_in_metrics_v2() -> Result:
    f = ROOT / "src" / "metrics_v2.py"
    if not f.exists():
        return "PENDING", "", "src/metrics_v2.py is built in Stage 1"
    tree = ast.parse(f.read_text(encoding="utf-8"))
    used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | \
           {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
    bad = used & {"g_h", "entities", "copy_score"}
    return ("FAIL" if bad else "PASS"), _rel(f), f"uses {sorted(bad)}" if bad else "no G/H/entity code used"


def check_correctness() -> Result:
    val = V2 / "oracle" / "validation.csv"
    if not val.exists():
        return "PENDING", "", "oracle not validated"
    rows = _csv(val)
    bad = [r for r in rows if r["ok"] != "True"]
    if bad:
        return "FAIL", _rel(val), f"{len(bad)} validation checks not as expected"
    kappa = OUTPUTS / "review" / "kappa.json"
    if not kappa.exists():
        return "OPEN", _rel(val), f"oracle validation {len(rows)}/{len(rows)} PASS; manual review sheets not filled, no kappa.json"
    k = json.loads(kappa.read_text(encoding="utf-8"))
    return "PASS", f"{_rel(val)}, {_rel(kappa)}", f"oracle validated; kappa {k['cohen_kappa']:.3f}"


FREEZE_COMMIT = "52e20eb"
V2_CONDITIONS_SEED43 = ("B_C0", "B_C3", "B_NT", "S_ONE", "S_WIDE", "S_STYLE")


def _git_show(rev_path: str) -> Optional[bytes]:
    import subprocess
    try:
        return subprocess.run(["git", "show", rev_path], cwd=ROOT, capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None


def check_protocol_before_data() -> Result:
    """Raw rows carry no clock time, so the order is shown by content: every generated v2 sample
    belongs to a task of outputs/v2/tasks_v2.jsonl, and that file is byte-identical to the one in the
    freeze commit (PROTOCOL_V2 frozen there). No sample could be generated from these prompts before
    that commit existed. PROTOCOL_V2.md sections 1-5.10 must also be unchanged since that commit (only
    the Deviations section may grow)."""
    proto, raw, tasks = ROOT / "PROTOCOL_V2.md", V2 / "raw_outputs_v2.jsonl", V2 / "tasks_v2.jsonl"
    if not proto.exists() or not raw.exists():
        return "PENDING", "", "needs the frozen PROTOCOL_V2.md commit and v2 generations"
    frozen_tasks = _git_show(f"{FREEZE_COMMIT}:outputs/v2/tasks_v2.jsonl")
    frozen_proto = _git_show(f"{FREEZE_COMMIT}:PROTOCOL_V2.md")
    if frozen_tasks is None or frozen_proto is None:
        return "FAIL", _rel(proto), f"cannot read the freeze commit {FREEZE_COMMIT} with git"
    problems = []
    if frozen_tasks.replace(b"\r\n", b"\n") != tasks.read_bytes().replace(b"\r\n", b"\n"):
        problems.append("tasks_v2.jsonl differs from the freeze commit")
    cut = "## Deviations"
    now = proto.read_text(encoding="utf-8").replace("\r\n", "\n")
    was = frozen_proto.decode("utf-8").replace("\r\n", "\n")
    if now.split(cut, 1)[0] != was.split(cut, 1)[0]:
        problems.append("PROTOCOL_V2.md changed above its Deviations section since the freeze commit")
    ids = {t["task_id"] for t in read_jsonl(tasks)}
    stray = sum(1 for f in (raw, V2 / "raw_outputs_v2_seed43.jsonl") if f.exists()
                for r in read_jsonl(f) if r["task_id"] not in ids)
    if stray:
        problems.append(f"{stray} generated rows belong to no frozen task")
    detail = f"every v2 sample comes from the task file frozen in {FREEZE_COMMIT}; protocol unchanged above Deviations"
    s3 = _stage3_protocol_check(ids)
    if s3 is not None:
        problems += s3[0]
        detail += "; " + s3[1]
    return ("FAIL" if problems else "PASS"), f"{_rel(proto)}, {_rel(tasks)} (git {FREEZE_COMMIT})", \
        "; ".join(problems) or detail


STAGE3_MARK = "## Stage 3 (written after the Stage 2 decision"


def _stage3_commit() -> Optional[str]:
    """The first commit whose PROTOCOL_V2.md holds the Stage 3 section, or None."""
    import subprocess
    try:
        out = subprocess.run(["git", "log", "--reverse", "--format=%H", "-S", STAGE3_MARK, "--", "PROTOCOL_V2.md"],
                             cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    except (OSError, subprocess.CalledProcessError):
        return None
    return out[0] if out else None


def _stage3_protocol_check(v2_ids: set) -> Optional[Tuple[List[str], str]]:
    """Stage 3 data, if any: the Stage 3 protocol section must be committed, tasks_v2_stage3.jsonl must
    equal the file in that commit, and every Stage 3 row must belong to a frozen task."""
    from src.analyze_v2 import STAGE3_RUNS
    raws = [(V2 / "stage3" / f, t) for f, t, *_ in STAGE3_RUNS if (V2 / "stage3" / f).exists()]
    if not raws:
        return None
    commit = _stage3_commit()
    if commit is None:
        return ["Stage 3 data exist but no commit holds the Stage 3 protocol section"], ""
    problems = []
    s3_tasks = V2 / "tasks_v2_stage3.jsonl"
    frozen = _git_show(f"{commit}:outputs/v2/tasks_v2_stage3.jsonl")
    if frozen is None or not s3_tasks.exists() or \
            frozen.replace(b"\r\n", b"\n") != s3_tasks.read_bytes().replace(b"\r\n", b"\n"):
        problems.append(f"tasks_v2_stage3.jsonl differs from the Stage 3 protocol commit {commit[:7]}")
    ids = v2_ids | ({t["task_id"] for t in read_jsonl(s3_tasks)} if s3_tasks.exists() else set())
    stray = sum(1 for f, _ in raws for r in read_jsonl(f) if r["task_id"] not in ids)
    if stray:
        problems.append(f"{stray} Stage 3 rows belong to no frozen task")
    return problems, f"Stage 3: {len(raws)} files, tasks frozen in {commit[:7]} before generation"


def check_budgets() -> Result:
    """Same samples, sampling settings and token limit in every cell: every task of every model has
    one complete set of n = 10 with the per-task seed; every v2 generation-log entry used n = 10; the
    config's sampling block is the one in the freeze commit."""
    raw = V2 / "raw_outputs_v2.jsonl"
    if not raw.exists():
        return "PENDING", "", "no v2 generations yet"
    import yaml
    from src.common import load_config, stable_seed
    from src.generate import load_complete_sets
    problems = []
    cfg = load_config()
    frozen = _git_show(f"{FREEZE_COMMIT}:config.yaml")
    if frozen is None or yaml.safe_load(frozen.decode("utf-8"))["sampling"] != cfg["sampling"]:
        problems.append("config sampling block differs from the freeze commit")
    n = int(cfg["sampling"]["n"])
    tasks = read_jsonl(V2 / "tasks_v2.jsonl")
    for path, base, cells in ((raw, int(cfg["sampling"]["base_seed"]), None),
                              (V2 / "raw_outputs_v2_seed43.jsonl", 43, V2_CONDITIONS_SEED43)):
        if not path.exists():
            problems.append(f"{path.name} missing")
            continue
        want = [t["task_id"] for t in tasks if cells is None or t["condition"] in cells]
        for m in sorted({r["model"] for r in read_jsonl(path)}):
            sets = load_complete_sets(path, m)
            miss = [t for t in want if t not in sets]
            bad_n = [t for t in want if t in sets and len(sets[t]) != n]
            bad_seed = [t for t in want if t in sets and any(int(r["seed"]) != stable_seed(base, t, m) for r in sets[t])]
            if miss or bad_n or bad_seed:
                problems.append(f"{path.name} {m}: {len(miss)} missing, {len(bad_n)} not n={n}, {len(bad_seed)} wrong seed")
    from src.analyze_v2 import STAGE3_RUNS
    s3_done = []
    for fname, tname, models, cells, temp in STAGE3_RUNS:
        path = V2 / "stage3" / fname
        if not path.exists():
            continue
        want = [t["task_id"] for t in read_jsonl(V2 / tname) if t["condition"] in cells]
        for m in models:
            sets = load_complete_sets(path, m)
            miss = [t for t in want if t not in sets]
            bad = [t for t in want if t in sets and (len(sets[t]) != n or any(
                int(r["seed"]) != stable_seed(int(cfg["sampling"]["base_seed"]), t, m) or r.get("temperature") != temp
                for r in sets[t]))]
            if miss or bad:
                problems.append(f"stage3/{fname} {m}: {len(miss)} missing, {len(bad)} with wrong n, seed or temperature")
        s3_done.append(fname)
    log = V2 / "generation_log_v2.jsonl"
    if log.exists():
        bad = [r for r in read_jsonl(log) if "smoke" not in r["out"] and int(r["n"]) != n]
        if bad:
            problems.append(f"{len(bad)} generation-log runs not at n={n}")
    return ("FAIL" if problems else "PASS"), f"{_rel(raw)}, raw_outputs_v2_seed43.jsonl, config.yaml", \
        "; ".join(problems) or f"every cell: n={n}, temperature {cfg['sampling']['temperature']}, top_p " \
        f"{cfg['sampling']['top_p']}, max_new_tokens {cfg['sampling']['max_new_tokens']}, per-task seeds" + \
        (f"; Stage 3 files complete: {', '.join(s3_done)}" if s3_done else "")


def check_provenance() -> Result:
    """Every generated row stores revision, seed, backend and a task id whose prompt is stored."""
    raw = OUTPUTS / "raw_outputs.jsonl"
    tasks = {t["task_id"] for t in read_jsonl(OUTPUTS / "tasks.jsonl") if t.get("user_prompt")}
    bad = 0
    n = 0
    for r in read_jsonl(raw):
        n += 1
        if not (r.get("revision") and r.get("seed") is not None and r.get("backend") and r["task_id"] in tasks):
            bad += 1
    detail = f"first study: {n - bad}/{n} rows complete"
    files = "outputs/raw_outputs.jsonl, outputs/tasks.jsonl"
    v2_tasks = {t["task_id"] for t in read_jsonl(V2 / "tasks_v2.jsonl") if t.get("user_prompt")} \
        if (V2 / "tasks_v2.jsonl").exists() else set()
    s3_tasks = V2 / "tasks_v2_stage3.jsonl"
    if s3_tasks.exists():
        v2_tasks |= {t["task_id"] for t in read_jsonl(s3_tasks) if t.get("user_prompt")}
    for f in (V2 / "raw_outputs_v2.jsonl", V2 / "raw_outputs_v2_seed43.jsonl",
              *sorted((V2 / "stage3").glob("raw_*.jsonl"))):
        if f.exists():
            n2 = bad2 = 0
            for r in read_jsonl(f):
                n2 += 1
                if not (r.get("revision") and r.get("seed") is not None and r.get("backend") and r["task_id"] in v2_tasks):
                    bad2 += 1
            bad += bad2
            detail += f"; {f.name}: {n2 - bad2}/{n2} rows complete"
            files += f", {_rel(f)}"
    return ("FAIL" if bad else "PASS"), files, detail


def check_leakage() -> Result:
    """First study: no self-evidence, no reference code in a prompt. v2 (once built): no example from
    the target itself, no reference code in a BUGGY-target prompt (5.2; correct targets show it)."""
    bad = []
    rows = read_jsonl(OUTPUTS / "tasks.jsonl")
    for t in rows:
        if t["evidence_program"] == t["program"] or t["reference_code"] in t["user_prompt"]:
            bad.append(t["task_id"])
    files = ["outputs/tasks.jsonl"]
    note = f"first study: {len(rows)} prompts clean"
    v2 = V2 / "tasks_v2.jsonl"
    if v2.exists():
        rows2 = read_jsonl(v2)
        for t in rows2:
            if (t["evidence_program"] == t["program"]
                    or (t["target_state"] == "buggy" and t["reference_code"] in t["user_prompt"])):
                bad.append(t["task_id"])
        files.append(_rel(v2))
        note += f"; v2: {len(rows2)} prompts clean"
    else:
        note += "; v2 tasks not built yet"
    return ("FAIL" if bad else "PASS"), ", ".join(files), ", ".join(bad[:5]) or note


def check_seed_replication() -> Result:
    main_, rep = V2 / "raw_outputs_v2.jsonl", V2 / "raw_outputs_v2_seed43.jsonl"
    table = V2 / "analysis" / "replication_primary.csv"
    if not main_.exists() or not rep.exists():
        return "PENDING", "", "both files are produced in Stage 2"
    if not table.exists():
        return "PENDING", f"{_rel(main_)}, {_rel(rep)}", "both files present; replication table not built yet"
    return "PASS", f"{_rel(main_)}, {_rel(rep)}, {_rel(table)}", "both files present; replication reported beside the main run"


def check_worked_example() -> Result:
    """WORKED_EXAMPLE.md equals what ``src.worked_example`` renders from the current data."""
    f = V2 / "WORKED_EXAMPLE.md"
    if not f.exists():
        return "PENDING", "", "Stage 2"
    from src.worked_example import render
    want = render(V2 / "metrics_v2.csv", V2 / "raw_outputs_v2.jsonl", V2 / "tasks_v2.jsonl")
    same = f.read_text(encoding="utf-8").replace("\r\n", "\n") == want
    return ("PASS" if same else "FAIL"), _rel(f), "matches a fresh render from the data" if same else \
        "differs from a fresh render: rerun python -m src.worked_example"


def check_release() -> Result:
    """outputs/v2/release/verify.json says the archive was unpacked in a clean folder, every table was
    rebuilt there and all rebuilt files are identical; if the archive is present, its md5 matches."""
    from src.release import ARCHIVE, VERIFY_JSON, _md5_file
    if not (ROOT / "src" / "release.py").exists() or not VERIFY_JSON.exists():
        return "PENDING", "", "run python -m src.release"
    v = json.loads(VERIFY_JSON.read_text(encoding="utf-8"))
    problems = [] if v.get("ok") else ["verify.json: ok is false"]
    if ARCHIVE.exists() and _md5_file(ARCHIVE) != v.get("md5"):
        problems.append("archive md5 differs from the verified one: rerun python -m src.release")
    same = sum(c["identical"] for c in v.get("compared", []))
    return ("FAIL" if problems else "PASS"), _rel(VERIFY_JSON), "; ".join(problems) or \
        f"{v['files']} files; {same}/{len(v['compared'])} rebuilt files identical; no test fixtures, no review key"


def check_baselines() -> Result:
    """PASS once the second model family's primary table exists (Stage 3); OPEN before."""
    f = V2 / "stage3" / "analysis" / "family_primary.csv"
    if not f.exists():
        return "OPEN", "", "second model family in Stage 3"
    models = sorted({r["model"] for r in _csv(f)})
    return "PASS", _rel(f), f"B_C0, B_NT, B_C1, B_KEEP baselines in Stage 2; second family {', '.join(models)} in Stage 3"


def _claim_texts() -> List[Tuple[str, str]]:
    """(file, text) of generated claim texts: the README Results section and v2 reports."""
    from src.report import END, START
    out = []
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    if START in readme:
        out.append(("README.md (Results)", readme.split(START, 1)[1].split(END, 1)[0]))
    if V2.exists():
        for f in sorted(V2.rglob("*.md")):
            if f.name not in ("DOMAINS.md",):
                out.append((_rel(f), f.read_text(encoding="utf-8")))
    return out


def check_claims() -> Result:
    """Strong words need the user's approval (data/approved_claim_words.txt); report generators use claim()."""
    approved = set()
    if APPROVED_WORDS.exists():
        approved = {w.strip().lower() for w in APPROVED_WORDS.read_text(encoding="utf-8").splitlines() if w.strip()}
    hits = []
    for name, text in _claim_texts():
        prose = re.sub(r"```.*?```", "", text, flags=re.S)
        for w in BANNED:
            if w not in approved and re.search(rf"\b{w}\b", prose, re.I):
                hits.append(f"'{w}' in {name}")
    has_claim = "claim(" in (ROOT / "src" / "report.py").read_text(encoding="utf-8")
    if not has_claim:
        hits.append("src/report.py has no claim() checks")
    return ("FAIL" if hits else "PASS"), "README.md, outputs/v2/*.md, src/report.py", "; ".join(hits) or "no unapproved strong words"


def check_benchmark_named() -> Result:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    named = "QuixBugs" in readme and "Python" in readme and "40" in readme
    return "OPEN", "README.md", ("benchmark named (40 Python QuixBugs programs)" if named else "benchmark not named") + \
        "; more benchmarks only in Stage 5"


def check_related_work() -> Result:
    f = ROOT / "RELATED_WORK.md"
    return ("PENDING", "", "written in Stage 1") if not f.exists() else ("MANUAL", _rel(f), "the user checks it against the papers")


def check_protocol_tests() -> Result:
    f = ROOT / "PROTOCOL_V2.md"
    return ("PENDING", "", "PROTOCOL_V2.md is written in Stage 1") if not f.exists() else ("MANUAL", _rel(f), "explained in the protocol")


ROWS: List[Tuple[str, str, str, Callable[[], Result]]] = [
    ("Two metrics with one meaning but different values", "One definition per metric, in one place; counts and denominators beside every percentage", "AUTO: recompute each table value from the sample rows", check_recompute),
    ("Point estimate outside its own CI", "Estimate and CI come from the same function", "AUTO: estimate lies inside the CI on every row", check_estimate_in_ci),
    ("Effect size does not match the data", "Only the effect size defined in 5.5", "AUTO", check_effect_size),
    ("Wrong test for the data", "Unit is the program; outcome is a rate over 10 samples, so paired bootstrap and Wilcoxon", "Explained in the protocol", check_protocol_tests),
    ("Metric built from the method's own rules", "W is counted from the code and correctness comes from the oracle; neither uses G", "AUTO: `metrics_v2` never uses G", check_no_g_in_metrics_v2),
    ("\"Correct\" is not independently shown", "Oracle plus two human reviewers with kappa", "Oracle AUTO, review OPEN until filled", check_correctness),
    ("Tuning data reused as test data", "Nothing is tuned; the hypothesis source is declared; Stage 5 uses new bugs", "Protocol commit is older than the first generated v2 sample", check_protocol_before_data),
    ("Unequal budgets", "Same number of samples, sampling settings and token limit in every cell", "AUTO", check_budgets),
    ("Missing prompts, versions, checkpoints", "Revisions, prompts, seeds and backend stored on or beside every row", "AUTO", check_provenance),
    ("Leakage from the target fix", "Target never its own donor; reference code never in a buggy-target prompt", "AUTO", check_leakage),
    ("Only one seed", "Seed replication reported beside the main run", "AUTO: both files present", check_seed_replication),
    ("Weak baselines", "No example, neutral text, matched example, preservation clause; second model family in Stage 3", "OPEN until Stage 3", check_baselines),
    ("Narrow benchmark, unclear language", "\"40 Python QuixBugs programs\" stated everywhere; Stage 5 for more", "OPEN until Stage 5", check_benchmark_named),
    ("No worked example", "`WORKED_EXAMPLE.md`", "AUTO: exists and matches the data", check_worked_example),
    ("Released archive was empty or held test fixtures", "`python -m src.release` builds the archive from an explicit list", "AUTO: unpack in a clean folder, rebuild every table, compare", check_release),
    ("Overstated claims", "Each claim in a report has a `claim()` check; strong words need approval", "AUTO", check_claims),
    ("Novelty unclear", "`RELATED_WORK.md`: per paper, what it varies, what it measures, whether it controls example edit size", "The user checks it by reading the papers", check_related_work),
]


def run() -> List[Dict[str, str]]:
    out = []
    for concern, must, how, fn in ROWS:
        try:
            status, evidence, detail = fn()
        except Exception as exc:  # noqa: BLE001 - a crashing check is a failing check
            status, evidence, detail = "FAIL", "", f"check crashed: {type(exc).__name__}: {exc}"
        out.append({"concern": concern, "must": must, "check": how, "evidence": evidence,
                    "status": status, "detail": detail})
    return out


def write_matrix(rows: List[Dict[str, str]], path: Path = ROOT / "REVIEWER_MATRIX.md") -> None:
    lines = ["# Reviewer matrix (second study, section 7)", "",
             "Generated by `python -m src.audit`; do not edit by hand. PASS needs an evidence file; PENDING = the "
             "evidence does not exist yet at this stage; OPEN = not solved; MANUAL = checked by reading. "
             "This study does not repair the HAKG-APR paper and uses none of its numbers.", "",
             "| Reviewer concern | What this study must show | Check | Evidence file | Status | Detail |",
             "|---|---|---|---|---|---|"]
    for r in rows:
        cells = [r[k].replace("|", "\\|") for k in ("concern", "must", "check", "evidence", "status", "detail")]
        lines.append("| " + " | ".join(cells) + " |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main(argv: Optional[List[str]] = None) -> int:
    start_script("audit")
    rows = run()
    write_matrix(rows)
    for r in rows:
        print(f"  {r['status']:8s} {r['concern']}: {r['detail']}")
    fails = [r for r in rows if r["status"] == "FAIL"]
    print(f"\n{len(rows)} rows: " + ", ".join(f"{s} {sum(r['status'] == s for r in rows)}"
                                         for s in ("PASS", "FAIL", "PENDING", "OPEN", "MANUAL")))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
