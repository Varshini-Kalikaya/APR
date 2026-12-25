"""Differential-testing oracle (PROTOCOL_V2 5.7): is a patch CORRECT beyond the provided tests?

  python -m src.oracle inputs              build the seeded inputs and reference outputs (cached)
  python -m src.oracle validate            references agree, renamed references agree, buggy disagree
  python -m src.oracle domains             write the domain table for approval
  python -m src.oracle first-study         label the first study's PASSING patches (only after the
                                           domains are approved: refuses without --approved)

Inputs (per program, shared by both variants)
- Candidates come from ``input_domains.DOMAINS[program]["gen"]`` with ``random.Random(seed)``, seed =
  int(md5("42|<program>")[:8], 16). Duplicates (same JSON spec) and inputs equal to an original JSON
  test input are skipped. Graph programs (hand-built test graphs in Python files) are not compared
  with their test graphs: a match is possible only by chance.
- The ORIGINAL normalised reference fix runs on every candidate in the sandbox, with a limit of
  REF_LIMIT_S seconds per input. Inputs on which the reference raises or exceeds the limit are dropped
  and counted. The first N_INPUTS (200) remaining inputs are kept, in generation order. A domain with
  fewer distinct inputs keeps all of them (``max_distinct``) and is reported.
- Where an INDEPENDENT textbook implementation exists (``INDEPENDENT``; so far only
  shortest_path_length, textbook Dijkstra), inputs on which the reference disagrees with it are also
  dropped and listed ("reference_disagrees_independent"). Reason: the QuixBugs reference lowers a
  heap key without re-heapifying and returns a too-long path on some graphs (ASSUMPTIONS 83, 85).
Judging a program text
- The harness runs it on the kept inputs, inside the sandbox (run_tests.run_command_in_sandbox), with
  a per-input limit of PATCH_LIMIT_BASE_S + PATCH_LIMIT_FACTOR x the reference's time on that input.
- Per input: "ok" outputs are compared with the reference output by the domain's rule ("eq" =
  Python ==, as the original tests; "approx_eps" = pytest.approx(reference, abs=epsilon); "topo" /
  "lcs" = the required property). A raised exception, a timeout, or a crash (a "begin" line without a
  record) on an input the reference answers counts as a difference.
- Label: ``disagrees`` if any input differs; ``agrees`` if every input was answered and none
  differs; ``inconclusive`` otherwise (the run ended early, e.g. the whole-run limit, without any
  difference). Inconclusive is counted separately, never dropped and never called correct.
- CORRECT (5.7) = passes the provided tests AND the oracle label is ``agrees``.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import shutil
import sys
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from src.common import OUTPUTS, ROOT, get_logger, load_config, md5_hex, quixbugs_dir, read_jsonl, start_script, write_json
from src.input_domains import DOMAINS
from src.oracle_harness import dec
from src.run_tests import _rmtree, run_command_in_sandbox

LOG = get_logger("esapr.oracle")
ORACLE_DIR = OUTPUTS / "v2" / "oracle"
INPUT_DIR = ORACLE_DIR / "inputs"
N_INPUTS = 200
SEED = 42
MAX_CANDIDATES = 400
MAX_TRIES = 20000
REF_LIMIT_S = 2.0
PATCH_LIMIT_BASE_S = 2.0
PATCH_LIMIT_FACTOR = 20.0
RUN_LIMIT_CAP_S = 900.0
LABELS = ("agrees", "disagrees", "inconclusive")
SRC = ROOT / "src"


# =========================================================================== sandbox run

def run_harness(program: str, code: str, specs: Sequence[Any], limits: Sequence[float],
                quixbugs: Path) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Run ``code`` as python_programs/<program>.py on ``specs`` in a fresh sandbox.
    Returns (records, run info)."""
    sandbox = Path(tempfile.mkdtemp(prefix="esapr_")).resolve()
    try:
        progs = sandbox / "python_programs"
        progs.mkdir()
        (sandbox / "_tmp").mkdir()
        shutil.copy2(quixbugs / "python_programs" / "node.py", progs / "node.py")
        (progs / f"{program}.py").write_text(code, encoding="utf-8", newline="\n")
        for name in ("oracle_harness.py", "input_domains.py"):
            shutil.copy2(SRC / name, sandbox / name)
        (sandbox / "inputs.json").write_text(json.dumps({"specs": list(specs), "limits": list(limits)}),
                                             encoding="utf-8")
        total = min(RUN_LIMIT_CAP_S, sum(limits) + 30.0)
        run = run_command_in_sandbox(
            sandbox, [sys.executable, "oracle_harness.py", program, "inputs.json", "records.jsonl"], total)
        recs_path = sandbox / "records.jsonl"
        lines = recs_path.read_text(encoding="utf-8").splitlines() if recs_path.exists() else []
        records = []
        for line in lines:
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                break  # a line cut by a kill
        info = {"timed_out": run["timed_out"], "returncode": run["returncode"], "runtime_s": run["runtime_s"],
                "stderr_tail": run["output"][-500:]}
        return records, info
    finally:
        _rmtree(sandbox)


