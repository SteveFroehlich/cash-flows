Build a local-only PII redaction CLI.

Goal:
Take raw text/markdown/CSV files, detect sensitive info, and write redacted copies to an output folder. No network calls at runtime.

Runtime:
- Docker only (Docker Desktop on host). Do not require local Python, pip, spaCy, or Presidio installs.
- Image name: `redact`
- Compose service/container name: `redact`
- Compose uses `network_mode: none` (fully offline at runtime)

Use:
- Python 3.11 (inside container)
- Microsoft Presidio as the default detection engine
- spaCy `en_core_web_sm` for NER (installed from wheel in `requirements.txt`)
- Regex patterns for phones, emails, URLs, IPs, plus config-defined patterns
- Custom literal terms from config
- Configured find→replace mappings (case-insensitive whole-word)
- `click` pinned explicitly (required by spaCy CLI imports)

Inputs:
- One file or directory
- Supported formats: `.txt`, `.md`, `.csv`
- Config file: `redaction-config.yaml` (mounted into container at `/app/redaction-config.yaml`)
- Local overlay: `redaction-config.local.yaml` (gitignored; mounted at `/app/redaction-config.local.yaml`; merged at runtime)
- Input files mounted read-only at `/data/in` (host path: `~/SecureRAM/transactions`, created by `scripts/setup-secure-ram.sh`)
- Output written to `/data/out` (default host path: `./redacted/`)

Detect:
- Names, emails, phone numbers, addresses/locations, dates, organizations, URLs, IP addresses (via Presidio)
- Account numbers and other patterns (via regex; config merges with built-in defaults)
- Custom terms from config (exact string match)
- Find→replace mappings from config (case-insensitive whole-word; uses the configured replacement text)

Detection pipeline:
1. `PresidioDetector` — Presidio `AnalyzerEngine` + spaCy
2. `RegexDetector` — built-in patterns merged with config `regex_patterns`
3. `CustomTermsDetector` — literal terms from config
4. `ReplacementsDetector` — `find`/`replace` mappings from config
5. `merge_entities()` — dedupe overlaps; longer span wins; priority on ties: replacements > custom_terms > regex > presidio

Output:
- Redacted file(s) in output directory
- Optional audit JSON: entity type, confidence, line number, replacement placeholder, detector
- Never log or write raw sensitive values

Replacement style:
- Consistent placeholders per file:
  - Jordan Hale → `[PERSON_1]`
  - jordan.hale@example.com → `[EMAIL_1]`
  - custom term → `[CUSTOM_1]`
  - configured replacement → the `replace` text (`Example Bank` → `bank`)
- Preserve readability

Privacy:
- Must run fully offline at runtime
- No telemetry, no cloud LLM, no external API calls
- No raw PII in logs, errors, or audit output
- `engine.py` configures tldextract to use bundled suffix data (no runtime fetch)
- tldextract cache warmed during Docker build
- `private-data/`, `redacted/`, `logs/`, and `redaction-config.local.yaml` are gitignored; excluded from Docker build context via `.dockerignore`

Architecture:
- `redact_cli.py` — CLI entrypoint (`redact`, `scan` subcommands)
- `engine.py` — config loading, detector orchestration, file collection
- `detectors/`
  - `presidio_detector.py`
  - `regex_detector.py`
  - `custom_terms_detector.py`
  - `replacements_detector.py`
  - `types.py` — `DetectedEntity`, `merge_entities()`
- `redactors/placeholder_redactor.py`
- `redaction-config.yaml` — committed generic settings
- `redaction-config.local.yaml` — local overlay for household-specific terms and replacements; gitignored
- `tests/` — acceptance tests + `fixtures/sample.md`
- `Dockerfile`, `docker-compose.yml`
- `scripts/setup-secure-ram.sh` — mount the `~/SecureRAM` RAM disk and create `~/SecureRAM/transactions`
- `scripts/teardown-secure-ram.sh` — detach the RAM disk and remove `~/SecureRAM`
- `scripts/redact-docker.sh` — compose wrapper; `./scripts/redact-docker.sh test` builds and runs pytest
- `scripts/run.sh` — one-liner to redact `/data/in` → `/data/out` recursively
- `logs/` — user-written build/test logs (not committed)
- `README.md` — concise human docs

Docker:
- `Dockerfile`: `python:3.11-slim`, `PYTHONPATH=/app`, installs deps + spaCy model wheel, copies app code
- `docker-compose.yml`: mounts `~/SecureRAM/transactions` → `/data/in:ro`, `./redacted` → `/data/out`, config → `/app/redaction-config.yaml:ro`, local overlay → `/app/redaction-config.local.yaml:ro`. Tests override the input mount with `REDACT_IN=tests/fixtures`.

Commands (inside container paths):
```bash
# Mount the RAM disk and create ~/SecureRAM/transactions
./scripts/setup-secure-ram.sh

# Build image
docker compose build

# Run tests
./scripts/redact-docker.sh test

# Redact (via helper)
./scripts/redact-docker.sh redact /data/in --out /data/out --recursive

# Redact (daily shortcut)
./scripts/run.sh

# Scan only (audit JSON, no redacted file)
./scripts/redact-docker.sh scan /data/in/file.md --audit /data/out/audit.json

# Wipe the RAM disk
./scripts/teardown-secure-ram.sh
```

Direct CLI (if running Python locally or overriding entrypoint):
```bash
python redact_cli.py redact /data/in --out /data/out --recursive
python redact_cli.py redact /data/in/file.md --out /data/out --audit /data/out/audit.json
python redact_cli.py scan /data/in/file.md --audit /data/out/audit.json
```

Acceptance tests (`tests/test_redaction.py`):
- Sample fixture with names, emails, phones, addresses, orgs, account numbers, URLs, IPs, dates, custom terms
- Verify detected values are removed from redacted output
- Verify placeholders are consistent within a file
- Verify original file is never modified
- Verify audit file does not contain raw PII

When changing dependencies or Python code, rebuild the image. Config changes (`redaction-config.yaml` or `redaction-config.local.yaml`) take effect on next run without rebuild (both files are volume-mounted).

When the smaller spaCy model misses entities, add household-specific strings to `custom_terms` in `redaction-config.local.yaml`, or add/adjust `regex_patterns` in `redaction-config.yaml`, rather than switching models unless accuracy requires it.
