# PII Redaction

Redact sensitive data from `.txt`, `.md`, and `.csv` files. Runs offline in Docker.

**Requires:** Docker Desktop

## Setup

1. Point `docker-compose.yml` at your input folder:

```yaml
volumes:
  - /path/to/your/files:/data/in:ro
  - ./redacted:/data/out
```

2. Build once:

```bash
docker compose build
```

## Run

```bash
./scripts/run.sh
```

Redacted files appear in `redacted/`. Originals are never modified.

## Config

`redaction-config.yaml` holds the generic engine settings: entity types, CSV columns, regex patterns, and synthetic fixture terms.

Household-specific custom terms and find→replace mappings go in `redaction-config.local.yaml`. That file is gitignored. The redactor merges it on top of `redaction-config.yaml` at runtime.

On a new machine, copy `redaction-config.local.yaml` into `pii-redactor-component/` through a private channel. If the file is missing, `scripts/redact-docker.sh` creates an empty overlay so Docker can mount it.

Config-only changes apply on the next run (no rebuild needed). Code changes require `docker compose build`.
