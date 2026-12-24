"""Phase 0: config, stable seed, and resumable JSONL that survives a truncated last line."""
from __future__ import annotations

import hashlib
import json

import pytest

from src.common import (append_jsonl, config_hash, done_keys, load_config, read_jsonl,
                        repair_jsonl, stable_seed)


def test_config_loads_and_hash_is_stable():
    cfg = load_config()
    assert cfg["sampling"]["n"] == 10
    assert cfg["quixbugs"]["commit"] == "4257f44b0ff1181dedaedee6a447e133219fcebf"
    assert config_hash(cfg) == config_hash(json.loads(json.dumps(cfg)))
    assert len(config_hash(cfg)) == 12


def test_stable_seed_matches_definition():
    expected = (42 + int(hashlib.md5("gcd|original|C0qwen7b".encode()).hexdigest()[:8], 16)) % 2 ** 31
    assert stable_seed(42, "gcd|original|C0", "qwen7b") == expected
    assert stable_seed(42, "gcd|original|C0", "qwen7b") != stable_seed(42, "gcd|original|C0", "qwen1_5b")


def test_resume_survives_truncated_last_line(tmp_path):
    path = tmp_path / "out.jsonl"
    append_jsonl(path, [{"task_id": "a", "v": 1}, {"task_id": "b", "v": 2}])
    # Simulate a crash in the middle of writing the third record.
    with path.open("a", encoding="utf-8") as fh:
        fh.write('{"task_id": "c", "v"')
    rows = read_jsonl(path)
    assert [r["task_id"] for r in rows] == ["a", "b"]
    assert done_keys(path, lambda r: r["task_id"]) == {"a", "b"}
    # Resuming: the next append must not glue onto the broken fragment.
    append_jsonl(path, [{"task_id": "c", "v": 3}])
    rows = read_jsonl(path)
    assert [r["task_id"] for r in rows] == ["a", "b", "c"]
    assert path.read_text(encoding="utf-8").count("\n") == 3


def test_complete_last_record_without_newline_is_kept(tmp_path):
    path = tmp_path / "out.jsonl"
    path.write_text('{"task_id": "a"}\n{"task_id": "b"}', encoding="utf-8")
    assert repair_jsonl(path) == 0
    append_jsonl(path, [{"task_id": "c"}])
    assert [r["task_id"] for r in read_jsonl(path)] == ["a", "b", "c"]


def test_corrupt_middle_line_raises(tmp_path):
    path = tmp_path / "out.jsonl"
    path.write_text('{"a": 1}\n{"a": \n{"a": 3}\n', encoding="utf-8")
    with pytest.raises(ValueError):
        read_jsonl(path)


def test_missing_file_is_empty(tmp_path):
    assert read_jsonl(tmp_path / "nope.jsonl") == []
