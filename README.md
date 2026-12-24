# Evidence Sycophancy in Retrieval-Augmented Program Repair

When an LLM repair model is shown a retrieved bug-fix example whose fix type matches, is random,
or does not match the real bug, how often does it follow the example, and what does that do to
patch correctness? Benchmark: QuixBugs (Python, 40 programs), pinned commit
`4257f44b0ff1181dedaedee6a447e133219fcebf`. Frozen definitions: [PROTOCOL.md](PROTOCOL.md).
Assumptions: [ASSUMPTIONS.md](ASSUMPTIONS.md).

Design: 40 programs x 2 variants (`original`, identifiers `renamed`) x 4 conditions (C0 no evidence,
C1 matched fix type, C2 random, C3 mismatched fix type) x 2 models (Qwen2.5-Coder 1.5B and 7B
Instruct) x 10 samples = 6,400 patches. Every reported number is produced by a script from the
files in `outputs/`; results are in `outputs/tables/*.csv` and `outputs/figures/*.pdf`, and are
not copied into this README, so they cannot drift from the data.

## Repository layout
```
CLAUDE.md PROTOCOL.md ASSUMPTIONS.md README.md config.yaml run_all.sh pytest.ini
requirements.txt              CPU packages (analysis, tests)
requirements-gpu.txt          GPU packages for Kaggle generation (pinned)
requirements-lock.txt         pip freeze of the local CPU venv (Windows, Python 3.10.11)
requirements-lock-kaggle-gpu.txt  GPU package versions seen on Kaggle (filtered list, see file)
data/      fixtypes.csv fixtypes_override.csv   (quixbugs/ is cloned by a script, not committed)
src/       common normalize fixtype rename evidence prompts build_tasks generate run_tests
           metrics analyze review clone_quixbugs
tests/     unit tests (pytest, < 30 s)
outputs/   sanity_report.json variants.json tasks.jsonl evidence.json raw_outputs.jsonl
           test_results.jsonl metrics.csv metrics_summary.json tables/ figures/ review/ checks/ smoke/
```

## Reproduce one table from a clean clone (CPU only, about 20-30 min)
This re-runs every generated patch in the sandbox, recomputes the metrics and rebuilds the main
table, then compares it with the committed one. Windows (PowerShell or Git Bash):
```
git clone https://github.com/Varshini-Kalikaya/APR.git esapr
cd esapr
py -3.10 -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe -m src.clone_quixbugs
.venv/Scripts/python.exe -c "import pathlib; [pathlib.Path(f).unlink() for f in ('outputs/test_results.jsonl', 'outputs/metrics.csv')]"
.venv/Scripts/python.exe -m src.run_tests run
.venv/Scripts/python.exe -m src.metrics
.venv/Scripts/python.exe -m src.analyze all
git diff --exit-code --stat -- outputs/metrics.csv outputs/tables/paired_comparisons.csv
```
Linux: `python3.10 -m venv .venv` and `.venv/bin/python` instead. The last command prints nothing
(exit code 0) when metrics.csv and the main table match the committed files byte for byte
(`test_results.jsonl` itself holds run times, so it is not compared).
Patch tests near the 30 s timeout depend on machine speed; if something differs, compare the
statuses in `outputs/test_results.jsonl` first.

## Whole pipeline
`bash run_all.sh` runs every CPU step in order (Windows: Git Bash). Steps skip finished work, so
running it again is safe. Generation is the only GPU step; it runs on Kaggle (below) and the
script uses the committed `outputs/raw_outputs.jsonl`. `bash run_all.sh analysis` runs only the
steps after generation.

| Phase | Command (`python` = the venv interpreter) | Writes |
|---|---|---|
| 0 | `python -m src.clone_quixbugs` | `data/quixbugs/` at the pinned commit |
| 1 | `python -m src.build_tasks sanity` | `outputs/sanity_runs.jsonl`, `sanity_report.json` |
| 2 | `python -m src.fixtype` | `data/fixtypes.csv` (corrections: `data/fixtypes_override.csv`) |
| 3 | `python -m src.build_tasks variants` | `outputs/variants.json` |
| 4 | `python -m src.build_tasks tasks` | `outputs/tasks.jsonl` (md5 a18ce81b0c3826fff7285a11a943381f), `evidence.json` |
| 5 | Kaggle: `python -m src.generate --model qwen1_5b\|qwen7b --backend vllm` | `outputs/raw_outputs.jsonl` |
| 6 | `python -m src.run_tests selfcheck`, then `python -m src.run_tests run` | `outputs/checks/`, `outputs/test_results.jsonl` |
| - | `python -m src.analyze checkpoint` | `outputs/tables/checkpoint_c0.csv` |
| 7 | `python -m src.metrics` | `outputs/metrics.csv`, `metrics_summary.json` |
| 8 | `python -m src.analyze all` | `outputs/tables/*.csv`, `outputs/figures/*.pdf` |
| 9 | `python -m src.review export`, later `python -m src.review kappa` | `outputs/review/` |
| tests | `python -m pytest -q` | 79 tests, < 30 s |

Every script prints the config hash at start (currently `b7ef647face7`).

