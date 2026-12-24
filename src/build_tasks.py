"""Build the experiment's inputs.

Part 1 (Phase 1, ``sanity``): run the tests on raw AND normalised code (PROTOCOL 5.1), buggy and
correct, for every QuixBugs Python program. Each run is appended to
``outputs/sanity_runs.jsonl`` (resumable: runs already present for the same code hash are skipped).
``outputs/sanity_report.json`` is then rebuilt from that file only.

A program is ``included`` iff, for BOTH raw and normalised code, the correct program passes and the
buggy program does not pass. ``test_summary`` (PROTOCOL 5.5) comes from the normalised buggy run of
the original variant.

Usage:  python -m src.build_tasks sanity [--workers N]
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Tuple

from src.common import (OUTPUTS, append_jsonl, config_hash, get_logger, md5_hex, quixbugs_dir,
                        read_jsonl, start_script, write_json)
from src.normalize import count_module_strings, ends_with_docstring, normalize_code
from src.run_tests import run_program_tests, make_test_summary, strip_paths, summary_counts

LOG = get_logger("build_tasks")
SANITY_RUNS = OUTPUTS / "sanity_runs.jsonl"
SANITY_REPORT = OUTPUTS / "sanity_report.json"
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


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["sanity"])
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
    return 0


if __name__ == "__main__":
    sys.exit(main())
