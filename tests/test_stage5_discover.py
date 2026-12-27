from src.stage5_discover import ALLOWED_LICENSES


def test_stage5_license_allowlist():
    assert "mit" in ALLOWED_LICENSES
    assert "apache-2.0" in ALLOWED_LICENSES
    assert "bsd-3-clause" in ALLOWED_LICENSES
