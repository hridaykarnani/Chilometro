"""The central government's balance over 12 months as a percent of GDP: total revenue minus total
spending (fiscal_revenue, fiscal_spending; CLP millions, their monthly figures from January 2012,
the earlier quarterly and yearly totals left out), summed over the last 12 months, over nominal GDP
of the four quarters ending with the month's quarter (gdp_nominal_q; CLP billions), or the latest
four quarters for months after the last published quarter."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

from _common import benchmark, entry, monthly_run, series  # noqa: E402


def ratios(root: Path) -> pd.Series:
    """The 12-month balance as % of GDP, by month."""
    revenue, spending, gdp = series(root, "fiscal_revenue"), series(root, "fiscal_spending"), series(root, "gdp_nominal_q")
    if revenue.empty or spending.empty or len(gdp) < 4:
        return pd.Series(dtype=float)
    # Monthly figures only: the series hold quarterly totals up to December 2011.
    balance = monthly_run(revenue) - monthly_run(spending)
    twelve = balance.rolling(12, min_periods=12).sum().dropna()
    gdp.index = gdp.index.to_period("Q")
    four = gdp.rolling(4, min_periods=4).sum().dropna()
    out = {}
    for m, value in twelve.items():
        quarter = m.asfreq("Q")
        if quarter < four.index[0]:
            continue
        denominator = four[quarter] if quarter in four.index else four.iloc[-1]
        out[m.to_timestamp()] = value / (denominator * 1000) * 100
    return pd.Series(out, dtype=float)


def build(root: Path) -> dict:
    ratio = ratios(root)
    if ratio.empty:
        return {}
    return {"fiscal_balance_gdp": entry(ratio.index[-1], ratio.iloc[-1])}


def benchmarks(root: Path) -> list:
    """December's 12-month balance against Dipres's actual balance for the last closed year (its yearly workbook on
    the cyclically adjusted balance, data/dipres/structural.csv), and October 2026 against Dipres's report."""
    ratio, out = ratios(root), []
    path = Path(root) / "dipres" / "structural.csv"
    if not ratio.empty and path.exists():
        closed = pd.read_csv(path).set_index("year")["actual"].dropna()
        year = int(closed.index[-1])
        december = pd.Timestamp(f"{year}-12-01")
        if december in ratio.index:
            out.append(benchmark(f"Balance efectivo de {year}, % del PIB (Dirección de Presupuestos)",
                                 f"Actual balance in {year}, % of GDP (budget office)", entry(december, ratio[december]),
                                 entry(december, float(closed[year])), 0.05))
    # Dipres's budget execution report for October 2026 (November 30, 2026): a deficit of 1.5% of GDP over 12 months.
    october = pd.Timestamp("2026-10-01")
    if october in ratio.index:
        out.append(benchmark("Balance en 12 meses a octubre de 2026, % del PIB (informe de ejecución de Dipres)",
                             "Balance over the 12 months to October 2026, % of GDP (Dipres's execution report)",
                             entry(october, ratio[october]), entry(october, -1.5), 0.05))
    return [b for b in out if b is not None]


if __name__ == "__main__":
    import json

    root = Path(__file__).resolve().parents[2] / "data"
    print(json.dumps({"build": build(root), "benchmarks": benchmarks(root)}, indent=1, ensure_ascii=False))
