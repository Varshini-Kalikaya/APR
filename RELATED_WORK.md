# Related work (second study)

These four papers are named in the study's master prompt. Each was read on arXiv (abstract page and
HTML full text) on 25 Dec 2026.

Parts of some long HTML pages were taken from an automatic extract rather than read line by line:
- 2611.31993 from Section VI on
- 2609.04061 from Appendix D.3 on
- 2609.10123 for its appendices
- 2507.10103 from Section 4.2 on

Statements that rest on those parts are marked *(extract)*. Before citing a number, check it against
the paper. The audit row "Novelty unclear" stays OPEN until the user has done this.

## Summary

| Paper | What it varies | What it measures | Controls the example fix's edit size? | Measures the patch's edit size? |
|---|---|---|---|---|
| 2611.31993 (vulnerability repair, example selection) | How examples are chosen: zero-shot, random, cluster-guided, impact-guided, oracle | pass@3, judged on source (no compiling or running) | No | No |
| 2609.04061 (over-editing) | A preservation clause in the prompt, reasoning or not, model size, post-training method | Pass@1, excess Levenshtein distance against the gold fix, added cognitive complexity | No (its prompts contain no example fix) | Yes |
| 2609.10123 (iterative fixing of correct programs) | Edit format (whole file or search/replace), correct or incorrect start, temperature, steering | Repair rate α, damage rate β, attractors | No | No |
| 2507.10103 (SelRepair) | Retrieval on or off, the two retrievers, fine-tuning, the threshold of a gate on retrieved pairs | Exact match, BLEU-4, CodeBLEU, input length, inference time | No | No |

None of the four varies, or holds fixed, the size of the example fix shown in the prompt. That size
is this study's manipulation: S_ONE, S_WIDE and S_STYLE show the same bug and the same final code,
and differ only in how large the visible edit is.

## 1. arXiv 2611.31993: random against guided fix examples for vulnerability repair
Zichen Liu, Liangyi Huang, Stanley Nguyen, Kha Tu Nguyen, Xinda Wang, Xusheng Xiao. "Not Just Any
Example: Security Requirements and Fix Patterns for Guiding LLM Vulnerability Repair", v1, 24 Nov 2026.

- **Task:**
  - Repairing C/C++ vulnerabilities with retrieved fix examples, in a plan-then-code workflow.
  - 291 held-out repair targets from 75 repositories, and a pool of 5,642 examples *(extract)*.
  - Four generators: one commercial model, gpt-oss-120b, Qwen3.8-27B and GLM-4.5-Air.
- **Varies:**
  - How the three examples in a prompt are chosen: zero-shot, random, cluster-guided,
    impact-guided or oracle *(extract)*.
  - Also the retrieval query, the clustering representation, and target difficulty.
- **Measures:**
  - pass@3, judged on source. A candidate passes if it blocks the same dangerous path with an
    equivalent control-flow effect; nothing is compiled or run *(extract)*.
  - Plan quality.
- **Finding (abstract):** guided selection raises the four-model mean pass@3 from 37.9% (zero-shot)
  to up to 49.2%. Random examples reach 36.9%.
- **Edit size:**
  - The paper stratifies targets by the edit complexity of the developer's own patch.
  - It does not control, vary or report the size of the example fixes. Ranking uses code-change
    similarity, family diversity and impact categories.
  - It does not measure the size of the generated patches.
- **Relation to this study:** it shows that which example is shown matters. It does not separate
  what the example teaches from how much it edits.

## 2. arXiv 2609.04061: over-editing in repair
Tongyao Zhu, Wei Hern Lim, Min-Yen Kan. "When Models Edit Too Much: On the Fidelity of Minimal Code
Edits", v2, 20 Oct 2026 (EMNLP 2026 Main).

- **Task:**
  - Fixing Python functions from BigCodeBench, with one or two AST-level corruptions injected per
    task. 232 tasks have one, 168 have two, and no corruption touches more than two lines.
  - Frontier models and Qwen2.5-Coder-Instruct from 0.5B to 32B.
  - Post-training on Qwen3-4B *(extract)*.
- **Varies:**
  - A preservation clause. The prompt ends "Fix and complete my function.", and the explicit
    version adds "…but keep as much of the original code as possible".
  - Reasoning or not, model size, and post-training method: SFT, rSFT, DPO, RL and others
    *(extract)*.
- **Measures:**
  - Pass@1.
  - Excess normalised token Levenshtein distance, defined as d(model, corrupted) - d(gold, corrupted).
  - Added cognitive complexity.
