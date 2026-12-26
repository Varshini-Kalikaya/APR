"""Generation (Phase 5): sample n patches per task with vLLM (default) or HF transformers.

Usage (Kaggle GPU):
  python -m src.generate --model qwen1_5b --backend vllm --limit 3 --n 2 --out outputs/smoke_raw_outputs.jsonl
  python -m src.generate --model qwen7b   --backend vllm --conditions C0          # checkpoint run
  python -m src.generate --model qwen7b   --backend vllm                          # full run

Each output row: task_id, model, backend, revision, sample_idx, seed, raw_text, code, parse_ok,
finish_reason, plus bookkeeping fields n (samples in the set), attempt and n_new_tokens.

- Per-task seed = (base_seed + int(md5(task_id + model)[:8], 16)) % 2**31 (``stable_seed``).
  ``base_seed`` comes from config.yaml unless ``--base-seed`` is given (default: not given, so the
  behaviour is unchanged; the v2 seed replication uses 43 with a separate ``--out`` file).
- ``--temperature`` overrides sampling.temperature (v2 Stage 3 decoding sensitivity). Only then does
  every row get a ``temperature`` field; rows and the run summary are otherwise unchanged.
- ``--model`` accepts any model named in config.yaml.
- Code extraction and parse_ok follow 5.6 (``src.prompts.extract_code`` / ``parse_ok``).
- Resume per task: a task is done when its latest attempt holds a complete set of n samples
  (sample_idx 0..n-1). A task with fewer samples is regenerated WHOLE as a new attempt, and
  readers keep only the latest complete set (``load_complete_sets``). Each set is written with one
  append, so a crash leaves at most one partial set, which is then ignored.
- One backend and one revision per model per output file: appending rows of a different backend
  or revision for the same model is refused.
- The model revision is pinned in config.yaml and checked against the Hugging Face Hub before
  loading, so a long run never starts on a missing or changed model.
"""
from __future__ import annotations

import argparse
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from src.common import (OUTPUTS, ROOT, append_jsonl, get_logger, read_jsonl, stable_seed,
                        start_script)
from src.prompts import chat_messages, extract_code, parse_ok

LOG = get_logger("generate")
DEFAULT_OUT = OUTPUTS / "raw_outputs.jsonl"
DEFAULT_TASKS = OUTPUTS / "tasks.jsonl"
GEN_LOG = OUTPUTS / "generation_log.jsonl"

Sample = Tuple[str, str, int]  # (raw_text, finish_reason, n_new_tokens)


# --------------------------------------------------------------------------- resume helpers

def load_complete_sets(path: Path, model: str) -> Dict[str, List[Dict[str, Any]]]:
    """task_id -> rows of the LATEST complete attempt for ``model`` (sample_idx 0..n-1 all present
    exactly once). Incomplete attempts are ignored."""
    attempts: Dict[Tuple[str, int], List[Dict[str, Any]]] = defaultdict(list)
    for r in read_jsonl(path):
        if r.get("model") == model:
            attempts[(r["task_id"], int(r.get("attempt", 0)))].append(r)
    best: Dict[str, Tuple[int, List[Dict[str, Any]]]] = {}
    for (task_id, attempt), rows in attempts.items():
        n = int(rows[0].get("n", len(rows)))
        if sorted(int(r["sample_idx"]) for r in rows) != list(range(n)):
            continue
        if task_id not in best or attempt > best[task_id][0]:
            best[task_id] = (attempt, sorted(rows, key=lambda r: int(r["sample_idx"])))
    return {t: rows for t, (_, rows) in best.items()}


def next_attempt(path: Path, model: str) -> Dict[str, int]:
    """task_id -> attempt number to use for a regeneration (max seen + 1)."""
    out: Dict[str, int] = {}
    for r in read_jsonl(path):
        if r.get("model") == model:
            out[r["task_id"]] = max(out.get(r["task_id"], 0), int(r.get("attempt", 0)) + 1)
    return out


