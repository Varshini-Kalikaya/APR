"""The frozen first-study files match MANIFEST.sha256 (second study, section 3)."""
from src.manifest import MANIFEST, check, frozen_paths, read_manifest


def test_frozen_files_match_manifest():
    assert MANIFEST.exists(), "run python -m src.manifest build"
    assert check() == []


def test_manifest_lists_every_frozen_file():
    listed = set(read_manifest())
    assert set(frozen_paths()) == listed
    assert "outputs/tasks.jsonl" in listed and "outputs/tables/paired_comparisons.csv" in listed
    assert not any(p.endswith(("review_sheet_A.csv", "review_sheet_B.csv", "review_key.csv")) for p in listed)
