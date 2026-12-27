"""What moved the peso: the change in the peso's value in dollars over the last 52 weeks, split into the part of the
global dollar (the Federal Reserve's broad index, DTWEXBGS), the part of copper and the rest.

Rebuilt with plain pandas and numpy from the committed files: data/series/usd_observed.csv (the Banco Central dates it
by the business day after the market's, so each value moves back to the date before it in the series),
data/cochilco/copper.csv (the LME cash price, cash_clb in US cents a pound, from its first day), data/series/copper_lme.csv
before that (moved back the same way and scaled to meet Cochilco's price on its first day) and data/fred/dtwexbgs.csv.
Weekly points: every seven days back from the last day the three share, the last value on or
before each day, none older than seven days. Each week's change is 100 times the log change. A least-squares fit with a
constant on the last 156 weekly changes gives each factor's coefficient. A factor's part is its coefficient times its
summed change over the last 52 weeks, the rest is the remainder, and the parts are rescaled to add up to the peso's
percentage change."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from _common import entry, series  # noqa: E402

WINDOW, SPAN = 156, 52


def fred(root: Path, name: str) -> pd.Series:
    path = Path(root) / "fred" / f"{name}.csv"
    if not path.exists():
        return pd.Series(dtype=float)
    frame = pd.read_csv(path, parse_dates=["date"])
    return pd.to_numeric(frame["value"], errors="coerce").set_axis(frame["date"]).dropna().sort_index()


def previous_date(s: pd.Series) -> pd.Series:
    """Each value on the date before its own in the series: the market's day of a price dated by the day it applies."""
    s = s.dropna().sort_index()
    return pd.Series(s.to_numpy()[1:], index=s.index[:-1])


def cochilco_cash(root: Path) -> pd.Series:
    path = Path(root) / "cochilco" / "copper.csv"
    if not path.exists():
        return pd.Series(dtype=float)
    frame = pd.read_csv(path, parse_dates=["date"])
    return (pd.to_numeric(frame["cash_clb"], errors="coerce") / 100).set_axis(frame["date"]).dropna().sort_index()


def copper_price(root: Path) -> pd.Series:
    """Cochilco's LME cash price from its first day, the Banco Central's price before it, scaled to meet it there."""
    bcch, lme = previous_date(series(root, "copper_lme")), cochilco_cash(root)
    if lme.empty:
        return bcch
    first = lme.index[0]
    meet = bcch.loc[:first]
    if meet.empty:
        return lme
    return pd.concat([bcch[bcch.index < first] * (lme.iloc[0] / meet.iloc[-1]), lme])


def as_of(s: pd.Series, day: pd.Timestamp) -> float:
    before = s.loc[:day]
    if before.empty or (day - before.index[-1]).days > 7:
        return float("nan")
    return float(before.iloc[-1])


def build(root: Path) -> dict:
    peso = series(root, "usd_observed")
    copper = copper_price(root)
    dollar = fred(root, "dtwexbgs")
    if peso.empty or copper.empty or dollar.empty:
        return {}
    data = {"peso": 1 / previous_date(peso[peso > 0]), "dollar": dollar[dollar > 0], "copper": copper[copper > 0]}
    last = min(s.index.max() for s in data.values())
    days = [last - pd.Timedelta(weeks=k) for k in range(WINDOW + 1)][::-1]  # 157 points, 156 changes
    points = pd.DataFrame({k: [as_of(s, day) for day in days] for k, s in data.items()}, index=days)
    if points.isna().any().any():
        return {}
    changes = (np.log(points) * 100).diff().dropna()
    a = np.column_stack([np.ones(len(changes)), changes["dollar"], changes["copper"]])
    b = np.linalg.lstsq(a, changes["peso"].to_numpy(), rcond=None)[0]
    span = changes.iloc[-SPAN:]
    log_total = span["peso"].sum()
    parts = {"dollar": b[1] * span["dollar"].sum(), "copper": b[2] * span["copper"].sum()}
    parts["other"] = log_total - parts["dollar"] - parts["copper"]
    total = (np.exp(log_total / 100) - 1) * 100
    scale = total / log_total
    out = {"peso_52w_change": total, "peso_beta_dollar": b[1], "peso_beta_copper": b[2]}
    out.update({f"peso_part_{k}": v * scale for k, v in parts.items()})
    return {k: entry(last, float(v)) for k, v in out.items()}


if __name__ == "__main__":
    import json

    root = Path(__file__).resolve().parents[2] / "data"
    print(json.dumps(build(root), indent=2))
