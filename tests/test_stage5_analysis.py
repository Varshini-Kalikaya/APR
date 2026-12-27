from src.analyze_stage5 import analyze


def test_stage5_analysis_pending_without_raw(tmp_path):
    result = analyze(tasks_path=tmp_path / "missing_tasks.jsonl", raw_path=tmp_path / "missing_raw.jsonl")
    assert result["status"] == "pending"
