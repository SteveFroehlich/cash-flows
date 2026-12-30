#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

mkdir -p private-data redacted

if [[ ! -f redaction-config.local.yaml ]]; then
  cat > redaction-config.local.yaml <<'EOF'
# Local overlay. Gitignored. Merged on top of redaction-config.yaml at runtime.
custom_terms: []
replacements: []
EOF
fi


if [[ "${1:-}" == "test" ]]; then
  docker compose build
  docker compose run --rm --entrypoint pytest redact tests/ -q
  exit 0
fi

docker compose run --rm redact "$@"
