"""Phase 6: alpha-normalised AST equality (5.8) and the resumable, cached test-results CLI.

Uses a tiny fake QuixBugs tree so it stays fast; the real-benchmark check is
``python -m src.run_tests selfcheck``.
"""
from __future__ import annotations

import json

from src.common import read_jsonl
from src.rename import alpha_normalize, ast_equal
from src.run_tests import run_results
from src.run_tests import test_key as cache_key


def test_alpha_equal_renamed_locals_and_docstrings():
    a = "def f(xs):\n    total = 0\n    for x in xs:\n        total += x\n    return total\n"
    b = '"""doc"""\ndef f(v_1):\n    # comment\n    acc = 0\n    for e in v_1:\n        acc += e\n    return acc\n'
    assert ast_equal(a, b)


def test_alpha_not_equal_on_real_change_or_swapped_roles():
    a = "def f(a, b):\n    return a - b\n"
    assert not ast_equal(a, "def f(a, b):\n    return b - a\n")
    assert not ast_equal(a, "def f(a, b):\n    return a + b\n")
    assert not ast_equal(a, "def f(a, b)\n    return a - b\n")  # unparseable


def test_alpha_keeps_function_and_global_names():
    assert not ast_equal("def f(x):\n    return g(x)\n", "def f(x):\n    return h(x)\n")
    assert "_a0" in alpha_normalize("def f(x):\n    return x\n")


def _write(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def test_run_results_cache_resume_and_fields(fake_quixbugs, tmp_path):
    ref = "def toy(x):\n    return 2 * x\n"
    tasks = tmp_path / "tasks.jsonl"
    _write(tasks, [{"task_id": "toy|original|C0", "program": "toy", "reference_code": ref},
                   {"task_id": "toy|original|C1", "program": "toy", "reference_code": ref}])
    base = {"model": "m", "backend": "vllm", "revision": "r", "attempt": 0, "n": 3}
    raw = tmp_path / "raw.jsonl"
    same_fix = "def toy(y):\n    return 2 * y\n"          # passes, alpha-equal to ref
    _write(raw, [
        {**base, "task_id": "toy|original|C0", "sample_idx": 0, "code": same_fix},
        {**base, "task_id": "toy|original|C0", "sample_idx": 1, "code": "def toy(x):\n    return x + x\n"},
        {**base, "task_id": "toy|original|C0", "sample_idx": 2, "code": "def toy(x):\n    return x\n"},
        {**base, "task_id": "toy|original|C1", "sample_idx": 0, "code": same_fix},   # cache hit
        {**base, "task_id": "toy|original|C1", "sample_idx": 1, "code": "def toy(x:\n"},
        {**base, "task_id": "toy|original|C1", "sample_idx": 2, "code": ""},
    ])
    out = tmp_path / "results.jsonl"
    stats = run_results(raw, out, tasks, None, 3, 10.0, fake_quixbugs)
    assert stats == {"samples": 6, "unique_runs": 5}
    rows = {(r["task_id"], r["sample_idx"]): r for r in read_jsonl(out)}
    assert len(rows) == 6
    r0 = rows[("toy|original|C0", 0)]
    assert r0["status"] == "pass" and r0["passed"] and r0["ast_equal_ref"]
    assert set(r0) >= {"task_id", "model", "sample_idx", "status", "passed", "runtime_s", "ast_equal_ref"}
    r_plus = rows[("toy|original|C0", 1)]
    assert r_plus["passed"] and not r_plus["ast_equal_ref"]            # needs_review case
    assert rows[("toy|original|C0", 2)]["status"] == "fail"
    assert rows[("toy|original|C1", 0)]["cached"] and rows[("toy|original|C1", 0)]["passed"]
    assert rows[("toy|original|C1", 1)]["status"] == "syntax_error"
    assert rows[("toy|original|C1", 2)]["status"] == "no_code"
    assert rows[("toy|original|C0", 0)]["test_key"] == cache_key("toy", same_fix)
    # Resume: nothing left to do.
    assert run_results(raw, out, tasks, None, 3, 10.0, fake_quixbugs) == {"samples": 0, "unique_runs": 0}
    assert len(read_jsonl(out)) == 6
