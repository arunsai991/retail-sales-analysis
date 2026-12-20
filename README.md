# Retail sales analysis

A beginner-friendly Python and SQL analysis of a clearly synthetic retail sales dataset. It uses Python 3, SQLite, and the standard library only.

## Dataset

`data/synthetic_retail_sales.csv` is invented example data; it contains no real customer or transaction records. Each row represents a product sale and includes a sale date, product, category, quantity, and unit price in dollars.

## Run the analysis

From the project directory, run:

```sh
python3 analyze_sales.py
```

The script validates every CSV row, then replaces the contents of `sales.db` with the valid dataset and prints revenue by month, revenue by category, and the top five products by revenue. Re-running it produces the same database contents and reports.

Use another CSV or database file with `--csv` and `--database`. For example:

```sh
python3 analyze_sales.py --csv data/synthetic_retail_sales.csv --database /tmp/retail.db --top 3
```

The CSV header must be `sale_date,product,category,quantity,unit_price`. Dates must use `YYYY-MM-DD`; quantities and prices must be positive, and prices may have at most two decimal places. Invalid input is reported with its line number and is not loaded.

## Example output

```text
Loaded 10 sales.

Revenue by month
Month  Revenue
2025-01  $96.00
2025-02  $100.50

Revenue by category
Category  Revenue
Grocery  $87.50
Accessories  $45.00
Home  $40.00
Stationery  $24.00

Top products by revenue
Product  Units sold  Revenue
Coffee Beans  7  $87.50
Tote Bag  3  $45.00
Ceramic Mug  5  $40.00
Notebook  6  $24.00
```

The SQL is kept in named, readable queries in `analyze_sales.py`. For example, monthly revenue groups the quantity-times-unit-price total by the first seven characters of the ISO date. Prices are stored as integer cents to avoid floating-point arithmetic when loading data.

## Tests

Run the standard-library tests with:

```sh
python3 -m unittest discover -s tests -v
```

## Limitations

This is a small learning example, not a production accounting system. It assumes each CSV row is a sale line, does not model returns, taxes, discounts, inventory, customers, or multiple currencies, and replaces the database's sales each time it runs. The sample dataset is intentionally tiny and covers only two months.

## Learning-project note

This project was created with AI assistance as a learning example. Review the code and SQL, experiment with the synthetic data, and verify any results before applying these ideas to other work. It uses no real customer data, network access, credentials, external services, or third-party dependencies.
