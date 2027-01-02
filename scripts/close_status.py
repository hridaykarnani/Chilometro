"""Which rows of the evening close have their value for the day, for the scheduled task that builds the close.

Usage:  python scripts/close_status.py [YYYY-MM-DD]

One line per market row of the close (chilometro.mail.close): its market's last trading day on or before the day
(chilometro.mail.fresh), the last day the data have, and what the row needs: "ok", "news report" (its official figure
comes out after the close is built, as the IPSA's, the S&P 500's, the VIX's and WTI's do: the news step gives the day's
close as a news report gave it), or "missing" (a figure that should be in by now: pull the data again before building).
Then "press: ..." lists the markets the news step must find a close for, and "missing: ..." the rows a new pull should
bring, or "none". A row that stays without its day's value is left out of the close and named in its note. The day
defaults to today in Santiago.
"""

from __future__ import annotations

import sys
from datetime import UTC, date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd

from chilometro.mail.close import CLOSE_CHILE, CLOSE_WORLD, business_day
from chilometro.mail.fresh import last_trading_day
from chilometro.mail.press import PRESS_KEYS
from chilometro.site.data import Data
from chilometro.site.pages import santiago


def status(d: Data, day) -> list[tuple[str, str, pd.Timestamp, pd.Timestamp | None, str]]:
    """(key, label, the market's last trading day, the data's last day, what the row needs) for each market row. The
    email's IPSA is the exchange's official close, which a clone without the licensed closes lacks: there the IPSA
    needs a news report whatever the index-fund estimate (chilometro.cmf) has, as it does when the close is built."""
    day = pd.Timestamp(day).normalize()
    out = []
    for _, markets in CLOSE_CHILE + CLOSE_WORLD:
        for m in markets:
            if not m.dated:
                continue
            expected = last_trading_day(m.calendar, day)
            series = m.series(d)
            if m.key == "ipsa" and d.ipsa_source() != "bolsa":
                series = None
            series = series[series.index <= day] if series is not None else None
            last = series.index[-1] if series is not None and not series.empty else None
            if last is not None and last >= expected:
                need = "ok"
            elif m.key in PRESS_KEYS:
                need = "news report"
            else:
                need = "missing"
            out.append((m.key, m.label[0], expected, last, need))
    return out


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) > 1 or (args and args[0].startswith("-")):
        print(__doc__)
        return 2
    day = date.fromisoformat(args[0]) if args else santiago(datetime.now(UTC)).date()
    if not business_day(day):
        print(f"{day} is not a business day in Chile: no close.")
        return 0
    d = Data(ROOT / "data" / "series", ROOT / "registry" / "calendar.csv", today=day)
    rows = status(d, day)
    for key, label, expected, last, need in rows:
        print(f"{label}: market day {expected:%Y-%m-%d}, data {last:%Y-%m-%d} " if last is not None else
              f"{label}: market day {expected:%Y-%m-%d}, no data ", end="")
        print(need)
    press = [key for key, *_, need in rows if need == "news report"]
    missing = [key for key, *_, need in rows if need == "missing"]
    print("press: " + (" ".join(press) if press else "none"))
    print("missing: " + (" ".join(missing) if missing else "none"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
