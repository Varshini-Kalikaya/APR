"""Per-sample metrics of the second study (PROTOCOL_V2 5.1, 5.7). Never uses G, H, follow or copy.

One row per sample of the latest complete set of every v2 task (``generate.load_complete_sets``):
- ``pass``: all provided tests pass (run_tests result of that sample).
- ``patch_fixtype``: ``fixtype.patch_fixtype(shown program, patch)``; the shown program is the buggy
  program, or the correct one for a correct target (trap 6).
- ``edit_label`` / ``edit_size``: ``edit_scope.edit_label`` against the shown program, inside the
  target function (5.1). ``wide3``: edit size 3 or more (sensitivity only).
- ``oracle_label``: verdict of ``oracle`` on the patch's current input set, for passing samples only
  ("" otherwise). ``correct`` = pass AND oracle_label == "agrees" (5.7). A passing sample without a
  current verdict is an error: run ``python -m src.oracle v2`` first.
- ``broke_correct``: correct target and not pass.
- ``pastes_example_fn``: the example comes from another program and the patch defines a top-level
  function with that program's name (sensitivity: "samples that paste in the example's function").
- Bookkeeping: model, task fields, sample_idx, seed, attempt, finish_reason, n_new_tokens,
  prompt_tokens (pinned tokenizer, user message only).

Usage:  python -m src.metrics_v2 [--raw ...] [--results ...] [--tasks ...] [--oracle ...] [--out ...]
"""
from __future__ import annotations

import argparse
import ast
import csv
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.common import OUTPUTS, read_jsonl, start_script
from src.edit_scope import edit_label
from src.fixtype import patch_fixtype

V2 = OUTPUTS / "v2"
TASK_FIELDS = ("task_id", "program", "variant", "condition", "target_state", "cell", "experiment",
               "reference_fixtype", "evidence_kind", "evidence_program", "example_edit_size",
               "prompt_tokens")


def top_level_functions(code: str) -> set:
    """Names of the top-level functions of ``code`` (empty if it does not parse)."""
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError):
        return set()
    return {n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}


def sample_row(task: Dict[str, Any], raw: Dict[str, Any], result: Dict[str, Any],
               verdict: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """The metrics of one sample (module docstring)."""
    code = raw["code"]
    passed = bool(result["passed"])
    label, size = edit_label(task["shown_code"], code, task["program"])
    if passed and verdict is None:
        raise SystemExit(f"{task['task_id']} sample {raw['sample_idx']}: passing but no oracle verdict")
    ev = task.get("evidence_program")
    return {
        "model": raw["model"], **{k: task.get(k) for k in TASK_FIELDS},
        "sample_idx": int(raw["sample_idx"]), "attempt": int(raw.get("attempt", 0)), "seed": raw["seed"],
        "finish_reason": raw["finish_reason"], "n_new_tokens": raw.get("n_new_tokens"),
        "parse_ok": raw["parse_ok"], "status": result["status"], "pass": passed,
        "patch_fixtype": patch_fixtype(task["shown_code"], code),
        "edit_label": label, "edit_size": size, "wide3": size is not None and size >= 3,
        "oracle_label": verdict["label"] if passed else "",
        "correct": passed and verdict["label"] == "agrees",
        "broke_correct": task["target_state"] == "correct" and not passed,
        "pastes_example_fn": bool(ev) and ev != task["program"] and ev in top_level_functions(code),
    }


def build_rows(raw_path: Path, results_path: Path, tasks_path: Path, oracle_path: Path) -> List[Dict[str, Any]]:
    """Rows for every sample of ``raw_path`` (all models). Refuses missing test results."""
    from src.generate import load_complete_sets
    from src.oracle import current_verdicts, oracle_key
    tasks = {t["task_id"]: t for t in read_jsonl(tasks_path)}
    results = {(r["task_id"], r["model"], int(r["attempt"]), int(r["sample_idx"])): r
               for r in read_jsonl(results_path)}
    verdicts = current_verdicts(oracle_path)
    rows = []
    for m in sorted({r["model"] for r in read_jsonl(raw_path)}):
        for task_id, samples in sorted(load_complete_sets(raw_path, m).items()):
            t = tasks[task_id]
            for s in samples:
                key = (task_id, m, int(s.get("attempt", 0)), int(s["sample_idx"]))
                if key not in results:
                    raise SystemExit(f"no test result for {key}: run run_tests first")
                res = results[key]
                v = verdicts.get(oracle_key(t["program"], s["code"])[0]) if res["passed"] else None
                rows.append(sample_row(t, s, res, v))
    return rows


def write_csv(rows: List[Dict[str, Any]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw", default=str(V2 / "raw_outputs_v2.jsonl"))
    ap.add_argument("--results", default=str(V2 / "test_results_v2.jsonl"))
    ap.add_argument("--tasks", default=str(V2 / "tasks_v2.jsonl"))
    ap.add_argument("--oracle", default=str(V2 / "oracle_v2.jsonl"))
    ap.add_argument("--out", default=str(V2 / "metrics_v2.csv"))
    args = ap.parse_args(argv)
    start_script("metrics_v2")
    rows = build_rows(Path(args.raw), Path(args.results), Path(args.tasks), Path(args.oracle))
    write_csv(rows, Path(args.out))
    print(f"wrote {args.out} ({len(rows)} rows)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
