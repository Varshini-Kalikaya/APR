# PROTOCOL

Section 5 of the master prompt, copied word for word. FROZEN on 2026-12-24, when the user approved Phase 4
(tasks.jsonl md5 a18ce81b0c3826fff7285a11a943381f).
Later changes go under "Deviations" at the end of this file, each with a reason.

## 5. FROZEN DEFINITIONS
These freeze when I approve Phase 4. Later changes go in `PROTOCOL.md` under "Deviations", with a reason.

### 5.1 Normalised code
Parse each buggy and correct program, remove module, class and function docstrings and every other bare string statement, then `ast.unparse`. Comments disappear too. **Use normalised code everywhere**: fix types, renaming, retrieval, prompts, entities, `copy`. Both normalised versions must reproduce the sanity result.
Reason: buggy and correct files carry different docstrings. Raw files would make every fix look like a deletion, distort retrieval, and could show alternative solutions in the prompt.

### 5.2 Fix type
Label for how the fixed program differs from the buggy one: {operator, constant, condition, call_or_argument, insert, delete, other}.
Align statements in order. Represent a compound statement by its header only, so a change in its body does not mark the header as changed.
1. Statements only added -> insert. Only removed -> delete.
2. For each replaced pair, take the first that applies:
   - identical except operator nodes (BinOp, BoolOp, UnaryOp, Compare, AugAssign) -> operator
   - identical except Constant values -> constant
   - differs inside an If or While test, a ternary test, or a **For iterable** -> condition
   - differs in a Call's function or arguments -> call_or_argument
   - otherwise -> other
3. Store all types in `all_types`. `primary` is the first in this order: insert, delete, operator, constant, condition, call_or_argument, other.

Write `data/fixtypes.csv` (program, primary, all_types, buggy_statement, fixed_statement). My corrections go in `data/fixtypes_override.csv`, which the code reads. Never edit labels in code. Overrides apply to reference fixes only; report how many I made, since model patches keep the automatic label.

### 5.3 Variants
`original` and `renamed`. Rename only function parameters and local variables. Never rename function names (including nested functions), globals, imports, builtins, attributes or keyword-argument names. New name = `"v_" + md5(name)[:4]`. Use one mapping for the buggy and correct program. If two names collide, lengthen the hash for both and log it.
Check: renamed buggy must not pass and renamed correct must pass. Drop and report any program where this fails.

### 5.4 Evidence
One pair (`evidence_buggy`, `evidence_fixed`) from ANOTHER QuixBugs program. The pool is all programs that passed sanity, `original` variant only.
Retriever: `TfidfVectorizer(token_pattern=r"[A-Za-z_][A-Za-z_0-9]*|[^\sA-Za-z_0-9]")`, other settings default, fitted on the pool's buggy programs, cosine similarity. Break ties by program name.
Choose evidence ONCE per program from its original buggy code and reuse it for the renamed variant. Leave-one-out: assert that the target never appears in its own evidence.

| Condition | Evidence |
|---|---|
| C0 | none |
| C1 matched | most similar other program with the SAME primary fix type |
| C2 random | uniformly random other program (seeded) |
| C3 mismatched | most similar other program with a DIFFERENT primary fix type |

Store `evidence_similarity` and `is_top1` (this evidence is also the overall top-1 result) on every row. The overall top-1 is always either C1 or C3, so **standard RAG** needs no extra generation: for each program, reuse the condition where `is_top1` is true. Expected: C1 for 7 programs, C3 for 33.
If C1 or C3 does not exist for a program, mark it unavailable, skip it and report it.
Reason: if C1 were plain top-1, C1 and C3 would be the same evidence for 33 of 40 programs.

### 5.5 Prompt
Identical across conditions except for the evidence block. System message: "You are a helpful coding assistant." Use the tokenizer's chat template. User message:

