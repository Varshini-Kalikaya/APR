# ASSUMPTIONS

One line each, in the order they were made. Phase in brackets.

1. [setup] The project lives in `MAJ_PROJ/evidence-sycophancy-apr/` with its own `git init`, because the only enclosing Git repo is the whole user home directory.
2. [setup] Local development uses a `.venv` on Python 3.10.11 (inside the Kaggle range), not the system default 3.14 or Anaconda 3.13.
3. [setup] `config.yaml` adds a `quixbugs:` block (url, pinned commit, clone dir). It holds paths only and adds no definitions.
4. [setup] The clone script is `src/clone_quixbugs.py`, because section 7's layout has no `scripts/` folder. It refuses to run if HEAD is not the pinned commit or the clone has local changes.
5. [setup] Config hash = first 12 hex characters of md5 over the config as canonical JSON (sorted keys).
6. [setup] JSONL resume: a last line that does not parse is skipped on read and cut off before the next append. A bad line anywhere else raises an error (real corruption, never silently skipped).
7. [phase 1] Normalisation removes bare `str` statements at every depth. If a required block becomes empty (e.g. a class with only a docstring), one `pass` is inserted so the code still parses.
8. [phase 1] `run_program_tests(..., workdir)`: `workdir` is the PARENT folder. Each call creates a fresh unique temp folder inside it (default: the system temp folder) and deletes it afterwards.
9. [phase 1] The sandbox copies all of `python_testcases/` and `json_testcases/`, plus `conftest.py` and `python_programs/node.py`. It never copies `correct_python_programs/`, so code under test cannot import a reference fix.
10. [phase 1] The child environment is an allowlist (PATH and Windows system variables, plus HOME/TEMP pointing into the sandbox). Every other variable, including any token or key, is dropped.
11. [phase 1] `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` in the child, so third-party pytest plugins (common on Kaggle) cannot change results between machines. The section 4 command is otherwise used exactly.
12. [phase 1] pass = pytest exit 0 AND summary line shows >=1 passed, 0 failed, 0 errors. fail = exit 1 AND summary shows >=1 failed and 0 errors. Everything else is `error`. This stops a missing module (exit 1) from being counted as a test failure, and stops a program that calls `os._exit(0)` from counting as a pass.
13. [phase 1] Linux limits: RLIMIT_CPU = timeout + 5 s and RLIMIT_AS = 2 GiB on the pytest child. Windows has no CPU or memory limit, only the wall-clock timeout and Job Object tree kill.
14. [phase 1] `test_summary`: pytest lines matching `^E(\s|$)` (pytest's error-explanation lines, not lines such as `ERROR ...`), joined by newlines, with sandbox and temp paths removed, cut to 400 characters. The timeout message uses `timeout_s` from config (10).
15. [phase 1] `included` requires the result to hold for BOTH raw and normalised code: correct passes, and buggy does not pass. `buggy_status`, `correct_status` and `test_summary` in the report come from the NORMALISED run, since normalised code is what every later step uses.
16. [phase 1] `test_summary` is produced on the machine that runs the sanity phase (Windows here) and stored. Later phases read it from `outputs/`, so prompts do not change between Windows and Kaggle.
17. [phase 1] The sandbox timeout stays at 10 s as specified, although correct `levenshtein` needs 9.4 to 9.6 s on this machine (margin about 0.5 s). The user continued without asking for a change. Any correct patch that times out will show up as `timeout` in the results; check `levenshtein` there.
18. [phase 2] Statement units are pre-order, with headers only. The alignment key is (nesting depth, `ast.dump(header)`), so a statement moved into or out of a block counts as changed; it is labelled `other`.
19. [phase 2] Alignment uses `difflib.SequenceMatcher(autojunk=False)`. In a `replace` block of unequal length, units are paired in order, and leftover units count as insert or delete.
20. [phase 2] "Identical except operator nodes / Constant values" means every difference found by a parallel AST walk sits in an operator field (BinOp.op, BoolOp.op, UnaryOp.op, Compare.ops, AugAssign.op) / in `Constant.value`. Swapped operands are not an operator change.
21. [phase 2] "For iterable" = the `iter` of a `for` STATEMENT only, not of a comprehension. "Differs inside" a test means ANY difference lies inside it, not all of them.
22. [phase 2] "Differs in a Call's function or arguments" = some difference lies inside a Call's func/args/keywords, OR the statement's multiset of calls (function + arguments) changed, so an added or removed call counts. The narrow reading gave call_or_argument 8 and other 13. The broad one moves exactly flatten, lis, max_sublist_sum and minimum_spanning_tree to call_or_argument, giving the expected 12 / 9.
23. [phase 2] `data/fixtypes_override.csv` has columns program, primary, reason. It starts with only a header (0 overrides). An override for an unknown program or label is an error.
24. [phase 3] Renaming uses ONE name-level mapping for all scopes of both programs. A name is renamed only if it is bound as a parameter or function local somewhere and is never protected anywhere in either program, so every scope stays consistent.
25. [phase 3] Every keyword-argument name used in a call is protected, so a parameter with that name is NOT renamed (otherwise `f(key=...)` would no longer match `def f(key)`). Comprehension targets count as locals and are renamed. Lambda parameters are function parameters and are renamed. Names bound in a class body are class attributes and are kept.
26. [phase 3] A new name also counts as a collision if it equals a name already present in either program. Collisions lengthen the hash of every name involved by one hex digit at a time and are logged in `outputs/variants.json`.
27. [phase 3] Renamed runs go into the same resumable `outputs/sanity_runs.jsonl` with version `renamed`. `outputs/variants.json` stores, per program, the renamed buggy and correct code, the mapping, statuses and the renamed variant's own `test_summary` (5.5: "THAT variant's buggy program").
28. [phase 3] A parameter or local whose name is also a builtin stays unrenamed ("never rename builtins"). Only case: `sieve`'s parameter `max`. All other parameters and locals in the 40 programs are renamed.
