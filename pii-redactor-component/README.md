# PII Redaction

Redact sensitive data from `.txt`, `.md`, and `.csv` files. Runs offline in Docker.

**Requires:** Docker Desktop, macOS

## Quick start

```bash
cd pii-redactor-component
./scripts/security-setup.sh
./scripts/setup-secure-ram.sh
# copy raw files into ~/SecureRAM/transactions
./scripts/run.sh
./scripts/teardown-secure-ram.sh
```

## Setup

1. Create the RAM disk and raw-file folder:

```bash
./scripts/setup-secure-ram.sh
```

This mounts `~/SecureRAM` and creates `~/SecureRAM/transactions`. Details: `security-and-secure-data.md`.

2. Build once:

```bash
docker compose build
```

## Run

Put raw files in `~/SecureRAM/transactions`, then:

```bash
./scripts/run.sh
```

Redacted files appear in `redacted/`. Originals are never modified.

When finished, wipe the RAM disk:

```bash
./scripts/teardown-secure-ram.sh
```

## Config

`redaction-config.yaml` holds the generic engine settings: entity types, CSV columns, regex patterns, and synthetic fixture terms.

Household-specific custom terms and find→replace mappings go in `redaction-config.local.yaml`. That file is gitignored. The redactor merges it on top of `redaction-config.yaml` at runtime.

On a new machine, copy `redaction-config.local.yaml` into `pii-redactor-component/` through a private channel. If the file is missing, `scripts/redact-docker.sh` creates an empty overlay so Docker can mount it.

Config-only changes apply on the next run (no rebuild needed). Code changes require `docker compose build`.
