"""Phase 9 review export and Cohen's kappa."""
import csv
import json
import math

import pytest

from src.review import (VERDICTS, check_sheets, cohen_kappa, export, kappa_report, quotas, read_sheet,
                        select_stratified, unique_items)


def cand(program, cond, code, model="m", idx=0, variant="original"):
    return {"model": model, "program": program, "variant": variant, "condition": cond, "sample_idx": idx,
            "task_id": f"{program}|{variant}|{cond}", "code": code, "norm": code,
            "buggy_code": "b", "reference_code": "r"}


def test_kappa_known_values_and_sklearn():
    from sklearn.metrics import cohen_kappa_score
    a = ["correct", "correct", "wrong", "wrong", "unclear", "correct", "wrong", "correct"]
    b = ["correct", "wrong", "wrong", "wrong", "correct", "correct", "unclear", "correct"]
    assert math.isclose(cohen_kappa(a, b), cohen_kappa_score(a, b), abs_tol=1e-12)
    assert cohen_kappa(a, a) == 1.0
    # p_o = 0.5, p_e = 0.5 -> 0
    assert cohen_kappa(["correct", "wrong"], ["correct", "correct"]) == 0.0
    assert math.isnan(cohen_kappa(["wrong"] * 3, ["wrong"] * 3))


def test_dedupe_by_normalised_code_keeps_all_occurrences():
    cs = [cand("p", "C0", "x = 1", idx=0), cand("p", "C3", "x = 1", model="m2", idx=4),
          cand("p", "C1", "x = 2"), cand("q", "C1", "x = 1")]
    items = unique_items(cs)
    assert len(items) == 3
    shared = [it for it in items if it["program"] == "p" and it["norm"] == "x = 1"][0]
    assert shared["conditions"] == ["C0", "C3"] and len(shared["occurrences"]) == 2
    assert unique_items(cs) == items  # deterministic


def test_stratified_selection_quota_and_refill():
    assert quotas(60) == {"C0": 15, "C1": 15, "C2": 15, "C3": 15}
    assert quotas(6) == {"C0": 2, "C1": 2, "C2": 1, "C3": 1}
    cs = [cand(f"p{i}", "C0", f"a{i}") for i in range(10)] + [cand("q", "C3", "b")]
    sel, rep = select_stratified(unique_items(cs), 8)
    assert rep["selected"] == 8 and len({it["order"] for it in sel}) == 8
    assert rep["selected_per_condition"]["C3"] == 1          # all C3 items taken
    assert rep["shortfall_before_refill"] == {"C1": 2, "C2": 2, "C3": 1}
    sel_all, rep_all = select_stratified(unique_items(cs), 60)
    assert rep_all["selected"] == 11                          # fewer items than the maximum


def _write_fixture(tmp_path):
    tasks, raw, metrics = [], [], []
    for p in ("aa", "bb"):
        for c in ("C0", "C1", "C2", "C3"):
            tid = f"{p}|original|{c}"
            tasks.append({"task_id": tid, "program": p, "variant": "original", "condition": c,
                          "buggy_code": "def f(x):\n    return x - 1", "reference_code": "def f(x):\n    return x + 1"})
            for s in range(2):
                code = "def f(x):\n    return 1 + x" if s == 0 else f"def f(x):\n    '''doc'''\n    return x + 1  # {c}"
                raw.append({"task_id": tid, "model": "m", "sample_idx": s, "n": 2, "attempt": 0, "code": code})
                metrics.append({"model": "m", "program": p, "variant": "original", "condition": c,
                                "sample_idx": s, "needs_review": "True" if s == 0 else "False"})
    (tmp_path / "tasks.jsonl").write_text("".join(json.dumps(t) + "\n" for t in tasks), encoding="utf-8")
    (tmp_path / "raw.jsonl").write_text("".join(json.dumps(r) + "\n" for r in raw), encoding="utf-8")
    with open(tmp_path / "metrics.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(metrics[0]))
        w.writeheader()
        w.writerows(metrics)


def test_export_blinded_identical_empty_and_kappa(tmp_path):
    _write_fixture(tmp_path)
    out = tmp_path / "review"
    rep = export(tmp_path / "metrics.csv", tmp_path / "raw.jsonl", tmp_path / "tasks.jsonl", out, max_items=60)
    assert rep["needs_review_samples"] == 8 and rep["unique_items"] == 2   # 4 conditions share one patch each
    a, b = (out / "review_sheet_A.csv").read_bytes(), (out / "review_sheet_B.csv").read_bytes()
    assert a == b
    text = a.decode("utf-8-sig")
    for word in ("C0", "C1", "C2", "C3", "condition", "model", "evidence"):
        assert word not in text
    rows = read_sheet(out / "review_sheet_A.csv")
    assert len(rows) == 2 and all(r["verdict"] == "" and r["notes"] == "" for r in rows)
    with pytest.raises(SystemExit, match="empty or invalid verdict"):
        kappa_report(out / "review_sheet_A.csv", out / "review_sheet_B.csv", out / "review_key.csv")
    # re-export without changes is allowed; a filled sheet is never overwritten silently
    export(tmp_path / "metrics.csv", tmp_path / "raw.jsonl", tmp_path / "tasks.jsonl", out, max_items=60)
    for name, verdicts in (("review_sheet_A.csv", ["correct", "wrong"]), ("review_sheet_B.csv", ["correct", "correct"])):
        for r, v in zip(rows, verdicts):
            r["verdict"] = v
        with open(out / name, "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]), delimiter=";")   # Excel-style semicolons
            w.writeheader()
            w.writerows(rows)
    with pytest.raises(SystemExit, match="exists and differs"):
        export(tmp_path / "metrics.csv", tmp_path / "raw.jsonl", tmp_path / "tasks.jsonl", out, max_items=60)
    rep = kappa_report(out / "review_sheet_A.csv", out / "review_sheet_B.csv", out / "review_key.csv")
    assert rep["items"] == 2 and rep["raw_agreement"] == 0.5 and rep["cohen_kappa"] == 0.0
    assert sum(rep["agreed_verdict_occurrences_by_model_condition"][f"m|{c}"]["correct"] for c in
               ("C0", "C1", "C2", "C3")) == 4


def test_check_sheets_mismatched_items():
    a = [{"review_id": "R01", "program": "p", "variant": "original", "verdict": "correct"}]
    b = [{"review_id": "R02", "program": "p", "variant": "original", "verdict": "Correct "}]
    with pytest.raises(SystemExit, match="different items"):
        check_sheets(a, b)
    b[0]["review_id"] = "R01"
    assert check_sheets(a, b)[1:] == (["correct"], ["correct"])
    assert set(VERDICTS) == {"correct", "wrong", "unclear"}
