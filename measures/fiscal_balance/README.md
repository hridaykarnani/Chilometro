# Fiscal balance, % of GDP (Balance fiscal, % del PIB)

The central government's balance over 12 months as a percent of GDP: total revenue minus total
spending (fiscal_revenue, fiscal_spending; CLP millions, their monthly figures from January 2012:
the series hold yearly and then quarterly totals before, which are left out), summed over the last
12 months, over nominal GDP of the four quarters ending with the month's quarter (gdp_nominal_q;
CLP billions), or the latest four quarters for months after the last published quarter.

Benchmarks: December's figure against Dipres's actual balance for the last closed year (its yearly
workbook on the cyclically adjusted balance, `data/dipres/structural.csv`: 2012 to 2025 all match
within 0.03 points), and October 2026 against Dipres's execution report (−1.5% of GDP).

- `build.py` rebuilds the measure from the committed data with plain pandas (shared readers in `../_common.py`).
- `check.json` lists the values compared with the site (`chilometro/site/measures.py`) and the tolerance.
- Run it alone: `python measures/fiscal_balance/build.py`. Run every check: `python scripts/check_measures.py`.
- On the site: https://hridaykarnani.github.io/Chilometro/fiscal/
