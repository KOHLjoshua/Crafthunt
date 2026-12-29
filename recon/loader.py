"""Load trade files into SQLite, validating every row on the way in.

Bad rows are never silently dropped: each one becomes a Rejection so an
operations person can see exactly which line failed and why.
"""

import csv
import sqlite3
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

TABLES = ("broker", "cdsc")
REQUIRED_COLUMNS = ["trade_ref", "trade_date", "cds_account", "symbol", "side", "quantity", "price"]


@dataclass
class Rejection:
    source: str
    line: int
    trade_ref: str
    reason: str


def create_schema(conn):
    """Create fresh broker and cdsc tables. Every run starts from a clean slate."""
    for table in TABLES:
        conn.execute(f"DROP TABLE IF EXISTS {table}")
        conn.execute(f"""
            CREATE TABLE {table} (
                trade_ref   TEXT PRIMARY KEY,
                trade_date  TEXT NOT NULL,
                cds_account TEXT NOT NULL,
                symbol      TEXT NOT NULL,
                side        TEXT NOT NULL CHECK (side IN ('BUY', 'SELL')),
                quantity    INTEGER NOT NULL CHECK (quantity > 0),
                price_cents INTEGER NOT NULL CHECK (price_cents > 0)
            )
        """)


def parse_row(row):
    """Turn one CSV row into clean values, or raise ValueError explaining why not."""
    for column in REQUIRED_COLUMNS:
        if not (row.get(column) or "").strip():
            raise ValueError(f"missing {column}")

    trade_ref = row["trade_ref"].strip()
    cds_account = row["cds_account"].strip()
    symbol = row["symbol"].strip().upper()

    try:
        trade_date = date.fromisoformat(row["trade_date"].strip()).isoformat()
    except ValueError:
        raise ValueError(f"trade_date {row['trade_date']!r} is not a YYYY-MM-DD date")

    side = row["side"].strip().upper()
    if side not in ("BUY", "SELL"):
        raise ValueError(f"unknown side {row['side']!r}")

    try:
        quantity = int(row["quantity"])
    except ValueError:
        raise ValueError(f"quantity {row['quantity']!r} is not a whole number")
    if quantity <= 0:
        raise ValueError(f"quantity must be positive, got {quantity}")

    # Money is never a float: 0.1 + 0.2 != 0.3 in floating point.
    # Parse as Decimal, then store whole cents as an integer.
    try:
        price = Decimal(row["price"].strip())
    except InvalidOperation:
        raise ValueError(f"price {row['price']!r} is not a number")
    if price <= 0:
        raise ValueError(f"price must be positive, got {price}")
    price_cents = price * 100
    if price_cents != price_cents.to_integral_value():
        raise ValueError(f"price {price} has more than 2 decimal places")

    return (trade_ref, trade_date, cds_account, symbol, side, quantity, int(price_cents))


def load_csv(conn, table, path):
    """Load one CSV file into `table`. Returns (rows_loaded, rejections)."""
    if table not in TABLES:
        raise ValueError(f"unknown table {table!r}")

    loaded = 0
    rejections = []
    # utf-8-sig quietly strips the BOM that Excel adds when saving CSVs.
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = [c for c in REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path} is missing columns: {', '.join(missing)}")

        for line, row in enumerate(reader, start=2):  # line 1 is the header
            trade_ref = (row.get("trade_ref") or "").strip()
            try:
                values = parse_row(row)
                conn.execute(f"INSERT INTO {table} VALUES (?, ?, ?, ?, ?, ?, ?)", values)
                loaded += 1
            except ValueError as e:
                rejections.append(Rejection(table, line, trade_ref, str(e)))
            except sqlite3.IntegrityError:
                rejections.append(Rejection(table, line, trade_ref, "duplicate trade_ref"))

    conn.commit()
    return loaded, rejections
