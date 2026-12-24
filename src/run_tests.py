"""Sandboxed test runner for QuixBugs Python programs.

Sandbox = subprocess + fresh temp directory + hard timeout; on timeout the whole process tree is
killed (Windows: Job Object, fallback ``taskkill /T``; Linux: new session + ``killpg``). On Linux,
CPU and address-space rlimits are also set. The child gets an allow-listed environment, so
secrets (tokens, keys) in the parent environment never reach it.
This limits accidents, not a determined attacker.

Sandbox layout (section 4): root ``conftest.py``, ``python_testcases/``, ``json_testcases/``,
``python_programs/node.py`` and the code under test at ``python_programs/<program>.py``.
Command, run WITHOUT ``--correct`` for every kind of code:
    python -m pytest -q -x -p no:cacheprovider python_testcases/test_<program>.py

Status values: pass, fail, error, timeout, syntax_error, no_code.
- no_code: the code is empty or only whitespace.
- syntax_error: ``ast.parse`` fails (nothing is executed).
- timeout: the run did not finish within ``timeout_s`` seconds (tree killed).
- pass: pytest exit code 0 AND its summary line reports >= 1 passed and no failed/error.
- fail: pytest exit code 1 AND its summary line reports >= 1 failed and no error.
- error: anything else (collection/import error, crash, killed by a limit, exit 0 without a
  valid summary line).
"""
from __future__ import annotations

import ast
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

try:  # Linux-only; never fail the import on Windows.
    import resource  # type: ignore
except ImportError:  # pragma: no cover - Windows
    resource = None  # type: ignore

IS_WINDOWS = os.name == "nt"
MAX_OUTPUT_CHARS = 100_000
MEMORY_LIMIT_BYTES = 2 * 1024 ** 3  # Linux RLIMIT_AS for the pytest child

STATUSES = ("pass", "fail", "error", "timeout", "syntax_error", "no_code")
_SUMMARY_RE = re.compile(r"^=*\s*(?P<body>(?:\d+ \w+(?:, )?)+) in [\d.]+s", re.MULTILINE)


# --------------------------------------------------------------------------- environment

