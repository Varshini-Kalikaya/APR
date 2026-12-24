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

def _run(qb: Path, code: str, timeout_s: float = 10.0):
    return run_program_tests("toy", code, quixbugs=qb, timeout_s=timeout_s)


def test_no_code_and_syntax_error_do_not_execute(fake_quixbugs):
    assert _run(fake_quixbugs, "   \n")["status"] == "no_code"
    assert _run(fake_quixbugs, None)["status"] == "no_code"
    assert _run(fake_quixbugs, "def toy(x)\n  return")["status"] == "syntax_error"


def test_pass_secrets_stripped_and_sandbox_removed(fake_quixbugs, monkeypatch, tmp_path):
    monkeypatch.setenv("ESAPR_FAKE_SECRET", "hunter2")
    monkeypatch.setenv("HF_TOKEN", "hf_fake")
    code = ("import os\n"
            "assert 'ESAPR_FAKE_SECRET' not in os.environ and 'HF_TOKEN' not in os.environ\n"
            "def toy(x):\n    return 2 * x\n")
    res = run_program_tests("toy", code, tmp_path, quixbugs=fake_quixbugs)
    assert res["status"] == "pass", res["output"]
    assert res["passed"] is True
    assert not list(tmp_path.glob("esapr_*")), "sandbox folder left behind"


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
    res = _run(fake_quixbugs, code, timeout_s=4)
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


def test_rmtree_removes_readonly_folders(tmp_path):
    """Folders copied from a OneDrive clone are read-only on Windows; they must still be removed."""
    import stat
    from src.run_tests import _rmtree
    d = tmp_path / "esapr_x" / "json_testcases"
    d.mkdir(parents=True)
    (d / "a.json").write_text("{}", encoding="utf-8")
    os.chmod(d / "a.json", stat.S_IREAD)
    os.chmod(d, stat.S_IREAD | stat.S_IEXEC)
    _rmtree(tmp_path / "esapr_x")
    assert not (tmp_path / "esapr_x").exists()

