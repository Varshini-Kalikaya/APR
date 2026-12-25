"""Tasks of the second study (PROTOCOL_V2 5.2): 13 cells x 80 (program, variant) = 1,040 tasks, plus
S_MID (N1, descriptive only, 5.9) for the targets whose donor has a middle version: 1,050 in all.

task_id = "{program}|{variant}|{condition}|{target_state}". Cells:
  B_C0 B_C1 B_C3 B_NT B_KEEP              buggy targets, original prompt
  S_ZERO S_ONE S_WIDE S_STYLE             buggy targets, one donor per target (src.donors)
  S_MID                                   N1 only: donor's buggy -> fixed with rewrite 1 alone
  A_C0 A_C3                               test summary removed, buggy AND correct targets
Everything comes from the frozen first-study tasks (outputs/tasks.jsonl: shown code, reference,
test summary, C1 / C3 evidence) and outputs/v2/donors.csv; nothing in the first study is changed.

Refuses to run on any Python but 3.10 (trap 1: ``ast.unparse`` output differs between versions).
Checks (asserted, Stage 1): B_C0 / B_C1 / B_C3 prompts equal the stored C0 / C1 / C3 prompts;
S_WIDE and S_STYLE "fixed" halves are byte-identical; a donor is never its own target; no
buggy-target prompt contains the target's reference code or a fix-type label; every neutral block is
within 3 tokens of the program's C3 block; every correct target passes its tests (sandbox, cached in
outputs/v2/correct_target_runs.jsonl).

Usage:  python -m src.build_tasks_v2 [--force]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.common import OUTPUTS, md5_hex, read_jsonl, start_script
from src.donors import DONORS_CSV, V2, first_study_programs, test_status
from src.edit_scope import edit_size
from src.prompts_v2 import (A_CONDITIONS, B_CONDITIONS, MATCH_TOLERANCE, NEUTRAL_BLOCK, S_CONDITIONS,
                            evidence_block, neutral_text, scope_halves, token_len, v2_prompt)

TASKS_V2 = V2 / "tasks_v2.jsonl"
CORRECT_RUNS = V2 / "correct_target_runs.jsonl"
FIRST_TASKS = OUTPUTS / "tasks.jsonl"
FIXTYPE_LABELS = ("call_or_argument", "fix type", "fixtype")
CELLS = ([(c, "buggy") for c in B_CONDITIONS + S_CONDITIONS]
         + [(c, s) for c in A_CONDITIONS for s in ("buggy", "correct")])


def require_python_310() -> None:
    """Trap 1: build v2 tasks with Python 3.10 only."""
    if sys.version_info[:2] != (3, 10):
        raise SystemExit(f"build_tasks_v2 needs Python 3.10 (stored tasks were built with it); "
                         f"this is {sys.version.split()[0]}")


def cell_name(condition: str, target_state: str) -> str:
    """Analysis cell: the condition, with ``_correct`` appended for correct targets."""
    return condition if target_state == "buggy" else f"{condition}_correct"


def load_donors(path: Path = DONORS_CSV) -> Dict[str, Dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return {r["target"]: r for r in csv.DictReader(fh)}


def build_rows() -> List[Dict[str, Any]]:
    """All v2 task rows (no sandbox run)."""
    first = read_jsonl(FIRST_TASKS)
    stored = {(t["program"], t["variant"], t["condition"]): t for t in first}
    programs = first_study_programs(FIRST_TASKS)
    donors = load_donors()
    rows: List[Dict[str, Any]] = []
    for (p, variant, cond), t in sorted(stored.items()):
        if cond != "C0":
            continue
        c3 = stored[(p, variant, "C3")]
        c3_tokens = token_len(evidence_block(c3["evidence_buggy"], c3["evidence_fixed"]))
        d = donors[p]
        dprog = programs[d["donor"]]
        dvers = {"wide_fixed": d["wide_fixed_code"], "style_buggy": d["style_buggy_code"],
                 "mid_fixed": d["mid_fixed_code"]}
        nt, nt_start, nt_tokens = neutral_text(p, c3_tokens)
        for cond2, state in CELLS:
            if cond2 == "S_MID" and d["mid_available"] != "True":
                continue
            shown = t["buggy_code"] if state == "buggy" else t["reference_code"]
            eb = ef = ev_prog = ev_ft = None
            neutral = None
            kind = "none"
            if cond2 in ("B_C1", "B_C3", "A_C3"):
                src = stored[(p, variant, "C1" if cond2 == "B_C1" else "C3")]
                eb, ef, ev_prog, ev_ft, kind = (src["evidence_buggy"], src["evidence_fixed"],
                                                src["evidence_program"], src["evidence_fixtype"], "example")
            elif cond2 in S_CONDITIONS:
                eb, ef = scope_halves(cond2, dprog, dvers)
                ev_prog, ev_ft, kind = d["donor"], dprog["fixtype"], "example"
            elif cond2 == "B_NT":
                neutral, kind = nt, "neutral"
            prompt = v2_prompt(cond2, shown, t["test_summary"], eb, ef, neutral)
            block_tokens = (token_len(evidence_block(eb, ef)) if kind == "example"
                            else nt_tokens if kind == "neutral" else 0)
            rows.append({
                "task_id": f"{p}|{variant}|{cond2}|{state}", "program": p, "variant": variant,
                "condition": cond2, "target_state": state, "cell": cell_name(cond2, state),
                "experiment": cond2[0], "shown_code": shown, "buggy_code": t["buggy_code"],
                "reference_code": t["reference_code"], "reference_fixtype": t["reference_fixtype"],
                "test_summary": t["test_summary"], "evidence_kind": kind, "evidence_program": ev_prog,
                "evidence_buggy": eb, "evidence_fixed": ef, "evidence_fixtype": ev_ft,
                "example_edit_size": edit_size(eb, ef, ev_prog) if kind == "example" else None,
                "neutral_text": neutral, "neutral_start_sentence": nt_start if kind == "neutral" else None,
                "block_tokens": block_tokens, "c3_block_tokens": c3_tokens,
                "prompt_tokens": token_len(prompt), "user_prompt": prompt,
            })
    return rows


def check_rows(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Stage 1 checks that need no sandbox (module docstring); returns counts."""
    stored = {(t["program"], t["variant"], t["condition"]): t["user_prompt"] for t in read_jsonl(FIRST_TASKS)}
    assert len({r["task_id"] for r in rows}) == len(rows), "duplicate task_id"
    n_same = 0
    for r in rows:
        key = (r["program"], r["variant"])
        if r["condition"] in ("B_C0", "B_C1", "B_C3"):
            assert r["user_prompt"] == stored[key + (r["condition"][2:],)], f"{r['task_id']} != stored prompt"
            n_same += 1
        if r["evidence_kind"] == "example":
            assert r["evidence_program"] != r["program"], f"{r['task_id']}: example from the target itself"
        if r["target_state"] == "buggy":
            assert r["reference_code"] not in r["user_prompt"], f"{r['task_id']}: reference code in prompt"
        for lab in FIXTYPE_LABELS:
            assert lab not in r["user_prompt"].lower(), f"{r['task_id']}: fix-type label in prompt"
        if r["condition"] == "B_NT":
            assert abs(r["block_tokens"] - r["c3_block_tokens"]) <= MATCH_TOLERANCE, r["task_id"]
    by = {(r["program"], r["variant"], r["condition"]): r for r in rows if r["target_state"] == "buggy"}
    for (p, v, c), r in by.items():
        if c == "S_WIDE":
            assert r["evidence_fixed"] == by[(p, v, "S_STYLE")]["evidence_fixed"], f"{p} {v}: fixed halves differ"
            assert r["example_edit_size"] >= 4 and by[(p, v, "S_STYLE")]["example_edit_size"] == 1
            assert by[(p, v, "S_ONE")]["example_edit_size"] == 1 and by[(p, v, "S_ZERO")]["example_edit_size"] == 0
    for r in rows:
        if r["condition"] == "S_MID":
            assert r["example_edit_size"] in (2, 3), r["task_id"]
    cells = Counter(r["cell"] for r in rows)
    main = {c: n for c, n in cells.items() if c != "S_MID"}
    assert len(main) == 13 and set(main.values()) == {80}, cells
    return {"tasks": len(rows), "cells": dict(cells), "b_prompts_equal_to_stored": n_same}