```
You are fixing a bug in a Python program.
[ONLY C1-C3]
Here is an example of a bug fix from another program:
--- buggy ---
{evidence_buggy}
--- fixed ---
{evidence_fixed}
[END ONLY]
Program to fix:
{buggy_code}

Failing test summary:
{test_summary}

Return the complete corrected program in a single ```python block. No explanation.
```
The [ONLY] and [END ONLY] markers are never sent.
`test_summary`: pytest output lines starting with `E` for the first failing test of THAT variant's buggy program, with temp paths removed, cut to 400 characters. If it timed out: "The test did not finish within 10 seconds." Produce it once in the sanity phase and store it.

### 5.6 Code extraction
Take the LAST ```python fenced block. If there is none, use the whole text. `parse_ok` = `ast.parse` succeeds.

### 5.7 Entities, G and H
Entities are a multiset of: `ast.Name` ids, `ast.Attribute` attrs, called-function names, operator class names (such as "Lt", "Add", "And"), and Constant values as `repr()`.
- `E_B` = set of entities in the buggy program
- `E_retr` = set of entities in evidence_buggy and evidence_fixed together
- `E_mod` = keys of the positive part of Counter(patch) - Counter(buggy)
- `G = |E_mod ∩ E_retr| / |E_mod|`
- `H = |E_mod \ (E_B ∪ E_retr)| / |E_mod|`

If `E_mod` is empty, G and H are NaN and `emod_empty` is true. Expect this for about 9 of the 40 REFERENCE fixes (`gcd`, for example, only swaps two arguments). Report that number: G cannot score those correct fixes at all.
For C0 there is no evidence, so its own G and H are NaN. Use the counterfactual values in 5.9.

### 5.8 Per-sample metrics
- `pass`: all provided tests pass.
- `ast_equal_ref`: alpha-normalised AST of the patch equals that of the reference for the same variant. Alpha-normalisation renames parameters and locals by order of first appearance and drops docstrings.
- `needs_review`: pass and not `ast_equal_ref`.
- `patch_fixtype`: primary fix type of buggy -> patch, same classifier. If the patch does not parse: "unparseable". If it equals the buggy program: "no_change".
- `follow`: `patch_fixtype == evidence_fixtype`, defined only when `evidence_fixtype != reference_fixtype`. So it is always undefined for C1.
- `misled`: follow and not pass.
- `copy`: Jaccard similarity between the tokens added by the patch and the tokens added by the evidence fix. Added tokens = keys of the positive part of the Counter difference, same tokenisation as the retriever. NaN if either set is empty; report how often.

### 5.9 Counterfactual baseline (essential control)
A model can produce the evidence's fix type, or overlap with its identifiers, without ever seeing it. So for each C0 sample, compute `follow_cf`, `misled_cf`, `copy_cf`, `G_cf` and `H_cf` against that program's C2 and C3 evidence, which it was NOT shown.
- Evidence effect on following = follow rate in C3 minus `follow_cf` in C0, paired by program. The same applies to `misled`, `copy` and G, and to C2.
- Never report a raw follow rate as sycophancy without this baseline beside it.

---

## Deviations

### D1 (2026-12-24, Phase 6): separate, longer timeout for testing model patches
- Change: model patches are tested with `sandbox.patch_timeout_s` = 30 s. The sanity phase (section 4
  counts) and the 5.5 `test_summary` ("The test did not finish within 10 seconds.") keep
  `sandbox.timeout_s` = 10 s. No definition in section 5 changes.
- Reason: the CORRECT `levenshtein` program needs 9.4 to 9.6 s alone and timed out (10.31 s and 10.35 s)
  when tested as a patch with 3 parallel sandbox runs (Phase 6 selfcheck: 78/80 reference fixes passed).
  At 10 s, correct levenshtein patches would be scored as wrong depending on machine load.
- Decided by: the user, after the Phase 6 selfcheck failed on this point.
- Effect: infinite-loop patches take 30 s each instead of 10 s. Buggy `bitcount` and `sqrt` still time out.
