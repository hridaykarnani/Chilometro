# Composite activity and inflation indicators (Indicadores compuestos de actividad e inflación)

After Econvitals' composite indicators (econvitals.org/methods): each series is read as a robust z-score against its
own history since January 2013 (or its whole history when that is shorter than two years), with the median and 1.4826
times the median absolute deviation (the standard deviation for normal data, but not moved by outliers such as 2020),
signed so that higher means stronger activity or more price pressure, and capped at ±4. The scores are averaged by
theme. A month's composite needs at least 60% of the theme's series with a reading of their own; a series published
later than the others carries its latest reading forward for up to two months.

Activity (11 series): non-mining IMACEC (12-month change, and seasonally adjusted, its 3-month average against the 3
before, annualized), real retail
sales (IVDCM, 28 days against the same 28 days 52 weeks earlier, deflated by CPI goods), business confidence excluding
mining (IMCE), consumer confidence (IPEC), internet job ads (12-month change), the unemployment rate's 12-month change
(inverted, the difference of INE's published rates, to one decimal), employment, power generation and IMACON construction (12-month changes), and capital goods imports (3 months
against a year earlier, in current dollars: the BDE has no monthly volume of them).

Checked on December 27, 2026, input by input, after the house-price error in the risk monitor: every
level series is a level and every 12-month change is one, retail sales are deflated once (the Banco Central's IVDCM is
nominal), wages enter the inflation side in nominal terms on purpose, and only capital goods imports stay in dollars.
Real retail sales start in 2019, so their scale is set mostly by 2020–2022 and their score moves less than the others.

Inflation (9 series): CPI, CPI excluding volatile items and its services and goods (12-month changes), the CPI
excluding volatile items' seasonally adjusted 3-month annualized pace (STL, as in `../cpi_momentum`), expected
inflation 11 months ahead (EEE), 2-year inflation compensation from swaps (monthly average), firms' expected inflation
(IMCE, commerce and manufacturing averaged) and nominal wages (IR, 12-month change). The EEE's 23-month expectation is
left out: it sits at 3% nearly every month, so its median absolute deviation is zero.

There is no second version scored against forecasts: Chile's consensus forecasts are the Banco
Central's surveys, which cover only the CPI and the IMACEC (see the Sorpresas section).

- `build.py` rebuilds the indicators from the committed data with plain pandas (shared readers in `../_common.py`).
- `check.json` lists the values compared with the site (`chilometro/site/measures.py`) and the tolerance.
- Run it alone: `python measures/composite_indicators/build.py`. Run every check: `python scripts/check_measures.py`.
- On the site: https://chilometro.cl/actividad/ and /inflacion/, and the two-by-two on the front page.
