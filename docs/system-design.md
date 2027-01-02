# Cash Flow Analysis System design


## PII redactor component

#### component job
Remove all PII and sensitive information so that financial information can be safely fed into AI 
driven systems securely.

#### Handles sensitive data
Yes. Local only. No AI used.

#### input
Raw CSV/TXT/MD files from financial organizations. The format does not matter as the component reads the whole file as a string.

#### output
fully redacted document free of PII and sensitive info


## Transaction standardizer component

#### component job
Normalize redacted, bank-specific CSVs into one common transaction format the rest of the system can compute from.

Currently empty / not wired.

#### Handles sensitive data
No. Input is already redacted. Local only. No AI used.

#### input
Redacted CSV files from the PII redactor (`pii-redactor-component/redacted/`)

#### output
Canonical `transactions.csv` for the statement generator (`date, description, amount, type, category, exception, notes`)


## Statement generator component

#### component job
Turn standardized checking transactions into monthly numbers: how much we spent, how much we saved, and where cash moved.

#### Handles sensitive data
No. Reads already-redacted transactions; output is monthly totals only. Local only. No AI used.

#### input
Canonical `transactions.csv` (and `accounts.csv` account reference data)

#### output
`monthly-summary.csv` with income, spending, savings, savings rate, transfers, and cash-flow totals

## data flow

```
~/SecureRAM/transactions/*

- pii redactor processes

pii-redactor-component/redacted/*

- transaction-standardizer-component proceeses

??? - standardized transaction log

- statement-generator-component proccess

monthly-report.csv, ???-other reports
```
