"""Sovereign spreads: JP Morgan's EMBI Global (EMBIG) spreads, which Peru's central bank (BCRP) republishes every day in
BCRPData, Chile's included. Public CDS quotes for Chile do not exist (they are Markit data, sold commercially), so
the EMBIG spread is the public measure of the same risk: the extra yield of a country's dollar bonds over US
Treasuries, in basis points.

BCRPData's API: https://estadisticas.bcrp.gob.pe/estadisticas/series/api/<code-code-...>/json/<start>/<end>, with
daily periods named like "18.Dic.26" and "n.d." where there is no value. The answer names each series ("... - Spread -
EMBIG Chile (pbs)") but not its code, and its order has changed: ascending codes until December 2026, descending codes
since December 30, 2026, whatever order the request used. So each series is matched by the economy its name gives
(``NAMES``), never by its place in the answer, and an answer whose names do not match one economy each is refused.
Since 2016 the spreads have new codes (PD43662XD to PD43671XD); the older codes
stop in 2015. In the first days of 2016, where both exist, they agree to within rounding (Chile 257 and 257.67 on
January 4, 2016), so the history joins the old codes up to 2015 with the new ones from 2016. The BCRP's terms let
anyone reproduce its data citing the source; the figures are JP Morgan's.
"""

from __future__ import annotations

import json
import re
import unicodedata

import pandas as pd

API = "https://estadisticas.bcrp.gob.pe/estadisticas/series/api"
SPLICE = pd.Timestamp("2016-01-01")  # new codes from this day on

# key, Spanish name, English name, code since 2016, code before 2016
EMBIG = [
    ("chile", "Chile", "Chile", "PD43671XD", "PD38581XD"),
    ("peru", "Perú", "Peru", "PD43663XD", "PD04709XD"),
    ("colombia", "Colombia", "Colombia", "PD43669XD", "PD04715XD"),
    ("mexico", "México", "Mexico", "PD43667XD", "PD04713XD"),
    ("brazil", "Brasil", "Brazil", "PD43665XD", "PD04711XD"),
    ("latam", "América Latina", "Latin America", "PD43662XD", "PD04708XD"),
    ("emerging", "Economías emergentes", "Emerging economies", "PD43670XD", "PD38580XD"),
]
# The economy in each series' name, after "EMBIG " (accents and case ignored) -> key of EMBIG
NAMES = {"chile": "chile", "peru": "peru", "colombia": "colombia", "mexico": "mexico", "brasil": "brazil",
         "america latina": "latam", "economias emergentes": "emerging"}
MONTHS = {"ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6, "jul": 7, "ago": 8, "set": 9, "sep": 9,
          "oct": 10, "nov": 11, "dic": 12}
_PERIOD = re.compile(r"^(\d{1,2})\.([A-Za-z]{3})\.(\d{2})$")


def api_url(codes: list[str], start: str, end: str) -> str:
    return f"{API}/{'-'.join(codes)}/json/{start}/{end}"


def period_date(name: str) -> pd.Timestamp | None:
    """'18.Dic.26' -> 2026-12-18 (two-digit years: 98 and 99 are 1998 and 1999)."""
    match = _PERIOD.match(name.strip())
    if not match:
        return None
    day, month, year = int(match.group(1)), MONTHS.get(match.group(2).lower()), int(match.group(3))
    if month is None:
        return None
    return pd.Timestamp(year=(1900 + year) if year >= 90 else (2000 + year), month=month, day=day)


def _number(text) -> float:
    try:
        return float(str(text).replace(",", ""))
    except ValueError:
        return float("nan")  # "n.d."


def economy(name: str) -> str | None:
    """The EMBIG key of a BCRPData series name ("... - Spread - EMBIG Perú (pbs)" -> "peru"), else None."""
    plain = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower()
    match = re.search(r".*embig\s+(.+?)\s*\(pbs\)\s*$", plain)  # after the last "EMBIG"
    return NAMES.get(re.sub(r"\s+", " ", match.group(1)).strip()) if match else None


def parse(payload: bytes | str, codes: list[str]) -> pd.DataFrame:
    """A BCRPData answer as a frame: one column per requested code, each series matched to its code by the economy
    its name gives (never by its place in the answer), dated rows, values in basis points, days without any value
    dropped. Refuses an answer whose number of series differs from the codes', or whose names do not match one
    requested economy each."""
    data = json.loads(payload)
    names = [s.get("name", "") for s in data.get("config", {}).get("series", [])]
    if len(names) != len(codes):
        raise ValueError(f"BCRP answered {len(names)} series for {len(codes)} codes")
    by_key = {row[0]: {row[3], row[4]} for row in EMBIG}
    ordered = []
    for name in names:
        key = economy(name)
        found = [c for c in codes if key is not None and c in by_key.get(key, set())]
        if len(found) != 1:
            raise ValueError(f"BCRP series {name!r} matches no requested code")
        ordered.append(found[0])
    if len(set(ordered)) != len(ordered):
        raise ValueError("BCRP answered the same economy twice")
    rows, index = [], []
    for period in data.get("periods", []):
        when = period_date(period.get("name", ""))
        if when is None:
            continue
        index.append(when)
        rows.append([_number(v) for v in period.get("values", [])])
    frame = pd.DataFrame(rows, index=pd.DatetimeIndex(index, name="date"), columns=ordered)
    return frame.dropna(how="all").sort_index()


def splice(new: pd.DataFrame, old: pd.DataFrame) -> pd.DataFrame:
    """One column per country (keys of EMBIG): the old codes before 2016, the new ones from 2016."""
    out = {}
    for key, _, _, code_new, code_old in EMBIG:
        parts = []
        if code_old in old:
            parts.append(old[code_old][old.index < SPLICE])
        if code_new in new:
            parts.append(new[code_new][new.index >= SPLICE])
        if parts:
            out[key] = pd.concat(parts)
    frame = pd.DataFrame(out).sort_index()
    frame.index.name = "date"
    return frame.dropna(how="all")


REVISED_BP = 1.0  # a value that moved more than this many basis points counts as changed
REVISED_SHARE = 0.01  # a history with more changed days than this share (and more than REVISED_DAYS) was misread
REVISED_DAYS = 3


def changed_history(old: pd.DataFrame, new: pd.DataFrame) -> list[str]:
    """The economies whose spreads on the days both frames hold moved by more than REVISED_BP on more than
    REVISED_DAYS days and REVISED_SHARE of those days. JP Morgan's spreads are hardly ever revised, so a history that
    changes wholesale means the answer was read wrong (as when the BCRP changed its answer's order in December 2026),
    and the file is left as it was."""
    out = []
    for key in old.columns.intersection(new.columns):
        both = pd.concat([old[key], new[key]], axis=1, keys=["old", "new"]).dropna()
        if both.empty:
            continue
        moved = int(((both["new"] - both["old"]).abs() > REVISED_BP).sum())
        if moved > max(REVISED_DAYS, REVISED_SHARE * len(both)):
            out.append(key)
    return out