- **Findings:**
  - Abstract: the best intervention lowers average excess Levenshtein distance from 0.195 to 0.131,
    cuts added cognitive complexity by 26.6%, and raises Pass@1 by 2.3 points.
  - Section 3.2 heading: "Size scaling does not monotonically reduce over-editing."
- **Edit size:**
  - It measures how large the model's patch is, against a known minimal fix. This is the closest of
    the four papers to this study's outcome.
  - Its prompts contain no example fix, so example size is neither controlled nor varied.
- **Relation to this study:**
  - Its preservation clause is this study's B_KEEP baseline, using a sentence close to its wording.
  - It measures over-editing as distance from the gold fix; this study counts changed statements in
    the target function (5.1).
  - This study asks whether an example's edit size moves patch size, which that paper does not test.

## 3. arXiv 2609.10123: models "fix" correct programs
Xietao Wang-Lin, Anton Isopoussu, Louis Mahon. "If It's Not Buggy, Don't Fix It: On the Dynamics of
Iterative Bug-fixing with LLMs", v1, 9 Sep 2026.

- **Task:**
  - Blind, repeated fixing of C++ submissions from CodeContests+: 20 problems with 40 submissions
    each, up to 100 turns.
  - The model sees only the current code. Models: Gemini 2.5 Flash-Lite and Qwen2.5-7B-Instruct.
- **Varies:**
  - Edit format: whole file, or search/replace blocks with "fix the single most important bug".
  - A correct or incorrect start, temperature 0 or 0.7, and a "bugginess" steering vector.
- **Measures:**
  - Repair rate α = P(next correct | current incorrect).
  - Damage rate β = P(next incorrect | current correct).
  - Attractors (fixed points and cycles).
- **Findings (Table 2):**
  - Search/replace blocks at temperature 0: Gemini has damage rate β = 0.293 from a correct start
    and repair rate α = 0.023 from an incorrect start. Qwen's β is 0.424.
  - Section 4.1: "For SRBs, the damage rate is substantially higher than the repair rate; for
    whole-file edits, the two are similar."
- **Edit size:**
  - Not measured. The two edit formats differ in scope as well as format, and the paper does not
    separate the two.
  - No examples are shown.
- **Relation to this study:**
  - Showing a correct program to a repair model, as in A_C0_correct and A_C3_correct, is not new on
    its own; this paper already does it.
  - What this study adds is whether a fix example restrains editing of a correct program
    (A_C3_correct against A_C0_correct). That paper does not test this.

## 4. arXiv 2507.10103: SelRepair
Hanyang Guo, Xiaoheng Xie, Hong-Ning Dai, Peng Di, Yu Zhang, Bishenghui Tao, Zibin Zheng.
"Accelerating Automatic Program Repair with Dual Retrieval-Augmented Fine-Tuning and Patch
Generation on Large Language Models", v1, 14 Jul 2025.

- **Task:**
  - Generating fixed methods from buggy ones with a fine-tuned model and two retrievers.
  - Datasets: Tufano subsets 1 and 2 (Java), VulRepair (C/C++), an enterprise set, and Defects4J
    *(extract)*.
- **Varies:**
  - Retrieval on or off, and each of the two retrievers.
  - Fine-tuning.
  - A threshold on similarity that decides whether a retrieved bug-fix pair enters the context.
    This is a per-pair gate, not a decision about whether to retrieve at all.
- **Measures:**
  - Exact match, BLEU-4, CodeBLEU.
  - Input length and inference time.
- **Findings:**
  - Abstract: 26.29% and 17.64% exact match on two datasets.
  - Without retrieval, exact match drops to 15.02, 6.52 and 19.24 (Table 2).
  - The paper gives its RAG codebase size as 200 in Table 4 and 2,000 in Appendix E.1.
- **Edit size:** neither the size of the retrieved example fixes nor the size of the generated
  patches is controlled or measured.
- **Relation to this study:** it decides whether a retrieved pair is used. This study does not build
  a gate (master prompt, "Do not build"). It studies what a shown example does to the size of the
  edit.

## What this study claims as new
This claim stays exploratory until Stage 5:
- **Controlled manipulation.** The study changes only the size of a fix example's visible edit.
  It holds the example's bug, its behaviour, and its final code (S_WIDE against S_STYLE) fixed.
- **Outcome.** It measures the effect on the size of the model's edit (W). It compares this with
  the known prompt remedy (B_KEEP, after 2609.04061) and with a length-matched neutral text (B_NT).
- None of the four papers above varies or controls example edit size.

Not claimed:
- a new repair technique;
- that the correct-program control is new (2609.10123 has one);
- any result on benchmarks other than the 40 Python QuixBugs programs.
