"""Release archive of the second study (master prompt section 7, "Released archive was empty or held
test fixtures").

  python -m src.release build     write outputs/v2/release/esapr_v2_release.zip from the explicit list
  python -m src.release verify    unpack it in a clean temp folder, rebuild every v2 table there, compare
  python -m src.release           build, then verify

The archive holds exactly the files named in ``RELEASE`` (groups: code, configuration, protocol and
documents, prompts, all patches, all test and oracle results, tables and reports, licence). Every
group must match at least one file and every file but a package ``__init__.py`` must be non-empty, or the build stops. Nothing
under ``tests/`` and no review key is ever included. Entries are written in sorted order with a fixed
timestamp, so the same files give the same archive bytes.

Verify: unpack into a fresh temporary folder, run ``metrics_v2`` (main and seed 43), ``analyze_v2 run``,
``report_v2 --out`` and ``worked_example --out`` THERE (``sys.executable``, working directory = the
unpacked folder), and compare every rebuilt file byte for byte with the archived one. The result goes to
outputs/v2/release/verify.json (archive md5, file count, each comparison); ``src.audit`` reads it.
"""
from __future__ import annotations

import argparse
import fnmatch
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from src.common import ROOT, start_script, write_json

V2 = "outputs/v2"
RELEASE_DIR = ROOT / V2 / "release"
ARCHIVE = RELEASE_DIR / "esapr_v2_release.zip"
VERIFY_JSON = RELEASE_DIR / "verify.json"
FIXED_TIME = (2026, 1, 1, 0, 0, 0)

# (group, patterns relative to the project root). Patterns use fnmatch on posix paths.
RELEASE: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("code", ("src/*.py",)),
    ("configuration", ("config.yaml", "requirements.txt", "requirements-gpu.txt", "requirements-lock.txt",
                       "requirements-lock-kaggle-gpu.txt", f"{V2}/pip_freeze_kaggle_v2.txt")),
    ("protocol and documents", ("PROTOCOL.md", "PROTOCOL_V2.md", "ASSUMPTIONS.md", "RELATED_WORK.md",
                                "REVIEWER_MATRIX.md", "README.md", "KAGGLE_V2.md", "MANIFEST.sha256")),
    ("data", ("data/neutral_text.txt", "data/fixtypes.csv", "data/fixtypes_override.csv")),
    ("prompts", (f"{V2}/tasks_v2.jsonl", f"{V2}/stage1_prompts.md", "outputs/tasks.jsonl")),
    ("donors", (f"{V2}/donors.csv", f"{V2}/donor_validity.csv", f"{V2}/donor_runs.jsonl",
                f"{V2}/correct_target_runs.jsonl")),
    ("all patches", (f"{V2}/raw_outputs_v2.jsonl", f"{V2}/raw_outputs_v2_seed43.jsonl",
                     f"{V2}/smoke_raw_outputs_v2.jsonl", f"{V2}/generation_log_v2.jsonl")),
    ("all test results", (f"{V2}/test_results_v2.jsonl", f"{V2}/test_results_v2_seed43.jsonl")),
    ("all oracle results", (f"{V2}/oracle_v2.jsonl", f"{V2}/oracle/inputs/*.json", f"{V2}/oracle/validation.csv",
                            f"{V2}/oracle/domains.csv", f"{V2}/oracle/DOMAINS.md")),
    ("tables and reports", (f"{V2}/metrics_v2.csv", f"{V2}/metrics_v2_seed43.csv", f"{V2}/analysis/*.csv",
                            f"{V2}/analysis/decision.json", f"{V2}/figures/*.png", f"{V2}/RESULT_REPORT.md",
                            f"{V2}/WORKED_EXAMPLE.md", f"{V2}/simulation.csv")),
    ("manual review sheets (blank)", (f"{V2}/review/review_sheet_wide_A.csv", f"{V2}/review/review_sheet_wide_B.csv",
                                      f"{V2}/review/review_items_wide.md")),
    ("licence", ("LICENSE",)),
)
FORBIDDEN = ("tests/*", "*review_key*", "*.pyc", "data/tokenizers/*", "data/quixbugs/*")

# Rebuilt in the clean folder: (command args after ``-m``, {archived path: rebuilt path}).
OUT = "_rebuilt"
REBUILD: Tuple[Tuple[Tuple[str, ...], Dict[str, str]], ...] = (
    (("src.metrics_v2", "--out", f"{OUT}/metrics_v2.csv"), {f"{V2}/metrics_v2.csv": f"{OUT}/metrics_v2.csv"}),
    (("src.metrics_v2", "--raw", f"{V2}/raw_outputs_v2_seed43.jsonl", "--results", f"{V2}/test_results_v2_seed43.jsonl",
      "--out", f"{OUT}/metrics_v2_seed43.csv"), {f"{V2}/metrics_v2_seed43.csv": f"{OUT}/metrics_v2_seed43.csv"}),
    (("src.analyze_v2", "run", "--metrics", f"{OUT}/metrics_v2.csv", "--replication", f"{OUT}/metrics_v2_seed43.csv",
      "--out", f"{OUT}/analysis"), {}),       # compared per file below
    (("src.report_v2", "--analysis", f"{OUT}/analysis", "--metrics", f"{OUT}/metrics_v2.csv",
      "--out", f"{OUT}/RESULT_REPORT.md", "--no-figures"), {f"{V2}/RESULT_REPORT.md": f"{OUT}/RESULT_REPORT.md"}),
    (("src.worked_example", "--metrics", f"{OUT}/metrics_v2.csv", "--out", f"{OUT}/WORKED_EXAMPLE.md"),
     {f"{V2}/WORKED_EXAMPLE.md": f"{OUT}/WORKED_EXAMPLE.md"}),
)


