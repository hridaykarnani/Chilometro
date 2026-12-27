"""Languages and formats: every number, date and phrase on the site goes through F."""

from __future__ import annotations

import math
from dataclasses import dataclass

import pandas as pd

from chilometro import metrics

# The published site: GitHub Pages at its own domain since December 27, 2026 (the github.io address redirects here).
# Canonical links, the sitemap, robots.txt, the calendar file, the emails' links and the reader API's links point here.
SITE = "https://chilometro.cl/"

DASH = "–"
MINUS = "−"


def _ok(value) -> bool:
    return value is not None and not (isinstance(value, float) and math.isnan(value))


def shown(value, decimals: int = 1) -> float:
    """``value`` rounded as the site prints it with ``decimals`` decimals (NaN stays NaN).

    INE publishes its rates (unemployment, informality, the CPI's changes) to one decimal and reports their changes as
    the difference of the published figures: 10.0% against 8.4% a year earlier is +1.6 pp, though the unrounded rates
    in the BDE (9.977 and 8.448) differ by 1.53. ``F.pp_between`` and ``F.updown_between`` follow that rule, so a change
    matches the two figures printed beside it and INE's own release."""
    if not _ok(value):
        return float("nan")
    return float(f"{float(value):.{decimals}f}")


def add_up(total, parts, decimals: int = 1) -> list[float]:
    """``parts`` rounded to ``decimals`` so that, as printed, they add up to ``total`` as printed: each part rounded
    down, then one unit more for the parts with the largest remainders (Hamilton's method), so no part moves more than
    one unit from its value. Plain rounding when that cannot reach the total (a total that is not the parts' sum)."""
    plain = [shown(p, decimals) for p in parts]
    if not _ok(total) or not all(_ok(p) for p in parts):
        return plain
    unit = 10.0 ** -decimals
    target = round(shown(total, decimals) / unit)
    floors = [math.floor(float(p) / unit + 1e-9) for p in parts]
    need = target - sum(floors)
    if not 0 <= need <= len(parts):
        return plain
    order = sorted(range(len(parts)), key=lambda i: float(parts[i]) / unit - floors[i], reverse=True)
    units = list(floors)
    for i in order[:need]:
        units[i] += 1
    return [shown(u * unit, decimals) for u in units]


def shown_series(s: pd.Series | None, decimals: int = 1) -> pd.Series | None:
    """A series rounded value by value as ``shown`` rounds it (INE's published figures)."""
    return s.map(lambda v: shown(v, decimals)) if s is not None else None


@dataclass(frozen=True)
class Lang:
    code: str
    months: tuple[str, ...]
    days: tuple[str, ...]
    decimal: str
    group: str


ES = Lang("es", ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sept", "oct", "nov", "dic"),
          ("lun", "mar", "mié", "jue", "vie", "sáb", "dom"), ",", ".")
EN = Lang("en", tuple(metrics.MONTHS), ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"), ".", ",")
QUARTERS_ES = {1: "1er", 2: "2º", 3: "3er", 4: "4º"}
MONTHS_FULL = {
    "es": ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre",
           "diciembre"),
    "en": ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
           "December"),
}
DAYS_FULL = {
    "es": ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"),
    "en": ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"),
}


