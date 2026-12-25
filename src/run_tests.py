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


def _clear_readonly_and_retry(func, path, _exc) -> None:
    """rmtree error handler: Windows refuses to delete read-only entries. Folders copied from a
    OneDrive-synced clone carry the read-only attribute (copytree copies it), so clear it and retry."""
    import stat
    try:
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD | stat.S_IEXEC)
        func(path)
    except OSError:
        pass


def _rmtree(path: Path) -> None:
    """Remove a sandbox folder completely: clear read-only flags, and retry briefly because
    Windows may still hold handles of just-killed processes. Warns if something remains."""
    for _ in range(10):
        if sys.version_info >= (3, 12):
            shutil.rmtree(path, onexc=_clear_readonly_and_retry)
        else:
            shutil.rmtree(path, onerror=_clear_readonly_and_retry)
        if not path.exists():
            return
        time.sleep(0.3)
    import logging
    logging.getLogger("esapr.run_tests").warning("sandbox folder not removed: %s", path)


def remove_stale_sandboxes(parent: Optional[Path] = None) -> int:
    """Remove leftover ``esapr_*`` sandbox folders in ``parent`` (default: system temp). Returns
    how many were removed. Only folders with this project's prefix are touched."""
    parent = Path(parent) if parent is not None else Path(tempfile.gettempdir())
    n = 0
    for d in parent.glob("esapr_*"):
        if d.is_dir():
            _rmtree(d)
            n += not d.exists()
    return n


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
        run = run_command_in_sandbox(sandbox, cmd, timeout_s)
        output = run["output"]
        status = "timeout" if run["timed_out"] else classify(run["returncode"], output)
        return {"status": status, "passed": status == "pass", "runtime_s": run["runtime_s"],
                "output": output, "sandbox": str(sandbox)}
    finally:
        _rmtree(sandbox)


def run_command_in_sandbox(sandbox: Path, cmd: List[str], timeout_s: float) -> Dict[str, Any]:
    """Run ``cmd`` with cwd = ``sandbox`` (an existing folder the caller created and removes): allow-
    listed environment, stdin closed, stdout+stderr captured (capped), hard timeout that kills the
    whole process tree, and on Linux CPU / address-space rlimits.
    Returns {timed_out, returncode, output, runtime_s}. Used by the test runner and the v2 oracle."""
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
    return {"timed_out": timed_out, "returncode": proc.returncode,
            "output": _cap((raw or b"").decode("utf-8", errors="replace")), "runtime_s": round(runtime, 3)}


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


# =========================================================================== Phase 6: CLI
#
#   python -m src.run_tests run       [--raw outputs/raw_outputs.jsonl] [--out outputs/test_results.jsonl]
#                                     [--model M ...] [--workers N] [--timeout S]
#   python -m src.run_tests selfcheck [--workers N]
#
# ``run`` tests the latest complete sample set of every task (src.generate.load_complete_sets) in
# the sandbox and appends one row per sample to test_results.jsonl:
#   {task_id, model, sample_idx, status, passed, runtime_s, ast_equal_ref}
#   + bookkeeping: attempt, test_key, cached.
# Resumable: samples already in the output (same task, model, attempt, sample_idx) are skipped.
# Cache: test_key = md5(program + "\n" + code); identical patches of a program run once, and a
# cached row copies status/passed/runtime_s of the first run (``cached`` = true).
# ast_equal_ref (5.8): alpha-normalised AST of the patch equals that of the task's reference
# (same variant); False when the patch does not parse.

def test_key(program: str, code: str) -> str:
    """Cache key = md5(program + newline + code)."""
    from src.common import md5_hex
    return md5_hex(program + "\n" + (code or ""))


def _test_worker(job: tuple) -> Dict[str, Any]:
    """Process-pool worker: run one unique (program, code) in a fresh sandbox."""
    key, program, code, quixbugs, timeout_s = job
    res = run_program_tests(program, code, quixbugs=Path(quixbugs), timeout_s=timeout_s)
    return {"test_key": key, "status": res["status"], "passed": res["passed"], "runtime_s": res["runtime_s"]}


