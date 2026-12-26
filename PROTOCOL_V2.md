# PROTOCOL_V2: Do Repair Models Copy the Size of a Fix? Edit-Scope Imitation in Retrieval-Augmented Program Repair

**Status: FROZEN.** The user approved Stage 1 on 25 Dec 2026, which freezes this file. The
commit that holds this version is quoted in every later report. Later changes go under
"Deviations" below, with a reason.

The first study (`PROTOCOL.md`, section 5) is frozen and unchanged. This file holds the second
study's definitions. Section 5 below is the user's master prompt (Version 2, 25 Dec 2026), copied
word for word. Section 5.8 records how each definition is implemented and every choice the text
leaves open; each choice is also logged in `ASSUMPTIONS.md`.

## 5. DEFINITIONS (go into `PROTOCOL_V2.md`; frozen when I approve Stage 1)

### 5.1 Edit size and outcomes
- **Edit size** = number of statements changed inside the target function, including its nested functions. Normalise both programs, take the last top-level function with the target's name, `flatten` it, align with `SequenceMatcher(autojunk=False)`, and sum `max(old statements, new statements)` over all non-equal blocks.
- **Wide** = size 2 or more. **Narrow** = size 1. **Unchanged** = `patch_fixtype` is "no_change". **Outside only** = changed, but size 0. **Invalid** = unparseable, or the target function is missing. Every sample gets exactly one label; assert it.
- **W** = share of ALL samples that are wide. **U** = share unchanged. Report every label split by pass and fail.
- Always report W among changed samples too, because more unchanged outputs lower W automatically.

### 5.2 Conditions
`task_id = "{program}|{variant}|{condition}|{target_state}"`. All 40 programs, both variants, n = 10, both models.

**Experiment B: original prompt, buggy targets**
| Name | Evidence block |
|---|---|
| `B_C0` | none |
| `B_C1` | matched example, copied from C1 |
| `B_C3` | mismatched example, copied from C3 |
| `B_NT` | neutral text, same token length as this program's C3 block |
| `B_KEEP` | none, but the sentence "Keep as much of the original code as possible." is added just before "Return the complete corrected program". This is the known remedy for over-editing and serves as the published baseline |

**Experiment S: scope, original prompt, buggy targets.** One donor per target, same donor in all four:
| Name | "buggy" half | "fixed" half | Example's edit size |
|---|---|---|---|
| `S_ZERO` | donor's fixed program | donor's fixed program | 0 |
| `S_ONE` | donor's buggy program | donor's fixed program | 1 |
| `S_WIDE` | donor's buggy program | donor's fixed program, rewritten (5.3) | 4 or more |
| `S_STYLE` | donor's buggy program, rewritten | donor's fixed program, rewritten | 1 |

`S_WIDE` and `S_STYLE` show exactly the same "fixed" code. Only the size of the visible edit differs, so this pair is the cleanest test of the claim.

**Experiment A: test summary removed, buggy AND correct targets:** `A_C0`, `A_C3`. Remove the heading "Failing test summary:" and its text for both target states. Everything else stays word for word. Buggy and correct prompts differ only in the program shown.

**Main run:** 13 cells x 80 = 1,040 tasks and 10,400 samples per model.
**Seed replication:** `B_C0`, `B_C3`, `B_NT`, `S_ONE`, `S_WIDE`, `S_STYLE` again with base seed 43, in a separate output file: 480 tasks and 4,800 samples per model. `generate.py` reads the seed from the config only, so add a `--base-seed` option whose default leaves behaviour unchanged. Decisions use the main run ONLY; the replication is reported beside it and never pooled in to change a decision.
Earlier logs suggest about 1.5 hours of generation in total, excluding model loading.

