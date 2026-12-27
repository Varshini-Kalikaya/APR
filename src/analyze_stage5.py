"""Stage 5 confirmatory analysis for licensed GitHub Python bugs."""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from src.analyze import paired_row
from src.common import ROOT, read_jsonl, start_script
from src.edit_scope import edit_label


V2 = ROOT / "outputs/v2"
STAGE5 = V2 / "stage5"
TASKS = V2 / "tasks_v2_stage5.jsonl"
RAW = STAGE5 / "raw_stage5_qwen7b.jsonl"
OUT = STAGE5 / "analysis"


def _write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    keys = []
    for row in rows:
        for key in row:
            if key not in keys:
                keys.append(key)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=keys, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def program_wide_shares(tasks: list[dict], raw_rows: list[dict]) -> dict[tuple[str, str], float]:
    task_by_id = {row["task_id"]: row for row in tasks}
    groups: dict[tuple[str, str], list[float]] = defaultdict(list)
    for row in raw_rows:
        task = task_by_id.get(row["task_id"])
        if task is None:
            continue
        label, _ = edit_label(task["buggy_code"], row.get("code"), task["target_function"])
        groups[(row["model"], task["program"])].append(1.0 if label == "wide" else 0.0)
    return {
        key: float(np.mean(values) * 100)
        for key, values in groups.items()
    }


def analyze(tasks_path: Path = TASKS, raw_path: Path = RAW) -> dict:
    tasks = read_jsonl(tasks_path)
    raw = read_jsonl(raw_path)
    if not tasks:
        return {"status": "pending", "tasks": 0, "bugs": 0, "raw_rows": 0}
    if not raw:
        payload = {"status": "pending", "tasks": len(tasks), "bugs": len({row["program"] for row in tasks}), "raw_rows": 0}
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "stage5_summary.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return payload

    by_model_program = program_wide_shares(tasks, raw)
    rows = []
    for model in sorted({model for model, _ in by_model_program}):
        programs = sorted({
            program
            for (m, program) in by_model_program
            if m == model
            and (model, program) in by_model_program
        })
        pairs = []
        for program in programs:
            wide_key = next((key for key in by_model_program if key[0] == model and key[1] == program), None)
            if wide_key is None:
                continue
        # Tasks store S5_WIDE/S5_ONE separately. Reconstruct paired program differences from raw samples.
        task_by_id = {row["task_id"]: row for row in tasks}
        wide_values: dict[str, list[float]] = defaultdict(list)
        one_values: dict[str, list[float]] = defaultdict(list)
        for row in raw:
            task = task_by_id.get(row["task_id"])
            if task is None or row["model"] != model:
                continue
            label, _ = edit_label(task["buggy_code"], row.get("code"), task["target_function"])
            target = 1.0 if label == "wide" else 0.0
            if task["condition"] == "S5_WIDE":
                wide_values[task["program"]].append(target)
            elif task["condition"] == "S5_ONE":
                one_values[task["program"]].append(target)
        programs = sorted(set(wide_values) & set(one_values))
        diffs = np.array([
            np.mean(wide_values[program]) * 100 - np.mean(one_values[program]) * 100
            for program in programs
        ])
        if len(diffs) == 0:
            continue
        result = paired_row(
            diffs,
            "W(S5_WIDE)-W(S5_ONE)",
            {"model": model, "n_bugs": len(diffs)},
        )
        rows.append({
            "model": model,
            "comparison": "W(S5_WIDE)-W(S5_ONE)",
            "n_bugs": len(diffs),
            "mean_diff_points": result["mean_diff"],
            "ci_low": result["ci_low"],
            "ci_high": result["ci_high"],
            "wilcoxon_p": result["wilcoxon_p"],
            "programs_up": int((diffs > 0).sum()),
            "programs_down": int((diffs < 0).sum()),
            "programs_equal": int((diffs == 0).sum()),
            "confirmed": model == "qwen7b" and result["ci_low"] > 0,
        })

    OUT.mkdir(parents=True, exist_ok=True)
    _write_csv(OUT / "stage5_primary.csv", rows)
    payload = {"status": "complete", "tasks": len(tasks), "bugs": len({row["program"] for row in tasks}), "raw_rows": len(raw), "contrasts": rows}
    (OUT / "stage5_summary.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks", default=str(TASKS))
    parser.add_argument("--raw", default=str(RAW))
    args = parser.parse_args(argv)
    start_script("analyze_stage5")
    print(json.dumps(analyze(Path(args.tasks), Path(args.raw)), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
