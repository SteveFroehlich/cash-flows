#!/usr/bin/env python3

import csv
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Tuple


def sum_amounts(csv_path: Path) -> Tuple[Decimal, int, int]:
    total = Decimal("0")
    row_count = 0
    summed_count = 0

    with csv_path.open(newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        if not reader.fieldnames or "Amount" not in reader.fieldnames:
            raise ValueError("CSV is missing required 'Amount' column.")

        for row in reader:
            row_count += 1
            amount_raw = (row.get("Amount") or "").strip()
            if not amount_raw:
                continue

            try:
                total += Decimal(amount_raw)
                summed_count += 1
            except InvalidOperation:
                continue

    return total, summed_count, row_count


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python pii-redactor/scripts/sum_amounts.py <path-to-csv>")
        return 1

    csv_path = Path(sys.argv[1]).expanduser().resolve()
    if not csv_path.exists():
        print(f"File not found: {csv_path}")
        return 1

    try:
        total, summed_count, row_count = sum_amounts(csv_path)
    except ValueError as error:
        print(str(error))
        return 1

    print(f"Rows read: {row_count}")
    print(f"Amount values summed: {summed_count}")
    print(f"Sum: {total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
