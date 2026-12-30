# Transaction standardizer — implementation plan

Build the component that reads redacted bank CSVs and writes one canonical `transactions.csv`. The schema is `transaction-standardizer-component/transaction-log-schema.json`. Classification follows decision-H001 and decision-A001.

**Open:** the Python runtime is undecided (decision-H002). Until it is, the commands below assume a local Python 3.11 and no Docker. Running code is blocked on that decision.

The statement generator still expects the old header (`exception` included) and takes the absolute value of income and expense. This plan does not change that generator. It writes a file the generator cannot consume until a follow-on updates it. Until that follow-on, `monthly-report.csv` stays hand-produced.

## Outcome

A local Python command:

```bash
python3 standardize.py \
  --input-dir ../pii-redactor-component/redacted \
  --output output-standardized-transactions/transactions.csv \
  --review output-standardized-transactions/review.csv
```

`output-standardized-transactions/transactions.csv` has this header, in this order:

```csv
id,date,account,description,amount,currency,type,category,notes
```

Every row passes the schema. Re-running on the same redacted files produces the same ids. Overlapping exports collapse to one row. Unknown transaction codes stop the run.

## Decisions already made

- **decision-H001.** One row is one posted movement on one account. Income and spending are signed sums. A card payment is a transfer when that card’s purchases are in the log, and an expense when they are not.
- **decision-A001.** A card payment is a transfer only when the purchases that payment settles are in the log. Partial coverage keeps the payment as the expense and leaves those partial purchase rows out of spending.

## What the redacted files actually are

Two layouts. Placeholders such as `[ACCOUNT_1]` and `[DATE_4]` are assigned per file, so they are not account ids and they are not part of the stable id.

**Checking and savings.** Columns: `Details`, `Posting Date`, `Description`, `Amount`, `Type`, `Balance`, `Check or Slip #`. Dates are `MM/DD/YYYY`. Use `Posting Date`.

Current files overlap. `checking-oct-sept-2026_Activity_20261115.csv` (752 rows, 2024-11-15 through 2026-11-16) and `chk-jun-jul-aug.csv` (763 rows) are the same checking account. The two savings files overlap the same way. The standardizer merges them.

Checking `Type` values seen: `ACH_DEBIT`, `ACH_CREDIT`, `LOAN_PMT`, `BILLPAY`, `ACCT_XFER`, `BANK_TO_PARTNERFI`, `CHECK_PAID`, `QUICKPAY_DEBIT`, `DEBIT_CARD`, `CHECK_DEPOSIT`, `QUICKPAY_CREDIT`, `ATM`, `MISC_DEBIT`, `PARTNERFI_TO_BANK`, `FEE_TRANSACTION`.

The live export Type codes for those two partner transfers include the checking institution name. Keep the exact live strings in a local mapping, not in this plan.

Savings `Type` values seen: `ACCT_XFER`, `MISC_CREDIT` (interest), `CHECK_DEPOSIT` (remote deposit).

**Card.** Columns: `Transaction Date`, `Post Date`, `Description`, `Category`, `Type`, `Amount`, `Memo`. Use `Post Date`. The current file has 125 rows from 2026-10-01 through 2026-11-13: 123 `Sale`, one `Fee`, one `Payment`. Purchases are negative. The one `Payment` is positive and matches a checking `LOAN_PMT` of the same absolute amount posted one day later.

Most checking `LOAN_PMT` rows have no matching card file. Last-4 in those descriptions is often a `[DATE_n]` placeholder, so the description cannot name the card.

## Design

### Profiles, not filename guesses

A profile binds a file to an account. Matching is column layout plus an account id declared for that file, not a guess from a redacted description.

```yaml
# profiles/accounts.yaml
accounts:
  - id: checking
    layout: deposit
    currency: USD
    files: ["*chk*.csv", "*checking*.csv"]
  - id: savings
    layout: deposit
    currency: USD
    files: ["*sav*.csv", "*savings*.csv"]
  - id: card
    layout: card
    currency: USD
    files: ["*card*.csv"]
```

`account` in the canonical file is this id (`checking`, `savings`, `card`). Add another card by adding an account whose `files` list matches its export. A card with no export has no rows; payments to it stay expenses on checking.

Currency comes from the profile. These exports are `USD`. Do not sum mixed currencies later.

### Stable id

```text
id = first 16 hex chars of SHA-256(account, date, amount, source_type, check_or_slip, sequence)
```

