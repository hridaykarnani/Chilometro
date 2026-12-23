# Daily IPSA (IPSA diario)

The IPSA's daily level and its change over a year. From the official daily closes in the Santiago exchange's
daily bulletins (`data/licensed/ipsa_daily.csv`, written by `scripts/pull_ipsa.py`; Otherwise, from the CMF's daily values of the
ETF It Now MSCI IPSA fund (`data/cmf/ipsa_fund.csv`, `scripts/pull_cmf_ipsa.py`), scaled each month so
that the fund's average over its trading days equals the Banco Central's monthly IPSA.

Benchmark (the daily closes only): the average of the daily closes in the latest month both sources
have, against the Banco Central's monthly IPSA (a monthly average of the same closes), within 0.3
percent. The CMF estimate equals the monthly IPSA by construction, so it has no benchmark.

- `build.py` rebuilds the measure with plain pandas (shared readers in `../_common.py`).
- `check.json` lists the values compared with the site (`chilometro/site/measures.py`) and the tolerance.
- Run it alone: `python measures/ipsa_daily/build.py`. Run every check: `python scripts/check_measures.py`.
- On the site: https://hridaykarnani.github.io/Chilometro/mercados/
