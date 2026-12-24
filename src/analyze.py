"""Analysis (Phase 8). The unit of analysis is the PROGRAM, never the sample.

Implemented so far:
  python -m src.analyze checkpoint     C0 pass rate per (model, variant), before the full run.

``checkpoint`` reads ONLY C0 rows (the decision to go ahead must not look at C1-C3).
Pass rate per program = mean(pass) over its samples; the reported rate = mean over programs.
Writes outputs/tables/checkpoint_c0.csv and prints the decision rule (stop if > 90 % or < 5 %).
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.common import OUTPUTS, read_jsonl, start_script

TABLES = OUTPUTS / "tables"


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


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["checkpoint"])
    ap.add_argument("--results", default=str(OUTPUTS / "test_results.jsonl"))
    ap.add_argument("--tasks", default=str(OUTPUTS / "tasks.jsonl"))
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
    return 0


if __name__ == "__main__":
    sys.exit(main())
