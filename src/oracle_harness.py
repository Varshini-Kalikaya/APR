"""Oracle harness, run INSIDE the sandbox (standard library only; the host imports enc/dec from it).

  python oracle_harness.py <program> <inputs.json> <records.jsonl>

inputs.json = {"specs": [...], "limits": [seconds per input]}. For input i the harness writes a line
{"i": i, "phase": "begin"} and then, after the call, one record:
  {"i": i, "status": "ok", "out": <encoded canonical output>, "t": seconds}
  {"i": i, "status": "exc", "exc": "<ExceptionType>", "t": seconds}
  {"i": i, "status": "timeout", "t": limit}   (then the harness exits at once)
Arguments are built fresh from the spec for every call. The call and the conversion of its output
(generators are consumed) run in a worker thread joined with the per-input limit. The program's own
printing is discarded. A "begin" line without a record means the process died during that input.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import sys
import threading
import time
from typing import Any

MAX_DEPTH = 200


class Opaque:
    """An output value that has no data encoding; equal only to the same type name and repr."""

    def __init__(self, text: str) -> None:
        self.text = text

    def __eq__(self, other: Any) -> bool:
        return isinstance(other, Opaque) and other.text == self.text

    def __hash__(self) -> int:
        return hash(self.text)

    def __repr__(self) -> str:
        return f"Opaque({self.text})"


def enc(x: Any, depth: int = 0) -> Any:
    """Tagged JSON encoding that keeps tuple / list / set / dict (any keys) / inf / nan apart."""
    if depth > MAX_DEPTH:
        raise RecursionError("output nested too deeply")
    if x is None or isinstance(x, (bool, str)):
        return x
    if isinstance(x, int):
        return x
    if isinstance(x, float):
        return x if math.isfinite(x) else {"__t": "float", "v": repr(x)}
    if isinstance(x, list):
        return [enc(v, depth + 1) for v in x]
    if isinstance(x, tuple):
        return {"__t": "tuple", "v": [enc(v, depth + 1) for v in x]}
    if isinstance(x, (set, frozenset)):
        return {"__t": "set", "v": sorted((enc(v, depth + 1) for v in x), key=lambda e: json.dumps(e, sort_keys=True))}
    if isinstance(x, dict):
        return {"__t": "dict", "v": [[enc(k, depth + 1), enc(v, depth + 1)] for k, v in x.items()]}
    return {"__t": "opaque", "v": f"{type(x).__name__}:{repr(x)[:200]}"}


def dec(e: Any) -> Any:
    """Inverse of ``enc``."""
    if isinstance(e, list):
        return [dec(v) for v in e]
    if isinstance(e, dict):
        t, v = e["__t"], e["v"]
        if t == "float":
            return float(v)
        if t == "tuple":
            return tuple(dec(x) for x in v)
        if t == "set":
            return set(dec(x) for x in v)
        if t == "dict":
            return {dec(k): dec(x) for k, x in v}
        return Opaque(v)
    return e


class _Null:
    def write(self, s: str) -> int:
        return len(s)

    def flush(self) -> None:
        pass


def main() -> int:
    program, inputs_path, out_path = sys.argv[1:4]
    sys.setrecursionlimit(20000)
    threading.stack_size(192 * 1024 * 1024)  # 256 MiB exactly is rejected on Windows
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, os.path.join(here, "python_programs"))
    sys.path.insert(0, here)
    import input_domains  # noqa: E402  (copied next to this file)
    from node import Node  # noqa: E402
    dom = input_domains.DOMAINS[program]
    spec_ = importlib.util.spec_from_file_location(program, os.path.join(here, "python_programs", f"{program}.py"))
    module = importlib.util.module_from_spec(spec_)
    real_out, real_err = sys.stdout, sys.stderr
    sys.stdout = sys.stderr = _Null()
    try:
        spec_.loader.exec_module(module)
    finally:
        sys.stdout, sys.stderr = real_out, real_err
    fn = getattr(module, program)
    with open(inputs_path, encoding="utf-8") as fh:
        data = json.load(fh)
    with open(out_path, "a", encoding="utf-8") as out:
        def emit(rec: dict) -> None:
            out.write(json.dumps(rec) + "\n")
            out.flush()
            os.fsync(out.fileno())

        for i, (spec, limit) in enumerate(zip(data["specs"], data["limits"])):
            emit({"i": i, "phase": "begin"})
            box: dict = {}

            def work() -> None:
                try:
                    args = dom["build"](spec, Node)
                    result = fn(*args)
                    box["out"] = enc(dom["canon"](result, args))
                except BaseException as exc:  # noqa: BLE001 - any failure is the answer "raised"
                    box["exc"] = type(exc).__name__

            sys.stdout = sys.stderr = _Null()
            t0 = time.perf_counter()
            th = threading.Thread(target=work, daemon=True)
            th.start()
            th.join(limit)
            t = time.perf_counter() - t0
            sys.stdout, sys.stderr = real_out, real_err
            if th.is_alive():
                emit({"i": i, "status": "timeout", "t": limit})
                os._exit(3)
            if "out" in box:
                emit({"i": i, "status": "ok", "out": box["out"], "t": round(t, 6)})
            else:
                emit({"i": i, "status": "exc", "exc": box.get("exc", "unknown"), "t": round(t, 6)})
    return 0


if __name__ == "__main__":
    sys.exit(main())
