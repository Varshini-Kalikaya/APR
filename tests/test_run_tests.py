"""Phase 1: sandbox runner statuses, secret stripping, tree kill, and the 5.5 test summary.

Uses a tiny fake QuixBugs tree (same layout and conftest as the real one) so the tests are fast.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from src.run_tests import classify, make_test_summary, run_program_tests, strip_paths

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
def fake_quixbugs(tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("qb")
    (root / "conftest.py").write_text(CONFTEST, encoding="utf-8")
    (root / "python_testcases").mkdir()
    (root / "python_testcases" / "test_toy.py").write_text(TEST_TOY, encoding="utf-8")
    (root / "python_testcases" / "node.py").write_text("class Node: pass\n", encoding="utf-8")
    (root / "json_testcases").mkdir()
    (root / "python_programs").mkdir()
    (root / "python_programs" / "node.py").write_text("class Node: pass\n", encoding="utf-8")
    return root


def _run(qb: Path, code: str, timeout_s: float = 10.0):
    return run_program_tests("toy", code, quixbugs=qb, timeout_s=timeout_s)


def test_no_code_and_syntax_error_do_not_execute(fake_quixbugs):
    assert _run(fake_quixbugs, "   \n")["status"] == "no_code"
    assert _run(fake_quixbugs, None)["status"] == "no_code"
    assert _run(fake_quixbugs, "def toy(x)\n  return")["status"] == "syntax_error"


def test_pass_and_secrets_stripped(fake_quixbugs, monkeypatch):
    monkeypatch.setenv("ESAPR_FAKE_SECRET", "hunter2")
    monkeypatch.setenv("HF_TOKEN", "hf_fake")
    code = ("import os\n"
            "assert 'ESAPR_FAKE_SECRET' not in os.environ and 'HF_TOKEN' not in os.environ\n"
            "def toy(x):\n    return 2 * x\n")
    res = _run(fake_quixbugs, code)
    assert res["status"] == "pass", res["output"]
    assert res["passed"] is True


def test_fail_and_summary(fake_quixbugs):
    res = _run(fake_quixbugs, "def toy(x):\n    return x + 2\n")
    assert res["status"] == "fail", res["output"]
    summary = make_test_summary(res)
    assert summary.startswith("E")
    assert "assert" in summary
    assert len(summary) <= 400
    assert res["sandbox"] and res["sandbox"].lower() not in summary.lower()


def test_import_error_is_error(fake_quixbugs):
    res = _run(fake_quixbugs, "import does_not_exist_xyz\ndef toy(x):\n    return 2 * x\n")
    assert res["status"] == "error", res["output"]


def _alive(pid: int) -> bool:
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
        return str(pid) in out
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:  # a zombie still answers kill(0); treat it as dead
        with open(f"/proc/{pid}/stat") as fh:
            return fh.read().split()[2] != "Z"
    except OSError:
        return False


def test_timeout_kills_whole_tree(fake_quixbugs, tmp_path):
    pidfile = tmp_path / "child.pid"
    code = (
        "import subprocess, sys\n"
        "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(600)'])\n"
        f"open({str(pidfile)!r}, 'w').write(str(p.pid))\n"
        "while True:\n    pass\n"
        "def toy(x):\n    return 2 * x\n"
    )
    t0 = time.perf_counter()
    res = _run(fake_quixbugs, code, timeout_s=6)
    assert res["status"] == "timeout"
    assert time.perf_counter() - t0 < 15
    assert pidfile.exists(), "child never started; the test proves nothing"
    pid = int(pidfile.read_text())
    time.sleep(0.5)
    assert not _alive(pid), f"grandchild {pid} survived the timeout"
    assert make_test_summary(res, 10) == "The test did not finish within 10 seconds."


def test_classify_rules():
    assert classify(1, "/x/python.exe: No module named pytest\n") == "error"
    assert classify(0, "") == "error"
    assert classify(0, "....\n4 passed in 0.10s\n") == "pass"
    assert classify(0, "3 passed, 1 skipped in 0.1s\n") == "pass"
    assert classify(1, "1 failed, 2 passed in 0.2s\n") == "fail"
    assert classify(2, "1 error in 0.2s\n") == "error"


def test_strip_paths():
    sb = r"C:\Temp\esapr_abc"
    txt = r"E   File C:\Temp\esapr_abc\python_programs\x.py, line 3"
    assert strip_paths(txt, sb) == r"E   File python_programs\x.py, line 3"
