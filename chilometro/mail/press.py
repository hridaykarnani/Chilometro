"""The day's closes that news reports give before the official figures are out, for the emails' market rows.

Four markets close after their official figures can reach the evening close: the Santiago exchange posts the IPSA's
bulletin the next morning, FRED posts the S&P 500 late at night, Cboe updates the VIX's history near midnight and the
US EIA posts WTI's spot price once a week. The close's news step gives each day's close as a news report gave it, in
``closes`` in ``emails/cierre/<date>/news.json`` (chilometro.mail.news checks the format):

    "closes": {"ipsa": {"value": 10539.8, "change": 0.2, "outlet": "Diario Financiero", "url": "https://www.df.cl/..."},
               "wti": {"value": 80.93, "points": 0.45, "outlet": "AP", "url": "https://apnews.com/..."}}

``value`` is the close (WTI's the NYMEX settlement, in dollars), ``change`` the day's change in percent and ``points``
the day's change in the market's own units (index points, VIX points, dollars), as the report gives them. ``check``
keeps a close that agrees with the market's value on its previous trading day, official or from an earlier report;
``earlier`` reads the closes kept with the emails of the days before; and ``history`` gives a market's series with the
reports' closes on the days its official series lacks, so a row's changes over a day, a week and the year compare
like with like. The official figure always wins once it is in.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from chilometro.mail.fresh import previous_trading_day

PRESS_KEYS = ("ipsa", "sp500", "vix", "wti")  # the rows whose day's close may come from a news report
TOLERANCE = 0.15  # percentage points: a report's change against the one its close implies
POINTS_TOLERANCE = {"vix": 0.15}  # VIX points: stories give the index to a tenth
# WTI's official series is the EIA's spot price at Cushing, close to the NYMEX settlement the press reports but not the
# same price: against it a report's change may differ by this many percentage points.
SPOT_TOLERANCE = {"wti": 1.0}
MAX_MOVE = {"ipsa": 8.0, "sp500": 8.0, "vix": 60.0, "wti": 12.0}  # percent: a close given without its change
SANITY = {"ipsa": 15.0, "sp500": 15.0, "vix": 150.0, "wti": 25.0}  # percent from the last value known, as a last check


@dataclass(frozen=True)
class PressClose:
    """A market's close on a day as a news report gave it."""

    value: float
    outlet: str
    url: str
    change: float | None = None  # the day's change in percent, as the report gave it
    points: float | None = None  # the day's change in the market's units, as the report gave it

    def reported(self) -> float | None:
        """The day's change in percent the report gives: ``change``, else ``points`` over the close before."""
        if self.change is not None:
            return self.change
        if self.points is not None and self.value - self.points > 0:
            return self.points / (self.value - self.points) * 100
        return None


def _number(value) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if pd.notna(number) and abs(number) != float("inf") else None


def load(path) -> dict[str, PressClose]:
    """A news file's closes, {} without any: markets in PRESS_KEYS with a positive value, a link of an outlet in
    ``news.OUTLETS`` and, when given, a change in percent or in the market's units."""
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    from chilometro.mail.news import OUTLETS, _host_ok

    out = {}
    closes = raw.get("closes") if isinstance(raw, dict) else None
    for key, item in (closes.items() if isinstance(closes, dict) else []):
        if key not in PRESS_KEYS or not isinstance(item, dict):
            continue
        outlet, url = str(item.get("outlet") or "").strip(), str(item.get("url") or "").strip()
        value = _number(item.get("value"))
        if value is None or value <= 0 or outlet not in OUTLETS or not url.startswith("https://") or \
                not _host_ok(url, OUTLETS[outlet]):
            continue
        out[key] = PressClose(value, outlet, url, _number(item.get("change")), _number(item.get("points")))
    return out


def history(official: pd.Series | None, earlier: dict | None = None, day=None, today: PressClose | None = None
            ) -> pd.Series | None:
    """The market's official series with the reports' closes on the days it lacks: ``earlier`` ({day: value}, the
    closes checked on the days before ``day``) and ``today``, the report's close on ``day``."""
    s = official.dropna().astype(float) if official is not None else pd.Series(dtype=float)
    extra = {pd.Timestamp(k): float(v) for k, v in (earlier or {}).items()
             if (day is None or pd.Timestamp(k) < pd.Timestamp(day)) and pd.Timestamp(k) not in s.index}
    if today is not None and day is not None and pd.Timestamp(day) not in s.index:
        extra[pd.Timestamp(day)] = today.value
    if extra:
        s = pd.concat([s, pd.Series(extra, dtype=float)]).sort_index()
    return s if not s.empty else None