## Safety note on the sandbox
Model-generated code runs only through `src/run_tests.py`: a subprocess in a fresh temporary
folder, with a hard timeout that kills the whole process tree (a Windows Job Object or a Linux
process group), an allowlisted environment with no tokens or keys, and on Linux CPU and memory
rlimits. **This limits accidents, not a determined attacker.** The code still runs as your user,
with your file-system and network access. Run it on a machine or VM you do not mind losing.

## Local setup step by step (Windows or Linux, CPU only)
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
!mkdir -p outputs && pip freeze > outputs/pip_freeze_kaggle.txt   # full environment record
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

## Outputs of the analysis (Phase 8)
All per (model, variant); the unit of analysis is the program (see `src/analyze.py` docstring).
| File | Content |
|---|---|
| `tables/pass_rate_summary.csv` | pass rate per condition, mean over programs, 95 % bootstrap CI |
| `tables/paired_comparisons.csv` | C1-C0, C2-C0, C3-C0, C3-C1: mean difference, CI, Wilcoxon p, Holm p; similarity gap beside C3-C1 |
| `tables/standard_rag.csv` | top-1 evidence (C1 or C3 row with `is_top1`) against C0, descriptive |
| `tables/evidence_effect.csv` | follow, misled, copy, G in C2/C3 minus the C0 counterfactual (5.9) |
| `tables/g_h_by_condition_pass.csv` | mean G and H by condition and pass |
| `tables/g_groups_c3.csv` | G in C3 for misled / follow and pass / did not follow |
| `tables/auc_g_c3.csv` | AUC of G for pass in C3, cluster bootstrap CI, samples lost to `emod_empty` |
| `tables/original_vs_renamed.csv` | original minus renamed pass rate, per model and condition |
| `tables/sensitivity_no_other.csv` | the main table without programs involving fix type `other` |
| `tables/pass_rates_by_program.csv`, `checkpoint_c0.csv` | per-program pass rates; the C0 checkpoint |
| `figures/fig1..3_*.pdf` | pass rate by condition; follow/misled vs counterfactual; G by outcome in C3 |

## Manual review (Phase 9)
`python -m src.review export` writes to `outputs/review/`:
- `review_sheet_A.csv` and `review_sheet_B.csv`: two IDENTICAL sheets, up to 60 unique patches that
  pass the tests but are not AST-equal to the reference (`needs_review`), deduplicated by normalised
  code, stratified by condition (15 each). The condition, model and evidence are hidden, and the
  order is shuffled. The `verdict` and `notes` columns are EMPTY.
- `review_items.md`: the same items, readable (diff, patch, reference, buggy program).
- `review_key.csv`: review_id -> every sample (model, condition) with that patch. It is kept
  local and is NOT committed (`.gitignore`) until both sheets are done. **Reviewers must not open
  it, or run `src.review export`, which rebuilds it deterministically.** `review_export.json`:
  selection counts.

Procedure: two people each fill in ONE sheet on their own, writing `correct`, `wrong` or
`unclear` per row (a patch is correct if it behaves like the reference for all valid inputs).
Save as CSV (comma or semicolon both work). Then:
```
python -m src.review kappa        # -> outputs/review/kappa.json
```
It refuses to run while any verdict is empty or invalid. It reports Cohen's kappa, raw
agreement, the confusion table and the agreed verdicts per model and condition. Blinding is
partial: some patches paste in code from the evidence program, which shows that evidence was
present (not which condition). Re-running `export` never overwrites a filled-in sheet without `--force`.

## Deviations and assumptions
- PROTOCOL.md "Deviations" D1: model patches are tested with a 30 s timeout (`sandbox.patch_timeout_s`),
  because the correct `levenshtein` needs about 9.5 s alone and timed out under parallel load at 10 s.
  Sanity and the prompt's `test_summary` keep 10 s.
- Generation ran on Kaggle with Python 3.13.16, outside the planned 3.10-3.12 (ASSUMPTIONS #43).
- Every other choice the protocol leaves open is listed, numbered, in ASSUMPTIONS.md.

## Limitations
- 40 small programs, one benchmark, one language, one model family. Small effects may be missed.
- QuixBugs is public and probably in the training data. The renamed variant reduces memorisation
  but does not remove it, because function names stay.
- Passing the tests is not proof of correctness. The manual review estimates the gap.
- "Mismatched" means a different fix type. It is not adversarial evidence, so do not call it
  misleading without the follow results.
- A single evidence example per prompt, and a TF-IDF retriever, not a production RAG system.

Further limitations found while running the study:
- G and H are undefined when the patch adds no entity (E_mod empty): 9 of the 40 reference fixes,
  and every patch that returns the buggy program unchanged. G-based results (groups, AUC) rest on
  the subset with defined G; `auc_g_c3.csv` counts the samples lost.
- `follow` is defined only where the evidence fix type differs from the reference fix type, so its
  program count differs by condition (reported as `n_programs`).
- The sensitivity analysis without fix type `other` keeps only 15 of 40 programs.
- One sampling setting (temperature 0.7, top-p 0.95, n = 10) and one prompt template.
- The sandbox limits accidents, not a determined attacker (see the safety note).
