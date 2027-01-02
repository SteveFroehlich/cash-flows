# cash-flows

Income, spent, saved. Local only.

Copy `pii-redactor-component/redaction-config.local.yaml` in privately. Stage raw files on the RAM disk, then redact:

```bash
cd pii-redactor-component
./scripts/setup-secure-ram.sh
# copy raw files into ~/SecureRAM/transactions
./scripts/run.sh
./scripts/teardown-secure-ram.sh
```

Rules: `AGENTS.md`.
