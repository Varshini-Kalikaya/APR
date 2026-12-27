# Confirmatory plan (Stage 4, design only)

Status: **APPROVED by the user on 26 Dec 2026, revised for licensed GitHub Python repositories and approved
on 27 Dec 2026, with qwen7b as the decisive model and N = 150 bugs. The Codeforces registration af42bb9
is superseded before Stage 5 collection. This plan must be pushed as a new registration commit before model
output.** Nothing has been downloaded or scraped for the revised source.
Written 26 Dec 2026, while the last Stage 3 runs (DeepSeek-Coder-1.3B, temperature 0.2, must-change) were
still on Kaggle; the user asked to start Stage 4 before the Stage 3 STOP (ASSUMPTIONS 114). Two conditions
remain before Stage 5 can start (section 7): the user checks the selected source's Terms of Use, and the user registers
the text of section 4.1. If a remaining Stage 3 reading changes this plan, the change is made, shown to the
user and re-approved **before** registration; after registration, nothing can change.

This plan is for **Stage 5 only**. It does not repair the HAKG-APR paper and uses none of its numbers.

## 1. Why a confirmatory study, and what it tests

The hypothesis that a fix example changes the *scope* of a model's edit came from the 40 Python QuixBugs
programs, and every QuixBugs fix is one statement. Stage 2 (qwen7b, decisive) found that an example narrows
edits (H1, H2 hold) but gave no evidence that the model copies the example's edit size (H3a, H3b: CIs include
0; decision GO-WEAK). On the second family, DeepSeek-Coder-6.7B, H3a and H3b held (exploratory, Stage 3).
So the open question is H3, and it needs (a) bugs that are newer than every tested model and (b) bugs whose
real fix changes several statements, so that a wide edit can be the right edit. QuixBugs has neither.

## 2. Bugs: candidate sources (counts, dates, licence, terms)

Required (master prompt, Stage 4): newer than every tested model's release; from distinct problems; real
tests; **including bugs whose reference fix changes several statements**.

Release dates of the tested models (the cut-off every bug must postdate):

| Model | Release | Source |
|---|---|---|
| DeepSeek-Coder-1.3B / 6.7B-Instruct | 1-2 Nov 2023 (sources differ by one day) | Epoch AI, DataLearner |
| Qwen2.5-Coder-1.5B / 7B-Instruct | 18 Sep 2024 (technical report v1); report v3 12 Nov 2024 | arXiv 2409.12186 |

Proposed cut-off: **bugs created on or after 1 Jan 2025** (later than both, with a margin). If a newer model
is added before registration, the cut-off moves to after its release.

| Source | What it is | Count (as found) | Dates | Licence / terms | Fit |
|---|---|---|---|---|---|
| **Licensed GitHub Python bug-fix PRs** (revised fallback) | A merged bug-fix PR and its parent commit, on a licensed Python repository; real repository tests | Unknown until counted | merged PRs after 1 Jan 2025 | Repository LICENSE must permit research use (MIT, Apache-2.0, BSD or equivalent); the PR and repository terms are checked per item. No Docker. | Newer: yes. Distinct issues/problems: yes (one bug per issue/PR). Multi-statement fixes: yes, naturally. Python: yes. |
| ConDefects (Wu et al., FSE 2024 demo) | The same method, released dataset | 1,625 Python and 1,254 Java faulty programs (Oct 2021 - Sep 2023); README mentions an update to Jun 2024 | Oct 2021 - Jun 2024 | Data CC BY-SA 4.0 (per a mirror of the README; confirm on github.com/appmlk/ConDefects) | **Older than Qwen2.5-Coder: fails the date rule.** Useful only as the method and its tooling. |
| LiveCodeBench (code generation) | Contest problems with hidden tests, tagged by release date | release_v5: 880 problems, May 2023 - Jan 2025 (later releases not checked) | to Jan 2025+ | Dataset card says "cc" without a version; confirm | Problems and tests only, **no bugs**. Could supply tests for problems after the cut-off. |
| SWE-bench-Live (Microsoft, NeurIPS 2025 D&B) | Real GitHub issues with tests, repository level | 1,319 tasks at release; later 1,890 (counts differ by version); +50 per month | issues from Jan 2024 | repo shows MIT (unconfirmed); per-repository licences | Newer and multi-statement, but **needs Docker per repository**, which this project does not use (hard constraint). Not proposed unless the user lifts that constraint. |
| SWE-rebench (Nebius) | Continuously collected GitHub tasks | not checked | continuous | CC BY 4.0, plus each repository's licence per row | Same Docker issue as SWE-bench-Live. |
| DebugBench (ACL Findings 2024) | LeetCode solutions with bugs **implanted by GPT-4** | 4,253 (C++, Java, Python) | after Jun/Jul 2022 | Apache-2.0 (dataset card); hidden tests need a LeetCode account | Synthetic bugs, old: **excluded.** |

