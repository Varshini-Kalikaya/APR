"""The 320 stored first-study prompts are rebuilt exactly from the fields in tasks.jsonl (Stage 0)."""
from src.common import OUTPUTS, read_jsonl
from src.prompts import user_prompt


def test_all_stored_prompts_rebuild_from_fields():
    rows = read_jsonl(OUTPUTS / "tasks.jsonl")
    assert len(rows) == 320
    bad = [r["task_id"] for r in rows
           if user_prompt(r["buggy_code"], r["test_summary"], r["evidence_buggy"], r["evidence_fixed"]) != r["user_prompt"]]
    assert bad == []