def release_files(root: Path = ROOT) -> List[Tuple[str, str]]:
    """(group, posix path) of every file in the release, sorted by path. Stops if a group matches
    nothing, a file is empty, or a file matches ``FORBIDDEN``."""
    every = sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()
                   and ".git" not in p.relative_to(root).parts and ".venv" not in p.relative_to(root).parts)
    out: Dict[str, str] = {}
    for group, patterns in RELEASE:
        hits = [f for f in every if any(fnmatch.fnmatch(f, pat) for pat in patterns)]
        if not hits:
            raise SystemExit(f"release group {group!r} matches no file: {patterns}")
        for f in hits:
            out.setdefault(f, group)
    for f in out:
        if any(fnmatch.fnmatch(f, pat) for pat in FORBIDDEN):
            raise SystemExit(f"forbidden file in the release list: {f}")
        if (root / f).stat().st_size == 0 and not f.endswith("__init__.py"):
            raise SystemExit(f"empty file in the release list: {f}")
    return sorted(((g, f) for f, g in out.items()), key=lambda x: x[1])


def build(archive: Path = ARCHIVE, root: Path = ROOT) -> Dict[str, Any]:
    """Write the archive (sorted entries, fixed timestamps, deflate). Returns a summary."""
    files = release_files(root)
    archive.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for _, f in files:
            info = zipfile.ZipInfo(f, date_time=FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, (root / f).read_bytes())
    groups: Dict[str, int] = {}
    for g, _ in files:
        groups[g] = groups.get(g, 0) + 1
    return {"archive": archive.relative_to(root).as_posix(), "files": len(files), "per_group": groups,
            "md5": _md5_file(archive), "bytes": archive.stat().st_size}


def _md5_file(path: Path) -> str:
    import hashlib
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _child_env() -> Dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k.upper() in ("PATH", "SYSTEMROOT", "TEMP", "TMP", "HOME",
                                                                 "USERPROFILE", "LANG", "PYTHONUTF8")}
    env["PYTHONHASHSEED"] = "0"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def verify(archive: Path = ARCHIVE, root: Path = ROOT) -> Dict[str, Any]:
    """Unpack in a clean folder, rebuild every v2 table there, compare byte for byte (module docstring)."""
    if not archive.exists():
        raise SystemExit(f"{archive} not found: run `python -m src.release build` first")
    result: Dict[str, Any] = {"archive": archive.relative_to(root).as_posix(), "md5": _md5_file(archive)}
    with tempfile.TemporaryDirectory(prefix="esapr_release_") as tmp:
        work = Path(tmp)
        with zipfile.ZipFile(archive) as z:
            names = z.namelist()
            bad = [n for n in names if any(fnmatch.fnmatch(n, pat) for pat in FORBIDDEN)]
            z.extractall(work)
        result["files"] = len(names)
        result["forbidden_files"] = bad
        result["empty_files"] = [n for n in names if (work / n).stat().st_size == 0 and not n.endswith("__init__.py")]
        steps, compared = [], []
        for args, pairs in REBUILD:
            proc = subprocess.run([sys.executable, "-m", *args], cwd=work, env=_child_env(),
                                  capture_output=True, text=True, encoding="utf-8", errors="replace")
            steps.append({"command": " ".join(("python", "-m") + args), "returncode": proc.returncode,
                          "stderr_tail": proc.stderr[-800:] if proc.returncode else ""})
            if proc.returncode:
                break
            if args[0] == "src.analyze_v2":
                pairs = {f"{V2}/analysis/{p.name}": f"{OUT}/analysis/{p.name}"
                         for p in sorted((work / OUT / "analysis").iterdir())}
            for archived, rebuilt in pairs.items():
                a, b = work / archived, work / rebuilt
                compared.append({"archived": archived, "exists_in_archive": a.exists(),
                                 "identical": a.exists() and b.exists() and a.read_bytes() == b.read_bytes()})
        result["steps"] = steps
        result["compared"] = compared
    result["ok"] = (not result["forbidden_files"] and not result["empty_files"]
                    and all(s["returncode"] == 0 for s in result["steps"]) and len(result["steps"]) == len(REBUILD)
                    and bool(compared) and all(c["identical"] for c in compared))
    write_json(VERIFY_JSON if root == ROOT else root / V2 / "release" / "verify.json", result)
    return result


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", nargs="?", choices=["build", "verify", "all"], default="all")
    args = ap.parse_args(argv)
    start_script("release")
    if args.step in ("build", "all"):
        s = build()
        print(f"built {s['archive']}: {s['files']} files, {s['bytes']} bytes, md5 {s['md5']}")
        for g, n in s["per_group"].items():
            print(f"  {g:32s} {n:4d}")
    if args.step in ("verify", "all"):
        r = verify()
        for s in r["steps"]:
            print(f"  rc={s['returncode']} {s['command']}" + (f"\n{s['stderr_tail']}" if s["returncode"] else ""))
        same = sum(c["identical"] for c in r["compared"])
        print(f"verify: {same}/{len(r['compared'])} rebuilt files identical; forbidden {len(r['forbidden_files'])}; "
              f"empty {len(r['empty_files'])}; ok={r['ok']}")
        return 0 if r["ok"] else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