**Proposal.** Build the Stage 5 benchmark from merged GitHub bug-fix pull requests in licensed Python
repositories after 1 Jan 2025. For each bug, keep the parent commit plus the merge commit, one reproducible
test command, and 150 distinct issues/PRs. Keep a pair only if: the buggy parent fails at least one test,
the merge passes the relevant tests, both parse, the diff stays inside Python functions (5.1 edit size
computable), and the repository license permits research use. Label every bug by its **reference fix size**
(statements changed, 5.1): size 1 versus 2+. The design needs both kinds; target at least 40 % with size 2+.

**Source change.** AtCoder was removed because public submission opt-out status is not exposed. Codeforces
was revised but automated and authenticated submission pages returned `Source: N/A`, so source pairs could
not be collected. The GitHub fallback was selected by the user on 27 Dec 2026 before any model data.

## 3. Sample size (simulated from Stage 2)

All numbers below come from `outputs/v2/stage4/power.csv`, written by `python -m src.power_v2` (500
simulated studies per row, 1,000 bootstrap resamples each; Monte Carlo error about ±2 points of power).

- **Spread:** the per-program differences W(S_WIDE) − W(S_ONE) (H3a) and W(S_WIDE) − W(S_STYLE) (H3b) of the
  Stage 2 main run, qwen7b, **original variant only**, so one bug has one variant of 10 samples per cell, as a
  new bug will. SD 13.5 (H3a) and 13.8 points (H3b), against 12.0 and 12.3 when both variants are averaged.
  The differences are centred to mean 0 and a true shift is added.
- **Clustering:** bugs that share a problem get a shared problem effect; the analysis averages them per problem
  and bootstraps problems. Stage 2 has one bug per problem, so "2 bugs per problem, ICC 0.2" is an
  **assumption**, not an estimate.
- **Noise ×1.5:** new real bugs may vary more than QuixBugs; also an assumption.

Power (share of simulated studies whose 95 % CI lies entirely above 0):

| Scenario | 60 bugs | 80 | 100 | 120 | 150 | 200 |
|---|---|---|---|---|---|---|
| 5 pp, Stage 2 noise, 1 bug per problem (H3a / H3b) | 0.85 / 0.88 | 0.92 / 0.96 | 0.97 / 0.99 | 0.99 / 0.99 | 1.00 / 1.00 | 1.00 / 1.00 |
| 5 pp, noise ×1.5, 1 bug per problem | 0.50 / 0.52 | 0.64 / 0.63 | 0.73 / 0.74 | 0.80 / 0.81 | 0.90 / 0.88 | 0.96 / 0.94 |
| 5 pp, Stage 2 noise, 2 bugs per problem, ICC 0.2 | 0.71 / 0.69 | 0.81 / 0.82 | 0.85 / 0.87 | 0.92 / 0.91 | 0.95 / 0.95 | 0.99 / 0.99 |
| 5 pp, noise ×1.5, 2 bugs per problem, ICC 0.2 | 0.38 / 0.38 | 0.47 / 0.44 | 0.53 / 0.53 | 0.61 / 0.60 | 0.67 / 0.67 | 0.82 / 0.81 |
| 3 pp, Stage 2 noise, 1 bug per problem | 0.40 / 0.44 | 0.57 / 0.55 | 0.65 / 0.66 | 0.72 / 0.73 | 0.81 / 0.81 | 0.91 / 0.90 |
| 0 pp (false positives), Stage 2 noise | 0.04 / 0.01 | 0.03 / 0.02 | 0.03 / 0.02 | 0.03 / 0.02 | 0.04 / 0.02 | 0.02 / 0.03 |

