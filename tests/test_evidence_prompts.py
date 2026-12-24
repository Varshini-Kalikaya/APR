"""Phase 4: evidence selection (5.4) and prompt construction (5.5)."""
from __future__ import annotations

import pytest

from src.evidence import choose_evidence, ranking
from src.prompts import SYSTEM_MESSAGE, chat_messages, user_prompt

import numpy as np

POOL = {
    "a": ("def a(x):\n    return x + 1", "operator"),
    "b": ("def b(x):\n    return x + 2", "operator"),
    "c": ("def c(x):\n    return x + 3", "constant"),
    "d": ("def d(ys):\n    for y in ys:\n        print(y)", "constant"),
}


def _choose(seed=42):
    names = sorted(POOL)
    return choose_evidence(names, [POOL[n][0] for n in names], {n: POOL[n][1] for n in names}, seed)


def test_leave_one_out_and_types():
    ev, unavailable = _choose()
    assert unavailable == []
    for t, conds in ev.items():
        assert all(e.program != t for e in conds.values())
        assert conds["C1"].fixtype == POOL[t][1]
        assert conds["C3"].fixtype != POOL[t][1]
        assert conds["C1"].program != conds["C3"].program
        assert conds["C1"].is_top1 != conds["C3"].is_top1


def test_c2_is_seeded_and_deterministic():
    ev1, _ = _choose(42)
    ev2, _ = _choose(42)
    assert {t: c["C2"].program for t, c in ev1.items()} == {t: c["C2"].program for t, c in ev2.items()}


def test_ties_broken_by_name():
    sims = np.array([[1.0, 0.5, 0.5], [0.5, 1.0, 0.2], [0.5, 0.2, 1.0]])
    assert [n for n, _ in ranking("x", ["x", "zeta", "alpha"], sims)] == ["alpha", "zeta"]


def test_unavailable_when_no_same_type():
    names = ["a", "b", "c"]
    ev, unavailable = choose_evidence(names, [POOL[n][0] for n in names],
                                      {"a": "operator", "b": "constant", "c": "constant"}, 42)
    assert unavailable == ["a"] and "a" not in ev


def test_prompt_c0_and_c1_differ_only_in_evidence_block():
    p0 = user_prompt("BUGGY", "E   assert 1 == 2")
    p1 = user_prompt("BUGGY", "E   assert 1 == 2", "EVB", "EVF")
    block = ("Here is an example of a bug fix from another program:\n"
             "--- buggy ---\nEVB\n--- fixed ---\nEVF\n")
    assert p1 == p0.replace("Program to fix:\n", block + "Program to fix:\n", 1)
    assert p0 == ("You are fixing a bug in a Python program.\nProgram to fix:\nBUGGY\n\n"
                  "Failing test summary:\nE   assert 1 == 2\n\n"
                  "Return the complete corrected program in a single ```python block. No explanation.")
    for p in (p0, p1):
        assert "[ONLY" not in p and "[END ONLY]" not in p


def test_prompt_needs_both_evidence_fields():
    with pytest.raises(ValueError):
        user_prompt("B", "S", "EVB", None)


def test_chat_messages():
    msgs = chat_messages("hi")
    assert msgs == [{"role": "system", "content": SYSTEM_MESSAGE}, {"role": "user", "content": "hi"}]
    assert SYSTEM_MESSAGE == "You are a helpful coding assistant."
