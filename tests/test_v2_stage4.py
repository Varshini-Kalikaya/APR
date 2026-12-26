"""Stage 4 (design only): the sample-size simulation, on SYNTHETIC differences. Nothing here is a result."""
from __future__ import annotations

import numpy as np

from src.power_v2 import power


def test_power_rises_with_n_and_shift_and_stays_low_without_effect():
    d = np.random.default_rng(1).normal(0, 13.5, 40)
    lo = power(d, 40, 5.0, 1.0, 1, 0.0, n_sims=200, n_boot=300)["power"]
    hi = power(d, 150, 5.0, 1.0, 1, 0.0, n_sims=200, n_boot=300)["power"]
    null = power(d, 150, 0.0, 1.0, 1, 0.0, n_sims=200, n_boot=300)["power"]
    assert lo < hi and hi > 0.9 and null < 0.1


def test_clustering_averages_bugs_per_problem():
    d = np.random.default_rng(2).normal(0, 13.5, 40)
    r = power(d, 100, 5.0, 1.0, 2, 0.2, n_sims=50, n_boot=100)
    assert r["problems"] == 50 and r["bugs"] == 100
