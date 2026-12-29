# NSE Trade Reconciliation

A tool that checks a stockbroker's trade records against the depository's
settlement records (CDSC) and flags every disagreement before it becomes a
client complaint, a financial loss or a regulatory issue.

All sample data in `data/` is fictional.

## The problem

When a broker executes a trade on the Nairobi Securities Exchange, the trade
exists in two places: the broker's own books and the depository's settlement
records. These must agree exactly. When they don't, it's called a **break**:

| Break | Meaning | Real-world risk |
|---|---|---|
| `MISSING_IN_CDSC` | We booked a trade that never settled | Client thinks they own shares they don't |
| `MISSING_IN_BROKER` | A trade settled that we have no record of | Unexplained movement on a client account |
| `MISMATCH` | Both sides have it but disagree (quantity, price, side...) | Wrong client balances, wrong billing |

Operations teams investigate breaks daily. This tool finds them automatically.

## Run it

Requires Python 3.10+. There are no third-party dependencies.

```bash
python main.py                      # run on the sample data
python -m unittest -v               # run the test suite
python main.py --broker my_trades.csv --cdsc their_file.csv --out breaks.csv
python main.py --db recon.db        # keep the loaded data to query with SQL afterwards
```

Sample output:

```
Clean matches     : 8
Breaks            : 5
Value at risk     : KES 339,975.00
Rejected rows     : 2

BREAKS (investigate before end of day)
DB-0010   MISSING_IN_CDSC    BUY 10000 SCOM @ KES 27.65 not settled
DB-0099   MISSING_IN_BROKER  BUY 800 COOP @ KES 17.55 not in our books
DB-0003   MISMATCH           quantity: broker=500 cdsc=450
DB-0007   MISMATCH           price: broker=KES 19.95 cdsc=KES 19.59
DB-0011   MISMATCH           side: broker=BUY cdsc=SELL
```

The process exits with code `1` when there's anything to investigate, so a
scheduled job can raise an alert without anyone reading the output.

## How it works

1. **Load and validate** (`recon/loader.py`): each CSV row is checked
   (date format, side, positive quantity, price precision) and loaded into
   SQLite. Bad rows and duplicates are reported with their line number and are
   never silently dropped.
2. **Reconcile** (`recon/reconcile.py`): SQL `LEFT JOIN`s find trades that
   exist on only one side, and a `JOIN` with null-safe comparisons finds
   trades whose details differ.
3. **Report** (`recon/report.py`): a console summary for people and a
   `breaks.csv` file for follow-up work.

## Design decisions

- **Money is stored as integer cents, never floats.** Floating point can't
  represent `0.1` exactly, and errors add up across thousands of trades.
  Prices are parsed with `Decimal`, and anything finer than a cent is rejected.
- **Nothing fails silently.** A bad row becomes a visible rejection with a
  reason, and a duplicate trade reference is flagged rather than overwritten.
- **Database constraints double as a safety net.** `CHECK` constraints in the
  schema reject invalid data even if the Python validation has a bug.
- **Value at risk is reported**, so operations can prioritise the
  KES 276,500 break over the KES 5,985 one.