def check(official: pd.Series | None, key: str, press: PressClose, day, calendar: str, earlier: dict | None = None
          ) -> tuple[bool, str]:
    """Whether the report's close on ``day`` may fill the row, and why not. It is used only while the official series
    has no value that day. Against the market's value on its previous trading day (official, or an earlier report's)
    the change it implies must agree with the change the report gave, within TOLERANCE points (SPOT_TOLERANCE against
    the EIA's spot price for WTI, POINTS_TOLERANCE for a VIX change in points), and a close given without its change
    must imply a plausible move (MAX_MOVE). Without that day's value the report must give its change, and the close
    must lie within SANITY of the last value known."""
    day = pd.Timestamp(day).normalize()
    if official is not None and day in official.index:
        return False, ""  # the official close is in: the report is not needed
    known = history(official, earlier, day)
    before = previous_trading_day(calendar, day)
    reported = press.reported()
    if known is not None and before in known.index and known.loc[before] > 0:
        reference = float(known.loc[before])
        implied = (press.value / reference - 1) * 100
        spot = official is not None and before in official.index and key in SPOT_TOLERANCE
        if key in POINTS_TOLERANCE and press.change is None and press.points is not None:
            gap = abs((press.value - reference) - press.points)
            if gap > POINTS_TOLERANCE[key]:
                return False, (f"{key}: the press close {press.value:g} is {press.value - reference:+.2f} points from "
                               f"{reference:g} ({before:%Y-%m-%d}), the report said {press.points:+.2f}: left out")
            return True, ""
        if reported is not None:
            tolerance = SPOT_TOLERANCE[key] if spot else TOLERANCE
            if abs(implied - reported) > tolerance:
                return False, (f"{key}: the press close {press.value:g} implies {implied:+.2f}% against {reference:g} "
                               f"({before:%Y-%m-%d}), the report said {reported:+.2f}%: left out")
            return True, ""
        if abs(implied) > MAX_MOVE.get(key, 10.0):
            return False, (f"{key}: the press close {press.value:g} is {implied:+.1f}% from {reference:g} "
                           f"({before:%Y-%m-%d}) and the report gave no change: left out")
        return True, ""
    if reported is None:
        return False, (f"{key}: no value for {before:%Y-%m-%d} to check the press close against, and the report "
                       f"gave no change: left out")
    if known is None or known.empty:
        return False, f"{key}: no earlier value to check the press close against: left out"
    last = float(known.iloc[-1])
    if last <= 0 or abs(press.value / last - 1) * 100 > SANITY.get(key, 20.0):
        return False, (f"{key}: the press close {press.value:g} is too far from the last value known, {last:g} "
                       f"({known.index[-1]:%Y-%m-%d}): left out")
    return True, ""


def earlier(emails_dir, key: str, official: pd.Series | None, calendar: str, before, days: int = 21) -> dict:
    """The closes of ``key`` that the emails kept for the ``days`` before ``before`` (emails/cierre/<date>/news.json),
    each checked as on its own day against what was known then, oldest first: {day: value}."""
    from chilometro.mail.archive import EMAILS

    base = Path(emails_dir or EMAILS) / "cierre"
    before = pd.Timestamp(before).normalize()
    start = before - pd.Timedelta(days=days)
    out: dict = {}
    if not base.is_dir():
        return out
    for folder in sorted(base.iterdir()):
        try:
            when = pd.Timestamp(folder.name)
        except ValueError:
            continue
        if not (start <= when < before):
            continue
        press = load(folder / "news.json").get(key)
        if press is None:
            continue
        ok, _ = check(official, key, press, when, calendar, out)
        if ok:
            out[when] = press.value
    return out


__all__ = ["PRESS_KEYS", "TOLERANCE", "PressClose", "check", "earlier", "history", "load"]