def guard_backend(path: Path, model: str, backend: str, revision: str) -> None:
    """Refuse to append rows of a second backend or revision for the same model to ``path``."""
    seen = {(r.get("backend"), r.get("revision")) for r in read_jsonl(path) if r.get("model") == model}
    other = {s for s in seen if s != (backend, revision)}
    if other:
        raise SystemExit(f"{path} already holds {model} rows from backend/revision {sorted(other)}; "
                         f"refusing to append {backend}/{revision}. Use one backend per model.")


def select_tasks(tasks: List[Dict[str, Any]], limit: Optional[int], conditions: Optional[Sequence[str]],
                 variants: Optional[Sequence[str]]) -> List[Dict[str, Any]]:
    """Tasks of the first ``limit`` programs (by name), filtered by condition and variant."""
    programs = sorted({t["program"] for t in tasks})
    if limit is not None:
        programs = programs[:limit]
    keep = set(programs)
    return [t for t in tasks if t["program"] in keep
            and (not conditions or t["condition"] in conditions)
            and (not variants or t["variant"] in variants)]


def make_rows(task_id: str, model: str, backend: str, revision: str, seed: int, attempt: int,
              samples: List[Sample], extra: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """Output rows for one complete set of samples of a task (``extra`` fields added to each row)."""
    rows = []
    for i, (raw, finish, ntok) in enumerate(samples):
        code = extract_code(raw)
        rows.append({"task_id": task_id, "model": model, "backend": backend, "revision": revision,
                     "sample_idx": i, "seed": seed, "raw_text": raw, "code": code,
                     "parse_ok": parse_ok(code), "finish_reason": finish, "n": len(samples),
                     "attempt": attempt, "n_new_tokens": ntok, **(extra or {})})
    return rows


# --------------------------------------------------------------------------- model checks

def model_spec(cfg: Dict[str, Any], name: str, backend: str) -> Dict[str, Any]:
    """hf_id, revision, quantisation settings of model ``name`` for ``backend``."""
    m = next((m for m in cfg["models"] if m["name"] == name), None)
    if m is None:
        raise SystemExit(f"unknown model {name}; config has {[m['name'] for m in cfg['models']]}")
    return {"name": name, "hf_id": m[f"hf_id_{backend}"], "revision": m[f"revision_{backend}"],
            "quantization": m.get("vllm_quantization"), "load_in_4bit": bool(m.get("hf_load_in_4bit"))}


def verify_model(hf_id: str, revision: str) -> None:
    """Confirm the model id exists on the Hub at exactly the pinned revision."""
    from huggingface_hub import HfApi
    info = HfApi().model_info(hf_id, revision=revision)
    if info.sha != revision:
        raise SystemExit(f"{hf_id}: Hub returned revision {info.sha}, pinned {revision}")
    print(f"model ok: {hf_id} @ {revision}", flush=True)


# --------------------------------------------------------------------------- backends

class VLLMBackend:
    """vLLM, dtype float16 (T4 has no bf16); AWQ quantisation where the config says so."""

    def __init__(self, spec: Dict[str, Any], base_seed: int, tp: int, max_model_len: int) -> None:
        from transformers import AutoTokenizer
        from vllm import LLM
        self.tok = AutoTokenizer.from_pretrained(spec["hf_id"], revision=spec["revision"])
        self.llm = LLM(model=spec["hf_id"], revision=spec["revision"], tokenizer_revision=spec["revision"],
                       dtype="float16", quantization=spec["quantization"], seed=base_seed,
                       tensor_parallel_size=tp, max_model_len=max_model_len, gpu_memory_utilization=0.90)

    def prompt_text(self, user: str) -> str:
        return self.tok.apply_chat_template(chat_messages(user), tokenize=False, add_generation_prompt=True)

    def generate(self, prompts: List[str], seeds: List[int], n: int, s: Dict[str, Any]) -> List[List[Sample]]:
        from vllm import SamplingParams
        params = [SamplingParams(n=n, temperature=s["temperature"], top_p=s["top_p"],
                                 max_tokens=s["max_new_tokens"], seed=seed) for seed in seeds]
        outs = self.llm.generate(prompts, params, use_tqdm=True)
        return [[(o.text, str(o.finish_reason), len(o.token_ids))
                 for o in sorted(out.outputs, key=lambda o: o.index)] for out in outs]


class HFBackend:
    """transformers fallback: fp16, or bitsandbytes nf4 with fp16 compute where the config says so.
    One task at a time, ``num_return_sequences = n``."""

    def __init__(self, spec: Dict[str, Any]) -> None:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
        self.torch = torch
        self.tok = AutoTokenizer.from_pretrained(spec["hf_id"], revision=spec["revision"])
        kw: Dict[str, Any] = {"revision": spec["revision"], "torch_dtype": torch.float16, "device_map": "auto"}
        if spec["load_in_4bit"]:
            kw["quantization_config"] = BitsAndBytesConfig(
                load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.float16)
        self.model = AutoModelForCausalLM.from_pretrained(spec["hf_id"], **kw).eval()
        eos = self.model.generation_config.eos_token_id
        self.eos = set(eos if isinstance(eos, list) else [eos])
        self.pad = self.tok.pad_token_id if self.tok.pad_token_id is not None else next(iter(self.eos))

    def prompt_text(self, user: str) -> str:
        return self.tok.apply_chat_template(chat_messages(user), tokenize=False, add_generation_prompt=True)

    def generate(self, prompts: List[str], seeds: List[int], n: int, s: Dict[str, Any]) -> List[List[Sample]]:
        torch = self.torch
        results: List[List[Sample]] = []
        for prompt, seed in zip(prompts, seeds):
            enc = self.tok(prompt, return_tensors="pt").to(self.model.device)
            torch.manual_seed(seed)
            torch.cuda.manual_seed_all(seed)
            with torch.no_grad():
                out = self.model.generate(**enc, do_sample=True, temperature=s["temperature"],
                                          top_p=s["top_p"], max_new_tokens=s["max_new_tokens"],
                                          num_return_sequences=n, pad_token_id=self.pad)
            samples: List[Sample] = []
            for seq in out:
                gen = seq[enc["input_ids"].shape[1]:].tolist()
                stop = next((i for i, t in enumerate(gen) if t in self.eos), None)
                kept = gen if stop is None else gen[:stop + 1]
                text = self.tok.decode(kept, skip_special_tokens=True)
                samples.append((text, "length" if stop is None else "stop", len(kept)))
            results.append(samples)
        return results


# --------------------------------------------------------------------------- main loop

def run(cfg: Dict[str, Any], args: argparse.Namespace, backend: Any = None,
        gen_log: Path = GEN_LOG) -> None:
    """Generate all missing task sets. ``backend`` can be injected (unit tests only)."""
    spec = model_spec(cfg, args.model, args.backend)
    n = args.n or int(cfg["sampling"]["n"])
    s = dict(cfg["sampling"])
    if getattr(args, "base_seed", None) is not None:
        s["base_seed"] = int(args.base_seed)
    extra: Dict[str, Any] = {}
    if getattr(args, "temperature", None) is not None:
        s["temperature"] = float(args.temperature)
        extra["temperature"] = float(args.temperature)
    out = Path(args.out)
    guard_backend(out, args.model, args.backend, spec["revision"])
    tasks = select_tasks(read_jsonl(Path(args.tasks)), args.limit, args.conditions, args.variants)
    done = load_complete_sets(out, args.model)
    todo = [t for t in tasks if len(done.get(t["task_id"], [])) != n]
    partial = sum(1 for t in todo if t["task_id"] in done)
    print(f"{len(tasks)} tasks selected, {len(tasks) - len(todo)} complete with n={n}, "
          f"{len(todo)} to generate ({partial} have a set of another size and are regenerated whole)",
          flush=True)
    if not todo:
        return
    if backend is None:
        if not args.skip_revision_check:
            verify_model(spec["hf_id"], spec["revision"])
        if args.backend == "vllm":
            backend = VLLMBackend(spec, int(s["base_seed"]), args.tp, args.max_model_len)
        else:
            backend = HFBackend(spec)
    attempts = next_attempt(out, args.model)
    t0, n_tok, n_len, n_samples = time.perf_counter(), 0, 0, 0
    for i in range(0, len(todo), args.batch_tasks):
        chunk = todo[i:i + args.batch_tasks]
        seeds = [stable_seed(int(s["base_seed"]), t["task_id"], args.model) for t in chunk]
        prompts = [backend.prompt_text(t["user_prompt"]) for t in chunk]
        results = backend.generate(prompts, seeds, n, s)
        for t, seed, samples in zip(chunk, seeds, results):
            if len(samples) != n:
                raise RuntimeError(f"{t['task_id']}: backend returned {len(samples)} samples, wanted {n}")
            append_jsonl(out, make_rows(t["task_id"], args.model, args.backend, spec["revision"], seed,
                                        attempts.get(t["task_id"], 0), samples, extra))
            n_tok += sum(x[2] for x in samples)
            n_len += sum(x[1] == "length" for x in samples)
            n_samples += len(samples)
        el = time.perf_counter() - t0
        print(f"[{min(i + args.batch_tasks, len(todo))}/{len(todo)} tasks] {n_tok / el:.1f} tok/s, "
              f"cut by max_new_tokens: {n_len}/{n_samples} ({100 * n_len / max(n_samples, 1):.1f}%)", flush=True)
    el = time.perf_counter() - t0
    summary = {"model": args.model, "backend": args.backend, "revision": spec["revision"], "out": str(out),
               "n": n, "tasks": len(todo), "samples": n_samples, "new_tokens": n_tok,
               "seconds": round(el, 1), "tokens_per_s": round(n_tok / el, 1),
               "share_cut_by_max_new_tokens": round(n_len / max(n_samples, 1), 4), **extra}
    append_jsonl(gen_log, [summary])
    print("generation summary:", summary, flush=True)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    from src.common import load_config
    ap.add_argument("--model", required=True, choices=[m["name"] for m in load_config()["models"]])
    ap.add_argument("--backend", default="vllm", choices=["vllm", "hf"])
    ap.add_argument("--limit", type=int, default=None, help="only the first N programs (by name)")
    ap.add_argument("--n", type=int, default=None, help="samples per task (default: config)")
    ap.add_argument("--conditions", nargs="*", default=None, help="e.g. C0")
    ap.add_argument("--variants", nargs="*", default=None, help="original and/or renamed")
    ap.add_argument("--tasks", default=str(DEFAULT_TASKS))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--batch-tasks", type=int, default=40, help="tasks per generate call / write")
    ap.add_argument("--tp", type=int, default=1, help="vLLM tensor_parallel_size")
    ap.add_argument("--max-model-len", type=int, default=4096)
    ap.add_argument("--gen-log", default=str(GEN_LOG),
                    help="run-summary log (default: the first study's; v2 runs pass outputs/v2/generation_log_v2.jsonl)")
    ap.add_argument("--base-seed", type=int, default=None,
                    help="override sampling.base_seed of config.yaml (default: use the config)")
    ap.add_argument("--temperature", type=float, default=None,
                    help="override sampling.temperature (rows then carry a temperature field)")
    ap.add_argument("--skip-revision-check", action="store_true", help="offline only; not for real runs")
    args = ap.parse_args(argv)
    cfg = start_script("generate")
    run(cfg, args, gen_log=Path(args.gen_log))
    return 0


if __name__ == "__main__":
    sys.exit(main())
