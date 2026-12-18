#!/usr/bin/env bash
# Run Semgrep (pinned version) with the community Java rules (pinned commit)
# on the sanitized cases. Metrics off, no Semgrep account, no Pro/interfile rules.
set -euo pipefail
cd "$(dirname "$0")/.."

EXPECTED_VERSION="1.187.0"
RULES_COMMIT="a5ad1714f00c9f7fde980cab0ea1d6dc6d414fd2"

actual=$(semgrep --version)
[[ "$actual" == "$EXPECTED_VERSION" ]] || { echo "Semgrep $actual found, $EXPECTED_VERSION expected (pip install semgrep==$EXPECTED_VERSION)"; exit 1; }
rules_head=$(git -C ext/semgrep-rules rev-parse HEAD)
[[ "$rules_head" == "$RULES_COMMIT" ]] || { echo "semgrep-rules at $rules_head, expected $RULES_COMMIT"; exit 1; }

mkdir -p results
semgrep scan \
  --config ext/semgrep-rules/java \
  --exclude '*.test.yaml' \
  --metrics=off --disable-version-check \
  --json --output results/semgrep_raw.json \
  --jobs 4 --timeout 60 \
  data/cases
echo "Semgrep $actual, rules $rules_head -> results/semgrep_raw.json"
