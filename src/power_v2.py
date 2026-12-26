"""Stage 4 sample size (master prompt, Stage 4: "Sample size simulated from Stage 2"). Design only:
nothing is generated. Writes outputs/v2/stage4/power.csv.

Spread: the per-program differences W(S_WIDE) - W(the comparison cell) of the Stage 2 main run,
qwen7b, ORIGINAL variant only (one variant of 10 samples per cell, as one new bug would have),
CENTRED to mean 0. H3a (S_ONE) and H3b (S_STYLE) are both simulated.

For each scenario (number of bugs N, true shift in points, noise scale, bugs per problem m, ICC):
- per-bug differences = scale x (draw with replacement from the centred Stage 2 differences)
  + a problem effect shared by the m bugs of one problem + the true shift. The problem effect is
  normal with SD = s * sqrt(ICC / (1 - ICC)), s = SD of the scaled draws, so ICC is the share of
  variance between problems. ICC and m are ASSUMPTIONS (Stage 2 has one bug per problem); they are
  scenarios, not estimates.
- the analysis averages the bugs of each problem and takes a 95 % percentile bootstrap CI over
  problems (``analyze_v2._ci_batch``; ``n_boot`` resamples, fewer than the analysis's 10,000, for
  speed).
- power = share of simulations whose CI lies entirely above 0 (H3 holds, one-sided reading of a
  two-sided 95 % CI, as in 5.6).

  python -m src.power_v2 [--sims 500] [--boot 1000]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from src.analyze_v2 import PRIMARY_MODEL, V2, _ci_batch, load_metrics, program_diffs, write_csv
from src.analyze import SEED
from src.common import start_script

OUT = V2 / "stage4" / "power.csv"
CONTRASTS = (("H3a", "S_WIDE", "S_ONE"), ("H3b", "S_WIDE", "S_STYLE"))
N_GRID = (40, 60, 80, 100, 120, 150, 200)
# (label, true shift pp, noise scale, bugs per problem, ICC)
SCENARIOS: Tuple[Tuple[str, float, float, int, float], ...] = (
    ("5 pp, Stage 2 noise, 1 bug per problem", 5.0, 1.0, 1, 0.0),
    ("5 pp, noise x1.5, 1 bug per problem", 5.0, 1.5, 1, 0.0),
    ("5 pp, Stage 2 noise, 2 bugs per problem, ICC 0.2", 5.0, 1.0, 2, 0.2),
    ("5 pp, noise x1.5, 2 bugs per problem, ICC 0.2", 5.0, 1.5, 2, 0.2),
    ("3 pp, Stage 2 noise, 1 bug per problem", 3.0, 1.0, 1, 0.0),
    ("0 pp (false positive rate), Stage 2 noise", 0.0, 1.0, 1, 0.0),
)


def stage2_diffs(metrics: Path = V2 / "metrics_v2.csv", model: str = PRIMARY_MODEL,
                 variant: str = "original") -> Dict[str, np.ndarray]:
    """Per-program W differences (pp) of each H3 contrast, one variant, from the Stage 2 main run."""
    rows = [r for r in load_metrics(metrics) if r["model"] == model and r["variant"] == variant]
    return {h: np.array(list(program_diffs(rows, "W", model, a, b).values())) for h, a, b in CONTRASTS}


def power(diffs: np.ndarray, n_bugs: int, shift: float, scale: float, per_problem: int, icc: float,
          n_sims: int, n_boot: int, seed: int = SEED) -> Dict[str, float]:
    """Share of simulated studies of ``n_bugs`` bugs whose problem-level CI lies above 0 (module docstring)."""
    rng = np.random.default_rng(seed)
    centred = (diffs - diffs.mean()) * scale
    n_prob = max(1, n_bugs // per_problem)
    bugs = centred[rng.integers(0, len(centred), size=(n_sims, n_prob, per_problem))]
    if icc > 0:
        sd_c = centred.std(ddof=1) * np.sqrt(icc / (1 - icc))
        bugs = bugs + rng.normal(0.0, sd_c, size=(n_sims, n_prob, 1))
    prob_means = bugs.mean(axis=2) + shift
    lo, hi = _ci_batch(prob_means, n_boot, rng)
    return {"power": float(np.mean(lo > 0)), "mean_ci_width": float(np.mean(hi - lo)),
            "problems": n_prob, "bugs": n_prob * per_problem}


def run(n_sims: int = 500, n_boot: int = 1000, grid: Sequence[int] = N_GRID,
        scenarios=SCENARIOS, diffs: Optional[Dict[str, np.ndarray]] = None) -> List[Dict[str, Any]]:
    diffs = diffs if diffs is not None else stage2_diffs()
    out = []
    for h, d in diffs.items():
        for name, shift, scale, m, icc in scenarios:
            for n in grid:
                r = power(d, n, shift, scale, m, icc, n_sims, n_boot)
                out.append({"contrast": h, "scenario": name, "true_shift_pp": shift, "noise_scale": scale,
                            "bugs_per_problem": m, "icc": icc, "stage2_sd_pp": float(d.std(ddof=1)),
                            "n_sims": n_sims, "n_boot": n_boot, **r})
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sims", type=int, default=500)
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args(argv)
    start_script("power_v2")
    rows = run(args.sims, args.boot)
    write_csv(rows, Path(args.out))
    for r in rows:
        print(f"{r['contrast']} | {r['scenario']:<50} | bugs {r['bugs']:>3} | power {r['power']:.2f}")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