def per_input(records: Sequence[Dict[str, Any]], n: int) -> Tuple[List[Optional[Dict[str, Any]]], Optional[int]]:
    """(result record or None for each input, index of an input that began but has no record)."""
    res: List[Optional[Dict[str, Any]]] = [None] * n
    begun = None
    for r in records:
        if r.get("phase") == "begin":
            begun = r["i"]
        else:
            res[r["i"]] = r
            if begun == r["i"]:
                begun = None
    return res, begun


# =========================================================================== inputs

def json_test_inputs(quixbugs: Path, program: str) -> set:
    """Canonical JSON of each original JSON test input (empty for programs with Python-only tests)."""
    path = quixbugs / "json_testcases" / f"{program}.json"
    if not path.exists():
        return set()
    out = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.add(json.dumps(json.loads(line)[0], sort_keys=True))
    return out


def candidates(program: str, seed: int = SEED) -> Tuple[List[Any], Dict[str, int]]:
    """Seeded, de-duplicated candidate specs that are not original test inputs."""
    rng = random.Random(int(md5_hex(f"{seed}|{program}")[:8], 16))
    tests = json_test_inputs(quixbugs_dir(load_config()), program)
    seen, out = set(), []
    counts = Counter()
    for _ in range(MAX_TRIES):
        if len(out) >= MAX_CANDIDATES:
            break
        spec = DOMAINS[program]["gen"](rng)
        key = json.dumps(spec, sort_keys=True)
        if key in seen:
            counts["duplicate"] += 1
            continue
        seen.add(key)
        if key in tests:
            counts["equals_test_input"] += 1
            continue
        out.append(spec)
    return out, dict(counts)


def reference_code(program: str, variant: str = "original") -> Tuple[str, str]:
    """(normalised buggy, normalised reference) of a program variant, from the frozen tasks.jsonl."""
    for t in read_jsonl(OUTPUTS / "tasks.jsonl"):
        if t["program"] == program and t["variant"] == variant and t["condition"] == "C0":
            return t["buggy_code"], t["reference_code"]
    raise KeyError(f"{program} {variant}")


def reference_results(program: str, ref: str, specs: Sequence[Any]) -> Tuple[List[Optional[Dict[str, Any]]], Dict[str, Any]]:
    """Run the reference on every candidate. The harness stops at a timeout or crash, so the run is
    resumed after that input until every candidate has a record (a crash becomes status "crash")."""
    quixbugs = quixbugs_dir(load_config())
    res: List[Optional[Dict[str, Any]]] = [None] * len(specs)
    start, runs, info = 0, 0, {}
    while start < len(specs):
        part = specs[start:]
        records, info = run_harness(program, ref, part, [REF_LIMIT_S] * len(part), quixbugs)
        runs += 1
        got, crashed = per_input(records, len(part))
        last = start - 1
        for k, r in enumerate(got):
            if r is not None:
                res[start + k] = r
                last = start + k
        if crashed is not None:
            res[start + crashed] = {"i": start + crashed, "status": "crash"}
            last = start + crashed
        if last < start:  # nothing ran at all: harness failure, stop and report
            break
        start = last + 1
    info = dict(info, harness_runs=runs)
    return res, info


