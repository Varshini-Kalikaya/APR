# Evidence Sycophancy in Retrieval-Augmented Program Repair

When an LLM repair model is shown a retrieved bug-fix example whose fix type matches, is random,
or does not match the real bug, how often does it follow the example, and what does that do to
patch correctness? Benchmark: QuixBugs (Python, 40 programs), pinned commit
`4257f44b0ff1181dedaedee6a447e133219fcebf`. Frozen definitions: [PROTOCOL.md](PROTOCOL.md).
Assumptions: [ASSUMPTIONS.md](ASSUMPTIONS.md).

> This README is completed in Phase 9. Sections below cover what exists so far.

## Safety note on the sandbox
Model-generated code runs only through `src/run_tests.py`: a subprocess in a fresh temporary
folder, with a hard timeout that kills the whole process tree (a Windows Job Object or a Linux
process group), an allowlisted environment with no tokens or keys, and on Linux CPU and memory
rlimits. **This limits accidents, not a determined attacker.** The code still runs as your user,
with your file-system and network access. Run it on a machine or VM you do not mind losing.

## Local setup (Windows or Linux, CPU only)
```
py -3.10 -m venv .venv                                   # Linux: python3.10 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m src.clone_quixbugs           # pinned QuixBugs into data/quixbugs
.venv\Scripts\python.exe -m src.build_tasks sanity       # Phase 1
.venv\Scripts\python.exe -m src.fixtype                  # Phase 2
.venv\Scripts\python.exe -m src.build_tasks variants     # Phase 3
.venv\Scripts\python.exe -m src.build_tasks tasks        # Phase 4 -> outputs/tasks.jsonl
.venv\Scripts\python.exe -m pytest -q tests              # unit tests (< 30 s)
```

## Generation on Kaggle (Phase 5)
Generation needs only the code and `outputs/tasks.jsonl` (committed). It does not need QuixBugs.
Notebook settings: **Accelerator GPU T4 x2**, **Internet on** (both need a phone-verified Kaggle account).
After changing them, restart the session; `nvidia-smi` must list two Tesla T4 before you go on.
Tested on Kaggle with Python 3.13.16, vLLM 0.35.0 and torch 2.14.0 (`requirements-gpu.txt`). Run one cell after another.

**Cell 1: get the code.** Use either a Git remote of this repo or a Kaggle Dataset uploaded from
a zip of the repo.
```
# a) from a Git remote (public repo; a private one needs a token in Kaggle Secrets):
!git clone https://github.com/Varshini-Kalikaya/APR.git /kaggle/working/esapr
# b) or from a Kaggle Dataset named esapr-code holding the repo folder:
# !cp -r /kaggle/input/esapr-code/evidence-sycophancy-apr /kaggle/working/esapr
%cd /kaggle/working/esapr
!git log --oneline -1 2>/dev/null; md5sum outputs/tasks.jsonl   # expect a18ce81b0c3826fff7285a11a943381f
```

**Cell 2: restore earlier outputs (resume).** Add the output of the previous notebook version as
an input first (Add Input -> Your Work). Generation skips every task that already has a complete set.
```
!mkdir -p outputs
!for f in raw_outputs.jsonl smoke_raw_outputs.jsonl generation_log.jsonl; do \
   src=$(ls /kaggle/input/*/esapr/outputs/$f 2>/dev/null | head -1); \
   [ -n "$src" ] && cp -v "$src" outputs/$f; done; true
```

**Cell 3: install.**
```
!pip install -q -r requirements.txt -r requirements-gpu.txt
!python -c "import torch; print(torch.__version__, torch.cuda.device_count(), torch.cuda.get_device_name(0))"
!python -m pytest -q tests/test_generate.py tests/test_common.py
```

**Cell 4: run.** Smoke test first (Phase 5 acceptance): 3 programs x 2 variants x 4 conditions,
n = 2, small model, written to a separate file.
```
!python -m src.generate --model qwen1_5b --backend vllm --limit 3 --n 2 --out outputs/smoke_raw_outputs.jsonl
# If vLLM fails on the T4 (compute capability 7.5), use the transformers backend instead:
# !python -m src.generate --model qwen1_5b --backend hf --limit 3 --n 2 --out outputs/smoke_raw_outputs.jsonl
```
Checkpoint run (C0 only, both variants, n = 10, both models), then the full run:
```
!python -m src.generate --model qwen1_5b --backend vllm --conditions C0
!python -m src.generate --model qwen7b   --backend vllm --conditions C0
!python -m src.generate --model qwen1_5b --backend vllm      # full: all remaining tasks
!python -m src.generate --model qwen7b   --backend vllm
```
Keep one backend per model for the whole study: the script refuses to mix backends or revisions
of a model in one output file. Each task's samples are written in one append with fsync, so an
interrupted run loses at most the batch in progress.

**Cell 5: save outputs so a session timeout loses nothing.** Everything is written under
`/kaggle/working/esapr/outputs`. Make a copy that is easy to download and attach to the next version:
```
!cd /kaggle/working && zip -qr esapr_outputs_$(date +%Y%m%d_%H%M).zip esapr/outputs && ls -lh *.zip
```
Then **Save Version -> Save & Run All (Commit)**. A committed version keeps `/kaggle/working`
as its output; an interactive session does not after it times out. For long runs, use the commit
mode and split the work (for example `--conditions C0 C1` in one version and `C2 C3` in the next),
so each version finishes well inside Kaggle's time limit. Then resume with Cell 2.

## Reproducibility notes
- Model revisions are pinned in `config.yaml` and checked against the Hugging Face Hub before
  loading. Every output row stores `backend` and `revision`.
- Seeds: per-task seed `(42 + int(md5(task_id + model)[:8], 16)) % 2**31`. GPU sampling with vLLM
  can still differ slightly between hardware or library versions. Same seed, same machine and same
  versions is the reproducibility unit; the raw outputs are kept so that tests and analysis are
  exactly reproducible from them.
- The `knapsack` and `levenshtein` test files each skip one slow case (upstream QuixBugs
  behaviour, unchanged).