def run_results(raw_path: Path, out_path: Path, tasks_path: Path, models: Optional[List[str]],
                workers: int, timeout_s: float, quixbugs: Path) -> Dict[str, int]:
    """Test every not-yet-tested sample of ``raw_path``; append rows to ``out_path``."""
    from concurrent.futures import ProcessPoolExecutor, as_completed
    from src.common import append_jsonl, get_logger, read_jsonl
    from src.generate import load_complete_sets
    from src.rename import ast_equal

    log = get_logger("run_tests")
    tasks = {t["task_id"]: t for t in read_jsonl(tasks_path)}
    existing = read_jsonl(out_path)
    done = {(r["task_id"], r["model"], int(r["attempt"]), int(r["sample_idx"])) for r in existing}
    cache: Dict[str, Dict[str, Any]] = {}
    for r in existing:
        cache.setdefault(r["test_key"], {k: r[k] for k in ("status", "passed", "runtime_s")})
    models = models or sorted({r["model"] for r in read_jsonl(raw_path)})

    pending: Dict[str, List[Dict[str, Any]]] = {}
    unique: Dict[str, tuple] = {}
    n_samples = 0
    for m in models:
        for task_id, rows in sorted(load_complete_sets(raw_path, m).items()):
            if task_id not in tasks:
                raise SystemExit(f"{raw_path}: task {task_id} is not in {tasks_path}")
            t = tasks[task_id]
            for r in rows:
                if (task_id, m, int(r.get("attempt", 0)), int(r["sample_idx"])) in done:
                    continue
                n_samples += 1
                key = test_key(t["program"], r["code"])
                base = {"task_id": task_id, "model": m, "sample_idx": int(r["sample_idx"]),
                        "attempt": int(r.get("attempt", 0)), "test_key": key,
                        "ast_equal_ref": ast_equal(r["code"], t["reference_code"])}
                pending.setdefault(key, []).append(base)
                if key not in cache:
                    unique[key] = (key, t["program"], r["code"], str(quixbugs), timeout_s)

    def flush(key: str, res: Dict[str, Any], first_is_new: bool) -> None:
        rows = []
        for i, base in enumerate(pending.pop(key, [])):
            rows.append({**base, "status": res["status"], "passed": res["passed"],
                         "runtime_s": res["runtime_s"], "cached": not (first_is_new and i == 0)})
        append_jsonl(out_path, rows)

    log.info("%d samples to record, %d unique programs to run, %d from cache",
             n_samples, len(unique), len(pending) - len(unique))
    for key in [k for k in pending if k in cache]:
        flush(key, cache[key], first_is_new=False)
    if unique:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(_test_worker, j) for j in unique.values()]
            for i, fut in enumerate(as_completed(futures), 1):
                res = fut.result()
                cache[res["test_key"]] = res
                flush(res["test_key"], res, first_is_new=True)
                if i % 25 == 0 or i == len(futures):
                    log.info("[%d/%d] unique runs done", i, len(futures))
    return {"samples": n_samples, "unique_runs": len(unique)}


def patch_timeout(cfg: Dict[str, Any]) -> float:
    """Timeout for testing MODEL PATCHES: sandbox.patch_timeout_s (30 s). The sanity phase and the
    5.5 test_summary keep sandbox.timeout_s (10 s). See PROTOCOL.md, Deviations, D1."""
    return float(cfg["sandbox"]["patch_timeout_s"])


def process_alive(pid: int) -> bool:
    """True if a process with ``pid`` is running (zombies count as dead)."""
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"],
                             capture_output=True, text=True).stdout
        return str(pid) in out
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:
        with open(f"/proc/{pid}/stat") as fh:
            return fh.read().split()[2] != "Z"
    except OSError:
        return False