**N = 150 bugs from 150 distinct problems (one bug per problem); approved by the user on 26 Dec 2026.** That gives at least 0.80 power for
a 5-point shift even if new bugs are 1.5 times as noisy as QuixBugs (0.88-0.90), and for a 3-point shift at
Stage 2 noise (0.81). If one bug per problem cannot be had, 200 bugs with at most 2 per problem keep 0.80
power at 5 points under both assumptions. The user's own estimate (120-150 bugs) matches the cautious rows.
With no true effect, a CI above 0 occurred in at most 4 % of simulated studies (nominal 2.5 %).

## 4. Registered hypothesis, metric and analysis

**One primary hypothesis (H3, scope imitation).** On new bugs, a fix example whose edit changes several
statements makes the model edit more widely than a fix example of the same program whose edit changes one
statement.

- **Metric (one):** W = wide samples / all samples of the cell, per bug; wide = edit size 2 or more,
  edit size and labels exactly as PROTOCOL_V2 5.1 (frozen at 52e20eb).
- **Cells (both with an example; the only difference is the example's edit size):**
  - `WIDE`: an example pair whose real fix changes 2+ statements;
  - `ONE`: an example pair whose real fix changes 1 statement.
  Both examples come from the evidence pool (section 5), never from the test bugs, and are matched within a
  bug on length (tokens of the example block within 10 %) and on retrieval score as far as the pool allows.
  Unlike QuixBugs, these examples are **real fixes**, not constructed rewrites (Limit 3 of Stage 2).
- **Prompt:** the frozen v2 prompt (5.5 wording, the same system message); only the example block differs.
- **Models and sampling:** the four models of Stages 2-3 at their pinned revisions; temperature 0.7, top_p
  0.95, n = 10, 768 new tokens, base seed 42, per-task seeds. **The decisive model is qwen7b**
  (`Qwen/Qwen2.5-Coder-7B-Instruct-AWQ` @ 8e8ed243bbe6f9a5aff549a0924562fc719b2b8a), as in Stage 2 (approved 26 Dec 2026).
- **Unit:** the problem. Per bug, W over its 10 samples; bugs of one problem are averaged.
- **Test:** mean over problems of W(WIDE) − W(ONE), 95 % paired percentile bootstrap CI (10,000 resamples
  over problems, seed 42), plus a Wilcoxon signed-rank p (reported, not decisive).
- **Decision rule:** **H3 is confirmed if the CI lies entirely above 0** for the decisive model. Otherwise it
  is not confirmed; a CI entirely below 0 is reported as the reverse. No other contrast can confirm H3.
- **Reported, never decisive:** the other models; H3 split by the bug's own fix size (1 versus 2+); pass and
  oracle-correct rates per cell; the paste sensitivity (samples that return the example's function).
- **Reporting:** QuixBugs and the new benchmark are reported separately, **never pooled**.
- **Audit:** the same `src.audit` checks; the registration commit must be older than the first Stage 5
  sample.

### 4.1 Text to register publicly (draft)

> **Title:** Do fix examples change the scope of LLM program repair? A confirmatory test on post-2024 bugs.
> **Hypothesis:** For Qwen2.5-Coder-7B-Instruct (AWQ) (`Qwen/Qwen2.5-Coder-7B-Instruct-AWQ` @ 8e8ed243bbe6f9a5aff549a0924562fc719b2b8a, vLLM), a retrieved fix example whose real fix changes two
> or more statements makes the model's patch change more statements than an example whose real fix changes
> one statement, on the same bug.
> **Data:** 150 Python bugs from 150 distinct GitHub issues or merged bug-fix PRs (one bug per issue/PR),
> from licensed repositories, with merge commits after 1 Jan 2025. Each bug pairs the parent commit (failing)
> with the merge commit (fixed), using the repository's own tests. Inclusion rules as in section 2 of the plan.
> Fixed before any model output is generated.
> **Primary outcome:** W, the share of samples whose patch changes two or more statements inside the target
> function (edit size as defined in PROTOCOL_V2 5.1, commit 52e20eb).
> **Analysis:** per problem, W(WIDE example) − W(ONE example) over 10 samples per cell; mean over problems
> with a 95 % paired bootstrap CI (10,000 resamples, seed 42). Confirmed if the CI lies entirely above 0.
> **Sample size:** 150 bugs: at least 80 % power for a 5-point shift if new bugs are up to 1.5 times as noisy
> as the pilot data, simulated from the pilot study (section 3).
> **Deviations:** any change after registration is reported as a deviation with its reason.

## 5. Second retriever: code embeddings, with a separate evidence pool

- **Model:** `Salesforce/codet5p-110m-embedding` (BSD-3-Clause, 256-dimensional code embeddings), pinned to a
  revision at registration. Cosine similarity between the target's buggy program and each pool program's
  buggy version. Run on CPU; no GPU needed.
- **Evidence pool, kept separate from the test bugs by project and by problem:** fix pairs (failing,
  accepted) from licensed GitHub issues/PRs **not** used as test bugs, from merged fixes **before** the test window (for
  example 2024), so no pool item shares a problem or a contest with any test bug. Asserted in code; the audit
  fails if any pool problem id equals a test problem id.
- **Use:** the retriever proposes the `WIDE` and `ONE` examples for each bug (top-ranked pool pair of each
  fix size), so example choice is automatic and reproducible. The TF-IDF retriever of 5.4 is run beside it
  as a reported comparison; the registered analysis uses the embedding retriever.

## 6. Limits to state in the Stage 5 report
- Competitive-programming bugs are short, single-file programs; results may not carry over to repository
  bugs (SWE-bench-Live style), which this project cannot run without Docker.
- A later accepted submission is a user's fix and may not be the minimal fix: the reference fix size is a
  property of that submission.
- Models released after the cut-off may have seen the test bugs; the cut-off covers only the models tested.

## 7. Registration and count-only result
Decided on 26 Dec 2026: the plan is approved with qwen7b as the decisive model and N = 150 (one bug per
problem), the cut-off of 1 Jan 2025 and the inclusion rules of section 2.

Closed:
1. **Previous registrations.** Commit `af42bb9` registered the Codeforces fallback, but authenticated and
   anonymous submission pages returned `Source: N/A`; it was superseded before any bug source or model output.
   Commit `b0eab9b` registered the licensed-GitHub fallback before candidate discovery.
2. **GitHub license and test rules.** The fallback requires a per-repository license check and a runnable
   test command. Repositories must not require Docker. The planned evidence pool is separate by repository
   and issue/PR.
3. **Stage 3.** The must-change reading did not remove the narrowing effect for qwen7b; the 1.3B model was
   GO-WEAK and temperature 0.2 remained consistent with the narrowing reading. The confirmatory hypothesis
   in section 4 was not changed.

Count-only result: 146 finished Codeforces CF contests in the 1 Jan 2025–31 Dec 2026 window yielded
3,916 same-user Python wrong→accepted pairs across 522 distinct problems. This pass counted metadata only;
it did not download source code or model output. It shows enough distinct problems for the 150-bug target,
subject to the final inclusion, parse, edit-size and 40 % wide-fix checks.

GitHub discovery result: 150 selected PR candidates now have public PR-head commits in licensed repositories:
18 pandas, 18 SymPy, 18 NumPy, 18 Astropy, 18 SciPy, 10 Requests, 10 Django, 14 pytest, 10 pip,
8 FastAPI and 8 Pillow. These are candidates, not yet bugs. The first structural validation pass found
26 accepted candidates and 52 WIDE/ONE tasks. Final inclusion still requires the parent commit to fail a
repository test and the fixed commit to pass it, plus parsing and edit-size checks for 150 bugs.
