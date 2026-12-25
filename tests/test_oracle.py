"""Differential-testing oracle (PROTOCOL_V2 5.7)."""
import random

import pytest

from src.input_domains import DOMAINS
from src.oracle import N_INPUTS, _dijkstra_length, inputs_md5, judge, per_input, same
from src.oracle_harness import Opaque, dec, enc


def test_encoding_round_trip_keeps_types_apart():
    values = [None, True, 3, 2.5, float("inf"), "s", [1, (2, 3)], {(1, 2): {"a"}}, {"k": [1]}, ()]
    for v in values:
        assert dec(enc(v)) == v
        assert type(dec(enc(v))) is type(v)
    assert dec(enc((1, 3))) != [1, 3]                  # tuple vs list, as test_hanoi
    assert isinstance(dec(enc(object())), Opaque)


def test_comparison_rules():
    assert same("gcd", [4, 6], 2, 2) and not same("gcd", [4, 6], 2, 3)
    assert same("is_valid_parenthesization", ["()"], True, 1)     # Python ==, as the original tests
    assert same("sqrt", [2, 0.01], 1.4142, 1.41)
    assert not same("sqrt", [2, 0.01], 1.4142, 1.39)
    assert same("longest_common_subsequence", ["abc", "acb"], "ab", "ac")
    assert not same("longest_common_subsequence", ["abc", "acb"], "ab", "a")
    spec = {"n": 3, "edges": [[0, 1], [0, 2]], "listed": [2, 1, 0]}
    assert same("topological_ordering", spec, [0, 1, 2], [0, 2, 1])
    assert not same("topological_ordering", spec, [0, 1, 2], [1, 0, 2])
    assert not same("topological_ordering", spec, [0, 1, 2], [0, 1])
    assert not same("gcd", [4, 6], 2, Opaque("x"))


def test_per_input_detects_crash():
    recs = [{"i": 0, "phase": "begin"}, {"i": 0, "status": "ok", "out": 1}, {"i": 1, "phase": "begin"}]
    res, crashed = per_input(recs, 3)
    assert res[0]["out"] == 1 and res[1] is None and crashed == 1


def test_every_domain_generates_json_specs_deterministically():
    import json
    for name, d in DOMAINS.items():
        a = [json.dumps(d["gen"](random.Random(7))) for _ in range(3)]
        b = [json.dumps(d["gen"](random.Random(7))) for _ in range(3)]
        assert a == b, name


def test_judge_in_sandbox_agrees_disagrees_and_timeout(monkeypatch):
    import src.oracle
    monkeypatch.setattr(src.oracle, "PATCH_LIMIT_BASE_S", 0.5)   # shorter timeout case; the rule is unchanged
    inputs = {"specs": [[12, 18], [7, 0], [0, 5]], "ref_out": [6, 7, 5], "ref_time": [0.0] * 3, "n_inputs": 3}
    good = "def gcd(a, b):\n    return a if b == 0 else gcd(b, a % b)\n"
    wrong = "def gcd(a, b):\n    return a\n"
    loop = "def gcd(a, b):\n    while True:\n        pass\n"
    assert judge("gcd", good, inputs)["label"] == "agrees"
    w = judge("gcd", wrong, inputs)
    assert w["label"] == "disagrees" and w["first_difference"] == {"i": 0, "reason": "different output"}
    t = judge("gcd", loop, inputs)
    assert t["label"] == "disagrees" and t["first_difference"]["reason"] == "timeout"
    with pytest.raises(ValueError):
        judge("gcd", good, {"specs": [], "ref_out": [], "ref_time": [], "n_inputs": 0})
    assert N_INPUTS == 200


def test_independent_dijkstra_and_input_set_hash():
    # 0 -> 1 (5), 0 -> 2 (1), 2 -> 1 (1), 1 -> 3 (1): shortest 0 -> 3 is 0-2-1-3 = 3
    spec = {"n": 4, "edges": [[0, 1, 5], [0, 2, 1], [2, 1, 1], [1, 3, 1]], "start": 0, "goal": 3}
    assert _dijkstra_length(spec) == 3
    assert _dijkstra_length(dict(spec, goal=0)) == 0
    assert _dijkstra_length(dict(spec, start=3, goal=0)) == float("inf")
    a = {"specs": [spec], "ref_out": [3]}
    assert inputs_md5(a) == inputs_md5({"ref_out": [3], "specs": [spec]})
    assert inputs_md5(a) != inputs_md5({"specs": [spec], "ref_out": [4]})
