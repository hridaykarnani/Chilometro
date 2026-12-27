# GDP tracker from the IMACEC (Seguimiento del PIB con el Imacec)

GDP tracker: the quarter's GDP carried by the IMACEC, the Banco Central's monthly GDP proxy.

Annualized: for the quarter of the latest IMACEC month, the seasonally adjusted IMACEC (imacec_sa) with the months not
yet published held at the latest level; the quarter's average against the previous quarter's, ((ratio)^4 - 1).
12-month change (since December 27, 2026): the original IMACEC (imacec), the months not yet published equal to the same
month a year earlier times the latest month's ratio to its year-earlier value; the quarter's average against the same
quarter a year earlier, the basis of the Banco Central's 12-month GDP figures.
Benchmarks: for the latest quarter with official seasonally adjusted GDP (gdp_sa), the IMACEC's quarterly growth at an
annual rate against GDP's, within 2 points, and for the latest quarter with official GDP (gdp_q), the original IMACEC's
12-month change against GDP's, within 0.05 points (the Banco Central reconciles the IMACEC with the quarterly accounts).

- `build.py` rebuilds the measure from the committed data with plain pandas (shared readers in `../_common.py`).
- `check.json` lists the values compared with the site (`chilometro/site/measures.py`) and the tolerance.
- Run it alone: `python measures/gdp_tracker/build.py`. Run every check: `python scripts/check_measures.py`.
- On the site: https://hridaykarnani.github.io/Chilometro/actividad/