- `date` is `YYYY-MM-DD`.
- `amount` is the signed decimal with no `$` and no commas (`-3601.94`).
- `source_type` is the bank `Type` code.
- `check_or_slip` is empty for card rows.
- `sequence` is 0, 1, 2… among rows that share the other five fields, after sorting those rows by file order within one file.

Description is excluded. Placeholder numbers change between exports of the same transaction.

Dedup key is the same tuple. When two files produce the same key, keep one row. When the same key appears twice inside one file with different amounts, that is a different sequence, not a conflict. When two files produce the same key but the kept description is needed only for display, keep the longer export’s description. A conflict on `account`, `date`, `amount`, or `source_type` cannot happen if those fields are the key. Fail the run if a merged row would change `type` after classification.

### Pipeline

1. Load profiles. Fail if a CSV matches no profile or two accounts.
2. Parse each file into normalized rows: account, posting date, amount, source type, description, check number, balance (deposit layout only), card category.
3. Dedup on the identity tuple.
4. Classify every row except the checking-side card-payment decision. Card `Payment` rows are transfers immediately (the card-side leg). They are not income.
5. Run the card-coverage pass (below) on checking `LOAN_PMT` rows whose description is a card payment.
6. Run the completeness checks. Any failure exits non-zero and writes nothing to `transactions.csv`.
7. Write `transactions.csv` and `review.csv`.

`review.csv` lists suppressed card purchases, unmatched card payments, and rows whose pattern is recognized but worth a look (savings interest, remote deposits, inbound investment ACH). It is not input to the monthly totals.

### Classification

One canonical `type` per row. Sign is the bank sign: credits positive, debits negative.

**Checking**

| Source | Canonical `type` |
| --- | --- |
| `ACH_CREDIT` with `PAYROLL`, `DIRECT DEP`, or `EDI PYMNTS` | `income` |
| `ACH_CREDIT` with `bankInv` | `transfer` |
| `ACH_DEBIT` with `bankInv` | `transfer` |
| `ACH_DEBIT` otherwise (mortgage, insurance, tax, school, online payment) | `expense` |
| `BILLPAY`, `CHECK_PAID`, `DEBIT_CARD`, `MISC_DEBIT`, `FEE_TRANSACTION` | `expense` |
| `CHECK_DEPOSIT` | `income` |
| `QUICKPAY_CREDIT`, `PARTNERFI_TO_BANK` | `income` |
| `QUICKPAY_DEBIT`, `BANK_TO_PARTNERFI` | `expense` |
| `ATM` negative | `expense` |
| `ATM` positive | `income` |
| `ACCT_XFER` (`to SAV`, `from SAV`, `to CHK`, `from CHK`) | `transfer` |
| `LOAN_PMT` card payment | `expense` or `transfer` from the coverage pass |
| Anything else | fail the run |

A negative `income` amount is a reversal. A positive `expense` amount is a refund. Do not take absolute values here.

**Savings**

| Source | Canonical `type` |
| --- | --- |
| `ACCT_XFER` | `transfer` |
| `MISC_CREDIT` interest | `income` on `savings` |
| `CHECK_DEPOSIT` remote deposit | `income` on `savings` |

Interest and remote deposits are income on the savings account. They used to be notes on a checking-only report. Under decision-H001 they are rows in the ledger and they count in income.

**Card**

| Source | Canonical `type` |
| --- | --- |
| `Sale` negative | `expense`, unless the coverage pass suppresses it |
| `Sale` positive | `expense` (refund) |
| `Fee` | `expense` |
| `Payment` | `transfer` |
| Anything else | fail the run |

Copy the card `Category` into `category`. Leave `category` empty on checking and savings. Leave `notes` empty. `category` and `notes` do not affect totals.

### Card-coverage pass

This is decision-A001.

A checking `LOAN_PMT` whose description starts with `Payment to bank card` is a candidate. Other `LOAN_PMT` rows fail the run until a profile says what they are.

Link a candidate to a card `Payment` row when the absolute amounts are equal and the posting dates are within 3 days. The link is one-to-one. Zero matches: the checking row is an `expense` (no itemized card). Two matches: fail the run.

For a linked pair, the charges that payment settles are the card `Sale` and `Fee` rows with `Post Date` in `(previous card Payment date, this card Payment date]`.

- There is a previous card `Payment` in the log, and every post date in that interval falls inside the card export’s covered range: checking row is `transfer`, card `Payment` stays `transfer`, and those purchases stay `expense`.
- There is no previous card `Payment`, or the export does not cover the whole interval: checking row is `expense`, card `Payment` stays `transfer`, and purchase rows inside the interval are suppressed.