_ENV_ALLOW = ("PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "LANG", "LC_ALL")


def child_env(sandbox: Path) -> Dict[str, str]:
    """Allow-listed environment for the child: no tokens, keys or user variables leak in."""
    env = {k: os.environ[k] for k in _ENV_ALLOW if k in os.environ}
    tmp = str(sandbox / "_tmp")
    env.update(
        {
            "HOME": str(sandbox),
            "USERPROFILE": str(sandbox),
            "TMP": tmp,
            "TEMP": tmp,
            "TMPDIR": tmp,
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONHASHSEED": "0",
            "PYTHONIOENCODING": "utf-8",
            "PYTHONUTF8": "1",
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        }
    )
    if not IS_WINDOWS:
        env.setdefault("LANG", "C.UTF-8")
    return env


# --------------------------------------------------------------------------- process-tree control

class _WinJob:
    """Windows Job Object that kills every process in it when terminated (via ctypes)."""

    def __init__(self) -> None:
        import ctypes
        from ctypes import wintypes

        self.ctypes = ctypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self.k32 = k32

        class IO_COUNTERS(ctypes.Structure):
            _fields_ = [(n, ctypes.c_ulonglong) for n in (
                "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

        class BASIC(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_int64),
                ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wintypes.DWORD),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD),
            ]

        class EXTENDED(ctypes.Structure):
            _fields_ = [
                ("BasicLimitInformation", BASIC),
                ("IoInfo", IO_COUNTERS),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        k32.CreateJobObjectW.restype = wintypes.HANDLE
        k32.OpenProcess.restype = wintypes.HANDLE
        self.handle = k32.CreateJobObjectW(None, None)
        if not self.handle:
            raise OSError(ctypes.get_last_error(), "CreateJobObjectW failed")
        info = EXTENDED()
        info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        ok = k32.SetInformationJobObject(
            wintypes.HANDLE(self.handle), 9, ctypes.byref(info), ctypes.sizeof(info))
        if not ok:
            raise OSError(ctypes.get_last_error(), "SetInformationJobObject failed")

    def assign(self, pid: int) -> None:
        from ctypes import wintypes
        hproc = self.k32.OpenProcess(0x0100 | 0x0001, False, pid)  # SET_QUOTA | TERMINATE
        if not hproc:
            raise OSError(self.ctypes.get_last_error(), "OpenProcess failed")
        try:
            if not self.k32.AssignProcessToJobObject(wintypes.HANDLE(self.handle), wintypes.HANDLE(hproc)):
                raise OSError(self.ctypes.get_last_error(), "AssignProcessToJobObject failed")
        finally:
            self.k32.CloseHandle(wintypes.HANDLE(hproc))

    def kill_all(self) -> None:
        from ctypes import wintypes
        if self.handle:
            self.k32.TerminateJobObject(wintypes.HANDLE(self.handle), 1)
            self.k32.CloseHandle(wintypes.HANDLE(self.handle))
            self.handle = None


def _linux_limits(timeout_s: float):
    """preexec_fn for Linux: CPU-seconds and address-space limits, if ``resource`` exists."""
    def apply() -> None:
        if resource is None:
            return
        cpu = int(timeout_s) + 5
        for lim, val in ((getattr(resource, "RLIMIT_CPU", None), cpu),
                         (getattr(resource, "RLIMIT_AS", None), MEMORY_LIMIT_BYTES)):
            if lim is None:
                continue
            try:
                resource.setrlimit(lim, (val, val))
            except (ValueError, OSError):
                pass
    return apply


def _kill_tree(proc: subprocess.Popen, job: Optional[_WinJob]) -> None:
    """Kill ``proc`` and all its descendants. Safe to call when they already exited."""
    if IS_WINDOWS:
        if job is not None:
            job.kill_all()
        if proc.poll() is None:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        import signal
        try:
            os.killpg(proc.pid, signal.SIGKILL)  # start_new_session: pgid == pid
        except (ProcessLookupError, PermissionError):
            pass
    try:
        proc.kill()
    except OSError:
        pass


# --------------------------------------------------------------------------- sandbox

def build_sandbox(sandbox: Path, quixbugs: Path, program_name: str, code_text: str) -> None:
    """Create the section 4 layout inside ``sandbox`` with the code under test in place."""
    shutil.copy2(quixbugs / "conftest.py", sandbox / "conftest.py")
    shutil.copytree(quixbugs / "python_testcases", sandbox / "python_testcases")
    shutil.copytree(quixbugs / "json_testcases", sandbox / "json_testcases")
    progs = sandbox / "python_programs"
    progs.mkdir()
    shutil.copy2(quixbugs / "python_programs" / "node.py", progs / "node.py")
    (progs / f"{program_name}.py").write_text(code_text, encoding="utf-8", newline="\n")
    (sandbox / "_tmp").mkdir()


def _cap(text: str) -> str:
    """Keep at most MAX_OUTPUT_CHARS (head and tail halves) so rows stay bounded."""
    if len(text) <= MAX_OUTPUT_CHARS:
        return text
    half = MAX_OUTPUT_CHARS // 2
    return text[:half] + f"\n...[{len(text) - 2 * half} chars cut]...\n" + text[-half:]


def _rmtree(path: Path) -> None:
    """Remove a directory, retrying briefly (Windows may hold files of just-killed processes)."""
    for _ in range(5):
        shutil.rmtree(path, ignore_errors=True)
        if not path.exists():
            return
        time.sleep(0.2)


def summary_counts(output: str) -> Dict[str, int]:
    """Counts from pytest's LAST summary line, e.g. ``3 passed, 1 skipped in 0.1s`` -> dict."""
    m = None
    for m in _SUMMARY_RE.finditer(output):
        pass
    if m is None:
        return {}
    counts: Dict[str, int] = {}
    for n, w in re.findall(r"(\d+) (\w+)", m.group("body")):
        counts["error" if w == "errors" else w] = int(n)
    return counts


def classify(returncode: Optional[int], output: str) -> str:
    """Map a finished pytest run to pass / fail / error.

    pass: exit 0 and the summary line has passed >= 1, no failed, no error.
    fail: exit 1 and the summary line has failed >= 1 and no error.
    error: everything else (e.g. exit 1 from ``No module named pytest`` is NOT a test failure).
    """
    counts = summary_counts(output)
    if returncode == 0 and counts.get("passed", 0) >= 1 and not counts.get("failed") \
            and not counts.get("error"):
        return "pass"
    if returncode == 1 and counts.get("failed", 0) >= 1 and not counts.get("error"):
        return "fail"
    return "error"


def run_program_tests(
    program_name: str,
    code_text: Optional[str],
    workdir: Optional[Path] = None,
    *,
    quixbugs: Optional[Path] = None,
    timeout_s: float = 10.0,
) -> Dict[str, Any]:
    """Run the QuixBugs tests of ``program_name`` against ``code_text`` in a fresh sandbox.

    ``workdir`` is the parent directory in which a fresh, unique temp directory is created for
    this run and deleted afterwards (default: the system temp directory).
    Returns ``{status, passed, runtime_s, output}``; ``output`` is pytest's stdout+stderr
    (capped at MAX_OUTPUT_CHARS) with the sandbox path left in, plus key ``sandbox`` holding that
    path so callers can strip it.
    """
    if code_text is None or not code_text.strip():
        return {"status": "no_code", "passed": False, "runtime_s": 0.0, "output": "", "sandbox": ""}
    try:
        ast.parse(code_text)
    except (SyntaxError, ValueError) as exc:
        return {"status": "syntax_error", "passed": False, "runtime_s": 0.0,
                "output": f"{type(exc).__name__}: {exc}", "sandbox": ""}

    if quixbugs is None:
        from src.common import load_config, quixbugs_dir
        quixbugs = quixbugs_dir(load_config())
    parent = Path(workdir) if workdir is not None else Path(tempfile.gettempdir())
    parent.mkdir(parents=True, exist_ok=True)
    sandbox = Path(tempfile.mkdtemp(prefix="esapr_", dir=parent)).resolve()
    try:
        build_sandbox(sandbox, Path(quixbugs), program_name, code_text)
        cmd: List[str] = [sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider",
                          f"python_testcases/test_{program_name}.py"]
        popen_kw: Dict[str, Any] = dict(cwd=sandbox, env=child_env(sandbox), stdin=subprocess.DEVNULL,
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        job: Optional[_WinJob] = None
        if IS_WINDOWS:
            popen_kw["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            popen_kw["start_new_session"] = True
            popen_kw["preexec_fn"] = _linux_limits(timeout_s)
        t0 = time.perf_counter()
        proc = subprocess.Popen(cmd, **popen_kw)
        if IS_WINDOWS:
            try:
                job = _WinJob()
                job.assign(proc.pid)
            except OSError:
                job = None  # fall back to taskkill /T
        timed_out = False
        try:
            raw, _ = proc.communicate(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            timed_out = True
            _kill_tree(proc, job)
            try:
                raw, _ = proc.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                raw = b""
        runtime = time.perf_counter() - t0
        _kill_tree(proc, job)  # also reaps any stray grandchildren left after a normal exit
        output = _cap((raw or b"").decode("utf-8", errors="replace"))
        status = "timeout" if timed_out else classify(proc.returncode, output)
        return {"status": status, "passed": status == "pass", "runtime_s": round(runtime, 3),
                "output": output, "sandbox": str(sandbox)}
    finally:
        _rmtree(sandbox)


# --------------------------------------------------------------------------- test summary (5.5)

def strip_paths(text: str, sandbox: str) -> str:
    """Remove the sandbox path prefix and any other temp-dir paths from ``text``."""
    if not sandbox:
        return text
    variants = {sandbox, sandbox.replace("\\", "/"), sandbox.replace("/", "\\")}
    for v in sorted(variants, key=len, reverse=True):
        for sep in ("\\", "/"):
            text = re.sub(re.escape(v + sep), "", text, flags=re.IGNORECASE)
        text = re.sub(re.escape(v), "", text, flags=re.IGNORECASE)
    tmp = tempfile.gettempdir()
    for v in {tmp, tmp.replace("\\", "/")}:
        text = re.sub(re.escape(v) + r"[\\/]?[^\s'\"]*", "", text, flags=re.IGNORECASE)
    return text


def make_test_summary(result: Dict[str, Any], timeout_s: float = 10.0, max_chars: int = 400) -> str:
    """PROTOCOL 5.5 test summary for a buggy program's run.

    Lines of pytest output that start with ``E`` followed by a space or end of line (pytest's
    error-explanation lines), temp paths removed, joined by newlines, cut to ``max_chars``.
    If the run timed out: "The test did not finish within <timeout_s> seconds."
    """
    if result["status"] == "timeout":
        return f"The test did not finish within {int(timeout_s)} seconds."
    lines = [ln for ln in result.get("output", "").splitlines() if re.match(r"^E(\s|$)", ln)]
    text = strip_paths("\n".join(lines), result.get("sandbox", ""))
    return text[:max_chars]
