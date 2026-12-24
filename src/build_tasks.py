"""Build the experiment's inputs.

Part 1 (Phase 1, ``sanity``): run the tests on raw AND normalised code (PROTOCOL 5.1), buggy and
correct, for every QuixBugs Python program. Each run is appended to
``outputs/sanity_runs.jsonl`` (resumable: runs already present for the same code hash are skipped).
``outputs/sanity_report.json`` is then rebuilt from that file only.

A program is ``included`` iff, for BOTH raw and normalised code, the correct program passes and the
buggy program does not pass. ``test_summary`` (PROTOCOL 5.5) comes from the normalised buggy run of
the original variant.

Part 1b (Phase 3, ``variants``): build the renamed variant (5.3) of every included program from
its normalised buggy and correct code with one shared mapping, run both through the sandbox
(rows with version ``renamed`` in the same resumable ``sanity_runs.jsonl``), and write
``outputs/variants.json``. A program is dropped from the renamed variant if the renamed buggy
program passes or the renamed correct program does not pass. Its ``test_summary`` comes from the
renamed buggy run.

Usage:  python -m src.build_tasks sanity   [--workers N]
        python -m src.build_tasks variants [--workers N]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Tuple

from src.common import (OUTPUTS, append_jsonl, config_hash, get_logger, md5_hex, quixbugs_dir,
                        read_jsonl, start_script, write_json)
from src.normalize import count_module_strings, ends_with_docstring, normalize_code
from src.evidence import CONDITIONS, choose_evidence, evidence_table
from src.fixtype import reference_fixtypes
from src.prompts import user_prompt
from src.rename import rename_pair
from src.run_tests import run_program_tests, make_test_summary, strip_paths, summary_counts

LOG = get_logger("build_tasks")
SANITY_RUNS = OUTPUTS / "sanity_runs.jsonl"
SANITY_REPORT = OUTPUTS / "sanity_report.json"
VARIANTS = OUTPUTS / "variants.json"
TASKS = OUTPUTS / "tasks.jsonl"
EVIDENCE = OUTPUTS / "evidence.json"
VERSIONS = ("raw", "normalized")
KINDS = ("buggy", "correct")


def list_programs(quixbugs: Path) -> List[str]:
    """Program names = ``python_programs/*.py`` minus ``node.py`` and ``*_test.py``, sorted."""
    names = []
    for p in sorted((quixbugs / "python_programs").glob("*.py")):
        if p.name == "node.py" or p.stem.endswith("_test"):
            continue
        names.append(p.stem)
    return names


def program_source(quixbugs: Path, program: str, kind: str) -> str:
    """Raw source of the buggy (``python_programs``) or correct (``correct_python_programs``) file."""
    sub = "python_programs" if kind == "buggy" else "correct_python_programs"
    return (quixbugs / sub / f"{program}.py").read_text(encoding="utf-8")


def code_for(quixbugs: Path, program: str, kind: str, version: str) -> str:
    """Raw source, or its normalised form (PROTOCOL 5.1)."""
    src = program_source(quixbugs, program, kind)
    return src if version == "raw" else normalize_code(src)


def _run_job(job: Tuple[str, str, str, str, str, float]) -> Dict[str, Any]:
    """Worker: run one (program, kind, version) and return a sanity_runs row."""
    program, kind, version, code, quixbugs, timeout_s = job
    res = run_program_tests(program, code, quixbugs=Path(quixbugs), timeout_s=timeout_s)
    return {
        "program": program, "kind": kind, "version": version, "code_md5": md5_hex(code),
        "status": res["status"], "passed": res["passed"], "runtime_s": res["runtime_s"],
        "counts": summary_counts(res["output"]),
        "test_summary": make_test_summary(res, timeout_s) if kind == "buggy" else "",
        "output": strip_paths(res["output"], res.get("sandbox", "")),
    }


def run_sanity(cfg: Dict[str, Any], workers: int) -> None:
    """Run all missing sanity jobs (resumable) and append their rows to SANITY_RUNS."""
    q = quixbugs_dir(cfg)
    timeout_s = float(cfg["sandbox"]["timeout_s"])
    programs = list_programs(q)
    done = {(r["program"], r["kind"], r["version"], r["code_md5"]) for r in read_jsonl(SANITY_RUNS)}
    jobs = []
    for program in programs:
        for kind in KINDS:
            for version in VERSIONS:
                code = code_for(q, program, kind, version)
                if (program, kind, version, md5_hex(code)) in done:
                    continue
                jobs.append((program, kind, version, code, str(q), timeout_s))
    LOG.info("%d programs, %d runs needed, %d already done", len(programs), len(jobs),
             len(programs) * 4 - len(jobs))
    run_jobs(jobs, workers)


def run_jobs(jobs: List[Tuple[str, str, str, str, str, float]], workers: int) -> None:
    """Run sandbox jobs in a process pool, appending each result row to SANITY_RUNS."""
    if not jobs:
        return
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_run_job, j) for j in jobs]
        for i, fut in enumerate(as_completed(futures), 1):
            row = fut.result()
            append_jsonl(SANITY_RUNS, [row])
            LOG.info("[%d/%d] %s %s %s -> %s (%.1fs)", i, len(jobs), row["program"], row["kind"],
                     row["version"], row["status"], row["runtime_s"])


def build_report(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Build the sanity report from SANITY_RUNS for the current code of every program."""
    q = quixbugs_dir(cfg)
    programs = list_programs(q)
    latest: Dict[Tuple[str, str, str, str], Dict[str, Any]] = {}
    for r in read_jsonl(SANITY_RUNS):
        latest[(r["program"], r["kind"], r["version"], r["code_md5"])] = r

    rows: List[Dict[str, Any]] = []
    status_counts: Dict[str, Counter] = {f"{v}_{k}": Counter() for v in VERSIONS for k in KINDS}
    timeouts: Dict[str, List[str]] = {f"{v}_{k}": [] for v in VERSIONS for k in KINDS}
    skipped: Dict[str, Dict[str, int]] = {}
    missing: List[str] = []
    for program in programs:
        st: Dict[str, Dict[str, Any]] = {}
        for version in VERSIONS:
            for kind in KINDS:
                key = (program, kind, version, md5_hex(code_for(q, program, kind, version)))
                if key not in latest:
                    missing.append(f"{program}/{kind}/{version}")
                    continue
                run = latest[key]
                st[f"{version}_{kind}"] = run
                status_counts[f"{version}_{kind}"][run["status"]] += 1
                if run["status"] == "timeout":
                    timeouts[f"{version}_{kind}"].append(program)
                if kind == "correct" and run["counts"].get("skipped"):
                    skipped.setdefault(program, {})[version] = run["counts"]["skipped"]
        if len(st) < 4:
            continue
        reasons = []
        for version in VERSIONS:
            if st[f"{version}_correct"]["status"] != "pass":
                reasons.append(f"{version} correct is {st[f'{version}_correct']['status']}")
            if st[f"{version}_buggy"]["status"] == "pass":
                reasons.append(f"{version} buggy passes")
        rows.append({
            "program": program,
            "buggy_status": st["normalized_buggy"]["status"],
            "correct_status": st["normalized_correct"]["status"],
            "raw_buggy_status": st["raw_buggy"]["status"],
            "raw_correct_status": st["raw_correct"]["status"],
            "included": not reasons,
            "reason": "; ".join(reasons) if reasons else "ok",
            "test_summary": st["normalized_buggy"]["test_summary"],
        })

    buggy_end_doc = sum(ends_with_docstring(program_source(q, p, "buggy")) for p in programs)
    correct_with_strings = [p for p in programs if count_module_strings(program_source(q, p, "correct"))]
    return {
        "config_hash": config_hash(cfg),
        "quixbugs_commit": cfg["quixbugs"]["commit"],
        "python": sys.version.split()[0],
        "timeout_s": cfg["sandbox"]["timeout_s"],
        "n_programs": len(programs),
        "n_included": sum(r["included"] for r in rows),
        "excluded": [{"program": r["program"], "reason": r["reason"]} for r in rows if not r["included"]],
        "missing_runs": missing,
        "status_counts": {k: dict(sorted(v.items())) for k, v in status_counts.items()},
        "timeouts": timeouts,
        "skipped_tests_in_correct_runs": skipped,
        "buggy_files_ending_with_docstring": buggy_end_doc,
        "correct_files_with_module_strings": len(correct_with_strings),
        "correct_files_with_module_strings_list": correct_with_strings,
        "empty_test_summaries": [r["program"] for r in rows
                                 if r["buggy_status"] != "timeout" and not r["test_summary"]],
        "programs": rows,
    }


def included_programs() -> List[str]:
    """Programs marked ``included`` in outputs/sanity_report.json."""
    rep = json.loads(SANITY_REPORT.read_text(encoding="utf-8"))
    return [r["program"] for r in rep["programs"] if r["included"]]


def build_variants(cfg: Dict[str, Any]) -> Dict[str, Dict[str, str]]:
    """Renamed buggy/correct code, mapping and collision log for every included program."""
    q = quixbugs_dir(cfg)
    out: Dict[str, Dict[str, Any]] = {}
    for p in included_programs():
        rb, rc, mapping, log = rename_pair(program_source(q, p, "buggy"), program_source(q, p, "correct"))
        for line in log:
            LOG.warning("%s: %s", p, line)
        out[p] = {"buggy": rb, "correct": rc, "mapping": mapping, "collisions": log}
    return out


def run_variants(cfg: Dict[str, Any], workers: int) -> Dict[str, Any]:
    """Run renamed buggy and correct programs (resumable) and build outputs/variants.json."""
    q = quixbugs_dir(cfg)
    timeout_s = float(cfg["sandbox"]["timeout_s"])
    variants = build_variants(cfg)
    done = {(r["program"], r["kind"], r["version"], r["code_md5"]) for r in read_jsonl(SANITY_RUNS)}
    jobs = [(p, kind, "renamed", v[kind], str(q), timeout_s)
            for p, v in variants.items() for kind in KINDS
            if (p, kind, "renamed", md5_hex(v[kind])) not in done]
    LOG.info("%d programs, %d renamed runs needed", len(variants), len(jobs))
    run_jobs(jobs, workers)

    runs = {(r["program"], r["kind"], r["code_md5"]): r
            for r in read_jsonl(SANITY_RUNS) if r["version"] == "renamed"}
    rows = []
    for p, v in variants.items():
        rb = runs[(p, "buggy", md5_hex(v["buggy"]))]
        rc = runs[(p, "correct", md5_hex(v["correct"]))]
        reasons = []
        if rb["status"] == "pass":
            reasons.append("renamed buggy passes")
        if rc["status"] != "pass":
            reasons.append(f"renamed correct is {rc['status']}")
        rows.append({
            "program": p, "included": not reasons, "reason": "; ".join(reasons) or "ok",
            "buggy_status": rb["status"], "correct_status": rc["status"],
            "n_renamed": len(v["mapping"]), "mapping": v["mapping"], "collisions": v["collisions"],
            "test_summary": rb["test_summary"],
            "buggy_code": v["buggy"], "correct_code": v["correct"],
        })
    return {
        "config_hash": config_hash(cfg),
        "n_programs": len(rows),
        "n_included": sum(r["included"] for r in rows),
        "dropped": [{"program": r["program"], "reason": r["reason"]} for r in rows if not r["included"]],
        "status_counts": {
            "renamed_buggy": dict(Counter(r["buggy_status"] for r in rows)),
            "renamed_correct": dict(Counter(r["correct_status"] for r in rows)),
        },
        "collisions": {r["program"]: r["collisions"] for r in rows if r["collisions"]},
        "programs_with_no_renamed_name": [r["program"] for r in rows if r["n_renamed"] == 0],
        "programs": rows,
    }


def build_task_rows(cfg: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Part 2 (Phase 4): one row per (program, variant, condition), and an evidence report.

    Pool and evidence: original variant, normalised code, programs included by sanity (5.4).
    The renamed variant uses the same evidence and only programs kept in outputs/variants.json.
    """
    q = quixbugs_dir(cfg)
    pool = included_programs()
    fixtypes, n_overrides = reference_fixtypes()
    norm = {p: {k: normalize_code(program_source(q, p, k)) for k in KINDS} for p in pool}
    ev, unavailable = choose_evidence(pool, [norm[p]["buggy"] for p in pool], fixtypes,
                                      int(cfg["sampling"]["base_seed"]))
    for p in unavailable:
        LOG.warning("%s: C1 or C3 unavailable, program skipped", p)
    sanity = {r["program"]: r for r in json.loads(SANITY_REPORT.read_text(encoding="utf-8"))["programs"]}
    variants = {r["program"]: r for r in json.loads(VARIANTS.read_text(encoding="utf-8"))["programs"]}

    rows: List[Dict[str, Any]] = []
    for p in pool:
        if p in unavailable:
            continue
        versions = {"original": (norm[p]["buggy"], norm[p]["correct"], sanity[p]["test_summary"])}
        if variants.get(p, {}).get("included"):
            v = variants[p]
            versions["renamed"] = (v["buggy_code"], v["correct_code"], v["test_summary"])
        else:
            LOG.warning("%s: not in the renamed variant (dropped in Phase 3)", p)
        for variant, (buggy, reference, summary) in versions.items():
            for cond in CONDITIONS:
                e = ev[p].get(cond)
                eb = norm[e.program]["buggy"] if e else None
                ef = norm[e.program]["correct"] if e else None
                prompt = user_prompt(buggy, summary, eb, ef)
                # Leakage checks: the reference fix and its fix type never enter a prompt.
                # (Fix-type labels are never passed to user_prompt; check no label-like text slipped in.)
                assert reference not in prompt, f"reference code of {p} leaked into its prompt"
                assert "fix type" not in prompt.lower() and "fixtype" not in prompt.lower()
                assert "call_or_argument" not in prompt, f"fix-type label in prompt of {p}"
                rows.append({
                    "task_id": f"{p}|{variant}|{cond}", "program": p, "variant": variant,
                    "condition": cond, "buggy_code": buggy, "reference_code": reference,
                    "evidence_program": e.program if e else None, "evidence_buggy": eb,
                    "evidence_fixed": ef, "evidence_fixtype": e.fixtype if e else None,
                    "evidence_similarity": round(e.similarity, 6) if e else None,
                    "is_top1": bool(e.is_top1) if e else False,
                    "reference_fixtype": fixtypes[p], "test_summary": summary, "user_prompt": prompt,
                })
    check_tasks(rows)
    report = {
        "config_hash": config_hash(cfg), "pool_size": len(pool), "unavailable": unavailable,
        "n_fixtype_overrides_changing_a_label": n_overrides,
        "evidence": evidence_table(ev),
    }
    return rows, report


def check_tasks(rows: List[Dict[str, Any]]) -> None:
    """Protocol asserts over all task rows (5.4): leave-one-out, C1 same type, C3 different type,
    C1 != C3, evidence identical across variants, unique task ids, top-1 is C1 xor C3."""
    assert len({r["task_id"] for r in rows}) == len(rows), "duplicate task_id"
    by_pc: Dict[Tuple[str, str], set] = {}
    for r in rows:
        if r["condition"] == "C0":
            assert r["evidence_program"] is None and "--- buggy ---" not in r["user_prompt"]
            continue
        assert r["evidence_program"] != r["program"], f"leave-one-out: {r['task_id']}"
        if r["condition"] == "C1":
            assert r["evidence_fixtype"] == r["reference_fixtype"], r["task_id"]
        if r["condition"] == "C3":
            assert r["evidence_fixtype"] != r["reference_fixtype"], r["task_id"]
        by_pc.setdefault((r["program"], r["condition"]), set()).add(
            (r["evidence_program"], r["evidence_buggy"], r["evidence_fixed"]))
    for (p, c), evs in by_pc.items():
        assert len(evs) == 1, f"evidence differs across variants for {p} {c}"
    for p in {r["program"] for r in rows}:
        c1 = next(iter(by_pc[(p, "C1")]))[0]
        c3 = next(iter(by_pc[(p, "C3")]))[0]
        assert c1 != c3, f"C1 and C3 are the same program for {p}"
        tops = [r["condition"] for r in rows
                if r["program"] == p and r["variant"] == "original" and r["condition"] in ("C1", "C3")
                and r["is_top1"]]
        assert len(tops) == 1, f"{p}: top-1 must be exactly one of C1/C3, got {tops}"


def write_tasks(rows: List[Dict[str, Any]], force: bool) -> None:
    """Write TASKS (LF, one JSON per line). Refuse to replace a DIFFERENT existing file unless
    ``force``, so generation outputs never silently refer to changed tasks."""
    text = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows)
    if TASKS.exists():
        old = TASKS.read_text(encoding="utf-8")
        if old == text:
            print(f"{TASKS} unchanged (md5 {md5_hex(text)})")
            return
        if not force:
            raise SystemExit(f"{TASKS} exists and differs from the rebuilt tasks; "
                             f"use --force only if no generation has used it")
    TASKS.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {TASKS} ({len(rows)} rows, md5 {md5_hex(text)})")


def print_task_summary(rows: List[Dict[str, Any]], report: Dict[str, Any]) -> None:
    """Rows per condition, mean similarity of C1/C3, top-1 split, and one full prompt per condition."""
    print("rows per condition:", dict(sorted(Counter(r["condition"] for r in rows).items())))
    print("rows per variant:", dict(sorted(Counter(r["variant"] for r in rows).items())))
    orig = [r for r in rows if r["variant"] == "original"]
    for c in ("C1", "C2", "C3"):
        sims = [r["evidence_similarity"] for r in orig if r["condition"] == c]
        print(f"mean similarity {c}: {sum(sims) / len(sims):.4f} (n={len(sims)})")
    print("is_top1 (original): C1 =", sum(r["is_top1"] for r in orig if r["condition"] == "C1"),
          "programs, C3 =", sum(r["is_top1"] for r in orig if r["condition"] == "C3"), "programs")
    ev = {(r["program"], r["condition"]): r["evidence_program"] for r in orig}
    progs = sorted({r["program"] for r in orig})
    print("C2 evidence equal to C1:", sum(ev[(p, "C2")] == ev[(p, "C1")] for p in progs),
          "| equal to C3:", sum(ev[(p, "C2")] == ev[(p, "C3")] for p in progs))
    print("unavailable programs:", report["unavailable"])
    example = progs[0]
    for c in CONDITIONS:
        r = next(r for r in orig if r["program"] == example and r["condition"] == c)
        print(f"\n===== FULL PROMPT {r['task_id']} =====\n{r['user_prompt']}\n===== END =====")


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["sanity", "variants", "tasks"])
    ap.add_argument("--force", action="store_true", help="tasks: replace a different tasks.jsonl")
    ap.add_argument("--workers", type=int, default=None)
    args = ap.parse_args(argv)
    cfg = start_script("build_tasks")
    if args.step == "sanity":
        run_sanity(cfg, args.workers or int(cfg["sandbox"]["workers"]))
        report = build_report(cfg)
        write_json(SANITY_REPORT, report)
        print(f"wrote {SANITY_REPORT}")
        for key in ("n_programs", "n_included", "status_counts", "timeouts", "excluded",
                    "missing_runs", "skipped_tests_in_correct_runs", "buggy_files_ending_with_docstring",
                    "correct_files_with_module_strings", "empty_test_summaries"):
            print(f"{key}: {report[key]}")
    elif args.step == "variants":
        report = run_variants(cfg, args.workers or int(cfg["sandbox"]["workers"]))
        write_json(VARIANTS, report)
        print(f"wrote {VARIANTS}")
        for key in ("n_programs", "n_included", "dropped", "status_counts", "collisions",
                    "programs_with_no_renamed_name"):
            print(f"{key}: {report[key]}")
    elif args.step == "tasks":
        rows, report = build_task_rows(cfg)
        write_json(EVIDENCE, report)
        write_tasks(rows, args.force)
        print_task_summary(rows, report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
