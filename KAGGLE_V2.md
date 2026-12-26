# Second study: generation on Kaggle (Stage 2)

Generation is the only GPU step. It needs only the code and `outputs/v2/tasks_v2.jsonl`
(1,050 tasks, md5 `0d5372e0d9459f549e668c2da1154b55`), both committed on branch `v2-edit-scope`.
The frozen protocol is commit `52e20eb`.

Use the same setup as the first study:
- Notebook settings: **Accelerator GPU T4 x2**, **Internet on**.
- `nvidia-smi` must list two Tesla T4.
- Same pinned model revisions (`config.yaml`), vLLM 0.35.0 and torch 2.14.0 (`requirements-gpu.txt`).
- One backend (vLLM) per model and file.

Every v2 file goes to `outputs/v2/`. Generation never writes to a first-study file: the run
summaries go to `outputs/v2/generation_log_v2.jsonl` through `--gen-log`.

Expected time, from the first study's speed (about 0.25 s per sample for 7B and 0.1 s for 1.5B):
- main run: about 45 min for 7B and 18 min for 1.5B;
- seed replication: about 20 min for 7B and 8 min for 1.5B;
- plus model loading.

## Session 1 (interactive): smoke test
**Cell 1: get the code** (the branch must be pushed first).
```
!git clone -b v2-edit-scope https://github.com/Varshini-Kalikaya/APR.git /kaggle/working/esapr
%cd /kaggle/working/esapr
!git log --oneline -1
!git merge-base --is-ancestor 52e20eb HEAD && echo "frozen protocol 52e20eb is in this history"
!md5sum outputs/v2/tasks_v2.jsonl    # expect 0d5372e0d9459f549e668c2da1154b55
```

**Cell 2: restore earlier v2 outputs (resume).** Skip this in the first session. In later sessions,
first add the previous version's output as an input (Add Input -> Your Work).
```
!mkdir -p outputs/v2
!for f in smoke_raw_outputs_v2.jsonl raw_outputs_v2.jsonl raw_outputs_v2_seed43.jsonl generation_log_v2.jsonl; do \
   src=$(find /kaggle/input -path "*esapr/outputs/v2/$f" 2>/dev/null | head -1); \
   [ -n "$src" ] && cp -v "$src" outputs/v2/$f; done; true
```

**Cell 3: install.**
```
!pip install -q -r requirements.txt -r requirements-gpu.txt
!python -c "import torch, vllm; print(torch.__version__, vllm.__version__, torch.cuda.device_count(), torch.cuda.get_device_name(0))"
!python -m pytest -q tests/test_generate.py tests/test_common.py
!pip freeze > outputs/v2/pip_freeze_kaggle_v2.txt
```

**Cell 4: smoke test.** It covers 2 programs x 26 tasks, n = 2, both models, in a separate file.
```
!python -m src.generate --model qwen1_5b --backend vllm --tasks outputs/v2/tasks_v2.jsonl --limit 2 --n 2 \
    --out outputs/v2/smoke_raw_outputs_v2.jsonl --gen-log outputs/v2/generation_log_v2.jsonl
!python -m src.generate --model qwen7b --backend vllm --tasks outputs/v2/tasks_v2.jsonl --limit 2 --n 2 \
    --out outputs/v2/smoke_raw_outputs_v2.jsonl --gen-log outputs/v2/generation_log_v2.jsonl
!python -m src.check_raw_v2 --raw outputs/v2/smoke_raw_outputs_v2.jsonl --limit 2 --n 2
```
It should print `ALL COMPLETE` with 52 tasks and 104 samples per model. **Paste the output of
Cells 3 and 4 to Claude and wait**, then download `outputs/v2/smoke_raw_outputs_v2.jsonl`.

## Session 2 (Save Version -> Save & Run All (Commit)): main run and seed replication
Put Cells 1, 2 and 3 first, then:

**Cell 5: main run.** It covers all 1,050 tasks, n = 10, both models, with base seed 42 from the config.
```
!python -m src.generate --model qwen1_5b --backend vllm --tasks outputs/v2/tasks_v2.jsonl \
    --out outputs/v2/raw_outputs_v2.jsonl --gen-log outputs/v2/generation_log_v2.jsonl
!python -m src.generate --model qwen7b --backend vllm --tasks outputs/v2/tasks_v2.jsonl \
    --out outputs/v2/raw_outputs_v2.jsonl --gen-log outputs/v2/generation_log_v2.jsonl
```

**Cell 6: seed replication.** It covers 6 conditions x 80 = 480 tasks, base seed 43, in a separate file.
```
!python -m src.generate --model qwen1_5b --backend vllm --tasks outputs/v2/tasks_v2.jsonl --base-seed 43 \
    --conditions B_C0 B_C3 B_NT S_ONE S_WIDE S_STYLE \
    --out outputs/v2/raw_outputs_v2_seed43.jsonl --gen-log outputs/v2/generation_log_v2.jsonl
!python -m src.generate --model qwen7b --backend vllm --tasks outputs/v2/tasks_v2.jsonl --base-seed 43 \
    --conditions B_C0 B_C3 B_NT S_ONE S_WIDE S_STYLE \
    --out outputs/v2/raw_outputs_v2_seed43.jsonl --gen-log outputs/v2/generation_log_v2.jsonl
```

**Cell 7: check and save.**
```
!python -m src.check_raw_v2 --raw outputs/v2/raw_outputs_v2.jsonl
!python -m src.check_raw_v2 --raw outputs/v2/raw_outputs_v2_seed43.jsonl --base-seed 43 \
    --conditions B_C0 B_C3 B_NT S_ONE S_WIDE S_STYLE
!cat outputs/v2/generation_log_v2.jsonl
!cd /kaggle/working && zip -qr esapr_v2_outputs_$(date +%Y%m%d_%H%M).zip esapr/outputs/v2 && ls -lh *.zip
```
Expected:
- main run: 1,050 tasks and 10,500 samples per model;
- replication: 480 tasks and 4,800 samples per model;
- both checks print `ALL COMPLETE`.

If the version stops before the end, every finished task set is already on disk. Make a new version
with Cell 2 restoring the files, and generation continues with the missing tasks only.

Download the zip and unpack only its `outputs/v2/` files into the local repo. Do not copy any
first-study file back.

## Afterwards, on the laptop (Stage 2, CPU)
```
python -m src.run_tests --raw outputs/v2/raw_outputs_v2.jsonl --tasks outputs/v2/tasks_v2.jsonl --out outputs/v2/test_results_v2.jsonl
python -m src.run_tests --raw outputs/v2/raw_outputs_v2_seed43.jsonl --tasks outputs/v2/tasks_v2.jsonl --out outputs/v2/test_results_v2_seed43.jsonl
python -m src.oracle v2
python -m src.oracle v2 --raw outputs/v2/raw_outputs_v2_seed43.jsonl --results outputs/v2/test_results_v2_seed43.jsonl
python -m src.metrics_v2
python -m src.metrics_v2 --raw outputs/v2/raw_outputs_v2_seed43.jsonl --results outputs/v2/test_results_v2_seed43.jsonl --out outputs/v2/metrics_v2_seed43.csv
python -m src.analyze_v2 run
python -m src.audit
```