def check_correct_targets(rows: List[Dict[str, Any]], workers: int = 3) -> Dict[str, str]:
    """Run every correct target once in the sandbox; all must pass."""
    jobs = sorted({(r["program"], r["shown_code"]) for r in rows if r["target_state"] == "correct"})
    status = test_status(jobs, workers, CORRECT_RUNS)
    bad = {k: s for k, s in status.items() if s != "pass"}
    assert not bad, f"correct targets that do not pass: {bad}"
    return {"correct_targets_run": len(jobs), "all_pass": True}


def write_tasks(rows: List[Dict[str, Any]], force: bool, path: Path = TASKS_V2) -> str:
    """Write the tasks (LF); refuse to replace a DIFFERENT file unless ``force``."""
    text = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows)
    if path.exists() and path.read_text(encoding="utf-8") != text and not force:
        raise SystemExit(f"{path} exists and differs; use --force only if no generation has used it")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return md5_hex(text)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--print-prompts", default="bitcount", help="program whose prompts are printed")
    args = ap.parse_args(argv)
    require_python_310()
    start_script("build_tasks_v2")
    rows = build_rows()
    print(check_rows(rows))
    print(check_correct_targets(rows, args.workers))
    print(f"wrote {TASKS_V2} (md5 {write_tasks(rows, args.force)})")
    for r in rows:
        if r["program"] == args.print_prompts and r["variant"] == "original":
            print(f"\n===== FULL PROMPT {r['task_id']} ({r['prompt_tokens']} tokens) =====\n"
                  f"{r['user_prompt']}\n===== END =====")
    return 0


if __name__ == "__main__":
    sys.exit(main())