class F:
    """Formats numbers, dates and phrases in one language."""

    def __init__(self, lang: Lang, today=None):
        self.lang = lang
        self.es = lang.code == "es"
        self.today = today  # dates in this year drop the year where space is short

    def t(self, es: str, en: str) -> str:
        return es if self.es else en

    # numbers
    def num(self, value, decimals: int = 1, signed: bool = False) -> str:
        if not _ok(value):
            return DASH
        text = f"{abs(value):,.{decimals}f}"
        if self.es:
            text = text.translate(str.maketrans({",": ".", ".": ","}))
        if text.strip("0.,") == "":
            return text  # zero: no sign
        if value < 0:
            return MINUS + text
        return ("+" if signed else "") + text

    def pct(self, value, decimals: int = 1, signed: bool = False) -> str:
        return DASH if not _ok(value) else self.num(value, decimals, signed) + "%"

    def pp(self, value, decimals: int = 1) -> str:
        if not _ok(value):
            return DASH
        text = self.num(value, decimals, signed=True)
        return self.t("sin cambio", "unchanged") if text.strip("+0.,") == "" else text + " pp"

    def pp_between(self, now, before, decimals: int = 1) -> str:
        """The change from ``before`` to ``now`` in percentage points, as the difference of the two figures as printed
        (INE's rule for its rates, see ``shown``)."""
        return self.pp(shown(now, decimals) - shown(before, decimals), decimals)

    def bp(self, value) -> str:
        if not _ok(value):
            return DASH
        text = self.num(value, 0, signed=True)
        return self.t("sin cambio", "unchanged") if text.strip("+0.,") == "" else text + self.t(" pb", " bp")

    def updown(self, value, decimals: int = 1) -> str:
        """'up 1.5 points' / 'un alza de 1,5 puntos', or 'unchanged'."""
        if not _ok(value):
            return DASH
        text = self.num(abs(value), decimals)
        if text.strip("0.,") == "":
            return self.t("sin cambio", "unchanged")
        if self.es:
            return f"{'un alza' if value > 0 else 'una baja'} de {text} puntos"
        return f"{'up' if value > 0 else 'down'} {text} points"

    def moved(self, value, es: tuple[str, str, str], en: tuple[str, str, str], decimals: int = 1) -> str:
        """'subió 0,6%' / 'rose 0.6%', with the verbs given for up, down and unchanged, so the verb follows the sign
        of the figure as printed."""
        if not _ok(value):
            return DASH
        if self.num(abs(value), decimals).strip("0.,") == "":
            return self.t(es[2], en[2])
        words = es if self.es else en
        return f"{words[0] if value > 0 else words[1]} {self.pct(abs(value), decimals)}"

    def updown_between(self, now, before, decimals: int = 1) -> str:
        """``updown`` of the difference of the two figures as printed (see ``shown``)."""
        return self.updown(shown(now, decimals) - shown(before, decimals), decimals)

    def net_easier(self, value) -> str:
        """A lending survey's net percentage in the Banco Central's convention, positive when more banks eased than
        tightened: '7% neto más flexibles' / '7% net easier', '9% neto más restrictivos' / '9% net tighter'. Mercados,
        the risk monitor and the financial conditions index print it alike."""
        if not _ok(value):
            return DASH
        size = self.num(abs(value), 0)
        if size.strip("0.,") == "":
            return self.t("sin cambio neto", "no net change")
        if value > 0:
            return self.t(f"{size}% neto más flexibles", f"{size}% net easier")
        return self.t(f"{size}% neto más restrictivos", f"{size}% net tighter")

    def higher_lower(self, value, decimals: int = 1) -> str:
        """'1.0% lower than' / '1,0% menor que'."""
        if not _ok(value):
            return DASH
        size = self.pct(abs(value), decimals)
        if self.es:
            return f"{size} {'mayor' if value >= 0 else 'menor'} que"
        return f"{size} {'higher' if value >= 0 else 'lower'} than"

    # dates
    def period(self, when, frequency: str) -> str:
        if when is None:
            return DASH
        month = self.lang.months[when.month - 1]
        if frequency == "QUARTERLY":
            q = (when.month - 1) // 3 + 1
            return f"{QUARTERS_ES[q]} trim. {when.year}" if self.es else f"Q{q} {when.year}"
        if frequency == "MONTHLY":
            return f"{month} {when.year}"
        if frequency == "ANNUAL":
            return str(when.year)
        return f"{when.day} {month} {when.year}" if self.es else f"{month} {when.day}, {when.year}"

    def day(self, when) -> str:
        return self.period(when, "DAILY")

    def ahead(self, when) -> bool:
        """Whether ``when`` is after today in Santiago: the Banco Central publishes the observed dollar, the TCM and the
        policy rate in the afternoon for the next banking day, so its database already holds a value dated tomorrow (or
        Monday, on a weekend)."""
        return when is not None and self.today is not None and pd.Timestamp(when).date() > self.today

    def applies(self, when) -> str:
        """A daily value's date: 'para el 28 dic 2026' ('for Dec 28, 2026') when it applies to a day after today, as
        Chilean papers give tomorrow's observed dollar, else the day itself."""
        if when is None:
            return DASH
        return self.t(f"para el {self.day(when)}", f"for {self.day(when)}") if self.ahead(when) else self.day(when)

    def month_name(self, when) -> str:
        """The month's full name: 'octubre', 'October'."""
        return MONTHS_FULL[self.lang.code][when.month - 1]

    def long_day(self, when, weekday: bool = True, year: bool = True) -> str:
        """'miércoles 23 de diciembre de 2026' / 'Wednesday, December 23, 2026' (a dateline)."""
        if when is None:
            return DASH
        when = pd.Timestamp(when)
        name, month = DAYS_FULL[self.lang.code][when.weekday()], self.month_name(when)
        if self.es:
            text = f"{when.day} de {month}" + (f" de {when.year}" if year else "")
            return f"{name} {text}" if weekday else text
        text = f"{month} {when.day}" + (f", {when.year}" if year else "")
        return f"{name}, {text}" if weekday else text

    def short_day(self, when) -> str:
        """'7 dic' ('Dec 7') in the current year, '7 dic 2025' otherwise."""
        if when is None:
            return DASH
        when = pd.Timestamp(when)
        month = self.lang.months[when.month - 1]
        if self.today is not None and when.year == self.today.year:
            return f"{when.day} {month}" if self.es else f"{month} {when.day}"
        return self.day(when)

    def short_period(self, when, frequency: str) -> str:
        """Comparison period: 'Oct', 'Q2' ('oct', '2º trim.')."""
        if when is None:
            return DASH
        full = self.period(when, frequency)
        return full.rsplit(" ", 1)[0] if frequency in ("MONTHLY", "QUARTERLY") else full

    def rolling_quarter(self, when) -> str:
        """ENE rates are three-month averages dated by their last month: 2026-10 is Aug-Oct 2026."""
        if when is None:
            return DASH
        start = when - pd.DateOffset(months=2)
        a, b = self.lang.months[start.month - 1], self.lang.months[when.month - 1]
        if start.year == when.year:
            return f"{a}–{b} {when.year}"
        return f"{a} {start.year}–{b} {when.year}"

    def since(self, label: str) -> str:
        """'from Oct' / 'vs. oct'."""
        return f"vs. {label}" if self.es else f"from {label}"


def last(series: pd.Series | None):
    if series is None:
        return None, float("nan")
    clean = series.dropna()
    if clean.empty:
        return None, float("nan")
    return clean.index[-1], float(clean.iloc[-1])
