# Statement Generator

Minimal CSV-based monthly budget reporting system.

## Files

- `accounts.csv`: account reference data.
- `transactions.csv`: source of truth for all computations.
- `monthly-summary.csv`: generated monthly output.
- `build_monthly_summary.py`: generator script.

## transactions.csv schema

```csv
date,description,amount,type,category,exception,notes
```

- `date`: `YYYY-MM-DD`
- `type`: one of `income`, `expense`, `transfer`
- `amount`:
  - `income`: positive value
  - `expense`: usually negative (positive accepted and treated as outflow)
  - `transfer`:
    - positive = inbound transfer to checking
    - negative = outbound transfer from checking

## Generate monthly summary

From `statement-generator/` (default local files):

```bash
python3 build_monthly_summary.py
```

Use data from one directory and write output to another:

```bash
python3 build_monthly_summary.py \
  --input-dir /path/to/source-csvs \
  --output-dir /path/to/output-folder \
  --plots-dir /path/to/plot-folder
```

Use fully explicit file paths:

```bash
python3 build_monthly_summary.py \
  --transactions /path/to/source-csvs/transactions.csv \
  --accounts /path/to/source-csvs/accounts.csv \
  --output /path/to/output-folder/monthly-summary.csv \
  --plots-dir /path/to/plot-folder
```

### Path behavior

- `--input-dir` is used as the base path for `--transactions` and `--accounts` when those are relative paths.
- `--output-dir` is used as the base path for `--output` when `--output` is a relative path.
- `--plots-dir` is the target directory for future plot outputs.
- If `--output` is an absolute path, it is used directly.
- `--output-dir` is created automatically if it does not exist.
- If `--plots-dir` is omitted and `--output-dir` is provided, plots default to `<output-dir>/plots`.
- If both are omitted, plots default to local `./plots`.
- The script validates that both `accounts.csv` and `transactions.csv` exist.

## Output columns

- `month`
- `income`
- `spending`
- `savings`
- `savings_rate`
- `inbound_transfers`
- `outbound_transfers`
- `total_cash_in`
- `total_cash_out`
- `net_cash_flow`
