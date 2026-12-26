"""Stage 3 of the second study: must-change prompts, temperature override, new models and the Stage 3
analysis, on hand-made and SYNTHETIC data. Nothing here is a result."""
from __future__ import annotations

import random

from src.analyze_v2 import family_secondary, stage3_family, stage3_must, stage3_temperature
from src.common import OUTPUTS, load_config, read_jsonl
from src.prompts import user_prompt
from src.prompts_v2 import MUST_SENTENCE, RETURN_LINE, v2_prompt

V2 = OUTPUTS / "v2"


def test_must_prompt_is_b_prompt_plus_one_line():
    code, summary = "def f(a):\n    return a\n", "E assert 1 == 2"
    for cond, ev in (("B_C0_MUST", (None, None)), ("B_C3_MUST", ("def g():\n    return 1\n", "def g():\n    return 2\n"))):
        base = user_prompt(code, summary, *ev)
        out = v2_prompt(cond, code, summary, *ev)
        i = base.index(RETURN_LINE)
        assert out == base[:i] + MUST_SENTENCE + "\n" + base[i:]


def test_stored_stage3_tasks_match_frozen_b_tasks():
    stored = {t["task_id"]: t for t in read_jsonl(V2 / "tasks_v2.jsonl")}
    rows = read_jsonl(V2 / "tasks_v2_stage3.jsonl")
    assert len(rows) == 160 and {r["cell"] for r in rows} == {"B_C0_MUST", "B_C3_MUST"}
    for r in rows:
        b = stored[r["task_id"].replace("_MUST|", "|")]
        assert r["user_prompt"].replace(MUST_SENTENCE + "\n", "", 1) == b["user_prompt"]
        assert r["evidence_program"] == b["evidence_program"] and r["shown_code"] == b["shown_code"]


def test_config_has_second_family_unquantised():
    models = {m["name"]: m for m in load_config()["models"]}
    for name in ("deepseek1_3b", "deepseek6_7b"):
        assert models[name]["vllm_quantization"] is None and not models[name]["hf_load_in_4bit"]
        assert len(models[name]["revision_vllm"]) == 40


def test_temperature_override_is_recorded_and_checked(tmp_path):
    from src import check_raw_v2, generate

    class Fake:
        seen = []

        def __init__(self, *a, **k):
            pass

        def prompt_text(self, user):
            return user

        def generate(self, prompts, seeds, n, s):
            Fake.seen.append(s["temperature"])
            return [[("```python\nx = 1\n```", "stop", 3)] * n for _ in seeds]

    raw, log = tmp_path / "raw.jsonl", tmp_path / "log.jsonl"
    orig = generate.VLLMBackend
    generate.VLLMBackend = Fake
    try:
        generate.main(["--model", "qwen7b", "--tasks", str(V2 / "tasks_v2.jsonl"), "--limit", "1", "--n", "2",
                       "--conditions", "B_C0", "--temperature", "0.2", "--out", str(raw), "--gen-log", str(log),
                       "--skip-revision-check"])
    finally:
        generate.VLLMBackend = orig
    assert Fake.seen == [0.2] and all(r["temperature"] == 0.2 for r in read_jsonl(raw))
    assert read_jsonl(log)[0]["temperature"] == 0.2
    args = ["--raw", str(raw), "--limit", "1", "--n", "2", "--models", "qwen7b", "--conditions", "B_C0"]
    assert check_raw_v2.main(args) == 1                      # temperature not as stated
    assert check_raw_v2.main(args + ["--temperature", "0.2"]) == 0


def _rows(model, cells, rate, n=10, programs=20):
    """Synthetic metric rows: W (wide) with the given per-cell rate."""
    rng = random.Random(7)
    out = []
    for p in range(programs):
        for v in ("original", "renamed"):
            for c in cells:
                for i in range(n):
                    wide = rng.random() < rate[c]
                    out.append({"model": model, "program": f"p{p}", "variant": v, "cell": c, "condition": c,
                                "edit_label": "wide" if wide else "narrow", "pass": not wide, "correct": not wide,
                                "wide3": wide, "finish_reason": "stop"})
    return out


def test_stage3_family_reading_and_secondary_subset():
    cells = ("B_C0", "B_C3", "B_NT", "B_KEEP", "S_ONE", "S_WIDE", "S_STYLE")
    rate = {"B_C0": 0.5, "B_C3": 0.1, "B_NT": 0.5, "B_KEEP": 0.4, "S_ONE": 0.2, "S_WIDE": 0.2, "S_STYLE": 0.2}
    res = stage3_family(_rows("deepseek6_7b", cells, rate))
    assert res["narrowing_seen_in_family"] and res["decisions_as_if_primary"]["deepseek6_7b"] == "GO-WEAK"
    assert len(family_secondary()) == 4 and {r["comparison"] for r in res["secondary"]} == {
        f"{m} {a} - {b}" for m, a, b, _ in family_secondary()}


def test_stage3_temperature_and_must_readings():
    t = stage3_temperature(_rows("qwen7b", ("B_C0", "B_C3", "S_WIDE", "S_STYLE"),
                                 {"B_C0": 0.5, "B_C3": 0.1, "S_WIDE": 0.2, "S_STYLE": 0.2}))
    assert t["h1_holds_qwen7b"]
    main = _rows("qwen7b", ("B_C0", "B_C3"), {"B_C0": 0.5, "B_C3": 0.1})
    same = [dict(r, cell=r["cell"] + "_MUST", condition=r["cell"] + "_MUST") for r in main]
    m = stage3_must(same, main)
    assert m["effect_removed_qwen7b"] is False
    inter = next(r for r in m["rows"] if r["kind"] == "interaction" and r["metric"] == "W")
    assert inter["mean_diff"] == 0
    flat = _rows("qwen7b", ("B_C0_MUST", "B_C3_MUST"), {"B_C0_MUST": 0.3, "B_C3_MUST": 0.3})
    assert stage3_must(flat, main)["effect_removed_qwen7b"] is True


def test_check_raw_refuses_an_empty_selection(tmp_path):
    from src import check_raw_v2
    raw = tmp_path / "raw.jsonl"
    raw.write_text("", encoding="utf-8")
    assert check_raw_v2.main(["--raw", str(raw), "--conditions", "NO_SUCH_CELL"]) == 1
