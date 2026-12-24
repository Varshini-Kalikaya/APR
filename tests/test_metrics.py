"""Phase 7: metrics with hand-computed answers (5.7, 5.8, 5.9).

Worked example used throughout:
  buggy      def f(a, b): return a - b
             entities: a, b, Sub                      -> E_B = {a, b, Sub}
  patch      def f(a, b): return max(a, b) + 1
             entities: max (Name), max (callee), a, b, Add, '1'
             E_mod = keys of +(patch - buggy) = {max, Add, '1'}
  ev_buggy   def g(x): return x * 2                   -> x, Mult, '2'
  ev_fixed   def g(x): return max(x, 0) * 2           -> max, max, x, '0', Mult, '2'
             E_retr = {x, Mult, '2', max, '0'}
  G = |{max}| / 3 = 1/3 ;  H = |{Add, '1'}| / 3 = 2/3   (Add and '1' are in neither E_B nor E_retr)
Tokens (retriever analyzer: identifiers and single non-alphanumeric chars; digits are not tokens):
  added by patch    = {"(", ",", ")", "max", "+"}
  added by evidence = {"(", ",", ")", "max"}
  copy = 4 / 5 = 0.8
Fix type of buggy -> patch = call_or_argument (a call to max is added).
"""
from __future__ import annotations

import json
import math

import pytest

from src.fixtype import patch_fixtype
from src.metrics import build_rows, copy_score, entities, follow_misled, g_h

BUGGY = "def f(a, b):\n    return a - b\n"
PATCH = "def f(a, b):\n    return max(a, b) + 1\n"
EV_B = "def g(x):\n    return x * 2\n"
EV_F = "def g(x):\n    return max(x, 0) * 2\n"


def test_entities():
    assert entities(PATCH) == {"max": 2, "a": 1, "b": 1, "Add": 1, "1": 1}
    assert entities(BUGGY) == {"a": 1, "b": 1, "Sub": 1}


def test_g_and_h_hand_computed():
    g, h, empty = g_h(PATCH, BUGGY, EV_B, EV_F)
    assert g == pytest.approx(1 / 3) and h == pytest.approx(2 / 3) and empty is False


def test_g_h_emod_empty_and_no_evidence_and_unparseable():
    swapped = "def f(a, b):\n    return b - a\n"       # gcd-like: only an argument order changes
    g, h, empty = g_h(swapped, BUGGY, EV_B, EV_F)
    assert math.isnan(g) and math.isnan(h) and empty is True
    g, h, empty = g_h(PATCH, BUGGY, None, None)        # C0: no evidence
    assert math.isnan(g) and math.isnan(h) and empty is False
    g, h, empty = g_h("def f(:\n", BUGGY, EV_B, EV_F)
    assert math.isnan(g) and empty is None


def test_copy_hand_computed():
    assert copy_score(PATCH, BUGGY, EV_B, EV_F) == pytest.approx(0.8)
    assert math.isnan(copy_score(BUGGY, BUGGY, EV_B, EV_F))      # patch adds nothing
    assert math.isnan(copy_score(PATCH, BUGGY, None, None))


def test_follow_and_misled():
    pft = patch_fixtype(BUGGY, PATCH)
    assert pft == "call_or_argument"
    assert follow_misled(pft, "call_or_argument", "operator", passed=False) == (True, True)
    assert follow_misled(pft, "call_or_argument", "operator", passed=True) == (True, False)
    assert follow_misled(pft, "condition", "operator", passed=False) == (False, False)
    assert follow_misled(pft, "operator", "operator", passed=False) == (None, None)   # like C1
    assert follow_misled(pft, None, "operator", passed=False) == (None, None)         # C0


def _jsonl(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def test_counterfactual_for_c0_row(tmp_path):
    base = {"program": "p", "variant": "original", "buggy_code": BUGGY, "reference_code": BUGGY,
            "reference_fixtype": "operator", "is_top1": False, "evidence_similarity": None}
    tasks = [
        {**base, "task_id": "p|original|C0", "condition": "C0", "evidence_buggy": None,
         "evidence_fixed": None, "evidence_fixtype": None},
        # C2 evidence has the reference's own type -> follow_cf_c2 undefined
        {**base, "task_id": "p|original|C2", "condition": "C2", "evidence_buggy": EV_B,
         "evidence_fixed": EV_F, "evidence_fixtype": "operator", "evidence_similarity": 0.1},
        {**base, "task_id": "p|original|C3", "condition": "C3", "evidence_buggy": EV_B,
         "evidence_fixed": EV_F, "evidence_fixtype": "call_or_argument", "evidence_similarity": 0.4,
         "is_top1": True},
    ]
    _jsonl(tmp_path / "tasks.jsonl", tasks)
    _jsonl(tmp_path / "raw.jsonl", [{"task_id": "p|original|C0", "model": "m", "backend": "vllm",
                                     "revision": "r", "sample_idx": 0, "attempt": 0, "n": 1,
                                     "code": PATCH, "parse_ok": True}])
    _jsonl(tmp_path / "res.jsonl", [{"task_id": "p|original|C0", "model": "m", "sample_idx": 0, "attempt": 0,
                                     "status": "fail", "passed": False, "ast_equal_ref": False,
                                     "runtime_s": 1.0, "test_key": "k"}])
    (row,) = build_rows(tmp_path / "raw.jsonl", tmp_path / "res.jsonl", tmp_path / "tasks.jsonl")
    # Own evidence metrics are undefined in C0.
    assert row["follow"] is None and math.isnan(row["G"]) and math.isnan(row["copy"])
    # Counterfactual against the unseen C3 evidence (call_or_argument != reference operator).
    assert row["follow_cf_c3"] is True and row["misled_cf_c3"] is True
    assert row["G_cf_c3"] == pytest.approx(1 / 3) and row["H_cf_c3"] == pytest.approx(2 / 3)
    assert row["copy_cf_c3"] == pytest.approx(0.8)
    # Against C2 evidence of the reference's own type, follow is undefined, G still defined.
    assert row["follow_cf_c2"] is None and row["misled_cf_c2"] is None
    assert row["G_cf_c2"] == pytest.approx(1 / 3)
    assert row["patch_fixtype"] == "call_or_argument" and row["needs_review"] is False
