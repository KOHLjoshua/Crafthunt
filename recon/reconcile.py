"""Compare the broker's trade book against CDSC settlement records.

Three kinds of break:
  MISSING_IN_CDSC   - we booked a trade the depository never settled
  MISSING_IN_BROKER - the depository settled a trade we have no record of
  MISMATCH          - both sides have the trade but disagree on a detail
"""

from dataclasses import dataclass, field
from decimal import Decimal

COMPARED_FIELDS = ("trade_date", "cds_account", "symbol", "side", "quantity", "price_cents")


@dataclass
class Break:
    trade_ref: str
    break_type: str
    details: str
    value_cents: int  # trade value (quantity x price) at risk


@dataclass
class Result:
    matched: int
    breaks: list = field(default_factory=list)

    @property
    def value_at_risk_cents(self):
        return sum(b.value_cents for b in self.breaks)


def format_kes(cents):
    return f"KES {Decimal(cents) / 100:,.2f}"


def _format_value(name, value):
    return format_kes(value) if name == "price_cents" else str(value)


def reconcile(conn):
    breaks = []

    missing_in_cdsc = conn.execute("""
        SELECT b.trade_ref, b.symbol, b.side, b.quantity, b.price_cents
        FROM broker b
        LEFT JOIN cdsc c ON c.trade_ref = b.trade_ref
        WHERE c.trade_ref IS NULL
        ORDER BY b.trade_ref
    """)
    for ref, symbol, side, qty, price in missing_in_cdsc:
        breaks.append(Break(ref, "MISSING_IN_CDSC",
                            f"{side} {qty} {symbol} @ {format_kes(price)} not settled", qty * price))

    missing_in_broker = conn.execute("""
        SELECT c.trade_ref, c.symbol, c.side, c.quantity, c.price_cents
        FROM cdsc c
        LEFT JOIN broker b ON b.trade_ref = c.trade_ref
        WHERE b.trade_ref IS NULL
        ORDER BY c.trade_ref
    """)
    for ref, symbol, side, qty, price in missing_in_broker:
        breaks.append(Break(ref, "MISSING_IN_BROKER",
                            f"{side} {qty} {symbol} @ {format_kes(price)} not in our books", qty * price))

    # Pull both sides of every common trade, side by side: b.x, c.x, b.y, c.y ...
    columns = ", ".join(f"b.{f}, c.{f}" for f in COMPARED_FIELDS)
    # IS NOT is SQLite's null-safe "!=", so a NULL on one side still counts as different.
    differs = " OR ".join(f"b.{f} IS NOT c.{f}" for f in COMPARED_FIELDS)
    mismatched = conn.execute(f"""
        SELECT b.trade_ref, b.quantity * b.price_cents, {columns}
        FROM broker b
        JOIN cdsc c ON c.trade_ref = b.trade_ref
        WHERE {differs}
        ORDER BY b.trade_ref
    """)
    for ref, value, *pairs in mismatched:
        diffs = []
        for i, name in enumerate(COMPARED_FIELDS):
            ours, theirs = pairs[2 * i], pairs[2 * i + 1]
            if ours != theirs:
                label = "price" if name == "price_cents" else name
                diffs.append(f"{label}: broker={_format_value(name, ours)} "
                             f"cdsc={_format_value(name, theirs)}")
        breaks.append(Break(ref, "MISMATCH", "; ".join(diffs), value))

    (in_both,) = conn.execute(
        "SELECT COUNT(*) FROM broker b JOIN cdsc c ON c.trade_ref = b.trade_ref"
    ).fetchone()
    mismatch_count = sum(1 for b in breaks if b.break_type == "MISMATCH")

    return Result(matched=in_both - mismatch_count, breaks=breaks)
