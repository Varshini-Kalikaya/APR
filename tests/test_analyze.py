"""Phase 8 statistics on synthetic data: a null must come out null, a planted effect must be recovered."""
import math

import numpy as np
import pandas as pd

from src.analyze import auc, bootstrap_ci, evidence_effect, holm, paired_table, wilcoxon_p


def synthetic(n_programs: int = 20, n_samples: int = 10, c3_shift: float = 0.0, seed: int = 0) -> pd.DataFrame:
    """One model/variant. Per-program base pass probability p; C1 = C0 = C2 = p, C3 = p + c3_shift.
    Pass outcomes are fixed counts (round(p * n)), so C3 == C1 exactly when c3_shift == 0."""
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n_programs):
        p = float(rng.uniform(0.3, 0.7))
        for cond in ("C0", "C1", "C2", "C3"):
            k = round((p + (c3_shift if cond == "C3" else 0.0)) * n_samples)
            for s in range(n_samples):
                rows.append({"model": "m", "variant": "original", "program": f"p{i:02d}", "condition": cond,
                             "sample_idx": s, "pass": s < k, "is_top1": cond == "C3",
                             "evidence_similarity": {"C0": np.nan, "C1": 0.3, "C2": 0.1, "C3": 0.4}[cond]})
    return pd.DataFrame(rows)


def by_comparison(rows):
    return {r["comparison"]: r for r in rows}


def test_null_c3_equals_c1_gives_zero_and_p1():
    r = by_comparison(paired_table(synthetic(c3_shift=0.0)))["C3-C1"]
    assert r["mean_diff"] == 0.0
    assert r["ci_low"] == 0.0 and r["ci_high"] == 0.0
    assert r["wilcoxon_p"] == 1.0 and r["holm_p"] == 1.0
    assert r["n_programs"] == 20 and r["n_nonzero"] == 0
    assert abs(r["similarity_gap_C3_minus_C1"] - 0.1) < 1e-12


def test_planted_effect_is_recovered():
    rows = by_comparison(paired_table(synthetic(c3_shift=-0.3)))
    r = rows["C3-C1"]
    assert abs(r["mean_diff"] - (-0.3)) < 1e-9
    assert r["ci_high"] < 0
    assert r["wilcoxon_p"] < 0.001 and r["holm_p"] < 0.01
    assert rows["C1-C0"]["mean_diff"] == 0.0 and rows["C1-C0"]["wilcoxon_p"] == 1.0


def test_holm_known_values():
    assert np.allclose(holm([0.01, 0.04, 0.03]), [0.03, 0.06, 0.06])
    assert holm([0.5, 0.9]) == [1.0, 1.0]


def test_wilcoxon_all_zero_and_nan_dropped():
    assert wilcoxon_p([0, 0, 0]) == 1.0
    assert wilcoxon_p([float("nan")]) == 1.0
    assert wilcoxon_p([0.2] * 12) < 0.01


def test_auc_rank_formula():
    assert auc([0.1, 0.2, 0.8, 0.9], [False, False, True, True]) == 1.0
    assert auc([0.9, 0.8, 0.2, 0.1], [False, False, True, True]) == 0.0
    assert auc([0.5, 0.5, 0.5, 0.5], [False, True, False, True]) == 0.5
    assert math.isnan(auc([0.1, 0.2], [True, True]))


def test_bootstrap_deterministic_and_order_independent():
    v = list(np.linspace(0, 1, 15))
    a = bootstrap_ci(v)
    bootstrap_ci([3.0, 4.0])  # another call in between must not change the next result
    assert bootstrap_ci(v) == a
    assert a[0] < 0.5 < a[1]


def test_evidence_effect_against_counterfactual():
    """Follow in C3 is 1 for every sample, the C0 counterfactual follow is 0 -> effect +1 with CI [1, 1];
    for C2 shown == counterfactual -> effect 0."""
    rows = []
    for i in range(6):
        for cond in ("C0", "C2", "C3"):
            for s in range(4):
                r = {"model": "m", "variant": "original", "program": f"p{i}", "condition": cond,
                     "follow": None, "misled": None, "copy": np.nan, "G": np.nan, "pass": False}
                for k in ("follow", "misled"):
                    r[f"{k}_cf_c2"] = r[f"{k}_cf_c3"] = None
                for k in ("copy", "G"):
                    r[f"{k}_cf_c2"] = r[f"{k}_cf_c3"] = np.nan
                if cond == "C3":
                    r.update(follow=True, misled=True, copy=0.5, G=0.4)
                elif cond == "C2":
                    r.update(follow=s < 2, misled=s < 2, copy=0.2, G=0.1)
                else:
                    r.update(follow_cf_c3=False, misled_cf_c3=False, copy_cf_c3=0.5, G_cf_c3=0.1,
                             follow_cf_c2=s < 2, misled_cf_c2=s < 2, copy_cf_c2=0.2, G_cf_c2=0.1)
                rows.append(r)
    eff = {(r["condition"], r["metric"]): r for r in evidence_effect(pd.DataFrame(rows))}
    assert eff[("C3", "follow")]["effect"] == 1.0 and eff[("C3", "follow")]["ci_low"] == 1.0
    assert eff[("C3", "misled")]["effect"] == 1.0
    assert eff[("C3", "copy")]["effect"] == 0.0
    assert abs(eff[("C3", "G")]["effect"] - 0.3) < 1e-12
    for m in ("follow", "misled", "copy", "G"):
        assert eff[("C2", m)]["effect"] == 0.0
    assert eff[("C3", "follow")]["n_programs"] == 6
