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

# Stage 3: second model family, temperature 0.2, must-change prompt

Protocol: PROTOCOL_V2.md, section "Stage 3", committed before any Stage 3 sample. New files go to
`outputs/v2/stage3/` only. Same notebook settings (**GPU T4 x2**, **Internet on**), same
requirements. New: `outputs/v2/tasks_v2_stage3.jsonl` (160 must-change tasks, md5
`b58e0eaa76962a0eddecd31503f08297`). DeepSeek-Coder-6.7B runs unquantised with `--tp 2` (both T4s).

| Run | Models | Cells | Tasks per model | Samples per model | File |
|---|---|---|---|---|---|
| Second family | deepseek1_3b, deepseek6_7b | B_C0 B_C3 B_NT B_KEEP S_ONE S_WIDE S_STYLE | 560 | 5,600 | `raw_family.jsonl` |
| Temperature 0.2 | qwen1_5b, qwen7b | B_C0 B_C3 S_WIDE S_STYLE | 320 | 3,200 | `raw_t02.jsonl` |
| Must-change | qwen1_5b, qwen7b | B_C0_MUST B_C3_MUST | 160 | 1,600 | `raw_must.jsonl` |

## Session S3-1 (interactive): smoke test
**Cell 1: get the code.**
```
!git clone -b v2-edit-scope https://github.com/Varshini-Kalikaya/APR.git /kaggle/working/esapr
%cd /kaggle/working/esapr
!git log --oneline -1
!grep -c "## Stage 3 (written after" PROTOCOL_V2.md      # expect 1
!md5sum outputs/v2/tasks_v2.jsonl outputs/v2/tasks_v2_stage3.jsonl
# expect 0d5372e0d9459f549e668c2da1154b55 and b58e0eaa76962a0eddecd31503f08297
```

**Cell 2: restore earlier Stage 3 outputs (resume only; skip in the first session).**
```
!mkdir -p outputs/v2/stage3
!for f in smoke_family.jsonl smoke_t02.jsonl smoke_must.jsonl raw_family.jsonl raw_t02.jsonl raw_must.jsonl generation_log_stage3.jsonl; do \
   src=$(find /kaggle/input -path "*esapr/outputs/v2/stage3/$f" 2>/dev/null | head -1); \
   [ -n "$src" ] && cp -v "$src" outputs/v2/stage3/$f; done; true
!wc -l outputs/v2/stage3/*.jsonl 2>/dev/null; true
```

**Cell 3: install.**
```
!pip install -q -r requirements.txt -r requirements-gpu.txt
!python -c "import torch, vllm; print(torch.__version__, vllm.__version__, torch.cuda.device_count(), torch.cuda.get_device_name(0))"
!python -m pytest -q tests/test_generate.py tests/test_common.py
!mkdir -p outputs/v2/stage3 && pip freeze > outputs/v2/stage3/pip_freeze_kaggle_stage3.txt
```

**Cell 4: the DeepSeek prompt as the model sees it** (one task, rendered by the pinned chat template).
```
!python -c "import json; from transformers import AutoTokenizer; from src.prompts import chat_messages; \
t = AutoTokenizer.from_pretrained('deepseek-ai/deepseek-coder-6.7b-instruct', revision='e5d64addd26a6a1db0f9b863abf6ee3141936807'); \
task = next(json.loads(l) for l in open('outputs/v2/tasks_v2.jsonl', encoding='utf-8') if '|B_C3|' in l); \
print(t.apply_chat_template(chat_messages(task['user_prompt']), tokenize=False, add_generation_prompt=True))"
```