def _dijkstra_length(spec: Dict[str, Any]) -> float:
    """Textbook Dijkstra on a shortest_path_length spec: length of the shortest start -> goal path,
    float("inf") if unreachable. Lengths are non-negative (domain)."""
    import heapq
    adj: Dict[int, List[Tuple[int, int]]] = {}
    for u, v, w in spec["edges"]:
        adj.setdefault(u, []).append((v, w))
    dist: Dict[int, float] = {spec["start"]: 0}
    heap: List[Tuple[float, int]] = [(0, spec["start"])]
    done: set = set()
    while heap:
        d, u = heapq.heappop(heap)
        if u in done:
            continue
        if u == spec["goal"]:
            return d
        done.add(u)
        for v, w in adj.get(u, []):
            if d + w < dist.get(v, float("inf")):
                dist[v] = d + w
                heapq.heappush(heap, (d + w, v))
    return float("inf")


#: program -> independent implementation (spec -> expected output) the reference must agree with.
INDEPENDENT = {"shortest_path_length": _dijkstra_length}


def build_inputs(program: str, force: bool = False) -> Dict[str, Any]:
    """Seeded inputs + reference outputs for one program (cached in outputs/v2/oracle/inputs/)."""
    path = INPUT_DIR / f"{program}.json"
    if path.exists() and not force:
        return json.loads(path.read_text(encoding="utf-8"))
    specs, counts = candidates(program)
    _, ref = reference_code(program)
    res, info = reference_results(program, ref, specs)
    crashed = None
    kept, outs, times = [], [], []
    drop = Counter()
    disagreements: List[Dict[str, Any]] = []
    for idx, (spec, r) in enumerate(zip(specs, res)):
        if r is None:
            drop["not_run" if crashed is None else "reference_crash_or_after"] += 1
        elif r["status"] == "ok":
            if program in INDEPENDENT:
                want = INDEPENDENT[program](spec)
                if dec(r["out"]) != want:
                    drop["reference_disagrees_independent"] += 1
                    disagreements.append({"candidate": idx, "spec": spec,
                                          "reference": dec(r["out"]), "independent": want})
                    continue
            if len(kept) < N_INPUTS:
                kept.append(spec)
                outs.append(r["out"])
                times.append(r["t"])
        else:
            drop[f"reference_{r['status']}" + (f"_{r.get('exc')}" if r["status"] == "exc" else "")] += 1
    data = {"program": program, "seed": SEED, "domain": DOMAINS[program]["doc"],
            "max_distinct": DOMAINS[program]["max_distinct"], "n_candidates": len(specs),
            "candidate_skips": counts, "dropped": dict(drop), "n_inputs": len(kept),
            "specs": kept, "ref_out": outs, "ref_time": times, "reference_run": info,
            "independent_disagreements": [dict(d, reference=repr(d["reference"]), independent=repr(d["independent"]))
                                          for d in disagreements]}
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    write_json(path, data)
    return data


# =========================================================================== comparison

def _is_subsequence(s: Any, t: str) -> bool:
    it = iter(t)
    return isinstance(s, str) and all(ch in it for ch in s)


def same(program: str, spec: Any, ref: Any, out: Any) -> bool:
    """The domain's comparison rule for one input (decoded values)."""
    rule = DOMAINS[program]["compare"]
    try:
        if rule == "eq":
            return bool(out == ref)
        if rule == "approx_eps":
            import pytest
            return bool(out == pytest.approx(ref, abs=spec[-1]))
        if rule == "lcs":
            a, b = spec
            return _is_subsequence(out, a) and _is_subsequence(out, b) and len(out) == len(ref)
        if rule == "topo":
            n, edges = spec["n"], spec["edges"]
            if not isinstance(out, list) or sorted(map(repr, out)) != sorted(map(repr, range(n))):
                return False
            pos = {v: i for i, v in enumerate(out)}
            return all(pos[u] < pos[v] for u, v in edges)
    except Exception:  # noqa: BLE001 - an output that cannot even be compared is a different answer
        return False
    raise ValueError(f"unknown comparison rule {rule!r}")


