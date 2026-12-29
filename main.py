"""Reconcile the broker's trades against CDSC settlement records.

Usage:
    python main.py
    python main.py --broker path/to/broker.csv --cdsc path/to/cdsc.csv --out breaks.csv

Exit code is 0 when everything reconciles and 1 when there is anything to
investigate, so a scheduler can alert on it automatically.
"""

import argparse
import sqlite3
import sys
from pathlib import Path

from recon.loader import create_schema, load_csv
from recon.reconcile import reconcile
from recon.report import print_report, write_breaks_csv

HERE = Path(__file__).parent


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--broker", default=HERE / "data" / "broker_trades.csv")
    parser.add_argument("--cdsc", default=HERE / "data" / "cdsc_settlements.csv")
    parser.add_argument("--out", default=HERE / "output" / "breaks.csv")
    parser.add_argument("--db", default=":memory:",
                        help="SQLite file to keep the loaded data for inspection (default: in memory)")
    args = parser.parse_args(argv)

    conn = sqlite3.connect(args.db)
    try:
        create_schema(conn)
        _, broker_rejections = load_csv(conn, "broker", args.broker)
        _, cdsc_rejections = load_csv(conn, "cdsc", args.cdsc)
        rejections = broker_rejections + cdsc_rejections

        result = reconcile(conn)
        print_report(result, rejections)
        write_breaks_csv(result, args.out)
        print(f"\nBreak file written to {args.out}")
    finally:
        conn.close()

    return 1 if result.breaks or rejections else 0


if __name__ == "__main__":
    sys.exit(main())
