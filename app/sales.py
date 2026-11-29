"""Sales data layer: read-only SQLite queries over a sales CSV.

Loads data/sales.csv into an in-memory SQLite database and exposes two
typed, parameterized, read-only functions: order count and sales total.
All queries use parameterized statements — the model never builds SQL.
"""
from pathlib import Path
import sqlite3
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
CSV_PATH = BASE_DIR / "data" / "sales.csv"

# In-memory connection, created once at import time.
_conn = sqlite3.connect(":memory:", check_same_thread=False)


def init_sales_db(csv_path: Path = CSV_PATH) -> None:
    """Load sales CSV into SQLite. Idempotent — safe to call multiple times."""
    df = pd.read_csv(csv_path)
    df["order_date"] = pd.to_datetime(df["order_date"]).dt.date
    df.to_sql("orders", _conn, if_exists="replace", index=False)


def order_count(status: str | None = None, start_date=None, end_date=None) -> int:
    """Return the number of orders matching optional filters.

    Args:
        status: Optional order status filter (e.g. 'pending', 'shipped').
        start_date: Optional inclusive start date (YYYY-MM-DD or date).
        end_date: Optional inclusive end date (YYYY-MM-DD or date).

    Returns:
        Count of matching orders.
    """
    query = "SELECT COUNT(*) FROM orders WHERE 1=1"
    params: list = []

    if status is not None:
        query += " AND status = ?"
        params.append(status)

    if start_date is not None:
        query += " AND order_date >= ?"
        params.append(str(start_date))

    if end_date is not None:
        query += " AND order_date <= ?"
        params.append(str(end_date))

    cur = _conn.execute(query, params)
    return int(cur.fetchone()[0])


def sales_total(start_date=None, end_date=None) -> float:
    """Return the sum of order amounts within an optional date range.

    Args:
        start_date: Optional inclusive start date.
        end_date: Optional inclusive end date.

    Returns:
        Total sales amount (0.0 if no orders match).
    """
    query = "SELECT COALESCE(SUM(amount), 0.0) FROM orders WHERE 1=1"
    params: list = []

    if start_date is not None:
        query += " AND order_date >= ?"
        params.append(str(start_date))

    if end_date is not None:
        query += " AND order_date <= ?"
        params.append(str(end_date))

    cur = _conn.execute(query, params)
    return float(cur.fetchone()[0])


# Initialize on import so the DB is ready immediately.
init_sales_db()