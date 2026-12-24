"""README Results section: generated from the committed tables, every claim checked."""
from pathlib import Path

import pytest

from src.common import OUTPUTS
from src.report import END, START, ClaimError, claim, render, update_readme


def test_render_from_tables_has_no_nan_and_is_deterministic():
    text = render(OUTPUTS / "tables", OUTPUTS / "review")
    assert "nan" not in text.lower()
    assert "| 1.5B, original |" in text and "Bottom line" in text
    assert render(OUTPUTS / "tables", OUTPUTS / "review") == text


def test_claim_raises_and_markers_replaced(tmp_path: Path):
    with pytest.raises(ClaimError):
        claim(False, "x")
    readme = tmp_path / "README.md"
    readme.write_text(f"head\n{START}\nold\n{END}\ntail\n", encoding="utf-8")
    update_readme(readme, "new")
    update_readme(readme, "new")
    assert readme.read_text(encoding="utf-8") == f"head\n{START}\nnew\n{END}\ntail\n"
