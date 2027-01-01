#!/bin/bash
# Checks the style of all the code, as GitHub does on every push. Add --fix to tidy it instead.
set -euo pipefail
cd "$(dirname "$0")/.."
RUFF=(uv run --quiet --directory sync ruff)
CODE=(. ../evals ../package)
if [ "${1:-}" = "--fix" ]; then
  "${RUFF[@]}" check --fix "${CODE[@]}"
  "${RUFF[@]}" format "${CODE[@]}"
  npm --prefix frontend run style -- --write
else
  "${RUFF[@]}" check "${CODE[@]}"
  "${RUFF[@]}" format --check "${CODE[@]}"
  npm --prefix frontend run style
fi
echo "Style is good."
