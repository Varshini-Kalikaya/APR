from src.build_tasks_stage5 import read_candidates


def test_stage5_candidate_manifest_is_valid():
    rows = read_candidates()
    assert rows
    assert {row["repo"] for row in rows}
