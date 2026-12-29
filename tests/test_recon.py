import sqlite3
import unittest
from pathlib import Path

from recon.loader import create_schema, load_csv, parse_row
from recon.reconcile import reconcile

DATA = Path(__file__).parent.parent / "data"


def row(**overrides):
    base = {"trade_ref": "T1", "trade_date": "2026-10-05", "cds_account": "CDS-1",
            "symbol": "scom", "side": "buy", "quantity": "100", "price": "27.50"}
    base.update(overrides)
    return base


class ParseRowTests(unittest.TestCase):
    def test_valid_row_is_normalised(self):
        self.assertEqual(parse_row(row()),
                         ("T1", "2026-10-05", "CDS-1", "SCOM", "BUY", 100, 2750))

    def test_price_stored_as_exact_cents(self):
        # 0.1 + 0.2 style float errors must never touch money.
        self.assertEqual(parse_row(row(price="19.95"))[-1], 1995)

    def test_rejects_bad_values(self):
        bad = {
            "side": "BYU",
            "quantity": "-5",
            "price": "abc",
            "trade_date": "05/10/2026",
            "cds_account": "  ",
        }
        for column, value in bad.items():
            with self.subTest(column=column), self.assertRaises(ValueError):
                parse_row(row(**{column: value}))

    def test_rejects_fractions_of_a_cent(self):
        with self.assertRaises(ValueError):
            parse_row(row(price="27.505"))


class ReconcileTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        create_schema(self.conn)

    def insert(self, table, **overrides):
        self.conn.execute(f"INSERT INTO {table} VALUES (?, ?, ?, ?, ?, ?, ?)",
                          parse_row(row(**overrides)))

    def test_identical_books_have_no_breaks(self):
        self.insert("broker")
        self.insert("cdsc")
        result = reconcile(self.conn)
        self.assertEqual(result.matched, 1)
        self.assertEqual(result.breaks, [])

    def test_each_break_type_is_detected(self):
        self.insert("broker", trade_ref="ONLY_OURS")
        self.insert("cdsc", trade_ref="ONLY_THEIRS")
        self.insert("broker", trade_ref="DIFF", quantity="500")
        self.insert("cdsc", trade_ref="DIFF", quantity="450")

        types = {b.trade_ref: b.break_type for b in reconcile(self.conn).breaks}
        self.assertEqual(types, {"ONLY_OURS": "MISSING_IN_CDSC",
                                 "ONLY_THEIRS": "MISSING_IN_BROKER",
                                 "DIFF": "MISMATCH"})

    def test_mismatch_names_every_differing_field(self):
        self.insert("broker", side="BUY", price="19.95")
        self.insert("cdsc", side="SELL", price="19.59")
        (b,) = reconcile(self.conn).breaks
        self.assertIn("side: broker=BUY cdsc=SELL", b.details)
        self.assertIn("price: broker=KES 19.95 cdsc=KES 19.59", b.details)


class SampleDataTest(unittest.TestCase):
    """End-to-end check against the sample files in data/."""

    def test_sample_files(self):
        conn = sqlite3.connect(":memory:")
        create_schema(conn)
        loaded_b, rej_b = load_csv(conn, "broker", DATA / "broker_trades.csv")
        loaded_c, rej_c = load_csv(conn, "cdsc", DATA / "cdsc_settlements.csv")

        self.assertEqual((loaded_b, loaded_c), (12, 12))
        self.assertEqual([r.reason for r in rej_b], ["unknown side 'BYU'"])
        self.assertEqual([r.reason for r in rej_c], ["duplicate trade_ref"])

        result = reconcile(conn)
        self.assertEqual(result.matched, 8)
        self.assertEqual(sorted(b.trade_ref for b in result.breaks),
                         ["DB-0003", "DB-0007", "DB-0010", "DB-0011", "DB-0099"])


if __name__ == "__main__":
    unittest.main()
