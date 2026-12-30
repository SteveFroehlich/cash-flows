# AGENTS.md — Personal Budget System

## Goal

Maintain the simplest possible system that accurately answers:

1. How much did we save this month?
2. How much did we spend this month?

## Source of Truth

Only checking account transactions are recorded.

## Files

```
accounts.csv
transactions.csv
monthly-summary.csv
```

## transactions.csv

```csv
date,description,amount,type,category,exception,notes
```

### type

- income
- expense
- transfer

Definitions:

- income = money entering checking from outside
- expense = money permanently leaving checking
- transfer = money moved between the user's own accounts

## Monthly Reports

### 1. Operating Performance

Exclude transfers.

Metrics:

- Income
- Spending
- Savings = Income − Spending
- Savings Rate = Savings / Income

Purpose:

> How did we perform this month?

### 2. Cash Flow

Include transfers.

Metrics:

- Total Cash In = Income + Inbound Transfers
- Total Cash Out = Expenses + Outbound Transfers
- Net Cash Flow = Cash In − Cash Out

Purpose:

> Where did the cash come from, and where did it go?

## Guiding Principles

- Keep the model as simple as possible.
- Prefer adding reporting over adding schema.
- The same transaction data should power all reports.
- Changes to the schema require a compelling reason.

