"""Discover licensed GitHub Python bug-fix candidates for Stage 5."""
from __future__ import annotations

import argparse
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Iterable

from src.common import start_script


OUT = Path("outputs/v2/stage5/candidates.jsonl")
SUMMARY = Path("outputs/v2/stage5/candidate_summary.json")

REPOS = (
    "pandas-dev/pandas",
    "scikit-learn/scikit-learn",
    "numpy/numpy",
    "sympy/sympy",
    "scipy/scipy",
    "django/django",
    "pallets/flask",
    "psf/requests",
    "pytest-dev/pytest",
    "astropy/astropy",
)
ALLOWED_LICENSES = {"mit", "bsd-2-clause", "bsd-3-clause", "apache-2.0"}


def github_json(url: str) -> dict:
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "esapr-stage5-discovery"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def license_spdx(repo: str) -> str:
    owner, name = repo.split("/", 1)
    data = github_json(
        f"https://api.github.com/repos/{urllib.parse.quote(owner)}/{urllib.parse.quote(name)}/license"
    )
    license_data = data.get("license") or {}
    return str(license_data.get("spdx_id") or "").lower()


def search_repo(repo: str, page: int = 1, per_page: int = 100) -> dict:
    query = f"is:pr is:merged repo:{repo} (fix OR bug) created:2025-01-01..2026-12-31"
    url = "https://api.github.com/search/issues?" + urllib.parse.urlencode(
        {"q": query, "sort": "updated", "order": "desc", "per_page": per_page, "page": page}
    )
    return github_json(url)


def pull_detail(repo: str, number: int) -> dict:
    owner, name = repo.split("/", 1)
    url = f"https://api.github.com/repos/{urllib.parse.quote(owner)}/{urllib.parse.quote(name)}/pulls/{number}"
    return github_json(url)


def discover(repos: Iterable[str] = REPOS, limit_per_repo: int = 20) -> list[dict]:
    candidates: list[dict] = []
    for repo in repos:
        license_id = license_spdx(repo)
        time.sleep(1.2)
        if license_id not in ALLOWED_LICENSES:
            continue
        page = 1
        while True:
            result = search_repo(repo, page=page)
            items = result.get("items") or []
            for item in items:
                if sum(1 for row in candidates if row["repo"] == repo) >= limit_per_repo:
                    break
                number = int(item["number"])
                detail = pull_detail(repo, number)
                time.sleep(1.2)
                merged = detail.get("merged") is True
                merge_sha = detail.get("merge_commit_sha")
                base_sha = (detail.get("base") or {}).get("sha")
                if not merged or not merge_sha or not base_sha:
                    continue
                candidates.append(
                    {
                        "repo": repo,
                        "license": license_id,
                        "pr": number,
                        "title": str(item.get("title") or ""),
                        "url": str(item.get("html_url") or ""),
                        "created_at": str(item.get("created_at") or ""),
                        "closed_at": str(item.get("closed_at") or ""),
                        "base_sha": base_sha,
                        "merge_sha": merge_sha,
                        "changed_files": int(detail.get("changed_files") or 0),
                    }
                )
            if len(items) < 100:
                break
            page += 1
    unique = {f'{row["repo"]}#{row["pr"]}': row for row in candidates}
    return list(unique.values())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=str(OUT))
    parser.add_argument("--summary", default=str(SUMMARY))
    parser.add_argument("--limit-per-repo", type=int, default=20)
    args = parser.parse_args(argv)
    start_script("stage5_discover")

    rows = discover(limit_per_repo=args.limit_per_repo)
    out = Path(args.out)
    summary = Path(args.summary)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )
    payload = {
        "candidate_count": len(rows),
        "repo_counts": {
            repo: sum(1 for row in rows if row["repo"] == repo)
            for repo in sorted({row["repo"] for row in rows})
        },
    }
    summary.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(payload, sort_keys=True))
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