### 5.3 Wide donors
- **Donor** = the most similar other program (first study's similarity) that has a different primary fix type from the target AND a valid wide version. Choose once per program and reuse it for both variants.
- **Wide version:** apply fixed, behaviour-preserving AST rewrites to the donor's FIXED program:
  1. `x += y` becomes `x = x + y`, for plain names only
  2. a single comparison is flipped, `a < b` becomes `b > a`
  3. `return <expression>` becomes `result = <expression>` then `return result`; use another unused name if `result` is taken
- Apply the same rewrites to the donor's BUGGY program for `S_STYLE`.
- A donor is valid only if ALL hold: original edit size is 1; `S_WIDE` edit size is 4 or more; `S_STYLE` edit size is 1; the rewritten fixed program passes the donor's tests; the rewritten buggy program does not. My prototype found 15 valid donors among the 40 programs, a donor for all 40 targets, and 13 distinct donors in use (one serves 6 targets). If your counts differ or any target has no donor, stop and tell me. Do not add rewrites on your own.
- Save `outputs/v2/donors.csv`: target, donor, similarity, edit size, token length of all four blocks, and the rewritten code. Report the length gaps `S_WIDE` against `S_ONE` and against `S_STYLE`.

### 5.4 Neutral text
Block: `Here is some text:\n--- text ---\n{text}\n`, placed where the evidence goes. Write `data/neutral_text.txt`: at least 1,500 words of plain factual prose about gardening and weather. No code, no computing terms, and none of: bug, fix, error, wrong, correct, change, keep, small, large. I read it before the freeze. Match the C3 block's token length within 3 tokens using the pinned tokenizers, starting at a seeded sentence per program.

### 5.5 Analysis
- **Unit = program.** Average samples within a task, then the two variants. Never treat samples as independent.
- 95% CI: paired bootstrap over programs, 10,000 resamples, seed 42. Report Wilcoxon p beside it.
- Primary metric W, primary model `qwen7b`. `qwen1_5b` never changes a decision.
- H1: W(`B_C3`) - W(`B_C0`) below 0. H2: W(`B_C3`) - W(`B_NT`) below 0. H3: BOTH W(`S_WIDE`) - W(`S_ONE`) and W(`S_WIDE`) - W(`S_STYLE`) above 0.
- H3 counts only if H1 and H2 pass, and needs both of its parts. With this fixed order, no multiplicity correction is needed.
- **Effect size** = the mean paired difference in percentage points, plus how many programs went up, down and stayed equal. Do not report Cliff's delta or any effect size not defined here.
- **Secondary (Holm-corrected together):**
  - correct rate (5.7), `S_WIDE` - `S_ONE`: does a wide example win back lost fixes?
  - W and correct rate, `B_C3` - `B_KEEP`: is an example any better than one sentence of instruction?
  - U, `S_ZERO` - `S_ONE`: does a "no change" example teach the model to change nothing?
  - W, `B_C3` - `B_C1`: does matching the fix type matter?
  - W on CORRECT targets, `A_C3` - `A_C0`: does the example restrain editing even when there is no bug?
- **Descriptive:** W, U, pass and correct for every cell, with the counts and denominators behind each percentage; prompt and output tokens per cell; how many correct programs were broken; the C3-C0 pass loss split into unchanged, narrow and wide edits.
- **Sensitivity:** each variant alone; without fix type "other"; without samples that paste in the example's function; wide defined as 3 or more; H3 for donors with a length gap under 10%; H3 with a bootstrap that resamples DONORS instead of targets, because targets share donors.

### 5.6 Decision rules, fixed before generation
| Result | Rule | Meaning |
|---|---|---|
| **GO-STRONG** | CIs support H1, H2 and both parts of H3 | Models imitate edit scope. Main paper claim |
| **GO-WEAK** | H1 and H2 hold, H3 is not supported and not REVERSED | Fix examples narrow edits, but scope imitation is not shown. Report it that way |
| **REVERSED** | H1 and H2 hold, and the CI of either part of H3 is entirely below 0 | The imitation claim is wrong. Say so |
| **STOP** | CI of H1 includes 0 and its size is under 4 points; OR the size of H2 is under half of H1 and its CI includes 0 | No reliable effect, or just prompt length |
| **INCONCLUSIVE** | anything else | Do not add samples to force a GO. Show me |

Never read "CI includes 0" as proof of no effect. Before the freeze, simulate the chance of each result from the first study's per-program spread, for true effects of 10.6, 7 and 5 points, and put the table in `PROTOCOL_V2.md`. My rough simulation gives H1 alone a clear result about 99%, 71% and 39% of the time; the chance that H1, H2 and H3 all succeed is lower. The first estimate is probably too large, because we picked it after seeing the data.

### 5.7 Independent correctness check
"Passes the tests" and "correct" are different things and must never be mixed up.
- `src/oracle.py`: differential testing. For each program, run the patch and the reference on at least 200 seeded, valid inputs that the original tests do not contain, inside the existing sandbox.
- Write an explicit **input domain** per program (types, ranges, preconditions such as "sorted list" or "acyclic graph") in `src/input_domains.py`. I approve every domain. Never use an input on which the reference raises or times out.
- Copy inputs before each call, turn generators into lists, and use the original tolerance for `sqrt`. If several answers are valid, as in topological ordering, check the required PROPERTY instead of equality.
- Labels: `agrees`, `disagrees`, `inconclusive`. A patch that crashes or times out on an input the reference answers is `disagrees`. **Correct** = passes the tests AND agrees. Count `inconclusive` separately. Never drop it or call it correct.
- Validate the oracle first: every reference must agree with itself, every reference in its renamed form must agree, and every buggy program must disagree. List any buggy program the domain fails to expose and improve that domain BEFORE looking at model patches.
- Agreement on finite inputs is strong evidence, not proof. The manual review stays as a second check: report how often the oracle and the reviewers agree.
- W does not depend on this check, so the primary result cannot be circular.

### 5.8 Implementation decisions fixed at Stage 1

**Edit size and labels (5.1).**
- Labels are given in this order: an unparseable patch is invalid; then a `no_change` patch is
  unchanged; then a patch missing the target function is invalid; then size 0 is outside-only,
  size 1 is narrow, and size 2 or more is wide.
- The target function's own header counts as a statement, so a changed signature counts as one
  changed statement.
- Code: `src/edit_scope.py`.

**Conditions (5.2).**
- All 40 programs have both variants: 13 cells x 80 = 1,040 tasks, plus 10 S_MID tasks (5.9).
- Task ids have the form `program|variant|condition|target_state`. None of them occurs in the
  first study, so every sample gets a fresh seed. The tests check this.
- In the analysis, a cell is the condition name. For correct targets, `_correct` is appended
  (`A_C0_correct`, `A_C3_correct`).
- B_C1 and B_C3 copy the first study's C1 and C3 examples. A_C3 uses the C3 example.
- B_C0, B_C1 and B_C3 prompts are byte-identical to the stored C0, C1 and C3 prompts. This was
  checked on all 240 tasks.
- B_KEEP puts the sentence "Keep as much of the original code as possible." on its own line,
  directly before "Return the complete corrected program".
- A_C0 and A_C3 remove the text "Failing test summary:\n{summary}\n\n". Correct targets show the
  reference program and keep the first line "You are fixing a bug in a Python program." unchanged,
  as 5.2 asks ("Everything else stays word for word").
- Code: `src/prompts_v2.py`, which builds every prompt from the unchanged `prompts.user_prompt`.
  Also `src/build_tasks_v2.py`, which refuses to run on any Python but 3.10.
- Seed replication: `generate.py --base-seed 43 --conditions B_C0 B_C3 B_NT S_ONE S_WIDE S_STYLE`,
  written to a separate output file. Without `--base-seed`, behaviour is unchanged.

**Wide donors (5.3).**
- Each rule is applied to every match in the whole program.
- Rule 1 turns any augmented assignment to a plain name, `x op= y`, into `x = x op y`.
- Rule 2 flips only single-operator `<`, `>`, `<=` and `>=` comparisons. Chained comparisons and
  `==`, `!=`, `is` and `in` are left alone. This was the user's decision on 25 Dec 2026.
- Rule 3 splits every `return <expression>`. It uses `result`, or else the first of `result_1`,
  `result_2`, ... that occurs in neither the donor's buggy nor its fixed program. Buggy and fixed
  rewrites therefore use the same name.
- Edit sizes are measured inside the donor's own function.
- Result:
  - 27 valid donors among the 40 programs.
  - Every target has a donor.
  - 17 distinct donors are in use. get_factors serves 6 targets, quicksort 5.
  - These counts differ from the user's prototype (15 valid donors, 13 in use). The user was
    shown the difference and chose this reading of rule 2.
- Invalid donors fail on size only:
  - flatten and kheapsort: the wide version changes 1 statement.
  - 11 others: the wide version changes 3 statements.
  - No rewritten program broke a test.
- Files:
  - `outputs/v2/donor_validity.csv` lists every program.
  - `outputs/v2/donors.csv` lists every target.

**Neutral text (5.4).**
- `data/neutral_text.txt` has 2,462 words.
- The text is split into sentences. A program's text starts at sentence
  `random.Random(stable_seed(42, program, "|NT")).randrange(n)` and wraps around.
- The text is cut at the first word count whose block length is closest to the C3 block's length.
  Lengths count the block text alone, without special tokens.
- The pinned Qwen2.5-Coder `tokenizer.json` is byte-identical for both pinned model revisions
  (sha256 `c0382117…`).
- Result: all 80 neutral blocks are within 1 token of their C3 block (68 equal, 12 one token
  shorter).

**Analysis (5.5).**
- Effects are differences of program-level means in percentage points. Each comes with a paired
  bootstrap CI (10,000 resamples, seed 42), a Wilcoxon p, and the number of programs that went up,
  went down and stayed equal.
- A hypothesis "holds" when its CI lies entirely on the hypothesised side of 0.
- The secondary family holds the five contrasts of 5.5 (the `B_C3` - `B_KEEP` contrast counts
  twice, for W and for the correct rate), plus N2 and N3 (both approved by the user):
  - **N2:** W, `S_WIDE` - `B_KEEP`. Can a wide example cancel the preservation clause?
  - **N3:** W, `S_ZERO` - `S_STYLE`. Does the example's style alone, without a visible edit,
    move W?

  These 8 contrasts are Holm-corrected together.
- Sensitivity analyses:
  - "Paste in the example's function" means the patch defines a top-level function named after the
    example's program.
  - "Length gap under 10%" requires both |S_WIDE - S_ONE| and |S_WIDE - S_STYLE| to be under 10%
    of the comparison block. That holds for 23 of the 40 targets.
  - The donor bootstrap resamples donors with replacement and keeps all of each donor's targets.
- Code: `src/metrics_v2.py` (it never uses G, H, follow or copy) and `src/analyze_v2.py`.

**Decision rules (5.6).**
- `analyze_v2.decide` is a pure function, tested on every row of the table.
- The "size" of H1 and H2 is the mean difference in the hypothesised direction (-mean). An effect
  in the wrong direction therefore has a size below 0, which can trigger STOP.

**Oracle (5.7).**
- `src/oracle.py` and `src/input_domains.py`, with the domains the user approved at STOP 0a.
- Inputs on which the QuixBugs reference disagrees with an independent textbook implementation are
  also dropped. So far this applies only to shortest_path_length (textbook Dijkstra): 1 of 400
  candidates. The user approved this at STOP 0b.
- Every verdict stores the md5 of its input set. A verdict judged on another input set is stale and
  is judged again.

### 5.9 N1: dose-response on example size (descriptive only)
The user approved N1 as a middle example size made with rewrite 1 alone. That is buildable only for
some donors.

How it was resolved:
- Of the 17 donors in use, rule 1 changes nothing beyond the fix in 15. Their "middle" example
  would equal S_ONE.
- Middle version = rule 1 alone applied to the donor's FIXED program.
- A donor has a middle version if it is a valid donor, buggy -> middle-fixed changes 2 or 3
  statements, and the middle-fixed program passes the donor's tests.
- Two donors qualify: bitcount (size 2) and mergesort (size 3).
- They serve 5 targets: get_factors, lcs_length, lis, next_palindrome, to_base.
- Decided by the user on 25 Dec 2026: report N1 for these targets only.

The extra cell:
- **`S_MID`**, buggy targets only: the donor's buggy program -> its middle-fixed program.
- 5 targets x 2 variants = 10 tasks, so the main run has 1,050 tasks and 10,500 samples per model
  (not 10,400).
- S_MID is not in the seed replication.

How it is reported:
- `analyze_v2.n1_dose_response` gives the following for these 5 targets, per model, at example
  sizes 0 (S_ZERO), 1 (S_ONE), 2-3 (S_MID) and 4+ (S_WIDE):
  - program-level W, U and pass, with counts;
  - the mean patch edit size among changed samples.
- No test, no CI and no decision is attached. N1 never changes a decision and is never pooled into
  H3. With 5 targets it can only show whether a trend is visible.

### 5.10 Simulation (5.6), from the first study's per-program spread
Method:
- The spread comes from the first study, qwen7b: per-program W(C3) - W(C0) has mean -10.62
  points and SD 20.20 points over 40 programs.
- Each contrast's 40 per-program differences are drawn with replacement from these differences,
  centred, plus the true effect. The four contrasts are drawn independently.
- Each simulated study gets a percentile bootstrap CI with 2,000 resamples, and `decide` classifies
  it. There are 1,000 simulated studies per scenario, seed 42.

Caveats:
- The real contrasts share cells (B_C3 enters H1 and H2; S_WIDE enters both H3 parts), so they are
  correlated. The H2 and H3 contrasts may also spread more or less than C3 - C0.
- The first estimate of 10.6 points was chosen after seeing the data, so it is probably too large.

Source: `outputs/v2/simulation.csv` (`python -m src.analyze_v2 simulate`).

| Scenario (true effects) | H1 holds | H1, H2, H3 all hold | GO-STRONG | GO-WEAK | REVERSED | STOP | INCONCLUSIVE |
|---|---|---|---|---|---|---|---|
| all effects 10.6 pp | 97.5% | 72.5% | 72.5% | 22.7% | 0.0% | 3.0% | 1.8% |
| all effects 7.0 pp | 68.0% | 14.6% | 14.6% | 32.1% | 0.0% | 33.8% | 19.5% |
| all effects 5.0 pp | 34.8% | 1.3% | 1.3% | 11.3% | 0.0% | 59.7% | 27.7% |
| H1 = H2 = 10.6 pp, no scope imitation | 97.5% | 0.1% | 0.1% | 92.0% | 3.1% | 3.0% | 1.8% |
| H1 = H2 = 7.0 pp, no scope imitation | 68.0% | 0.0% | 0.0% | 45.0% | 1.7% | 33.8% | 19.5% |
| H1 = H2 = 5.0 pp, no scope imitation | 34.8% | 0.0% | 0.0% | 12.5% | 0.1% | 59.7% | 27.7% |
| no effect at all | 1.9% | 0.0% | 0.0% | 0.0% | 0.0% | 92.4% | 7.6% |

Reading: with true effects of 7 points, the chance of GO-STRONG is about 15%. A null or weak
result is the likely outcome unless the true effects are near the first estimate.

## 9. LIMITS TO STATE IN EVERY REPORT
- The hypothesis came from these 40 programs. Fresh samples and new controls test it, but not on new bugs.
- Every QuixBugs fix is one statement, so a wide edit is never strictly needed. Losing wide edits may matter more, or less, on real bugs.
- The wide examples contain needless rewrites. Real multi-statement fixes may act differently.
- QuixBugs is small, public and probably in the training data.
- One model family until Stage 3, with size mixed up with quantisation.
- Passing the tests and the oracle is strong evidence of correctness, not proof.

## Deviations
None. The protocol was frozen at commit 52e20eb (user approval, 25 Dec 2026) before any v2 sample was generated; nothing above this section has changed since.

## Stage 3 (written after the Stage 2 decision GO-WEAK and the user's approval, 26 Dec 2026; committed before any Stage 3 sample)
Stage 2 is accepted and committed (d39f7d9). Nothing in sections 5.1-5.10 changes: same edit size, labels, metrics, program-level analysis (paired bootstrap 10,000 resamples, seed 42, Wilcoxon), sampling (temperature 0.7 unless stated, top_p 0.95, n = 10, 768 new tokens, base seed 42, per-task seeds), system message, oracle and audit. Stage 3 asks whether the Stage 2 result is general and useful. It changes no Stage 2 decision, and none of its readings is confirmatory.

### S3.1 Second model family
- Models: DeepSeek-Coder-Instruct 1.3B (`deepseek-ai/deepseek-coder-1.3b-instruct` @ e063262dac8366fc1f28a4da0ff3c50ea66259ca) and 6.7B (`deepseek-ai/deepseek-coder-6.7b-instruct` @ e5d64addd26a6a1db0f9b863abf6ee3141936807). Both run **unquantised in fp16** with vLLM, so this family has the same quantisation at both sizes; 6.7B uses tensor parallel size 2 on the two T4s. Chat template from the pinned tokenizer, system message "You are a helpful coding assistant." (it replaces DeepSeek's default system text). Generation stops at `<|EOT|>` (token 32021, the pinned generation_config).
- Cells: B_C0, B_C3, B_NT, B_KEEP, S_ONE, S_WIDE, S_STYLE from the frozen `outputs/v2/tasks_v2.jsonl` (unchanged prompts): 7 x 80 = 560 tasks, 5,600 samples per model.
- The B_NT blocks were length-matched with the Qwen tokenizer (5.4); DeepSeek's tokenizer is not used for matching.
- Analysis per model: H1, H2, H3a, H3b and the 5.6 decision table, reported "as if primary"; the secondary contrasts whose cells were run (correct S_WIDE - S_ONE; W and correct B_C3 - B_KEEP; N2 W S_WIDE - B_KEEP), Holm-corrected together per model; the pass-loss split.
- Pre-registered reading: **the narrowing effect is seen in the second family if H1 and H2 hold for DeepSeek-Coder-6.7B.** Otherwise the report says it is not seen there.

### S3.2 Decoding sensitivity
- qwen7b and qwen1_5b (Stage 2 revisions), cells B_C0, B_C3, S_WIDE, S_STYLE, **temperature 0.2**, everything else as Stage 2, base seed 42 (same per-task seeds as the main run): 320 tasks, 3,200 samples per model. Rows carry `temperature: 0.2`.
- Analysis per model: H1 (W B_C3 - B_C0) and H3b (W S_WIDE - S_STYLE) at temperature 0.2, beside the Stage 2 values. H3a cannot be computed (S_ONE is not run).
- Pre-registered reading: **the result is consistent at temperature 0.2 if H1 holds for qwen7b at temperature 0.2.**

### S3.3 Must-change prompt
- New cells B_C0_MUST and B_C3_MUST: the frozen B_C0 / B_C3 prompt with the line "The program definitely contains a bug. You must change it." inserted on its own line just before "Return the complete corrected program" (the B_KEEP position). Built by `python -m src.build_tasks_stage3` into `outputs/v2/tasks_v2_stage3.jsonl` (160 tasks; each prompt is its B prompt plus that one line, 12 tokens).
- qwen7b and qwen1_5b, Stage 2 sampling: 1,600 samples per model.
- Analysis per model: W(B_C3_MUST) - W(B_C0_MUST); the interaction per program [W(B_C3_MUST) - W(B_C0_MUST)] - [W(B_C3) - W(B_C0)] against the Stage 2 main run (paired bootstrap); the sentence's own effect within each cell (B_C0_MUST - B_C0, B_C3_MUST - B_C3); the same for U and pass.
- Pre-registered reading: **the sentence removes the effect if, for qwen7b, the CI of W(B_C3_MUST) - W(B_C0_MUST) is not entirely below 0.** If so, the report says so plainly.

### S3.4 Pipeline and checks
- Kaggle (cells in KAGGLE_V2.md, section Stage 3): a smoke test of 2 programs at n = 2 for every new run, then the full runs into `outputs/v2/stage3/raw_family.jsonl`, `raw_t02.jsonl` and `raw_must.jsonl`, with the run log in `outputs/v2/stage3/generation_log_stage3.jsonl`.
- Laptop: `run_tests`, `oracle v2` (same verdict file), `metrics_v2` into `outputs/v2/stage3/metrics_{family,t02,must}.csv`, `analyze_v2 stage3`, `report_stage3` (STAGE3_REPORT.md), `audit`.
- Accept: 5,600 samples per DeepSeek model, 3,200 (temperature 0.2) and 1,600 (must-change) per Qwen model, none missing, every seed and temperature as stated; the audit passes. Then STOP.
- Three readings, no multiplicity correction across them: Stage 3 is exploratory. Words such as "generalises" still need the user's approval.
