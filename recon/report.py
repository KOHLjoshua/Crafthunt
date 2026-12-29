"""Turn a reconciliation result into something an operations team can act on."""

import csv
from pathlib import Path

from recon.reconcile import format_kes


def print_report(result, rejections):
    print("=" * 72)
    print("NSE TRADE RECONCILIATION: broker book vs CDSC settlements")
    print("=" * 72)
    print(f"Clean matches     : {result.matched}")
    print(f"Breaks            : {len(result.breaks)}")
    print(f"Value at risk     : {format_kes(result.value_at_risk_cents)}")
    print(f"Rejected rows     : {len(rejections)}")

    if result.breaks:
        print("\nBREAKS (investigate before end of day)")
        print("-" * 72)
        for b in result.breaks:
            print(f"{b.trade_ref:<9} {b.break_type:<18} {b.details}")

    if rejections:
        print("\nREJECTED ROWS (fix the source file)")
        print("-" * 72)
        for r in rejections:
            print(f"{r.source:<6} line {r.line:<4} {r.trade_ref or '(no ref)':<9} {r.reason}")

    if not result.breaks and not rejections:
        print("\nAll trades reconciled. Nothing to investigate.")


def write_breaks_csv(result, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["trade_ref", "break_type", "details", "value_kes"])
        for b in result.breaks:
            writer.writerow([b.trade_ref, b.break_type, b.details, f"{b.value_cents / 100:.2f}"])
