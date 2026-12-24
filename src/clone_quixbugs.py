"""Clone QuixBugs into ``data/quixbugs`` and check out the pinned commit (section 3).

Usage: python -m src.clone_quixbugs
Idempotent: if the clone exists it only verifies (and if needed checks out) the pinned commit.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from src.common import quixbugs_dir, start_script


def _git(args: list, cwd: Path | None = None) -> str:
    """Run git and return stripped stdout; raise with git's stderr on failure."""
    res = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    if res.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed:\n{res.stderr}")
    return res.stdout.strip()


def clone_pinned(url: str, commit: str, dest: Path) -> str:
    """Ensure ``dest`` is a clone of ``url`` at exactly ``commit``; return the HEAD hash."""
    if not (dest / ".git").exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        print(f"Cloning {url} -> {dest}")
        _git(["clone", "--quiet", url, str(dest)])
    head = _git(["rev-parse", "HEAD"], cwd=dest)
    if head != commit:
        _git(["-c", "advice.detachedHead=false", "checkout", "--quiet", commit], cwd=dest)
        head = _git(["rev-parse", "HEAD"], cwd=dest)
    if head != commit:
        raise RuntimeError(f"HEAD is {head}, expected {commit}")
    dirty = _git(["status", "--porcelain"], cwd=dest)
    if dirty:
        raise RuntimeError(f"QuixBugs clone has local changes:\n{dirty}")
    return head


def main() -> int:
    cfg = start_script("clone_quixbugs")
    q = cfg["quixbugs"]
    head = clone_pinned(q["url"], q["commit"], quixbugs_dir(cfg))
    print(f"QuixBugs at {quixbugs_dir(cfg)}, HEAD {head} (pinned, clean)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
