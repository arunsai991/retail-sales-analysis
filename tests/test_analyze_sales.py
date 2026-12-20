import csv
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import analyze_sales


class ReadSalesTests(unittest.TestCase):
    def write_csv(self, directory, rows, header=analyze_sales.CSV_COLUMNS):
        csv_path = Path(directory) / "sales.csv"
        with csv_path.open("w", encoding="utf-8", newline="") as csv_file:
            writer = csv.writer(csv_file)
            writer.writerow(header)
            writer.writerows(rows)
        return csv_path

    def test_reads_valid_rows_and_converts_price_to_cents(self):
        with tempfile.TemporaryDirectory() as directory:
            csv_path = self.write_csv(
                directory, [["2025-01-01", "Mug", "Home", "2", "8.25"]]
            )
            sales = analyze_sales.read_sales(csv_path)

        self.assertEqual(len(sales), 1)
        self.assertEqual(sales[0].unit_price_cents, 825)

    def test_rejects_invalid_date_quantity_and_price(self):
        invalid_rows = (
            ["2025-02-30", "Mug", "Home", "1", "8.00"],
            ["2025-01-01", "Mug", "Home", "0", "8.00"],
            ["2025-01-01", "Mug", "Home", "1", "8.001"],
        )
        for row in invalid_rows:
            with self.subTest(row=row), tempfile.TemporaryDirectory() as directory:
                csv_path = self.write_csv(directory, [row])
                with self.assertRaises(ValueError):
                    analyze_sales.read_sales(csv_path)

    def test_rejects_unexpected_header_and_empty_dataset(self):
        with tempfile.TemporaryDirectory() as directory:
            bad_header = self.write_csv(
                directory,
                [["2025-01-01", "Mug", "Home", "1", "8.00"]],
                header=("date",) + analyze_sales.CSV_COLUMNS[1:],
            )
            with self.assertRaisesRegex(ValueError, "CSV header"):
                analyze_sales.read_sales(bad_header)

            empty = self.write_csv(directory, [])
            with self.assertRaisesRegex(ValueError, "at least one sale"):
                analyze_sales.read_sales(empty)


class DatabaseAndCliTests(unittest.TestCase):
    def test_load_replaces_rows_and_reports_expected_totals(self):
        with tempfile.TemporaryDirectory() as directory:
            csv_path = Path(directory) / "sales.csv"
            csv_path.write_text(
                "sale_date,product,category,quantity,unit_price\n"
                "2025-01-01,Mug,Home,2,8.25\n"
                "2025-01-20,Mug,Home,1,8.25\n"
                "2025-02-02,Tea,Grocery,2,3.00\n",
                encoding="utf-8",
            )
            database_path = Path(directory) / "sales.db"

            self.assertEqual(analyze_sales.load_sales(csv_path, database_path), 3)
            self.assertEqual(analyze_sales.load_sales(csv_path, database_path), 3)

            with sqlite3.connect(database_path) as connection:
                self.assertEqual(
                    connection.execute("SELECT COUNT(*) FROM sales").fetchone()[0],
                    3,
                )
                self.assertEqual(
                    connection.execute(analyze_sales.MONTHLY_REVENUE_SQL).fetchall(),
                    [("2025-01", 24.75), ("2025-02", 6.0)],
                )
                self.assertEqual(
                    connection.execute(analyze_sales.CATEGORY_REVENUE_SQL).fetchall(),
                    [("Home", 24.75), ("Grocery", 6.0)],
                )
                self.assertEqual(
                    connection.execute(analyze_sales.TOP_PRODUCTS_SQL, (1,)).fetchall(),
                    [("Mug", 3, 24.75)],
                )

    def test_invalid_csv_does_not_replace_existing_sales(self):
        with tempfile.TemporaryDirectory() as directory:
            csv_path = Path(directory) / "sales.csv"
            database_path = Path(directory) / "sales.db"
            csv_path.write_text(
                "sale_date,product,category,quantity,unit_price\n"
                "2025-01-01,Mug,Home,1,8.00\n",
                encoding="utf-8",
            )
            analyze_sales.load_sales(csv_path, database_path)

            csv_path.write_text(
                "sale_date,product,category,quantity,unit_price\n"
                "not-a-date,Mug,Home,1,8.00\n",
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                analyze_sales.load_sales(csv_path, database_path)

            with sqlite3.connect(database_path) as connection:
                self.assertEqual(
                    connection.execute("SELECT COUNT(*) FROM sales").fetchone()[0],
                    1,
                )

    def test_cli_prints_reports_and_rejects_non_positive_top_count(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "sales.db"
            result = subprocess.run(
                [
                    sys.executable,
                    str(PROJECT_ROOT / "analyze_sales.py"),
                    "--database",
                    str(database_path),
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            invalid_count = subprocess.run(
                [
                    sys.executable,
                    str(PROJECT_ROOT / "analyze_sales.py"),
                    "--top",
                    "0",
                ],
                check=False,
                capture_output=True,
                text=True,
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Revenue by month", result.stdout)
        self.assertIn("Revenue by category", result.stdout)
        self.assertIn("Top products by revenue", result.stdout)
        self.assertIn("$87.50", result.stdout)
        self.assertEqual(invalid_count.returncode, 2)


if __name__ == "__main__":
    unittest.main()