**Cell 5: smoke test** (2 programs, n = 2, every new run, separate files).
```
!python -m src.generate --model deepseek1_3b --backend vllm --tasks outputs/v2/tasks_v2.jsonl --limit 2 --n 2 \
    --conditions B_C0 B_C3 B_NT B_KEEP S_ONE S_WIDE S_STYLE \
    --out outputs/v2/stage3/smoke_family.jsonl --gen-log outputs/v2/stage3/generation_log_stage3.jsonl
!python -m src.generate --model deepseek6_7b --backend vllm --tp 2 --tasks outputs/v2/tasks_v2.jsonl --limit 2 --n 2 \
    --conditions B_C0 B_C3 B_NT B_KEEP S_ONE S_WIDE S_STYLE \
    --out outputs/v2/stage3/smoke_family.jsonl --gen-log outputs/v2/stage3/generation_log_stage3.jsonl
!for m in qwen1_5b qwen7b; do python -m src.generate --model $m --backend vllm --tasks outputs/v2/tasks_v2.jsonl --limit 2 --n 2 \
    --conditions B_C0 B_C3 S_WIDE S_STYLE --temperature 0.2 \
    --out outputs/v2/stage3/smoke_t02.jsonl --gen-log outputs/v2/stage3/generation_log_stage3.jsonl; done
!for m in qwen1_5b qwen7b; do python -m src.generate --model $m --backend vllm --tasks outputs/v2/tasks_v2_stage3.jsonl --limit 2 --n 2 \
    --out outputs/v2/stage3/smoke_must.jsonl --gen-log outputs/v2/stage3/generation_log_stage3.jsonl; done
!python -m src.check_raw_v2 --raw outputs/v2/stage3/smoke_family.jsonl --models deepseek1_3b deepseek6_7b --limit 2 --n 2 \
    --conditions B_C0 B_C3 B_NT B_KEEP S_ONE S_WIDE S_STYLE
!python -m src.check_raw_v2 --raw outputs/v2/stage3/smoke_t02.jsonl --limit 2 --n 2 --conditions B_C0 B_C3 S_WIDE S_STYLE --temperature 0.2
!python -m src.check_raw_v2 --raw outputs/v2/stage3/smoke_must.jsonl --tasks outputs/v2/tasks_v2_stage3.jsonl --limit 2 --n 2
```
Expected: `ALL COMPLETE` three times: 28 tasks and 56 samples per DeepSeek model, 16 tasks and 32
samples per Qwen model at temperature 0.2, 8 tasks and 16 samples per Qwen model with the
must-change line. **Paste the output of Cells 3, 4 and 5 to Claude and wait.**

## Session S3-2 (Save Version -> Save & Run All (Commit)): full runs
Put Cells 1, 2 and 3 first, then:

**Cell 6: second model family.**
```
!python -m src.generate --model deepseek1_3b --backend vllm --tasks outputs/v2/tasks_v2.jsonl \
    --conditions B_C0 B_C3 B_NT B_KEEP S_ONE S_WIDE S_STYLE \
    --out outputs/v2/stage3/raw_family.jsonl --gen-log outputs/v2/stage3/generation_log_stage3.jsonl
!python -m src.generate --model deepseek6_7b --backend vllm --tp 2 --tasks outputs/v2/tasks_v2.jsonl \
    --conditions B_C0 B_C3 B_NT B_KEEP S_ONE S_WIDE S_STYLE \
    --out outputs/v2/stage3/raw_family.jsonl --gen-log outputs/v2/stage3/generation_log_stage3.jsonl
```

**Cell 7: temperature 0.2 and must-change.**
```
!for m in qwen1_5b qwen7b; do python -m src.generate --model $m --backend vllm --tasks outputs/v2/tasks_v2.jsonl \
    --conditions B_C0 B_C3 S_WIDE S_STYLE --temperature 0.2 \
    --out outputs/v2/stage3/raw_t02.jsonl --gen-log outputs/v2/stage3/generation_log_stage3.jsonl; done
!for m in qwen1_5b qwen7b; do python -m src.generate --model $m --backend vllm --tasks outputs/v2/tasks_v2_stage3.jsonl \
    --out outputs/v2/stage3/raw_must.jsonl --gen-log outputs/v2/stage3/generation_log_stage3.jsonl; done
```