Suppressed purchases are omitted from `transactions.csv` and listed in `review.csv` with reason `partial-card-coverage`. They must not also be `expense` rows. The payment is the spending for that cycle.

Purchases with `Post Date` after the payment are not part of that payment. They stay `expense`. The first itemized month can therefore contain both an unitemized settlement and newer purchases. That is the transition month, not a second definition of saved.

The current card export starts on 2026-10-01 and its only `Payment` is 2026-10-12. There is no previous `Payment` in the log, so that checking payment stays an expense and card purchases posted on or before 2026-10-12 are suppressed. Purchases posted after 2026-10-12 stay expenses. Later payments become transfers only when the preceding payment and the purchases between them are both in the log.

Do not use `[DATE_n]` in a description as a card id.

### Completeness checks

Fail the run, and do not write `transactions.csv`, when any of these fail:

1. **Schema.** Every output row matches `transaction-log-schema.json`. Ids are unique.
2. **Balance identity**, per deposit account, on each source file’s date span. Sum of that file’s amounts equals the earliest row’s balance-before (balance minus amount) subtracted from the latest row’s balance. Dedup must not drop a row that this check needs; run the check per source file before merge, and again on the merged account.
3. **Savings pairs.** Every checking `ACCT_XFER` to or from savings has one savings `ACCT_XFER` on the same posting date, with the same absolute amount and the opposite sign.
4. **Card spending.** For each checking card payment typed `expense`, no purchase row it would have settled is present as `expense`. For each one typed `transfer`, those purchases are present as `expense` and the checking amount is not also counted as spending.
5. **Closed set of codes.** An unrecognized `Type`, or an `ACH_CREDIT` / `ACH_DEBIT` description that matches none of the patterns above, fails the run. Add a pattern on purpose. Do not default it to `expense`.

Missing weekend days at month-end are normal. A month is usable when the merged account has rows on both sides of that month.

## Layout

```text
transaction-standardizer-component/
  transaction-log-schema.json
  meta-docs/implementation-plan.md
  standardize.py              # CLI
  profiles/accounts.yaml
  standardizer/               # parse, classify, coverage, validate
  tests/fixtures/             # small redacted slices, not full exports
  tests/test_standardize.py
  output-standardized-transactions/  # generated, gitignored
```

Python standard library only. No new packages. Whether to run locally or in Docker is open (decision-H002); this plan currently assumes local, with no Docker. Input is already redacted. Read CSVs with `csv`, money with `Decimal`, ids with `hashlib`.

## Tests

Fixtures are small hand-checkable slices of the redacted files, stored under `tests/fixtures/`. Assertions:

- A payroll credit and a payroll reversal become `income` with opposite signs, and the reversal is not an expense.
- `bankInv` and checking ↔ savings `ACCT_XFER` become `transfer`. The savings leg pairs.
- Savings interest becomes `income` on `savings`.
- Two overlapping checking files that contain the same posting collapse to one id.
- A card payment with no card file stays `expense`.
- The 2026-10-12 card payment stays `expense`, purchases on or before that date are suppressed, and a purchase after that date is `expense`.
- A second card payment, with the first payment and every purchase between them present, becomes `transfer` and those purchases stay `expense`.
- An unknown `Type` makes the command exit non-zero and write no `transactions.csv`.
- Re-running the fixture yields the same ids and the same bytes.

## Delivery order

1. **Parse and id.** Profiles, both layouts, dedup, deterministic ids. Output rows with `type` still empty. Test the overlap fixture.
2. **Classify.** The tables above, with `LOAN_PMT` card payments temporarily `expense`. Unknown codes fail. Test income, expense, and transfer fixtures.
3. **Coverage pass and checks.** Linking, suppression, balance identity, savings pairs, card-spending check. Test the October card case and a full-coverage case.
4. **Companion doc update.** `AGENTS.md` still says checking is the only source of truth and every card payment is an expense. Update it in the same delivery so the repo has one definition of saved. `docs/system-design.md` still lists the old header (`exception` included); point it at the schema file.

## Left for a follow-on

- Teach `build_monthly_summary.py` the new header, signed income and spending, per-account rows, and per-currency totals.
- Publish October to `monthly-report.csv` from the generated log.
- Statement-close dates, if we later want fewer suppressed purchases in the first days after a payment.
- Brokerage and bitcoin profiles. The schema allows them. No export is wired here.