def judge(program: str, code: str, inputs: Dict[str, Any], quixbugs: Optional[Path] = None) -> Dict[str, Any]:
    """Oracle label for one program text (see module docstring)."""
    quixbugs = quixbugs or quixbugs_dir(load_config())
    specs, n = inputs["specs"], inputs["n_inputs"]
    if n == 0:
        raise ValueError(f"{program}: no oracle inputs; a judgement on zero inputs means nothing")
    limits = [PATCH_LIMIT_BASE_S + PATCH_LIMIT_FACTOR * t for t in inputs["ref_time"]]
    records, info = run_harness(program, code, specs, limits, quixbugs)
    res, crashed = per_input(records, n)
    first = None
    answered = differing = 0
    for i, r in enumerate(res):
        reason = None
        if r is None:
            if crashed == i:
                reason = "crash"
        else:
            answered += 1
            if r["status"] == "timeout":
                reason = "timeout"
            elif r["status"] == "exc":
                reason = f"raised {r['exc']}"
            elif not same(program, specs[i], dec(inputs["ref_out"][i]), dec(r["out"])):
                reason = "different output"
        if reason is not None:
            differing += 1
            first = first or {"i": i, "reason": reason}
    if first is not None:
        label = "disagrees"
    elif answered == n:
        label = "agrees"
    else:
        label = "inconclusive"
    return {"label": label, "n_inputs": n, "n_answered": answered, "n_differing": differing,
            "first_difference": first, "runtime_s": info["runtime_s"], "run_timed_out": info["timed_out"]}


# =========================================================================== validation

def _validate_one(program: str) -> List[Dict[str, Any]]:
    inputs = build_inputs(program)
    rows = []
    for variant in ("original", "renamed"):
        buggy, ref = reference_code(program, variant)
        for kind, code, expect in (("reference", ref, "agrees"), ("buggy", buggy, "disagrees")):
            j = judge(program, code, inputs)
            rows.append({"program": program, "variant": variant, "kind": kind, "expected": expect,
                         "label": j["label"], "ok": j["label"] == expect, "n_inputs": j["n_inputs"],
                         "n_answered": j["n_answered"], "n_differing": j["n_differing"],
                         "first_difference": json.dumps(j["first_difference"]) if j["first_difference"] else "",
                         "runtime_s": j["runtime_s"]})
    return rows


def programs() -> List[str]:
    return sorted({t["program"] for t in read_jsonl(OUTPUTS / "tasks.jsonl")})


