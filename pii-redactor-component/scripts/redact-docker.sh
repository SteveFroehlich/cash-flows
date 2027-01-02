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


require_secure_input() {
  local mount="${HOME}/SecureRAM"
  local input="${REDACT_IN:-${mount}/transactions}"

  if [[ -n "${REDACT_IN:-}" ]]; then
    if [[ ! -d "$input" ]]; then
      echo "error: input directory missing: ${input}" >&2
      exit 1
    fi
    return 0
  fi

  if [[ ! -d "$mount" ]] || [[ "$(stat -f %d "$mount")" == "$(stat -f %d "$HOME")" ]]; then
    echo "error: SecureRAM is not mounted. Run ./scripts/setup-secure-ram.sh" >&2
    exit 1
  fi

  if [[ ! -d "$input" ]]; then
    echo "error: missing ${input}. Run ./scripts/setup-secure-ram.sh" >&2
    exit 1
  fi
}

if [[ "${1:-}" == "test" ]]; then
  docker compose build
  REDACT_IN="$ROOT/tests/fixtures" docker compose run --rm --entrypoint pytest redact tests/ -q
  exit 0
fi

require_secure_input
docker compose run --rm redact "$@"
