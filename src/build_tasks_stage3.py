"""Stage 3 tasks of the second study (PROTOCOL_V2, section "Stage 3"): the must-change cells.

B_C0_MUST and B_C3_MUST, one task per (program, variant): the frozen B_C0 / B_C3 task of
outputs/v2/tasks_v2.jsonl with ``prompts_v2.MUST_SENTENCE`` inserted on its own line just before
"Return the complete corrected program" (``prompts_v2.v2_prompt``). 2 x 80 = 160 tasks, written to
outputs/v2/tasks_v2_stage3.jsonl. task_id = "{program}|{variant}|{condition}|buggy"; every other
field is copied from the B task, except condition, cell, experiment ("M") and prompt_tokens (pinned
Qwen tokenizer, as in Stage 1).

The second model family and the temperature-0.2 runs use the frozen tasks_v2.jsonl unchanged
(``generate --conditions``), so they need no new tasks.

Checks (asserted): 160 rows, 80 per cell; each prompt equals the stored B prompt with exactly the one
inserted line and nothing else changed; the sentence occurs once; no prompt holds the reference code
or the preservation sentence. Python 3.10 only (as build_tasks_v2).

Usage:  python -m src.build_tasks_stage3 [--force]
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.build_tasks_v2 import require_python_310, write_tasks
from src.common import OUTPUTS, read_jsonl, start_script
from src.prompts_v2 import KEEP_SENTENCE, MUST_CONDITIONS, MUST_SENTENCE, RETURN_LINE, token_len, v2_prompt

V2 = OUTPUTS / "v2"
TASKS_V2 = V2 / "tasks_v2.jsonl"
TASKS_STAGE3 = V2 / "tasks_v2_stage3.jsonl"


def build_rows(tasks_path: Path = TASKS_V2) -> List[Dict[str, Any]]:
    rows = []
    for t in read_jsonl(tasks_path):
        if t["condition"] not in ("B_C0", "B_C3"):
            continue
        cond = t["condition"] + "_MUST"
        prompt = v2_prompt(cond, t["shown_code"], t["test_summary"], t["evidence_buggy"], t["evidence_fixed"])
        rows.append(dict(t, task_id=f"{t['program']}|{t['variant']}|{cond}|buggy", condition=cond, cell=cond,
                         experiment="M", user_prompt=prompt, prompt_tokens=token_len(prompt)))
    return sorted(rows, key=lambda r: r["task_id"])


def check_rows(rows: List[Dict[str, Any]], tasks_path: Path = TASKS_V2) -> Dict[str, Any]:
    stored = {t["task_id"]: t for t in read_jsonl(tasks_path)}
    count = Counter(r["cell"] for r in rows)
    assert len(rows) == 160 and all(count[c] == 80 for c in MUST_CONDITIONS), count
    for r in rows:
        b = stored[r["task_id"].replace("_MUST|", "|")]
        i = b["user_prompt"].index(RETURN_LINE)
        assert r["user_prompt"] == b["user_prompt"][:i] + MUST_SENTENCE + "\n" + b["user_prompt"][i:], r["task_id"]
        assert r["user_prompt"].count(MUST_SENTENCE) == 1
        assert KEEP_SENTENCE not in r["user_prompt"]
        assert r["reference_code"] not in r["user_prompt"], r["task_id"]
        assert r["evidence_program"] != r["program"]
    return {"rows": len(rows), "per_cell": dict(count),
            "extra_tokens": sorted({r["prompt_tokens"] - stored[r["task_id"].replace("_MUST|", "|")]["prompt_tokens"]
                                    for r in rows})}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)
    require_python_310()
    start_script("build_tasks_stage3")
    rows = build_rows()
    print(check_rows(rows))
    print(f"wrote {TASKS_STAGE3} (md5 {write_tasks(rows, args.force, TASKS_STAGE3)})")
    r = next(r for r in rows if r["task_id"] == "bitcount|original|B_C3_MUST|buggy")
    print(f"\n===== FULL PROMPT {r['task_id']} ({r['prompt_tokens']} tokens) =====\n{r['user_prompt']}\n===== END =====")
    return 0


if __name__ == "__main__":
    sys.exit(main())
