"""Rebuild every table from the STORED outputs and compare it byte for byte with the committed files.

  python -m src.reproduce            exit 0 if every rebuilt file is identical, 1 otherwise

Nothing is generated or executed again: generations (raw_outputs.jsonl), sandbox test results and
oracle verdicts are inputs. Steps, each written into a fresh temporary folder:
  1. frozen files match MANIFEST.sha256
  2. metrics.csv and metrics_summary.json from raw_outputs.jsonl + test_results.jsonl (src.metrics)
  3. the C0 checkpoint table and every Phase 8 table and figure from metrics.csv (src.analyze)
  4. the README Results section from the tables (src.report; compared with the README text)
  5. the v2 Stage 0 edit-scope tables (src.edit_scope), when outputs/v2/stage0 exists
  6. the oracle summaries from the stored verdicts (no sandbox run), when they exist
Figures are compared too (PDFs are written without a timestamp).
"""
from __future__ import annotations

import filecmp
import sys
import tempfile
from pathlib import Path
from typing import List, Optional, Tuple

from src.common import OUTPUTS, ROOT, start_script


def _compare(pairs: List[Tuple[Path, Path]]) -> List[str]:
    """'identical' / 'DIFFERENT' / 'MISSING' line per (rebuilt, stored) pair."""
    out = []
    for new, old in pairs:
        if not old.exists() or not new.exists():
            out.append(f"MISSING    {old.relative_to(ROOT).as_posix()}")
        elif filecmp.cmp(new, old, shallow=False):
            out.append(f"identical  {old.relative_to(ROOT).as_posix()}")
        else:
            out.append(f"DIFFERENT  {old.relative_to(ROOT).as_posix()}")
    return out


def run(tmp: Path) -> List[str]:
    from src import analyze, metrics
    from src.manifest import check
    lines = [f"DIFFERENT  {p}" for p in check()] or ["identical  frozen files (MANIFEST.sha256)"]

    metrics.main(["--out", str(tmp / "metrics.csv")])
    lines += _compare([(tmp / "metrics.csv", OUTPUTS / "metrics.csv"),
                       (tmp / "metrics_summary.json", OUTPUTS / "metrics_summary.json")])

    analyze.checkpoint(OUTPUTS / "test_results.jsonl", OUTPUTS / "tasks.jsonl", tmp / "tables" / "checkpoint_c0.csv")
    analyze.run_all(tmp / "metrics.csv", tmp)
    pairs = [(tmp / "tables" / p.name, p) for p in sorted((OUTPUTS / "tables").glob("*.csv"))]
    pairs += [(tmp / "figures" / p.name, p) for p in sorted((OUTPUTS / "figures").glob("*.pdf"))]
    lines += _compare(pairs)

    from src.report import END, START, render
    section = render(tmp / "tables", OUTPUTS / "review")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    stored = readme.split(START, 1)[1].split(END, 1)[0].strip("\n") if START in readme else None
    lines.append(("identical  " if stored == section else "DIFFERENT  ") + "README.md Results section")

    stage0 = OUTPUTS / "v2" / "stage0"
    if stage0.exists():
        from src.edit_scope import stage0 as build_stage0
        build_stage0(tmp / "stage0")
        lines += _compare([(tmp / "stage0" / p.name, p) for p in sorted(stage0.glob("*.csv"))]
                          + [(tmp / "stage0" / "stage0_summary.json", stage0 / "stage0_summary.json")])

    oracle_dir = OUTPUTS / "v2" / "oracle"
    if (oracle_dir / "first_study_oracle.jsonl").exists():
        import src.oracle as oracle
        saved = oracle.ORACLE_DIR
        try:
            oracle.ORACLE_DIR = tmp / "oracle"
            labelled, summary = oracle.first_study_from_verdicts(oracle_dir / "first_study_oracle.jsonl")
        finally:
            oracle.ORACLE_DIR = saved
        lines += _compare([(tmp / "oracle" / n, oracle_dir / n)
                           for n in ("first_study_oracle_samples.csv", "first_study_oracle_summary.csv")])
    return lines


def main(argv: Optional[List[str]] = None) -> int:
    start_script("reproduce")
    with tempfile.TemporaryDirectory(prefix="esapr_reproduce_") as d:
        lines = run(Path(d))
    print("\n".join(lines))
    bad = [line for line in lines if not line.startswith("identical")]
    print(f"\n{len(lines) - len(bad)}/{len(lines)} identical" + ("" if not bad else f"; {len(bad)} NOT reproduced"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
