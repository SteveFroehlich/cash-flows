# AGENTS.md — Cash flow monthly reports

## Goal

Answer, for each calendar month:

1. How much was **income**?
2. How much was **spent**?
3. How much was **saved**? (`income − spent`)

This is the operating-performance view. It is not “how much cash was moved into the savings account.”

Write results to `monthly-report.csv`.

## Inputs

Use the redacted exports only:

- Checking: `pii-redactor-component/redacted/*chk*.csv`
- Savings: `pii-redactor-component/redacted/*sav*.csv`

Do not name institutions. Rules are about column layout, transaction codes, and description patterns.

## Source of truth

**Checking only.**

Savings is a confirmation file:

- Pair `ACCT_XFER` rows that say `to SAV` / `from SAV` (checking) with `from CHK` / `to CHK` (savings).
- Note savings-only activity (interest, remote deposits) in `notes`. Do not add them to income, spent, or saved.

## Date rule

- Use **Posting Date**.
- A month is all checking rows whose posting date falls in that calendar month (`YYYY-MM`).
- A month is complete if the export includes the days before and after it (or the file continues into the prior month). Missing weekend days at month-end are normal.

## Classify every checking row

Exactly one of: `income`, `expense`, `transfer`.

### income

Money entering checking from **outside** the household’s own accounts.

- Payroll credits
- Payroll reversals: subtract from income (do not treat as spent)
- Inbound peer payments
- ATM cash deposits

### expense (spent)

Money that **permanently leaves** checking and is not a move to another own account.

- Payments to cards (`LOAN_PMT`, “Payment to bank card…”)
- Mortgage, insurance, medical, utilities, village/waste bills
- Store-card bill pay
- Installment-loan ACH
- Other bank online payments that are not investment ACH
- Outbound peer / troop payments
- Checks paid
- ATM withdrawals

Card payments are **settlements**, not merchant-level spend. Checking cannot explain what was on the card.

### transfer

Money moved between the user’s **own** accounts. Excluded from income, spent, and saved.

- Checking ↔ savings (`ACCT_XFER`)
- Investment ACH from checking (description pattern `bankInv`)
- Checking → another own checking account (`to CHK ...`)

Direction:

- Negative checking amount = outbound transfer
- Positive checking amount = inbound transfer

Report transfers separately. A $7,000 move to savings is a transfer, not saved. If $6,500 came back earlier the same month, **net to savings** is $500.

## Metrics

| Field | Formula |
| --- | --- |
| `cash-in` | Sum of income (reversals already netted) |
| `cash-out` | Sum of absolute expense amounts |
| `cash-retained` | `income − spent` |
| savings rate | `saved / income` (optional, not required in the CSV) |

Do not include transfers in `income`, `spent`, or `saved`.

## Completeness check

Before writing the row, verify both:

1. **Balance identity.** Sum of all checking amounts in the month equals ending checking balance minus starting checking balance.
2. **Savings pairs.** Every checking ↔ savings transfer has a matching savings row (same date, same absolute amount, opposite direction).

If either fails, stop and fix classification. Do not publish the month.

## Output

`monthly-report.csv`:

```csv
month,income,spent,saved,notes
```

- `month`: `May`, `June`, … (or `YYYY-MM` if you need to disambiguate years)
- Money: two decimal places, no `$`
- `notes`: exceptions only (savings-only deposits, paydowns funded from savings, activity that will post next month)

## Process (until `raw-bank-mapper` exists)

The statement generator expects a canonical `transactions.csv`. That mapper is not built yet. Until it is, produce a month like this:

1. Redact raw exports with `pii-redactor-component` if needed.
2. Filter checking and savings to the posting month.
3. Classify each checking row with the rules above.
4. Sum income, spent, saved; list transfers on the side.
5. Run the two completeness checks.
6. Append or update the row in `monthly-report.csv`.

When `raw-bank-mapper` exists, the same rules become mapper profiles (column layout + transaction codes). The statement generator then computes the totals. Do not invent a second definition of saved.

## What not to do

- Do not treat a transfer to savings as saved.
- Do not treat a transfer from savings as income.
- Do not put institution names in this file, reports, notes, or commit messages.
- Do not use savings interest or savings-only deposits as checking income.
- Do not double-count: if a card payment is an expense, the matching inbound savings transfer is still just a transfer.
