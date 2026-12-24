"""Phase 5: code extraction (5.6), seeds, resume and backend guard of generate.py.

The FakeBackend below exists only for these tests: it never writes to outputs/ and its text is
not a result. Real generation runs on Kaggle with vLLM or transformers.
"""
from __future__ import annotations

import argparse
import json

import pytest

from src.common import load_config, read_jsonl, stable_seed
from src.generate import guard_backend, load_complete_sets, run, select_tasks
from src.prompts import extract_code, parse_ok

FENCE = "```"


def test_extract_last_python_block():
    raw = f"text\n{FENCE}python\nx = 1\n{FENCE}\nmore\n{FENCE}python\ny = 2\n{FENCE}\n"
    assert extract_code(raw) == "y = 2\n"
    assert parse_ok(extract_code(raw))


def test_extract_without_block_uses_whole_text():
    assert extract_code("def f():\n    return 1\n") == "def f():\n    return 1\n"
    assert extract_code(f"{FENCE}\nz = 3\n{FENCE}") == f"{FENCE}\nz = 3\n{FENCE}"  # not ```python


def test_unclosed_block_is_not_a_block():
    raw = f"{FENCE}python\ndef f(:\n"  # cut off by max_new_tokens
    assert extract_code(raw) == raw
    assert not parse_ok(extract_code(raw))


class FakeBackend:
    """Deterministic stand-in for vLLM in unit tests only."""

    def __init__(self, fail_after: int | None = None) -> None:
        self.calls = 0
        self.fail_after = fail_after

    def prompt_text(self, user: str) -> str:
        return "<chat>" + user

    def generate(self, prompts, seeds, n, s):
        self.calls += 1
        if self.fail_after is not None and self.calls > self.fail_after:
            raise KeyboardInterrupt("simulated session timeout")
        return [[(f"{FENCE}python\nseed = {seed}\nidx = {i}\n{FENCE}", "stop", 7) for i in range(n)]
                for seed in seeds]


def _tasks(tmp_path):
    rows = [{"task_id": f"{p}|original|{c}", "program": p, "variant": "original", "condition": c,
             "user_prompt": f"fix {p} {c}"} for p in ("a", "b", "c", "d") for c in ("C0", "C1")]
    path = tmp_path / "tasks.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return path


def _args(tmp_path, **kw):
    base = dict(model="qwen1_5b", backend="vllm", limit=None, n=2, conditions=None, variants=None,
                tasks=str(_tasks(tmp_path)), out=str(tmp_path / "raw.jsonl"), batch_tasks=2, tp=1,
                max_model_len=4096, skip_revision_check=True)
    base.update(kw)
    return argparse.Namespace(**base)


def test_select_tasks_limit_and_filters(tmp_path):
    tasks = read_jsonl(_tasks(tmp_path))
    sel = select_tasks(tasks, 3, ["C0"], ["original"])
    assert [t["task_id"] for t in sel] == ["a|original|C0", "b|original|C0", "c|original|C0"]


def test_run_rows_seeds_and_resume_after_crash(tmp_path):
    cfg = load_config()
    args = _args(tmp_path)
    with pytest.raises(KeyboardInterrupt):
        run(cfg, args, backend=FakeBackend(fail_after=2), gen_log=tmp_path / "log.jsonl")
    # 2 chunks of 2 tasks were written before the "timeout"; leave a torn last line too.
    with open(args.out, "a", encoding="utf-8") as fh:
        fh.write('{"task_id": "c|original|C0", "model": "qwen1_5b", "sam')
    done = load_complete_sets(args.out, "qwen1_5b")
    assert len(done) == 4
    fake = FakeBackend()
    run(cfg, args, backend=fake, gen_log=tmp_path / "log.jsonl")
    done = load_complete_sets(args.out, "qwen1_5b")
    assert len(done) == 8 and fake.calls == 2  # only the 4 missing tasks were generated
    row = done["a|original|C1"][1]
    seed = stable_seed(cfg["sampling"]["base_seed"], "a|original|C1", "qwen1_5b")
    assert row["seed"] == seed and row["sample_idx"] == 1 and row["parse_ok"]
    assert row["code"] == f"seed = {seed}\nidx = 1\n"
    assert set(row) >= {"task_id", "model", "backend", "revision", "sample_idx", "seed", "raw_text",
                        "code", "parse_ok", "finish_reason"}
    # Nothing left to do: a third run makes no generate call.
    fake2 = FakeBackend()
    run(cfg, args, backend=fake2, gen_log=tmp_path / "log.jsonl")
    assert fake2.calls == 0


def test_incomplete_set_is_regenerated_whole(tmp_path):
    out = tmp_path / "raw.jsonl"
    base = {"task_id": "a|original|C0", "model": "m", "backend": "vllm", "revision": "r", "n": 3, "attempt": 0}
    out.write_text("".join(json.dumps({**base, "sample_idx": i}) + "\n" for i in (0, 1)), encoding="utf-8")
    assert load_complete_sets(out, "m") == {}
    with out.open("a", encoding="utf-8") as fh:
        for i in range(3):
            fh.write(json.dumps({**base, "attempt": 1, "sample_idx": i}) + "\n")
    sets = load_complete_sets(out, "m")
    assert [r["attempt"] for r in sets["a|original|C0"]] == [1, 1, 1]


def test_second_backend_refused(tmp_path):
    out = tmp_path / "raw.jsonl"
    out.write_text(json.dumps({"task_id": "x", "model": "m", "backend": "vllm", "revision": "r1"}) + "\n",
                   encoding="utf-8")
    guard_backend(out, "m", "vllm", "r1")
    guard_backend(out, "other_model", "hf", "r9")
    with pytest.raises(SystemExit):
        guard_backend(out, "m", "hf", "r1")
    with pytest.raises(SystemExit):
        guard_backend(out, "m", "vllm", "r2")
