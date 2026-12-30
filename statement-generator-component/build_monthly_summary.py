#!/usr/bin/env python3
"""Build monthly summary metrics from transactions.csv."""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path


TWOPLACES = Decimal("0.01")
FOURPLACES = Decimal("0.0001")


@dataclass
class MonthlyTotals:
    income: Decimal = Decimal("0")
    spending: Decimal = Decimal("0")
    inbound_transfers: Decimal = Decimal("0")
    outbound_transfers: Decimal = Decimal("0")


def parse_amount(raw_amount: str, row_num: int) -> Decimal:
    cleaned = raw_amount.strip().replace("$", "").replace(",", "")
    try:
        return Decimal(cleaned)
    except (InvalidOperation, AttributeError) as exc:
        raise ValueError(f"Row {row_num}: invalid amount '{raw_amount}'") from exc


def parse_month(raw_date: str, row_num: int) -> str:
    try:
        parsed = date.fromisoformat(raw_date.strip())
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"Row {row_num}: invalid date '{raw_date}', expected YYYY-MM-DD"
        ) from exc
    return parsed.strftime("%Y-%m")


def fmt_money(value: Decimal) -> str:
    return str(value.quantize(TWOPLACES, rounding=ROUND_HALF_UP))


def fmt_rate(value: Decimal) -> str:
    return str(value.quantize(FOURPLACES, rounding=ROUND_HALF_UP))


def resolve_input_path(path_arg: Path, input_dir: Path | None) -> Path:
    if path_arg.is_absolute():
        return path_arg
    if input_dir:
        return input_dir / path_arg
    return path_arg


def resolve_output_path(path_arg: Path, output_dir: Path | None) -> Path:
    if path_arg.is_absolute():
        return path_arg
    if output_dir:
        output_dir.mkdir(parents=True, exist_ok=True)
        return output_dir / path_arg
    return path_arg


def resolve_artifact_dir(
    artifact_dir: Path | None, fallback_dir: Path | None, default_dirname: str
) -> Path:
    if artifact_dir:
        resolved = artifact_dir.resolve()
    elif fallback_dir:
        resolved = fallback_dir.resolve() / default_dirname
    else:
        resolved = Path(default_dirname)
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


def compute_monthly_summary(transactions_path: Path) -> dict[str, MonthlyTotals]:
    monthly: dict[str, MonthlyTotals] = defaultdict(MonthlyTotals)

    with transactions_path.open(newline="", encoding="utf-8") as csvfile:
        reader = csv.DictReader(csvfile)
        required_fields = {
            "date",
            "description",
            "amount",
            "type",
            "category",
            "exception",
            "notes",
        }
        if not reader.fieldnames:
            raise ValueError("transactions.csv is missing a header row")
        missing = required_fields.difference(reader.fieldnames)
        if missing:
            raise ValueError(
                "transactions.csv is missing required columns: "
                + ", ".join(sorted(missing))
            )

        for row_num, row in enumerate(reader, start=2):
            month = parse_month(row.get("date", ""), row_num)
            amount = parse_amount(row.get("amount", ""), row_num)
            tx_type = (row.get("type", "") or "").strip().lower()

            totals = monthly[month]

            if tx_type == "income":
                totals.income += abs(amount)
            elif tx_type == "expense":
                totals.spending += abs(amount)
            elif tx_type == "transfer":
                if amount >= 0:
                    totals.inbound_transfers += amount
                else:
                    totals.outbound_transfers += abs(amount)
            else:
                raise ValueError(
                    f"Row {row_num}: invalid type '{tx_type}', expected "
                    "income, expense, or transfer"
                )

    return monthly


def write_monthly_summary(output_path: Path, monthly: dict[str, MonthlyTotals]) -> None:
    fieldnames = [
        "month",
        "income",
        "spending",
        "savings",
        "savings_rate",
        "inbound_transfers",
        "outbound_transfers",
        "total_cash_in",
        "total_cash_out",
        "net_cash_flow",
    ]

    with output_path.open("w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()

        for month in sorted(monthly.keys()):
            totals = monthly[month]
            savings = totals.income - totals.spending
            savings_rate = (
                savings / totals.income if totals.income != 0 else Decimal("0")
            )
            total_cash_in = totals.income + totals.inbound_transfers
            total_cash_out = totals.spending + totals.outbound_transfers
            net_cash_flow = total_cash_in - total_cash_out

            writer.writerow(
                {
                    "month": month,
                    "income": fmt_money(totals.income),
                    "spending": fmt_money(totals.spending),
                    "savings": fmt_money(savings),
                    "savings_rate": fmt_rate(savings_rate),
                    "inbound_transfers": fmt_money(totals.inbound_transfers),
                    "outbound_transfers": fmt_money(totals.outbound_transfers),
                    "total_cash_in": fmt_money(total_cash_in),
                    "total_cash_out": fmt_money(total_cash_out),
                    "net_cash_flow": fmt_money(net_cash_flow),
                }
            )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build monthly-summary.csv from transactions.csv"
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        help=(
            "Directory containing input CSV files. "
            "Defaults to transactions file parent or current directory."
        ),
    )
    parser.add_argument(
        "--transactions",
        type=Path,
        default=Path("transactions.csv"),
        help="Path to transactions CSV (overrides --input-dir default)",
    )
    parser.add_argument(
        "--accounts",
        type=Path,
        default=Path("accounts.csv"),
        help="Path to accounts CSV (validated for existence only)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        help="Target directory for generated output files",
    )
    parser.add_argument(
        "--plots-dir",
        type=Path,
        help=(
            "Target directory for plot outputs. "
            "Currently reserved for future use."
        ),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("monthly-summary.csv"),
        help="Path or filename for monthly summary CSV output",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    input_dir = args.input_dir.resolve() if args.input_dir else None
    output_dir = args.output_dir.resolve() if args.output_dir else None

    transactions_path = resolve_input_path(args.transactions, input_dir)
    accounts_path = resolve_input_path(args.accounts, input_dir)
    output_path = resolve_output_path(args.output, output_dir)

    # Pre-resolve plots directory now so future plotting can
    # follow the exact same user-facing directory pattern.
    plots_dir = resolve_artifact_dir(args.plots_dir, output_dir, "plots")

    if not transactions_path.exists():
        raise FileNotFoundError(f"transactions CSV not found: {transactions_path}")
    if not accounts_path.exists():
        raise FileNotFoundError(f"accounts CSV not found: {accounts_path}")

    monthly = compute_monthly_summary(transactions_path)
    write_monthly_summary(output_path, monthly)
    print(f"Wrote {output_path} with {len(monthly)} month(s)")
    print(f"Plot outputs directory reserved at: {plots_dir}")


if __name__ == "__main__":
    main()
