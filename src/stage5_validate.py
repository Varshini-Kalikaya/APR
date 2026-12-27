"""Validate GitHub Stage 5 PR candidates and write a frozen task manifest."""
from __future__ import annotations

import argparse
import ast
import difflib
import json
import shutil
import subprocess
from pathlib import Path
from typing import Iterable

from src.common import start_script
from src.fixtype import flatten
from src.normalize import normalize_code


ROOT = Path(__file__).resolve().parents[1]
SELECTED = ROOT / "outputs/v2/stage5/github_selected.jsonl"
OUT = ROOT / "outputs/v2/stage5/validated_candidates.jsonl"
SUMMARY = ROOT / "outputs/v2/stage5/validation_summary.json"
REJECTIONS = ROOT / "outputs/v2/stage5/rejected_candidates.jsonl"
REPO_CACHE = Path(r"C:\Users\Win11\.copilot\session-state\eebfbdcd-e6e4-42ac-aa6c-326895e34f26\files\stage5_repos")


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def run_git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )


def ensure_repo(repo_name: str) -> Path:
    repo_dir = REPO_CACHE / repo_name.replace("/", "__")
    if not repo_dir.exists():
        repo_dir.parent.mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(
            ["git", "clone", "--filter=blob:none", f"https://github.com/{repo_name}.git", str(repo_dir)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=900,
        )
        if proc.returncode:
            raise RuntimeError(proc.stderr[-4000:])
    fetch = run_git(repo_dir, "fetch", "--all", "--prune", "--tags")
    if fetch.returncode:
        raise RuntimeError(fetch.stderr[-4000:])
    return repo_dir


def changed_python_files(repo: Path, base_sha: str, fixed_sha: str) -> list[str]:
    proc = run_git(
        repo,
        "diff",
        "--name-only",
        "--diff-filter=ACMRT",
        base_sha,
        fixed_sha,
        "--",
        "*.py",
    )
    if proc.returncode:
        return []
    names = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    return [name for name in names if "test" not in Path(name).parts and not Path(name).name.startswith("test")]


def top_level_functions(code: str) -> dict[str, ast.AST]:
    tree = ast.parse(code)
    return {
        node.name: node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }


def named_functions(code: str) -> dict[str, ast.AST]:
    tree = ast.parse(normalize_code(code))
    found: dict[str, ast.AST] = {}

    def visit(node: ast.AST, qual: str = "") -> None:
        if isinstance(node, ast.ClassDef):
            for item in node.body:
                visit(item, f"{qual}.{node.name}" if qual else node.name)
            return
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            name = f"{qual}.{node.name}" if qual else node.name
            found[name] = node
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    visit(item, name)

    for node in tree.body:
        visit(node)
    return found


def function_edit_size(base_code: str, fixed_code: str, name: str) -> int:
    base = named_functions(base_code).get(name)
    fixed = named_functions(fixed_code).get(name)
    if base is None or fixed is None:
        raise ValueError("named function missing")
    base_units = [unit.key for unit in flatten(ast.Module(body=[base], type_ignores=[]))]
    fixed_units = [unit.key for unit in flatten(ast.Module(body=[fixed], type_ignores=[]))]
    sm = difflib.SequenceMatcher(a=base_units, b=fixed_units, autojunk=False)
    return sum(max(i2 - i1, j2 - j1) for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != "equal")


def validate_candidate(repo_name: str, row: dict) -> dict:
    repo = ensure_repo(repo_name)
    fixed_sha = str(row["fixed_sha"])
    resolved = run_git(repo, "cat-file", "-e", f"{fixed_sha}^{{commit}}")
    if resolved.returncode:
        return {**row, "status": "reject", "reason": "fixed_sha_fetch_failed"}
    fixed_resolved = fixed_sha

    main = run_git(repo, "rev-parse", "origin/main")
    if main.returncode:
        main = run_git(repo, "rev-parse", "origin/master")
    if main.returncode:
        return {**row, "status": "reject", "reason": "no_main_branch"}

    merge_base = run_git(repo, "merge-base", fixed_resolved, main.stdout.strip())
    if merge_base.returncode:
        return {**row, "status": "reject", "reason": "no_merge_base"}
    base_sha = merge_base.stdout.strip()

    files = changed_python_files(repo, base_sha, fixed_resolved)
    candidates = []
    candidate_files: dict[str, list[tuple[str, int]]] = {}
    for path in files:
        base_proc = run_git(repo, "show", f"{base_sha}:{path}")
        fixed_proc = run_git(repo, "show", f"{fixed_resolved}:{path}")
        if base_proc.returncode or fixed_proc.returncode:
            continue
        base_code = base_proc.stdout
        fixed_code = fixed_proc.stdout
        try:
            base_functions = named_functions(base_code)
            fixed_functions = named_functions(fixed_code)
        except SyntaxError:
            continue
        common = sorted(set(base_functions) & set(fixed_functions))
        for name in common:
            try:
                size = function_edit_size(base_code, fixed_code, name)
            except Exception:
                continue
            if size > 0:
                item = (name, size)
                candidates.append((path, name, size))
                candidate_files.setdefault(path, []).append(item)

    if len(candidates) != 1:
        return {
            **row,
            "status": "reject",
            "reason": "target_function_not_unique",
            "base_sha": base_sha,
            "changed_functions": candidates,
        }

    path, name, size = candidates[0]
    return {
        **row,
        "status": "candidate",
        "base_sha": base_sha,
        "fixed_sha": fixed_resolved,
        "target_file": path,
        "target_function": name,
        "reference_edit_size": size,
        "reference_label": "wide" if size >= 2 else "narrow",
    }


def validate_selected(limit: int = 150, repo_filter: str | None = None, offset: int = 0) -> tuple[list[dict], list[dict]]:
    accepted = []
    rejected = []
    all_rows = read_jsonl(SELECTED)
    if repo_filter:
        all_rows = [row for row in all_rows if row["repo"] == repo_filter]
    rows = all_rows[offset:offset + limit]
    by_repo: dict[str, list[dict]] = {}
    for row in rows:
        by_repo.setdefault(row["repo"], []).append(row)
    for repo_name, repo_rows in by_repo.items():
        repo = ensure_repo(repo_name)
        refs = [f"refs/pull/{row['pr']}/head" for row in repo_rows]
        if refs:
            run_git(repo, "fetch", "origin", *refs)
    for row in rows:
        try:
            result = validate_candidate(row["repo"], row)
        except Exception as exc:
            result = {**row, "status": "reject", "reason": "exception", "error": str(exc)}
        (accepted if result["status"] == "candidate" else rejected).append(result)
    return accepted, rejected


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=150)
    parser.add_argument("--out", default=str(OUT))
    parser.add_argument("--summary", default=str(SUMMARY))
    parser.add_argument("--rejections", default=str(REJECTIONS))
    parser.add_argument("--repo")
    parser.add_argument("--offset", type=int, default=0)
    args = parser.parse_args(argv)
    start_script("stage5_validate")
    accepted, rejected = validate_selected(args.limit, args.repo, args.offset)

    out = Path(args.out)
    summary = Path(args.summary)
    rejections = Path(args.rejections)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in accepted),
        encoding="utf-8",
    )
    rejections.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rejected),
        encoding="utf-8",
    )
    summary_payload = {
        "selected": args.limit,
        "accepted": len(accepted),
        "rejected": len(rejected),
        "wide": sum(row["reference_label"] == "wide" for row in accepted),
        "narrow": sum(row["reference_label"] == "narrow" for row in accepted),
        "rejections": {
            reason: sum(1 for row in rejected if row.get("reason") == reason)
            for reason in sorted({row.get("reason", "unknown") for row in rejected})
        },
    }
    summary.write_text(json.dumps(summary_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary_payload, sort_keys=True))
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
