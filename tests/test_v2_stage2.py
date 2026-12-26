"""Stage 2 of the second study: worked-example rule, release list, report helpers and the wide review
export, on SYNTHETIC data. Nothing here is a result."""
from __future__ import annotations

import csv
import json
import zipfile
from pathlib import Path

import pytest

from src import release
from src.report_v2 import size_cat
from src.worked_example import choose


def test_worked_example_takes_program_closest_to_median_ties_by_name():
    prog, med = choose({"a": 0.0, "b": 10.0, "c": 20.0, "d": 30.0})   # median 15: b and c tie at 5
    assert med == 15.0 and prog == "b"
    assert choose({"x": -5.0, "y": 1.0, "z": 50.0}) == ("y", 1.0)


def test_size_categories():
    assert size_cat({"edit_label": "unchanged", "edit_size": ""}) == "unchanged"
    assert size_cat({"edit_label": "invalid", "edit_size": ""}) == "outside / invalid"
    assert size_cat({"edit_label": "outside", "edit_size": "0"}) == "outside / invalid"
    assert size_cat({"edit_label": "narrow", "edit_size": "1"}) == "1 statement"
    assert size_cat({"edit_label": "wide", "edit_size": "3"}) == "2-3"
    assert size_cat({"edit_label": "wide", "edit_size": "4"}) == "4+"


def _tiny_root(tmp_path: Path) -> Path:
    for name, text in {"src/a.py": "x = 1\n", "LICENSE": "MIT\n", "data/n.txt": "words\n",
                       "tests/test_a.py": "def test(): pass\n", "outputs/v2/review_key_wide.csv": "id\n"}.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text, encoding="utf-8")
    return tmp_path


def test_release_list_is_explicit_and_deterministic(tmp_path, monkeypatch):
    root = _tiny_root(tmp_path)
    monkeypatch.setattr(release, "RELEASE", (("code", ("src/*.py",)), ("data", ("data/n.txt",)), ("licence", ("LICENSE",))))
    files = release.release_files(root)
    assert [f for _, f in files] == ["LICENSE", "data/n.txt", "src/a.py"]      # no tests/, no review key
    a, b = root / "r1.zip", root / "r2.zip"
    release.build(a, root)
    release.build(b, root)
    assert a.read_bytes() == b.read_bytes()
    assert zipfile.ZipFile(a).namelist() == ["LICENSE", "data/n.txt", "src/a.py"]


def test_release_refuses_missing_group_empty_file_and_fixtures(tmp_path, monkeypatch):
    root = _tiny_root(tmp_path)
    monkeypatch.setattr(release, "RELEASE", (("code", ("src/*.py",)), ("nothing", ("missing/*.csv",))))
    with pytest.raises(SystemExit, match="matches no file"):
        release.release_files(root)
    (root / "src" / "empty.py").write_text("", encoding="utf-8")
    monkeypatch.setattr(release, "RELEASE", (("code", ("src/*.py",)),))
    with pytest.raises(SystemExit, match="empty file"):
        release.release_files(root)
    monkeypatch.setattr(release, "RELEASE", (("tests", ("tests/*.py",)),))
    with pytest.raises(SystemExit, match="forbidden"):
        release.release_files(root)


def test_wide_review_export_is_blinded_and_buggy_targets_only(tmp_path):
    from src.review import export_wide
    buggy = "def f(a):\n    return a - 1\n"
    ref = "def f(a):\n    return a + 1\n"
    wide = "def f(a):\n    b = a\n    c = b + 1\n    d = c\n    return d\n"
    tasks, raw, metrics = [], [], []
    for cell, state in (("S_WIDE", "buggy"), ("B_C0", "buggy"), ("A_C0_correct", "correct")):
        cond = cell.replace("_correct", "")
        tid = f"f|original|{cond}|{state}"
        tasks.append({"task_id": tid, "shown_code": buggy if state == "buggy" else ref, "reference_code": ref})
        raw += [{"task_id": tid, "model": "m", "attempt": 0, "sample_idx": i, "n": 2, "code": wide} for i in range(2)]
        metrics += [{"model": "m", "task_id": tid, "program": "f", "variant": "original", "cell": cell,
                     "target_state": state, "sample_idx": i, "pass": "True", "edit_label": "wide"} for i in range(2)]
    paths = {k: tmp_path / f"{k}" for k in ("tasks.jsonl", "raw.jsonl", "metrics.csv")}
    for k, rows in (("tasks.jsonl", tasks), ("raw.jsonl", raw)):
        paths[k].write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    with open(paths["metrics.csv"], "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(metrics[0]))
        w.writeheader()
        w.writerows(metrics)
    rep = export_wide(paths["metrics.csv"], paths["raw.jsonl"], paths["tasks.jsonl"], tmp_path / "out", 60)
    assert rep["wide_passing_samples"] == 4                  # the correct-target samples are left out
    assert rep["unique_items"] == 1 and rep["occurrences_covered"] == 4
    sheet = (tmp_path / "out" / "review_sheet_wide_A.csv").read_text(encoding="utf-8-sig")
    assert sheet == (tmp_path / "out" / "review_sheet_wide_B.csv").read_text(encoding="utf-8-sig")
    header = sheet.splitlines()[0]
    assert "condition" not in header and "model" not in header and "S_WIDE" not in sheet
    key = (tmp_path / "out" / "review_key_wide.csv").read_text(encoding="utf-8")
    assert "S_WIDE" in key and "B_C0" in key and "A_C0_correct" not in key
