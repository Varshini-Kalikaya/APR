"""Build Stage 5 confirmatory tasks from structurally validated GitHub candidates."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.common import ROOT, md5_hex, read_jsonl, start_script
from src.prompts_v2 import token_len, v2_prompt


V2 = ROOT / "outputs/v2"
OUT = V2 / "tasks_v2_stage5.jsonl"
STAGE5 = V2 / "stage5"


def read_candidates() -> list[dict]:
    rows = []
    for path in sorted(STAGE5.glob("validated_*.jsonl")):
        rows.extend(read_jsonl(path))
    seen = set()
    unique = []
    for row in rows:
        key = (row["repo"], row["pr"])
        if key not in seen:
            seen.add(key)
            unique.append(row)
    return unique


def git_show(repo_name: str, sha: str, path: str) -> str:
    import subprocess
    from src.stage5_validate import ensure_repo
    cache = ensure_repo(repo_name)
    proc = subprocess.run(
        ["git", "-C", str(cache), "show", f"{sha}:{path}"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )
    if proc.returncode:
        raise RuntimeError(proc.stderr[-2000:])
    return proc.stdout


def build_rows(limit: int = 150) -> list[dict]:
    candidates = read_candidates()[:limit]
    if not candidates:
        raise RuntimeError("no structurally validated Stage 5 candidates")
    pool_wide = [row for row in candidates if row["reference_label"] == "wide"]
    pool_narrow = [row for row in candidates if row["reference_label"] == "narrow"]
    if not pool_wide or not pool_narrow:
        raise RuntimeError("Stage 5 needs both a wide and a narrow evidence pool")

    rows = []
    for target in candidates:
        buggy = git_show(target["repo"], target["base_sha"], target["target_file"])
        fixed = git_show(target["repo"], target["fixed_sha"], target["target_file"])
        program = f"{target['repo']}#{target['pr']}"
        variants = ("original",)
        for variant in variants:
            for condition, pool in (("S5_WIDE", pool_wide), ("S5_ONE", pool_narrow)):
                evidence = next(
                    (row for row in pool if (row["repo"], row["pr"]) != (target["repo"], target["pr"])),
                    pool[0],
                )
                evidence_buggy = git_show(evidence["repo"], evidence["base_sha"], evidence["target_file"])
                evidence_fixed = git_show(evidence["repo"], evidence["fixed_sha"], evidence["target_file"])
                task_id = f"{program}|{variant}|{condition}|buggy"
                prompt = v2_prompt(
                    "B_C3",
                    buggy,
                    "The repository regression test fails in the parent commit.",
                    evidence_buggy,
                    evidence_fixed,
                )
                rows.append({
                    "task_id": task_id,
                    "program": program,
                    "variant": variant,
                    "condition": condition,
                    "cell": condition,
                    "target_state": "buggy",
                    "buggy_code": buggy,
                    "reference_code": fixed,
                    "shown_code": buggy,
                    "test_summary": "The repository regression test fails in the parent commit.",
                    "evidence_buggy": evidence_buggy,
                    "evidence_fixed": evidence_fixed,
                    "evidence_program": f"{evidence['repo']}#{evidence['pr']}",
                    "user_prompt": prompt,
                    "prompt_tokens": token_len(prompt),
                    "source_repo": target["repo"],
                    "source_pr": target["pr"],
                    "base_sha": target["base_sha"],
                    "fixed_sha": target["fixed_sha"],
                    "target_file": target["target_file"],
                    "target_function": target["target_function"],
                    "reference_edit_size": target["reference_edit_size"],
                    "reference_label": target["reference_label"],
                })
    return sorted(rows, key=lambda row: row["task_id"])


def write_tasks(rows: list[dict], force: bool = False) -> str:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    if OUT.exists() and not force:
        raise RuntimeError(f"{OUT} exists; rerun with --force")
    text = "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows)
    OUT.write_text(text, encoding="utf-8")
    return md5_hex(text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=150)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    start_script("build_tasks_stage5")
    rows = build_rows(args.limit)
    print(f"rows={len(rows)} bugs={len({row['program'] for row in rows})}")
    print(f"wrote {OUT} md5={write_tasks(rows, args.force)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
