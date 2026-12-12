#!/usr/bin/env bash
# Runs the whole backend suite: pytest unit tests, then each integration script in its own process
# (they patch module globals at import time, so they can't share one interpreter).
set -uo pipefail
cd "$(dirname "$0")/.."

PY=${PYTHON:-python3}
fail=0

echo "== unit tests (pytest)"
$PY -m pytest -q || fail=1

SCRIPTS=(
  test_e2e test_keyword_spelling test_keyword_grounding test_jobs_cover test_justify test_parse_layout
  test_typography test_pdf test_file_names test_jd_fetch test_fuzz_docx_edit test_claude_code
  test_web_search test_default_resume test_find_jobs test_instruct test_new_bullets test_refine
)
for t in "${SCRIPTS[@]}"; do
  if out=$($PY "tests/$t.py" 2>&1); then
    echo "PASS $t"
  else
    echo "FAIL $t"; echo "$out" | tail -20; fail=1
  fi
done

exit $fail
