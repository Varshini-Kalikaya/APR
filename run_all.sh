#!/usr/bin/env bash
# Whole pipeline on a CPU machine (Windows Git Bash or Linux). Generation is GPU work and runs on
# Kaggle (README "Generation on Kaggle"); this script uses the committed outputs/raw_outputs.jsonl.
# Every step is deterministic and resumable: finished items are skipped, so re-running is safe.
#
#   bash run_all.sh            # all steps
#   bash run_all.sh analysis   # only: test running -> metrics -> analysis -> review export
#
# PY selects the interpreter; default: .venv (Windows or Linux layout), else python3.
set -euo pipefail
cd "$(dirname "$0")"

if [ -z "${PY:-}" ]; then
  if   [ -x .venv/Scripts/python.exe ]; then PY=.venv/Scripts/python.exe
  elif [ -x .venv/bin/python ];         then PY=.venv/bin/python
  else PY=python3; fi
fi
echo "== interpreter: $PY ($("$PY" --version 2>&1))"
step() { echo; echo "== $*"; "$PY" -m "$@"; }

if [ "${1:-all}" != "analysis" ]; then
  step src.clone_quixbugs                       # pinned QuixBugs -> data/quixbugs
  step pytest -q                                # unit tests (< 30 s)
  step src.build_tasks sanity                   # Phase 1 -> outputs/sanity_report.json
  step src.fixtype                              # Phase 2 -> data/fixtypes.csv
  step src.build_tasks variants                 # Phase 3 -> outputs/variants.json
  step src.build_tasks tasks                    # Phase 4 -> outputs/tasks.jsonl (refuses to change it)
  step src.run_tests selfcheck                  # Phase 6 acceptance -> outputs/checks/
fi

if [ ! -s outputs/raw_outputs.jsonl ]; then
  echo "outputs/raw_outputs.jsonl is missing: run generation on Kaggle first (README)." >&2
  exit 1
fi
step src.run_tests run                          # Phase 6 -> outputs/test_results.jsonl
step src.metrics                                # Phase 7 -> outputs/metrics.csv
step src.analyze checkpoint                     # C0 checkpoint table
step src.analyze all                            # Phase 8 -> outputs/tables/, outputs/figures/
step src.review export                          # Phase 9 -> outputs/review/ (never overwrites filled sheets)
step src.report                                 # README Results section, from the tables
echo; echo "== done. After both reviewers filled their sheets: $PY -m src.review kappa"
