# Practice exercises

Do these yourself; that's where the learning happens. Each one builds a skill
from the interview prep list. Run `python -m unittest -v` after every change.

## Level 1: Get comfortable

0. **Git.** Run `git init`, then `git add .` and `git commit -m "Initial reconciliation tool"`.
   Commit after every exercise below. A clean commit history is part of your portfolio.
1. **Read the code.** Open `recon/reconcile.py` and explain out loud, as if to
   an interviewer, what a `LEFT JOIN ... WHERE c.trade_ref IS NULL` does.
2. **Break the data on purpose.** Edit `data/cdsc_settlements.csv` and change
   a symbol from `SCOM` to `SCM`. Predict the output first, then run it.
3. **Explore with SQL.** Run `python main.py --db recon.db`, then open the
   database:
   ```
   python -c "import sqlite3; c=sqlite3.connect('recon.db'); print(c.execute('SELECT symbol, SUM(quantity) FROM broker GROUP BY symbol').fetchall())"
   ```
   Write queries to answer these:
   - What is the total traded value (quantity × price) per client account?
   - Which stock had the most trades?
   - What is the total BUY value vs SELL value per day?

## Level 2: Add features

4. **Price tolerance.** Some systems round prices differently. Add a
   `--price-tolerance` option (in cents) so differences of 1 cent are ignored.
   Write a test first.
5. **Per-client summary.** Add a section to the report showing the
   number of breaks and value at risk per `cds_account`.
6. **Ageing.** Add a `--as-of` date. Flag any `MISSING_IN_CDSC` trade older
   than 3 days as `OVERDUE`. (Look up the NSE's current settlement cycle
   and use that number.)

## Level 3: Think like a bank engineer

7. **Audit trail.** Regulators ask what was found and when. Save every run's
   results (timestamp, counts, breaks) into a `recon_runs` table so history
   is kept.
8. **Large files.** Generate a 100,000-row test file with a script. How long
   does the tool take? Add an index if it helps, and measure the difference.
9. **Security review.** `reconcile.py` builds SQL with f-strings. Explain why
   that's safe *here* (hint: where do the column names come from?) and why
   `load_csv` uses `?` placeholders for the values instead. Know this cold;
   SQL injection questions come up in interviews.

## Interview drill

Practise answering these out loud in under 60 seconds each:

- "Walk me through a project you built."
- "Why didn't you use floats for prices?"
- "What would you change if this had to run every day at 4 PM automatically?"
- "A broker says a client's shares are missing. How would you use this tool?"
