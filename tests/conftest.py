"""Make ``import src.*`` work when pytest is run from the project root."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pathlib import Path as _Path

import pytest


CONFTEST = '''import pytest


def pytest_addoption(parser):
    parser.addoption("--correct", action="store_true", help="run tests on the correct version")
    parser.addoption("--runslow", action="store_true", help="run slow tests")


def pytest_configure(config):
    pytest.use_correct = config.getoption("--correct")
    pytest.run_slow = config.getoption("--runslow")
'''

TEST_TOY = '''import pytest
if pytest.use_correct:
    from correct_python_programs.toy import toy
else:
    from python_programs.toy import toy


def test_one():
    assert toy(2) == 4


def test_two():
    assert toy(3) == 6
'''


@pytest.fixture(scope="module")
def fake_quixbugs(tmp_path_factory) -> _Path:
    root = tmp_path_factory.mktemp("qb")
    (root / "conftest.py").write_text(CONFTEST, encoding="utf-8")
    (root / "python_testcases").mkdir()
    (root / "python_testcases" / "test_toy.py").write_text(TEST_TOY, encoding="utf-8")
    (root / "python_testcases" / "node.py").write_text("class Node: pass\n", encoding="utf-8")
    (root / "json_testcases").mkdir()
    (root / "python_programs").mkdir()
    (root / "python_programs" / "node.py").write_text("class Node: pass\n", encoding="utf-8")
    return root


