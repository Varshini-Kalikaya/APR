"""MANIFEST.sha256: checksums of the FROZEN first-study files (second study, section 3).

  python -m src.manifest build     write MANIFEST.sha256 (refuses to change an existing different one
                                   without --force)
  python -m src.manifest check     exit 1 and list every frozen file that is missing or changed

Frozen = the first study's protocol, data labels, tasks, generations, test results, metrics, tables,
figures and the review export. Not frozen: the two review sheets (people fill them in) and the local,
git-ignored review key. Files are hashed as bytes; .gitattributes keeps text files LF on every OS.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path
from typing import Dict, List, Optional

from src.common import ROOT

MANIFEST = ROOT / "MANIFEST.sha256"
FROZEN_FILES = [
    "PROTOCOL.md", "data/fixtypes.csv", "data/fixtypes_override.csv",
    "outputs/sanity_report.json", "outputs/sanity_runs.jsonl", "outputs/variants.json",
    "outputs/tasks.jsonl", "outputs/evidence.json", "outputs/raw_outputs.jsonl",
    "outputs/smoke_raw_outputs.jsonl", "outputs/generation_log.jsonl", "outputs/test_results.jsonl",
    "outputs/metrics.csv", "outputs/metrics_summary.json",
    "outputs/review/review_export.json", "outputs/review/review_items.md",
]
FROZEN_GLOBS = ["outputs/tables/*.csv", "outputs/figures/*.pdf"]


def frozen_paths(root: Path = ROOT) -> List[str]:
    """Sorted relative paths of every frozen file."""
    paths = set(FROZEN_FILES)
    for g in FROZEN_GLOBS:
        paths |= {p.relative_to(root).as_posix() for p in root.glob(g)}
    return sorted(paths)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_text(root: Path = ROOT) -> str:
    """Manifest text: '<sha256>  <path>' per line, sorted by path (sha256sum format)."""
    return "".join(f"{sha256_file(root / p)}  {p}\n" for p in frozen_paths(root))


def read_manifest(path: Path = MANIFEST) -> Dict[str, str]:
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            digest, rel = line.split("  ", 1)
            out[rel] = digest
    return out


def check(root: Path = ROOT, manifest: Path = MANIFEST) -> List[str]:
    """Problems: frozen files that are missing or whose bytes changed, and listed files that vanished."""
    problems = []
    for rel, digest in read_manifest(manifest).items():
        p = root / rel
        if not p.exists():
            problems.append(f"missing: {rel}")
        elif sha256_file(p) != digest:
            problems.append(f"changed: {rel}")
    return problems


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["build", "check"])
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)
    if args.step == "build":
        text = build_text()
        if MANIFEST.exists() and MANIFEST.read_text(encoding="utf-8") != text and not args.force:
            raise SystemExit("MANIFEST.sha256 exists and differs: a frozen file changed. Use --force only "
                             "for a documented, approved change.")
        MANIFEST.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {MANIFEST} ({len(text.splitlines())} files)")
        return 0
    problems = check()
    for p in problems:
        print(p)
    print("frozen files OK" if not problems else f"{len(problems)} frozen file(s) missing or changed")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