def selfcheck(cfg: Dict[str, Any], workers: int) -> bool:
    """Phase 6 acceptance on real QuixBugs tests, through the same ``run_results`` path:
    every reference fixed program as a patch -> pass and ast_equal_ref; every buggy program ->
    not pass; one infinite loop that also spawns a child -> timeout, with no process and no
    sandbox folder left behind. Files go to outputs/checks/ (never mixed with study outputs)."""
    from src.common import OUTPUTS, append_jsonl, quixbugs_dir, read_jsonl
    checks = OUTPUTS / "checks"
    checks.mkdir(parents=True, exist_ok=True)
    raw, out, pidfile = checks / "selfcheck_raw.jsonl", checks / "selfcheck_results.jsonl", checks / "loop_child.pid"
    for p in (raw, out, pidfile):
        if p.exists():
            p.unlink()
    tasks = [t for t in read_jsonl(OUTPUTS / "tasks.jsonl") if t["condition"] == "C0"]
    rows = []
    for t in tasks:
        for model, code in (("check_reference", t["reference_code"]), ("check_buggy", t["buggy_code"])):
            rows.append({"task_id": t["task_id"], "model": model, "sample_idx": 0, "attempt": 0, "n": 1,
                         "code": code, "backend": "check", "revision": "check"})
    loop = ("import subprocess, sys\n"
            "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(600)'])\n"
            f"open({str(pidfile)!r}, 'w').write(str(p.pid))\n"
            "while True:\n    pass\n")
    rows.append({"task_id": "gcd|original|C0", "model": "check_loop", "sample_idx": 0, "attempt": 0,
                 "n": 1, "code": loop, "backend": "check", "revision": "check"})
    append_jsonl(raw, rows)
    before = set(Path(tempfile.gettempdir()).glob("esapr_*"))
    stats = run_results(raw, out, OUTPUTS / "tasks.jsonl", None, workers,
                        patch_timeout(cfg), quixbugs_dir(cfg))
    res = read_jsonl(out)
    by = lambda m: [r for r in res if r["model"] == m]
    ref, bug, lp = by("check_reference"), by("check_buggy"), by("check_loop")
    time.sleep(1.0)
    child = int(pidfile.read_text()) if pidfile.exists() else None
    leftover = set(Path(tempfile.gettempdir()).glob("esapr_*")) - before
    checks_ok = {
        f"reference fix as patch: pass ({sum(r['passed'] for r in ref)}/{len(ref)})":
            len(ref) == len(tasks) and all(r["passed"] for r in ref),
        f"reference fix as patch: ast_equal_ref ({sum(r['ast_equal_ref'] for r in ref)}/{len(ref)})":
            all(r["ast_equal_ref"] for r in ref),
        f"buggy program does not pass ({sum(not r['passed'] for r in bug)}/{len(bug)} not pass; "
        f"statuses {dict(sorted(__import__('collections').Counter(r['status'] for r in bug).items()))})":
            len(bug) == len(tasks) and not any(r["passed"] for r in bug),
        f"buggy program: ast_equal_ref false ({sum(not r['ast_equal_ref'] for r in bug)}/{len(bug)})":
            not any(r["ast_equal_ref"] for r in bug),
        f"infinite loop: status {lp[0]['status'] if lp else None}, runtime {lp[0]['runtime_s'] if lp else None}s":
            bool(lp) and lp[0]["status"] == "timeout",
        f"infinite loop: spawned child {child} killed": child is not None and not process_alive(child),
        f"no sandbox folders left ({len(leftover)} new)": not leftover,
    }
    print(f"selfcheck: {stats['samples']} samples, {stats['unique_runs']} unique runs")
    for name, ok in checks_ok.items():
        print(("PASS " if ok else "FAIL ") + name)
    return all(checks_ok.values())


def main(argv: Optional[List[str]] = None) -> int:
    import argparse
    from src.common import OUTPUTS, quixbugs_dir, start_script
    ap = argparse.ArgumentParser(description="Sandboxed test running for generated patches.")
    ap.add_argument("step", nargs="?", default="run", choices=["run", "selfcheck"])
    ap.add_argument("--raw", default=str(OUTPUTS / "raw_outputs.jsonl"))
    ap.add_argument("--out", default=str(OUTPUTS / "test_results.jsonl"))
    ap.add_argument("--tasks", default=str(OUTPUTS / "tasks.jsonl"))
    ap.add_argument("--model", nargs="*", default=None)
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--timeout", type=float, default=None, help="default: config sandbox.patch_timeout_s")
    args = ap.parse_args(argv)
    cfg = start_script("run_tests")
    workers = args.workers or int(cfg["sandbox"]["workers"])
    if args.step == "selfcheck":
        return 0 if selfcheck(cfg, workers) else 1
    stats = run_results(Path(args.raw), Path(args.out), Path(args.tasks), args.model, workers,
                        args.timeout or patch_timeout(cfg), quixbugs_dir(cfg))
    print(f"recorded {stats['samples']} samples ({stats['unique_runs']} unique sandbox runs) -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
