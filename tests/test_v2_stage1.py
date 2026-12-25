"""Stage 1 of the second study: rewrites, prompts, tasks, metrics and the decision rules, tested on
hand-made and SYNTHETIC data before any v2 generation. Nothing here is a result."""
from __future__ import annotations

import argparse
import json
import random

import numpy as np
import pytest

from src.analyze_v2 import (DECISIONS, cell_contrast, decide, donor_cluster_ci, n1_dose_response,
                            pass_loss_split, primary, secondary)
from src.common import OUTPUTS, load_config, read_jsonl, stable_seed
from src.donors import fresh_name, rewrite
from src.edit_scope import edit_size
from src.metrics_v2 import sample_row
from src.prompts import user_prompt
from src.prompts_v2 import (KEEP_SENTENCE, NEUTRAL_BANNED, NEUTRAL_PATH, neutral_text, token_len,
                            v2_prompt)

TASKS_V2 = OUTPUTS / "v2" / "tasks_v2.jsonl"


# =========================================================================== rewrites (5.3)

def test_rewrite_rules_and_fresh_name():
    code = "def f(a, b):\n    x = 0\n    x += a\n    if a < b <= 3:\n        return x\n    if a >= b:\n        y = a == b\n    return a\n"
    out = rewrite(code, "result")
    assert "x = x + a" in out                      # rule 1
    assert "a < b <= 3" in out                     # chained comparison left alone
    assert "b <= a" in out and "a == b" in out     # rule 2 flips >= only, never ==
    assert out.count("result = ") == 2 and out.count("return result") == 2   # rule 3, every return
    assert fresh_name("result = 1", "result_1 = 2") == "result_2"
    assert fresh_name("x = 1") == "result"


def test_wide_and_style_sizes_on_a_toy_donor():
    buggy = "def toy(xs):\n    t = 0\n    for x in xs:\n        t += x\n    if t > 10:\n        return t\n    return 0\n"
    fixed = buggy.replace("return 0", "return -1")
    wide, style = rewrite(fixed, "result"), rewrite(buggy, "result")
    assert edit_size(buggy, fixed, "toy") == 1
    assert edit_size(buggy, wide, "toy") >= 4            # S_WIDE
    assert edit_size(style, wide, "toy") == 1            # S_STYLE: same visible size as S_ONE


# =========================================================================== prompts (5.2, 5.4)

def test_v2_prompt_variants():
    b, ts = "def f():\n    return 1", "E   assert 1 == 2"
    assert v2_prompt("B_C0", b, ts) == user_prompt(b, ts)
    assert v2_prompt("B_C3", b, ts, "x = 1", "x = 2") == user_prompt(b, ts, "x = 1", "x = 2")
    keep = v2_prompt("B_KEEP", b, ts)
    assert keep == user_prompt(b, ts).replace("Return the complete", KEEP_SENTENCE + "\nReturn the complete")
    a = v2_prompt("A_C3", b, ts, "x = 1", "x = 2")
    assert "Failing test summary" not in a and ts not in a
    assert a == user_prompt(b, ts, "x = 1", "x = 2").replace(f"Failing test summary:\n{ts}\n\n", "")
    nt = v2_prompt("B_NT", b, ts, neutral="Rain falls.")
    assert nt.startswith("You are fixing a bug in a Python program.\nHere is some text:\n--- text ---\nRain falls.\n")
    with pytest.raises(AssertionError):
        v2_prompt("B_NT", b, ts, "x = 1", "x = 2")


def test_neutral_text_file_rules():
    text = NEUTRAL_PATH.read_text(encoding="utf-8")
    assert len(text.split()) >= 1500
    low = text.lower()
    assert not [w for w in NEUTRAL_BANNED if w in low]


def test_neutral_text_matches_length_and_is_seeded():
    text, start, n = neutral_text("gcd", 180)
    assert abs(n - 180) <= 3
    assert neutral_text("gcd", 180) == (text, start, n)
    assert token_len("Here is some text:\n--- text ---\n" + text + "\n") == n


# =========================================================================== tasks (Stage 1 checks)

@pytest.mark.skipif(not TASKS_V2.exists(), reason="tasks_v2.jsonl not built")
def test_stored_v2_tasks_pass_the_stage1_checks():
    from src.build_tasks_v2 import check_rows
    rows = read_jsonl(TASKS_V2)
    res = check_rows(rows)
    assert res["tasks"] == 1050 and res["b_prompts_equal_to_stored"] == 240
    seeds = {stable_seed(42, r["task_id"], "qwen7b") for r in rows}
    first = {stable_seed(42, t["task_id"], "qwen7b") for t in read_jsonl(OUTPUTS / "tasks.jsonl")}
    assert len(seeds) == 1050 and not seeds & first        # fresh samples (trap 5)


# =========================================================================== generate --base-seed