def write_csv(rows: Sequence[Dict[str, Any]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    keys: List[str] = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def validate(workers: int = 3) -> List[Dict[str, Any]]:
    """Run the 5.7 validation on all programs; write validation.csv and the domain table."""
    progs = programs()
    rows: List[Dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for part in ex.map(_validate_one, progs):
            rows += part
    write_csv(rows, ORACLE_DIR / "validation.csv")
    domain_table()
    return rows


def domain_table() -> List[Dict[str, Any]]:
    """outputs/v2/oracle/domains.csv: the explicit domain per program, with input counts."""
    rows = []
    for p in programs():
        d = json.loads((INPUT_DIR / f"{p}.json").read_text(encoding="utf-8"))
        rows.append({"program": p, "compare": DOMAINS[p]["compare"], "n_inputs": d["n_inputs"],
                     "n_candidates": d["n_candidates"], "max_distinct": d["max_distinct"] or "",
                     "candidate_skips": json.dumps(d["candidate_skips"], sort_keys=True),
                     "dropped_by_reference": json.dumps(d["dropped"], sort_keys=True), "domain": d["domain"]})
    write_csv(rows, ORACLE_DIR / "domains.csv")
    domains_markdown(rows)
    return rows


def domains_markdown(rows: Sequence[Dict[str, Any]]) -> None:
    """outputs/v2/oracle/DOMAINS.md: one entry per program for approval, with the validation result
    (how many inputs expose the buggy program) when validation.csv exists."""
    val = {}
    vpath = ORACLE_DIR / "validation.csv"
    if vpath.exists():
        with open(vpath, encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                val[(r["program"], r["variant"], r["kind"])] = r
    out = ["# Oracle input domains (PROTOCOL_V2 5.7), for approval", "",
           "Generated by `python -m src.oracle validate` from `src/input_domains.py`. Inputs: seeded "
           f"(seed {SEED}), de-duplicated, never equal to an original JSON test input; inputs on which "
           f"the reference raises or exceeds {REF_LIMIT_S:.0f} s are dropped. Comparison: `eq` = Python ==, "
           "as the original tests; `approx_eps` = pytest.approx(reference, abs=epsilon); `topo` / `lcs` = "
           "property check. 'Buggy exposed' = inputs on which the buggy program differs (a timeout ends "
           "the run, so `1/1` means it timed out on the first input).", ""]
    for r in rows:
        p = r["program"]
        line = f"## {p}\n\n- Domain: {r['domain']}\n- Comparison: `{r['compare']}`; inputs kept: {r['n_inputs']}"
        if r["max_distinct"]:
            line += f" (the domain holds only {r['max_distinct']} distinct inputs before removing test inputs)"
        line += f"\n- Dropped because the reference raised or timed out: {r['dropped_by_reference']}"
        for v in ("original", "renamed"):
            ref, bug = val.get((p, v, "reference")), val.get((p, v, "buggy"))
            if ref and bug:
                line += (f"\n- {v}: reference **{ref['label']}**; buggy **{bug['label']}**, exposed on "
                         f"{bug['n_differing']}/{bug['n_answered']} answered inputs (first: {bug['first_difference']})")
        out.append(line + "\n")
    (ORACLE_DIR / "DOMAINS.md").write_text("\n".join(out), encoding="utf-8", newline="\n")


# =========================================================================== first study (STOP 0b)

FIRST_STUDY_JSONL = ORACLE_DIR / "first_study_oracle.jsonl"


def inputs_md5(inputs: Dict[str, Any]) -> str:
    """md5 of the kept inputs and reference outputs: a verdict is valid only for this input set."""
    return md5_hex(json.dumps({"specs": inputs["specs"], "ref_out": inputs["ref_out"]}, sort_keys=True))


def current_verdicts(path: Path) -> Dict[str, Dict[str, Any]]:
    """Stored verdicts whose ``inputs_md5`` matches the program's current input set (the JSONL is
    append-only, so a later record for the same key wins). Verdicts on an older input set are stale."""
    if not path.exists():
        return {}
    want: Dict[str, str] = {}
    done: Dict[str, Dict[str, Any]] = {}
    for r in read_jsonl(path):
        prog = r["program"]
        if prog not in want:
            want[prog] = inputs_md5(build_inputs(prog))
        if r.get("inputs_md5") == want[prog]:
            done[r["key"]] = r
    return done


def _judge_job(job: Tuple[str, str, str]) -> Dict[str, Any]:
    key, program, code = job
    inputs = build_inputs(program)
    j = judge(program, code, inputs)
    return {"key": key, "program": program, "inputs_md5": inputs_md5(inputs), **j,
            "first_difference": json.dumps(j["first_difference"]) if j["first_difference"] else ""}


def first_study_samples() -> List[Dict[str, Any]]:
    """Every PASSING first-study sample with its code and oracle key md5(program + normalised code)."""
    from src.generate import load_complete_sets
    with open(OUTPUTS / "metrics.csv", encoding="utf-8", newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if r["pass"].lower() == "true"]
    sets = {m: load_complete_sets(OUTPUTS / "raw_outputs.jsonl", m) for m in sorted({r["model"] for r in rows})}
    out = []
    for r in rows:
        code = sets[r["model"]][f"{r['program']}|{r['variant']}|{r['condition']}"][int(r["sample_idx"])]["code"]
        key, norm = oracle_key(r["program"], code)
        out.append({"model": r["model"], "program": r["program"], "variant": r["variant"],
                    "condition": r["condition"], "sample_idx": int(r["sample_idx"]),
                    "ast_equal_ref": r["ast_equal_ref"].lower() == "true", "key": key, "code": norm})
    return out


def oracle_key(program: str, code: str) -> Tuple[str, str]:
    """(key, normalised code): a patch is judged once per md5(program + newline + normalised code)."""
    from src.normalize import normalize_code
    norm = normalize_code(code)
    return md5_hex(program + "\n" + norm), norm


def judge_unique(items: Sequence[Dict[str, Any]], path: Path, workers: int = 3) -> Dict[str, Dict[str, Any]]:
    """Judge every unique (key, program, code) of ``items`` not yet judged on its program's current
    input set; append verdicts to ``path`` (resumable). Returns key -> current verdict."""
    from src.common import append_jsonl
    done = current_verdicts(path)
    todo, seen = [], set(done)
    for s in items:
        if s["key"] not in seen:
            seen.add(s["key"])
            todo.append((s["key"], s["program"], s["code"]))
    LOG.info("%d samples, %d unique patches, %d already judged, %d to judge",
             len(items), len(seen), len(done), len(todo))
    if todo:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            for k, res in enumerate(ex.map(_judge_job, todo, chunksize=1), 1):
                append_jsonl(path, [res])
                done[res["key"]] = res
                if k % 50 == 0:
                    LOG.info("[%d/%d] unique patches judged", k, len(todo))
    return done


def first_study(workers: int = 3) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Judge every unique passing patch once (resumable JSONL), then label every passing sample.
    Writes first_study_oracle_samples.csv and first_study_oracle_summary.csv."""
    samples = first_study_samples()
    return label_samples(samples, judge_unique(samples, FIRST_STUDY_JSONL, workers))


V2_JSONL = OUTPUTS / "v2" / "oracle_v2.jsonl"


def v2_passing(raw_path: Path, results_path: Path, tasks_path: Path) -> List[Dict[str, Any]]:
    """Every PASSING v2 sample (latest complete set per task, test result present) with its key."""
    from src.generate import load_complete_sets
    tasks = {t["task_id"]: t for t in read_jsonl(tasks_path)}
    passed = {(r["task_id"], r["model"], int(r["attempt"]), int(r["sample_idx"])) for r in read_jsonl(results_path)
              if r["passed"]}
    out = []
    for m in sorted({r["model"] for r in read_jsonl(raw_path)}):
        for task_id, rows in load_complete_sets(raw_path, m).items():
            for r in rows:
                if (task_id, m, int(r.get("attempt", 0)), int(r["sample_idx"])) in passed:
                    key, norm = oracle_key(tasks[task_id]["program"], r["code"])
                    out.append({"key": key, "program": tasks[task_id]["program"], "code": norm})
    return out


def first_study_from_verdicts(path: Path = FIRST_STUDY_JSONL) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Rebuild the two first-study tables from stored verdicts only (no sandbox run); refuses if a
    passing sample has no verdict on the current input set."""
    done = current_verdicts(path)
    samples = first_study_samples()
    missing = {s["key"] for s in samples} - set(done)
    if missing:
        raise SystemExit(f"{len(missing)} unique passing patches have no stored verdict")
    return label_samples(samples, done)


def label_samples(samples: Sequence[Dict[str, Any]], done: Dict[str, Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Label every passing sample with its patch's verdict; write the sample and summary tables."""
    labelled = []
    for s in samples:
        j = done[s["key"]]
        labelled.append({k: v for k, v in s.items() if k != "code"} | {
            "oracle": j["label"], "n_differing": j["n_differing"], "first_difference": j["first_difference"],
            "correct": j["label"] == "agrees"})
    summary = []
    groups: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = {}
    for r in labelled:
        for key in ((r["model"], r["variant"], r["condition"]), (r["model"], "both", r["condition"]),
                    (r["model"], "both", "all")):
            groups.setdefault(key, []).append(r)
    for (m, v, c), rs in sorted(groups.items()):
        cnt = Counter(r["oracle"] for r in rs)
        nr = [r for r in rs if not r["ast_equal_ref"]]
        summary.append({"model": m, "variant": v, "condition": c, "passing_samples": len(rs),
                        "agrees": cnt["agrees"], "disagrees": cnt["disagrees"], "inconclusive": cnt["inconclusive"],
                        "wrong_pct_of_passing": round(100 * cnt["disagrees"] / len(rs), 2),
                        "needs_review_samples": len(nr),
                        "needs_review_disagrees": sum(r["oracle"] == "disagrees" for r in nr),
                        "ast_equal_ref_samples": len(rs) - len(nr),
                        "ast_equal_ref_not_agrees": sum(r["oracle"] != "agrees" for r in rs if r["ast_equal_ref"])})
    write_csv(labelled, ORACLE_DIR / "first_study_oracle_samples.csv")
    write_csv(summary, ORACLE_DIR / "first_study_oracle_summary.csv")
    return labelled, summary


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["inputs", "validate", "domains", "first-study", "v2"])
    ap.add_argument("--raw", default=str(OUTPUTS / "v2" / "raw_outputs_v2.jsonl"), help="v2: raw outputs")
    ap.add_argument("--results", default=str(OUTPUTS / "v2" / "test_results_v2.jsonl"), help="v2: test results")
    ap.add_argument("--tasks", default=str(OUTPUTS / "v2" / "tasks_v2.jsonl"), help="v2: tasks")
    ap.add_argument("--out", default=str(V2_JSONL), help="v2: verdict file")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--force", action="store_true", help="inputs: rebuild cached inputs")
    ap.add_argument("--approved", action="store_true", help="first-study: the domains were approved")
    args = ap.parse_args(argv)
    start_script("oracle")
    if args.step == "inputs":
        for p in programs():
            d = build_inputs(p, args.force)
            print(f"{p:28s} inputs={d['n_inputs']:3d} candidates={d['n_candidates']} dropped={d['dropped']}")
    elif args.step == "domains":
        domain_table()
    elif args.step == "validate":
        rows = validate(args.workers)
        bad = [r for r in rows if not r["ok"]]
        print(f"{len(rows) - len(bad)}/{len(rows)} validation checks as expected")
        for r in bad:
            print(f"  NOT AS EXPECTED: {r['program']} {r['variant']} {r['kind']}: {r['label']} "
                  f"(expected {r['expected']}) {r['first_difference']}")
    elif args.step == "v2":
        done = judge_unique(v2_passing(Path(args.raw), Path(args.results), Path(args.tasks)), Path(args.out), args.workers)
        print(f"{len(done)} current verdicts in {args.out}: {dict(Counter(r['label'] for r in done.values()))}")
    else:
        if not args.approved:
            raise SystemExit("first-study: the input domains must be approved first (STOP 0a); pass --approved")
        labelled, summary = first_study(args.workers)
        bad = sum(r["ast_equal_ref_not_agrees"] for r in summary if r["condition"] == "all")
        print(f"{len(labelled)} passing samples labelled; AST-equal-to-reference patches not agreeing: {bad}")
        for r in summary:
            if r["variant"] == "both":
                print(f"  {r['model']:9s} {r['condition']:4s} passing={r['passing_samples']:4d} agrees={r['agrees']:4d} "
                      f"disagrees={r['disagrees']:3d} ({r['wrong_pct_of_passing']:5.2f} %) inconclusive={r['inconclusive']} "
                      f"| needs_review {r['needs_review_samples']}: disagrees {r['needs_review_disagrees']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
