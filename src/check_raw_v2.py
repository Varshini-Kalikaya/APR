"""Check v2 raw outputs after a Kaggle run (no GPU, no sandbox): complete sets per model and cell,
samples per set, parse_ok, outputs cut by the token limit, one backend and revision per model,
seeds equal to stable_seed(base_seed, task_id, model), and tasks still missing.

Usage:  python -m src.check_raw_v2 --raw outputs/v2/raw_outputs_v2.jsonl [--base-seed 43]
                                   [--conditions B_C0 ...] [--n 10] [--limit N] [--tasks ...]
                                   [--models ...] [--temperature 0.2]
Exit 1 if no task is selected, if any selected task lacks a complete set of n samples, a seed is wrong, or a row's
``temperature`` field differs from ``--temperature`` (rows of a run without the override have none).
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import List, Optional

from src.common import OUTPUTS, read_jsonl, stable_seed, start_script
from src.generate import load_complete_sets, select_tasks


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw", required=True)
    ap.add_argument("--tasks", default=str(OUTPUTS / "v2" / "tasks_v2.jsonl"))
    ap.add_argument("--models", nargs="*", default=["qwen1_5b", "qwen7b"])
    ap.add_argument("--conditions", nargs="*", default=None)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--n", type=int, default=None)
    ap.add_argument("--base-seed", type=int, default=None)
    ap.add_argument("--temperature", type=float, default=None)
    args = ap.parse_args(argv)
    cfg = start_script("check_raw_v2")
    n = args.n or int(cfg["sampling"]["n"])
    base = args.base_seed if args.base_seed is not None else int(cfg["sampling"]["base_seed"])
    tasks = select_tasks(read_jsonl(Path(args.tasks)), args.limit, args.conditions, None)
    cell = {t["task_id"]: t.get("cell", t.get("condition", "unknown")) for t in tasks}
    raw = read_jsonl(Path(args.raw))
    ok = True
    for m in args.models:
        sets = load_complete_sets(Path(args.raw), m)
        backends = {(r["backend"], r["revision"]) for r in raw if r["model"] == m}
        per_cell, samples = Counter(), Counter()
        parse, cut, bad_seed, bad_temp = Counter(), Counter(), 0, 0
        missing = []
        for t in tasks:
            rows = sets.get(t["task_id"])
            if not rows or len(rows) != n:
                missing.append(t["task_id"])
                continue
            c = cell[t["task_id"]]
            per_cell[c] += 1
            samples[c] += len(rows)
            parse[c] += sum(bool(r["parse_ok"]) for r in rows)
            cut[c] += sum(r["finish_reason"] == "length" for r in rows)
            bad_seed += sum(int(r["seed"]) != stable_seed(base, t["task_id"], m) for r in rows)
            bad_temp += sum(r.get("temperature") != args.temperature for r in rows)
        total = sum(samples.values())
        print(f"\n{m}: backend/revision {sorted(backends)}; {sum(per_cell.values())}/{len(tasks)} tasks complete "
              f"with n={n}; {total} samples; wrong seeds {bad_seed}; wrong temperature {bad_temp}; missing {len(missing)}")
        for c in sorted(per_cell):
            print(f"  {c:14s} tasks {per_cell[c]:3d} samples {samples[c]:5d} parse_ok {parse[c]:5d} "
                  f"cut_by_token_limit {cut[c]:4d}")
        if missing:
            print("  first missing:", missing[:5])
        ok = ok and not missing and bad_seed == 0 and bad_temp == 0 and len(backends) <= 1
    if not tasks:
        print("\nno task selected: check --tasks, --conditions and --limit")
        ok = False
    print("\nALL COMPLETE" if ok else "\nNOT COMPLETE (see above)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