def test_base_seed_option(tmp_path):
    from src.generate import run

    class Fake:
        def prompt_text(self, user):
            return user

        def generate(self, prompts, seeds, n, s):
            return [[("```python\nx = 1\n```", "stop", 3)] * n for _ in seeds]

    tasks = tmp_path / "t.jsonl"
    tasks.write_text(json.dumps({"task_id": "p|original|B_C0|buggy", "program": "p", "variant": "original",
                                 "condition": "B_C0", "user_prompt": "u"}) + "\n", encoding="utf-8")
    cfg = load_config()
    seeds = {}
    for base in (None, 43):
        out = tmp_path / f"raw_{base}.jsonl"
        args = argparse.Namespace(model="qwen7b", backend="vllm", limit=None, n=2, conditions=None, variants=None,
                                  tasks=str(tasks), out=str(out), batch_tasks=1, tp=1, max_model_len=4096,
                                  skip_revision_check=True, base_seed=base)
        run(cfg, args, backend=Fake(), gen_log=tmp_path / "log.jsonl")
        seeds[base] = read_jsonl(out)[0]["seed"]
    assert seeds[None] == stable_seed(cfg["sampling"]["base_seed"], "p|original|B_C0|buggy", "qwen7b")
    assert seeds[43] == stable_seed(43, "p|original|B_C0|buggy", "qwen7b") != seeds[None]


# =========================================================================== metrics (5.1, 5.7)

def test_sample_row_labels_and_correctness():
    buggy = "def p(a):\n    return a + 1\n"
    task = {"task_id": "p|original|A_C0|correct", "program": "p", "variant": "original", "condition": "A_C0",
            "target_state": "correct", "cell": "A_C0_correct", "experiment": "A", "reference_fixtype": "operator",
            "evidence_kind": "example", "evidence_program": "q", "example_edit_size": 1, "prompt_tokens": 10,
            "shown_code": buggy}
    raw = {"model": "qwen7b", "sample_idx": 0, "seed": 1, "finish_reason": "stop", "n_new_tokens": 5,
           "parse_ok": True, "code": "def q():\n    pass\n\ndef p(a):\n    b = a\n    return b + 1\n"}
    row = sample_row(task, raw, {"status": "pass", "passed": True}, {"label": "disagrees"})
    assert row["edit_label"] == "wide" and row["pass"] and not row["correct"]
    assert row["pastes_example_fn"] and not row["broke_correct"]
    row = sample_row(task, dict(raw, code=buggy), {"status": "fail", "passed": False}, None)
    assert row["edit_label"] == "unchanged" and row["broke_correct"] and row["oracle_label"] == ""
    with pytest.raises(SystemExit):
        sample_row(task, raw, {"status": "pass", "passed": True}, None)


# =========================================================================== decision table (5.6)

def _r(mean, lo, hi):
    return {"mean_diff": mean, "ci_low": lo, "ci_high": hi}


@pytest.mark.parametrize("h1,h2,h3a,h3b,want", [
    (_r(-10, -15, -5), _r(-8, -12, -3), _r(6, 2, 10), _r(5, 1, 9), "GO-STRONG"),
    (_r(-10, -15, -5), _r(-8, -12, -3), _r(6, 2, 10), _r(1, -3, 5), "GO-WEAK"),       # H3b not supported
    (_r(-10, -15, -5), _r(-8, -12, -3), _r(-6, -9, -2), _r(5, 1, 9), "REVERSED"),     # H3a CI below 0
    (_r(-10, -15, -5), _r(-8, -12, -3), _r(6, 2, 10), _r(-4, -7, -1), "REVERSED"),    # H3b CI below 0
    (_r(-3, -7, 1), _r(-3, -6, 1), _r(0, -3, 3), _r(0, -3, 3), "STOP"),               # H1 includes 0, size < 4
    (_r(-10, -15, -5), _r(-4, -9, 1), _r(6, 2, 10), _r(5, 1, 9), "STOP"),             # H2 < half of H1, CI has 0
    (_r(5, -1, 11), _r(-3, -6, 1), _r(0, -3, 3), _r(0, -3, 3), "STOP"),               # wrong direction: size < 0
    (_r(-6, -11, 1), _r(-5, -9, -1), _r(6, 2, 10), _r(5, 1, 9), "INCONCLUSIVE"),     # H1 CI has 0, size >= 4
    (_r(-10, -15, -5), _r(-6, -11, 0.5), _r(6, 2, 10), _r(5, 1, 9), "INCONCLUSIVE"),  # H2 >= half, CI has 0
])
def test_every_row_of_the_decision_table(h1, h2, h3a, h3b, want):
    assert decide(h1, h2, h3a, h3b) == want
    assert want in DECISIONS


# =========================================================================== synthetic recovery

CELLS = ("B_C0", "B_C1", "B_C3", "B_NT", "B_KEEP", "S_ZERO", "S_ONE", "S_WIDE", "S_STYLE",
         "A_C0", "A_C3", "A_C0_correct", "A_C3_correct")


