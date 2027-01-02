"""When each market row in the emails should have its last value, so that no row shows an old one.

Every row of the evening close's and the weekly's market tables belongs to a market with its own calendar: Chile's
business days for the Banco Central's and the Santiago exchange's figures, London for copper (the LME closes on
England's bank holidays), New York for stocks, the VIX and oil, and the Federal Reserve's and the exchange's holidays
for the Treasury's yield curve. ``last_trading_day`` gives the market's last trading day on or before the email's day.
A row whose last value is older than that is stale: the emails leave it out and say so (chilometro.mail.close and
chilometro.mail.weekly), never print it. A row whose market did not trade on the email's day keeps its last trading
day's value, with that day in brackets and the reason in the note.
"""

from __future__ import annotations

from functools import lru_cache

import pandas as pd

# The calendars, and the place each one names when a market did not trade on the email's day.
CALENDARS = ("cl", "london", "nyse", "us_bonds")
PLACES = {
    "cl": ("Chile", "Chile"),
    "london": ("Londres", "London"),
    "nyse": ("Nueva York", "New York"),
    "us_bonds": ("Estados Unidos", "the United States"),
}
LOOK_BACK = 15  # days: no market here closes longer than that


@lru_cache(maxsize=64)
def _holidays(calendar: str, year: int) -> frozenset:
    import holidays

    if calendar == "cl":  # public and bank holidays, as chilometro.mail.close.business_day
        days = holidays.Chile(years=year, categories=("public", "bank"))
    elif calendar == "london":  # England's bank holidays: the LME and the LBMA close
        days = holidays.financial_holidays("XLON", years=year)
    elif calendar == "nyse":  # stocks, the VIX and NYMEX oil
        days = holidays.financial_holidays("NYSE", years=year)
    elif calendar == "us_bonds":  # the Treasury's curve: the Fed's holidays and the exchange's (Good Friday)
        days = {**holidays.financial_holidays("FED", years=year), **holidays.financial_holidays("NYSE", years=year)}
    else:
        raise ValueError(f"unknown calendar {calendar!r}, expected one of {', '.join(CALENDARS)}")
    return frozenset(days)


def trades(calendar: str, day) -> bool:
    """Whether the market of ``calendar`` trades on ``day``: a weekday that is not one of its holidays."""
    day = pd.Timestamp(day)
    return day.weekday() < 5 and day.date() not in _holidays(calendar, day.year)


def last_trading_day(calendar: str, day) -> pd.Timestamp:
    """The market's last trading day on or before ``day``."""
    day = pd.Timestamp(day).normalize()
    for _ in range(LOOK_BACK):
        if trades(calendar, day):
            return day
        day -= pd.Timedelta(days=1)
    raise ValueError(f"no trading day in the {LOOK_BACK} days before {day:%Y-%m-%d} ({calendar})")


def previous_trading_day(calendar: str, day) -> pd.Timestamp:
    """The market's last trading day before ``day``."""
    return last_trading_day(calendar, pd.Timestamp(day).normalize() - pd.Timedelta(days=1))


def place(calendar: str, lang: str) -> str:
    es, en = PLACES[calendar]
    return es if lang == "es" else en


__all__ = ["CALENDARS", "last_trading_day", "place", "previous_trading_day", "trades"]
