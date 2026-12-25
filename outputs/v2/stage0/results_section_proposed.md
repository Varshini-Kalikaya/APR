All numbers below are read from `outputs/tables/` by `src/report.py`. 40 programs x 2 variants x 2 models (Qwen2.5-Coder 1.5B and 7B Instruct) x 4 conditions x 10 samples. Differences and CIs are over programs (paired bootstrap, 95 %).

### Question 1: does the retrieved example help, and is it followed?

**Showing an example does not improve repair in any setting.** All 12 comparisons against no example (C1, C2, C3 minus C0) are negative (-0.070 to -0.003). None of the 16 paired comparisons is significant after Holm correction (smallest Holm p = 0.136).
Pooled over the 4 model-variant settings and the three example conditions, showing an example lowers the pass rate by 4.5 points (95 % CI -7.6 to -1.6, Wilcoxon p = 0.016; 14 programs up, 22 down, 4 equal). This pooled contrast is **exploratory**: it was chosen after seeing the per-setting results.

| Pass rate (mean over programs) | C0 no example | C1 same fix type | C2 random | C3 different fix type |
|---|---|---|---|---|
| 1.5B, original | 0.330 | 0.307 | 0.328 | 0.275 |
| 1.5B, renamed | 0.237 | 0.207 | 0.198 | 0.182 |
| 7B, original | 0.795 | 0.760 | 0.725 | 0.733 |
| 7B, renamed | 0.627 | 0.575 | 0.560 | 0.580 |

- **Different vs same fix type (C3-C1):** no detectable harm; differences -0.033 to +0.005, every CI includes 0, although the mismatched example is more similar to the target (similarity gap +0.093).
- **Standard RAG** (the top-1 retrieved example) is below no example in all 4 slices (-0.068 to -0.025).
- **Renamed code is harder in every condition** (original minus renamed, every CI above 0): 1.5B +0.092 to +0.130; 7B +0.152 to +0.185. This study cannot separate memorisation of the public benchmark from the loss of meaning in renamed identifiers such as `v_7b8b`.

**Models rarely follow the example's fix type.** Follow and misled rates in C3, against the same rate in C0 measured against the example the model never saw (5.9 counterfactual):

| C3 | follow shown | baseline | effect [95 % CI] | misled effect [95 % CI] |
|---|---|---|---|---|
| 1.5B, original | 0.087 | 0.037 | +0.050 [+0.007, +0.102] | +0.048 [+0.010, +0.098] |
| 1.5B, renamed | 0.055 | 0.050 | +0.005 [-0.037, +0.052] | +0.005 [-0.035, +0.052] |
| 7B, original | 0.105 | 0.142 | -0.037 [-0.107, +0.028] | -0.020 [-0.083, +0.035] |
| 7B, renamed | 0.058 | 0.072 | -0.015 [-0.045, +0.010] | -0.007 [-0.035, +0.015] |

Only 1.5B, original follows clearly more than its baseline (CI above 0). Raw follow rates are at most 0.105; without the baseline a raw rate would overstate following wherever the model makes that fix type anyway.

### Question 2: is G higher for wrong patches that followed a mismatched example?

| C3 | G misled (n programs) | G follow and pass | G did not follow | AUC of G for pass [95 % CI] |
|---|---|---|---|---|
| 1.5B, original | 0.693 (5) | 0.200 (5) | 0.414 (33) | 0.362 [0.222, 0.524] |
| 1.5B, renamed | 0.565 (4) | 0.127 (2) | 0.401 (23) | 0.299 [0.157, 0.478] |
| 7B, original | 0.267 (3) | 0.189 (5) | 0.415 (33) | 0.474 [0.295, 0.658] |
| 7B, renamed | 0.351 (3) | 0.333 (2) | 0.318 (29) | 0.452 [0.268, 0.635] |

G is higher for misled than for non-following patches in 3 of 4 slices (1.5B, original; 1.5B, renamed; 7B, renamed), on at most 5 programs per slice, so the CIs are wide.

**G does not predict correctness:** AUC 0.299 to 0.474, 3 of 4 CIs include 0.5; high G leans slightly towards failing patches.

### Caveats

- G is undefined when a patch adds no entity (e.g. it returns the buggy program unchanged): 105 to 272 of the 400 C3 patches per slice. G results rest on the rest.
- 40 small programs; the sensitivity analysis without fix type `other` keeps 15 of them. Small effects may be missed.
- Passing the tests is not proof of correctness. The blinded manual review (60 patches, Cohen's kappa) is not filled in yet, so the share of test-passing but wrong patches is still open.

**Bottom line** (40 Python QuixBugs programs, two Qwen2.5-Coder models): no example condition raises the pass rate in any of the 4 settings, and no single comparison is significant after Holm correction; pooled over settings (exploratory), an example lowers the pass rate by 4.5 points. Standard RAG is below no example in every setting. Following the example's fix type beyond the counterfactual baseline is at most +0.050 and clearly above it in 1 of 4 settings, and G does not predict which patches pass (AUC below 0.5 in every setting). Nothing was tuned to obtain an effect.