def synthetic(p_wide, n_prog=40, n=10, seed=1, model="qwen7b"):
    """Synthetic metric rows: each program has its own base wide rate; cell c adds p_wide[c]."""
    rng = random.Random(seed)
    rows = []
    for i in range(n_prog):
        base = rng.uniform(0.2, 0.5)
        for cell in CELLS:
            for var in ("original", "renamed"):
                for k in range(n):
                    u = rng.random()
                    wide = u < base + p_wide.get(cell, 0.0)
                    label = "wide" if wide else ("unchanged" if u > 0.9 else "narrow")
                    passed = rng.random() < (0.3 if wide else 0.6)
                    rows.append({"model": model, "program": f"p{i}", "variant": var, "cell": cell,
                                 "edit_label": label, "pass": passed, "correct": passed, "wide3": wide})
    return rows


def test_planted_effect_is_recovered_and_decided():
    rows = synthetic({"B_C3": -0.2, "S_WIDE": 0.0, "S_ONE": -0.2, "S_STYLE": -0.2})
    res = primary(rows)
    h = {r["hypothesis"]: r for r in res["rows"]}
    assert -24 < h["H1"]["mean_diff"] < -16 and h["H1"]["ci_high"] < 0
    assert -24 < h["H2"]["mean_diff"] < -16
    assert 16 < h["H3a"]["mean_diff"] < 24 and h["H3b"]["ci_low"] > 0
    assert res["decision"] == "GO-STRONG"
    sec = secondary(rows)
    assert len(sec) == 8 and all(r["holm_p"] >= r["wilcoxon_p"] for r in sec)


def test_shuffled_condition_labels_give_about_zero():
    rows = synthetic({"B_C3": -0.2})
    rng = random.Random(7)
    cells = [r["cell"] for r in rows]
    rng.shuffle(cells)
    shuffled = [dict(r, cell=c) for r, c in zip(rows, cells)]
    out = cell_contrast(shuffled, "W", "qwen7b", "B_C3", "B_C0")
    assert abs(out["mean_diff"]) < 4 and out["ci_low"] < 0 < out["ci_high"]


def test_pass_loss_split_adds_up():
    rows = synthetic({"B_C3": -0.2})
    parts = pass_loss_split(rows, "qwen7b")
    total = parts[-1]["loss_pp"]
    assert abs(sum(p["loss_pp"] for p in parts[:-1]) - total) < 1e-9


def test_donor_cluster_bootstrap():
    diffs = {f"t{i}": float(i % 3) for i in range(12)}
    donor_of = {f"t{i}": f"d{i % 4}" for i in range(12)}
    lo, hi = donor_cluster_ci(diffs, donor_of, n_boot=2000)
    assert lo <= np.mean(list(diffs.values())) <= hi
    same = donor_cluster_ci({t: 2.0 for t in diffs}, donor_of, n_boot=500)
    assert same == (2.0, 2.0)


def test_n1_dose_response_is_descriptive_and_limited_to_mid_targets():
    rows = synthetic({"S_ZERO": -0.2, "S_ONE": -0.1, "S_WIDE": 0.2})
    for r in rows:
        r["edit_size"] = 4 if r["edit_label"] == "wide" else 1 if r["edit_label"] == "narrow" else 0
    mid = [dict(r, cell="S_MID") for r in rows if r["cell"] == "S_ONE" and r["program"] in ("p0", "p1")]
    out = n1_dose_response(rows + mid)
    assert [r["cell"] for r in out] == ["S_ZERO", "S_ONE", "S_MID", "S_WIDE"]
    assert all(r["programs"] == 2 for r in out)
    assert out[0]["W_program_mean_pct"] < out[3]["W_program_mean_pct"]


@pytest.mark.skipif(not TASKS_V2.exists(), reason="tasks_v2.jsonl not built")
def test_generate_gen_log_and_check_raw_v2(tmp_path):
    """Fake generation on the first program's v2 tasks, its own log file, then the Kaggle check."""
    from src import check_raw_v2, generate

    class Fake:
        def __init__(self, *a, **k):
            pass

        def prompt_text(self, user):
            return user

        def generate(self, prompts, seeds, n, s):
            return [[("```python\nx = 1\n```", "stop", 3)] * n for _ in seeds]

    raw, log = tmp_path / "raw.jsonl", tmp_path / "gen_log.jsonl"
    orig = generate.VLLMBackend
    generate.VLLMBackend = Fake
    try:
        generate.main(["--model", "qwen7b", "--tasks", str(TASKS_V2), "--limit", "1", "--n", "2", "--out", str(raw),
                       "--gen-log", str(log), "--base-seed", "43", "--skip-revision-check"])
    finally:
        generate.VLLMBackend = orig
    assert len(read_jsonl(log)) == 1
    args = ["--raw", str(raw), "--limit", "1", "--n", "2", "--models", "qwen7b"]
    assert check_raw_v2.main(args) == 1                       # wrong base seed is caught
    assert check_raw_v2.main(args + ["--base-seed", "43"]) == 0