**Cell 8: check and save.**
```
!python -m src.check_raw_v2 --raw outputs/v2/stage3/raw_family.jsonl --models deepseek1_3b deepseek6_7b \
    --conditions B_C0 B_C3 B_NT B_KEEP S_ONE S_WIDE S_STYLE
!python -m src.check_raw_v2 --raw outputs/v2/stage3/raw_t02.jsonl --conditions B_C0 B_C3 S_WIDE S_STYLE --temperature 0.2
!python -m src.check_raw_v2 --raw outputs/v2/stage3/raw_must.jsonl --tasks outputs/v2/tasks_v2_stage3.jsonl
!cat outputs/v2/stage3/generation_log_stage3.jsonl
!cd /kaggle/working && zip -qr esapr_stage3_outputs_$(date +%Y%m%d_%H%M).zip esapr/outputs/v2/stage3 && ls -lh *.zip
```
Expected `ALL COMPLETE` three times: 560 tasks / 5,600 samples per DeepSeek model; 320 / 3,200 and
160 / 1,600 per Qwen model. If the version stops early, add its output as an input, keep Cell 2,
and commit a new version: only missing tasks are generated.

## Afterwards, on the laptop (Stage 3, CPU)
```
python -m src.run_tests --raw outputs/v2/stage3/raw_family.jsonl --tasks outputs/v2/tasks_v2.jsonl --out outputs/v2/stage3/test_results_family.jsonl
python -m src.run_tests --raw outputs/v2/stage3/raw_t02.jsonl --tasks outputs/v2/tasks_v2.jsonl --out outputs/v2/stage3/test_results_t02.jsonl
python -m src.run_tests --raw outputs/v2/stage3/raw_must.jsonl --tasks outputs/v2/tasks_v2_stage3.jsonl --out outputs/v2/stage3/test_results_must.jsonl
python -m src.oracle v2 --raw outputs/v2/stage3/raw_family.jsonl --results outputs/v2/stage3/test_results_family.jsonl
python -m src.oracle v2 --raw outputs/v2/stage3/raw_t02.jsonl --results outputs/v2/stage3/test_results_t02.jsonl
python -m src.oracle v2 --raw outputs/v2/stage3/raw_must.jsonl --results outputs/v2/stage3/test_results_must.jsonl --tasks outputs/v2/tasks_v2_stage3.jsonl
python -m src.metrics_v2 --raw outputs/v2/stage3/raw_family.jsonl --results outputs/v2/stage3/test_results_family.jsonl --out outputs/v2/stage3/metrics_family.csv
python -m src.metrics_v2 --raw outputs/v2/stage3/raw_t02.jsonl --results outputs/v2/stage3/test_results_t02.jsonl --out outputs/v2/stage3/metrics_t02.csv
python -m src.metrics_v2 --raw outputs/v2/stage3/raw_must.jsonl --results outputs/v2/stage3/test_results_must.jsonl --tasks outputs/v2/tasks_v2_stage3.jsonl --out outputs/v2/stage3/metrics_must.csv
python -m src.analyze_v2 stage3
python -m src.audit
```

# Stage 5: confirmatory GitHub bug set

Stage 5 starts only after the public registration commit is older than the first generated patch.
Do not generate until `outputs/v2/tasks_v2_stage5.jsonl` contains 150 distinct repository bugs and
the repository test/oracle validation has passed.

The current task file contains 26 structurally validated bugs (52 tasks), not the registered 150.
Do not generate until repository test validation reaches 150 bugs. Once the task file is frozen:

```text
python -m src.generate --model qwen7b --backend vllm \
  --tasks outputs/v2/tasks_v2_stage5.jsonl \
  --out outputs/v2/stage5/raw_stage5_qwen7b.jsonl \
  --gen-log outputs/v2/stage5/generation_log_stage5.jsonl
python -m src.check_raw_v2 --raw outputs/v2/stage5/raw_stage5_qwen7b.jsonl \
  --tasks outputs/v2/tasks_v2_stage5.jsonl
```

Importable Kaggle files:

- [KAGGLE_STAGE5_QWEN7B.ipynb](KAGGLE_STAGE5_QWEN7B.ipynb)
- [KAGGLE_STAGE5_QWEN7B.txt](KAGGLE_STAGE5_QWEN7B.txt)
