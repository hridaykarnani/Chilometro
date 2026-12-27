"""Shared readers for the measure rebuilds.

Each measures/<name>/build.py rebuilds a house measure from the files the pipeline commits
(data/series/<key>.csv with date and value, data/sp/contributors.csv) using plain pandas,
without the site's code, so the check compares two independent implementations.
"""

from __future__ import annotations

import math
from pathlib import Path

import pandas as pd


def series(root: Path, key: str) -> pd.Series:
    """data/series/<key>.csv as a float series indexed by date (empty if the file is missing)."""
    path = Path(root) / "series" / f"{key}.csv"
    if not path.exists():
        return pd.Series(dtype=float)
    frame = pd.read_csv(path, parse_dates=["date"])
    return pd.to_numeric(frame["value"], errors="coerce").set_axis(frame["date"]).dropna().sort_index()


def monthly_run(s: pd.Series) -> pd.Series:
    """A flow's last run of monthly observations, by period. The Banco Central's F051 fiscal operations series hold
    yearly totals, then quarterly totals dated by each quarter's last month up to December 2011, then monthly figures:
    everything up to the end of the last gap of more than two months is dropped, so no quarter's total passes for a
    month's."""
    if s.empty:
        return s
    gaps = s.index.to_series().diff().dt.days
    breaks = gaps[gaps > 62]
    if len(breaks):
        s = s[s.index > breaks.index[-1]]
    s = s.copy()
    s.index = s.index.to_period("M")
    s = s.groupby(level=0).last()
    return s.reindex(pd.period_range(s.index[0], s.index[-1], freq="M")) if len(s) else s


def contributors(root: Path) -> pd.DataFrame:
    path = Path(root) / "sp" / "contributors.csv"
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, parse_dates=["month"]).set_index("month").sort_index()


def entry(when, value) -> dict | None:
    if when is None or value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    return {"date": pd.Timestamp(when).strftime("%Y-%m-%d"), "value": float(value)}


def latest(s: pd.Series) -> dict | None:
    s = s.dropna()
    return entry(s.index[-1], s.iloc[-1]) if len(s) else None


def benchmark(label_es: str, label_en: str, ours: dict | None, official: dict | None, tolerance: float) -> dict | None:
    """Our number against a published one for the same date."""
    if ours is None or official is None or ours["date"] != official["date"]:
        return None
    gap = abs(ours["value"] - official["value"])
    return {"label_es": label_es, "label_en": label_en, "date": ours["date"], "ours": ours["value"],
            "official": official["value"], "tolerance": tolerance, "ok": gap <= tolerance}
