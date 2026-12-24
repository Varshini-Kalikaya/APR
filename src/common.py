"""Shared helpers: config loading, config hash, stable hashing and seeds, resumable JSONL.

Everything here is deterministic and cross-platform (Windows and Linux, Python 3.10 to 3.12).
Stable hashing always uses ``hashlib.md5``, never Python's built-in ``hash()``.
"""
from __future__ import annotations

import hashlib
import json
import logging
import sys
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, Iterator, List, Optional, Set

import yaml

ROOT: Path = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG: Path = ROOT / "config.yaml"
OUTPUTS: Path = ROOT / "outputs"
DATA: Path = ROOT / "data"

_LOG = logging.getLogger("esapr")


def get_logger(name: str = "esapr") -> logging.Logger:
    """Return a logger that writes ``LEVEL name: message`` lines to stderr (configured once)."""
    root = logging.getLogger("esapr")
    if not root.handlers:
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
        root.addHandler(handler)
        root.setLevel(logging.INFO)
        root.propagate = False
    return logging.getLogger(name if name.startswith("esapr") else f"esapr.{name}")


# --------------------------------------------------------------------------- hashing / seeds

def md5_hex(text: str) -> str:
    """Hex md5 digest of ``text`` encoded as UTF-8."""
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def stable_seed(base_seed: int, task_id: str, model: str) -> int:
    """Per-task seed = ``(base_seed + int(md5(task_id + model)[:8], 16)) % 2**31``."""
    return (int(base_seed) + int(md5_hex(task_id + model)[:8], 16)) % (2 ** 31)


# --------------------------------------------------------------------------- config

def load_config(path: Optional[Path] = None) -> Dict[str, Any]:
    """Load the YAML config (default ``config.yaml`` at the project root) as a dict."""
    p = Path(path) if path is not None else DEFAULT_CONFIG
    with p.open("r", encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)
    if not isinstance(cfg, dict):
        raise ValueError(f"Config {p} did not parse to a mapping")
    return cfg


def config_hash(cfg: Dict[str, Any]) -> str:
    """Config hash = first 12 hex chars of md5 of the config as canonical JSON (sorted keys)."""
    canonical = json.dumps(cfg, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return md5_hex(canonical)[:12]


def start_script(name: str, config_path: Optional[Path] = None) -> Dict[str, Any]:
    """Load the config and print the config hash (every script calls this at start)."""
    cfg = load_config(config_path)
    print(f"[{name}] config hash: {config_hash(cfg)}", flush=True)
    return cfg


# --------------------------------------------------------------------------- JSONL

def read_jsonl(path: Path) -> List[Dict[str, Any]]:
    """Read a JSONL file, tolerating a truncated LAST line.

    A last line that does not parse (an interrupted write) is skipped with a warning.
    A bad line anywhere else is real corruption and raises ``ValueError``.
    A missing file gives an empty list.
    """
    p = Path(path)
    if not p.exists():
        return []
    lines = p.read_text(encoding="utf-8").split("\n")
    # split gives a trailing "" when the file ends with a newline
    if lines and lines[-1] == "":
        lines.pop()
    rows: List[Dict[str, Any]] = []
    for i, line in enumerate(lines):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            if i == len(lines) - 1:
                _LOG.warning("%s: skipping truncated last line (%d chars)", p, len(line))
                continue
            raise ValueError(f"{p}: corrupt JSON on line {i + 1}: {exc}") from exc
    return rows


def repair_jsonl(path: Path) -> int:
    """Cut a truncated last line off a JSONL file so later appends start on a clean line.

    Returns the number of bytes removed (0 if the file was fine or missing).
    """
    p = Path(path)
    if not p.exists():
        return 0
    data = p.read_bytes()
    if not data or data.endswith(b"\n"):
        return 0
    cut = data.rfind(b"\n") + 1  # 0 if there is no newline at all
    tail = data[cut:]
    try:
        json.loads(tail.decode("utf-8"))
        # A complete record that only lacks its newline: keep it, add the newline.
        with p.open("ab") as fh:
            fh.write(b"\n")
        return 0
    except (json.JSONDecodeError, UnicodeDecodeError):
        with p.open("r+b") as fh:
            fh.truncate(cut)
        _LOG.warning("%s: removed truncated last line (%d bytes)", p, len(tail))
        return len(tail)


def append_jsonl(path: Path, rows: Iterable[Dict[str, Any]]) -> int:
    """Append rows to a JSONL file (UTF-8, one JSON object per line), after repairing the tail.

    Flushes and fsyncs, so a crash loses at most the line being written. Returns rows written.
    """
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    repair_jsonl(p)
    n = 0
    with p.open("a", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
            n += 1
        fh.flush()
        try:
            import os
            os.fsync(fh.fileno())
        except OSError:
            pass
    return n


def done_keys(path: Path, key_fn: Callable[[Dict[str, Any]], Any]) -> Set[Any]:
    """Set of ``key_fn(row)`` over all readable rows: the items a resumed run must skip."""
    return {key_fn(r) for r in read_jsonl(path)}


def iter_jsonl(path: Path) -> Iterator[Dict[str, Any]]:
    """Iterate rows of a JSONL file with the same tolerance rules as ``read_jsonl``."""
    yield from read_jsonl(path)


def write_json(path: Path, obj: Any) -> None:
    """Write ``obj`` as pretty UTF-8 JSON, replacing the file atomically."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=False) + "\n",
                   encoding="utf-8", newline="\n")  # LF on every OS, so files are byte-identical
    tmp.replace(p)


def quixbugs_dir(cfg: Dict[str, Any]) -> Path:
    """Absolute path of the pinned QuixBugs clone named in the config."""
    return (ROOT / cfg["quixbugs"]["dir"]).resolve()
