#!/usr/bin/env python3
"""Load synthetic retail sales into SQLite and print simple revenue reports."""

import argparse
import csv
import sqlite3
import sys
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path


ROOT = Path(__file__).resolve().parent
CSV_COLUMNS = ("sale_date", "product", "category", "quantity", "unit_price")

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS sales (
    sale_id INTEGER PRIMARY KEY,
    sale_date TEXT NOT NULL,
    product TEXT NOT NULL,
    category TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_cents INTEGER NOT NULL CHECK (unit_price_cents > 0)
)
"""

MONTHLY_REVENUE_SQL = """
SELECT substr(sale_date, 1, 7) AS month,
       ROUND(SUM(quantity * unit_price_cents) / 100.0, 2) AS revenue
FROM sales
GROUP BY month
ORDER BY month
"""

CATEGORY_REVENUE_SQL = """
SELECT category,
       ROUND(SUM(quantity * unit_price_cents) / 100.0, 2) AS revenue
FROM sales
GROUP BY category
ORDER BY revenue DESC, category
"""

TOP_PRODUCTS_SQL = """
SELECT product,
       SUM(quantity) AS units_sold,
       ROUND(SUM(quantity * unit_price_cents) / 100.0, 2) AS revenue
FROM sales
GROUP BY product
ORDER BY revenue DESC, product
LIMIT ?
"""


@dataclass(frozen=True)
class Sale:
    sale_date: str
    product: str
    category: str
    quantity: int
    unit_price_cents: int


def read_sales(csv_path):
    """Read and validate every row before returning any sales."""
    sales = []
    with open(csv_path, encoding="utf-8", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        if tuple(reader.fieldnames or ()) != CSV_COLUMNS:
            expected = ", ".join(CSV_COLUMNS)
            raise ValueError(f"CSV header must contain these columns in order: {expected}")

        for line_number, row in enumerate(reader, start=2):
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"line {line_number}: expected exactly {len(CSV_COLUMNS)} values")

            sale_date = row["sale_date"]
            if len(sale_date) != 10 or sale_date[4:5] != "-" or sale_date[7:8] != "-":
                raise ValueError(f"line {line_number}: sale_date must use YYYY-MM-DD format")
            try:
                date.fromisoformat(sale_date)
            except ValueError as error:
                raise ValueError(f"line {line_number}: invalid sale_date {sale_date!r}") from error

            product = row["product"].strip()
            category = row["category"].strip()
            if not product or not category:
                raise ValueError(f"line {line_number}: product and category cannot be empty")

            try:
                quantity = int(row["quantity"])
            except ValueError as error:
                raise ValueError(f"line {line_number}: quantity must be a whole number") from error
            if quantity <= 0:
                raise ValueError(f"line {line_number}: quantity must be greater than zero")

            try:
                price = Decimal(row["unit_price"])
                cents = price * 100
                if not price.is_finite() or cents != cents.to_integral_value():
                    raise ValueError
                unit_price_cents = int(cents)
            except (InvalidOperation, ValueError):
                raise ValueError(
                    f"line {line_number}: unit_price must be a positive amount with at most two decimal places"
                ) from None
            if unit_price_cents <= 0:
                raise ValueError(f"line {line_number}: unit_price must be greater than zero")

            sales.append(
                Sale(sale_date, product, category, quantity, unit_price_cents)
            )

    if not sales:
        raise ValueError("CSV must contain at least one sale")
    return sales


def load_sales(csv_path, database_path):
    """Replace the database's sales with a fully validated CSV dataset."""
    sales = read_sales(csv_path)
    with sqlite3.connect(database_path) as connection:
        connection.execute(CREATE_TABLE_SQL)
        connection.execute("DELETE FROM sales")
        connection.executemany(
            """
            INSERT INTO sales (sale_date, product, category, quantity, unit_price_cents)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (
                    sale.sale_date,
                    sale.product,
                    sale.category,
                    sale.quantity,
                    sale.unit_price_cents,
                )
                for sale in sales
            ],
        )
    return len(sales)


def print_report(title, headers, rows, money_columns=()):
    """Print a small, aligned text table for a query result."""
    print(title)
    print("  ".join(headers))
    for row in rows:
        values = []
        for index, value in enumerate(row):
            if index in money_columns:
                values.append(f"${value:,.2f}")
            else:
                values.append(str(value))
        print("  ".join(values))
    print()


def print_reports(database_path, top_count):
    with sqlite3.connect(database_path) as connection:
        monthly = connection.execute(MONTHLY_REVENUE_SQL).fetchall()
        categories = connection.execute(CATEGORY_REVENUE_SQL).fetchall()
        products = connection.execute(TOP_PRODUCTS_SQL, (top_count,)).fetchall()

    print_report("Revenue by month", ("Month", "Revenue"), monthly, (1,))
    print_report("Revenue by category", ("Category", "Revenue"), categories, (1,))
    print_report(
        "Top products by revenue",
        ("Product", "Units sold", "Revenue"),
        products,
        (2,),
    )


def positive_int(value):
    try:
        number = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be a positive whole number") from error
    if number <= 0:
        raise argparse.ArgumentTypeError("must be a positive whole number")
    return number


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Load synthetic retail sales into SQLite and summarize revenue."
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=ROOT / "data" / "synthetic_retail_sales.csv",
        help="input CSV file (default: data/synthetic_retail_sales.csv)",
    )
    parser.add_argument(
        "--database",
        type=Path,
        default=ROOT / "sales.db",
        help="SQLite database file (default: sales.db)",
    )
    parser.add_argument(
        "--top",
        type=positive_int,
        default=5,
        help="number of top products to show (default: 5)",
    )
    arguments = parser.parse_args(argv)

    try:
        row_count = load_sales(arguments.csv, arguments.database)
        print(f"Loaded {row_count} sales.\n")
        print_reports(arguments.database, arguments.top)
    except (OSError, sqlite3.Error, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
