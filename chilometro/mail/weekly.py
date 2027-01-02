"""The weekly email, "Datos de la semana", sent on Saturday mornings.

It holds the week's releases that update the site (from the release calendar, Saturday to Friday), each with its
figure, the figure before (the previous period's observation of the same series as the data show it today, with that
period named) and the Banco Central's survey median where a survey asks about it; up to two of the site's charts,
picked by how much the week's figures surprised (against the survey, or against the series' own history of changes);
the week in markets for Chile and the world, each row with its change over the calendar week and over the year; one
or two studies on Chile (chilometro.mail.research, approved by hand); and next week's releases.

Every number is computed here from the site's data and formatted through F, so the Spanish and English emails carry
the same figures. The text describes what the numbers did and never forecasts the Banco Central's decisions
(CLAUDE.md rule 13). Release names from the calendars stay in Spanish (rule 11).
"""

from __future__ import annotations

import html as htmlmod
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from chilometro import metrics
from chilometro.calendar import _fold
from chilometro.dollar import market_days
from chilometro.mail import press as reports
from chilometro.mail import research as studies
from chilometro.mail.fresh import last_trading_day, place, previous_trading_day
from chilometro.releases import updates_site
from chilometro.site.brand import NAME as SITE_NAME
from chilometro.site.brand import SUBTITLE
from chilometro.site.data import Data
from chilometro.site.fmt import DASH, DAYS_FULL, EN, ES, SITE, F, _ok

WEB = SITE + "correo/semana/"  # web copies: <WEB><date>/ (Spanish) and <WEB><date>/en/
SUBSCRIBE = SITE + "correo/"  # the sign-up page (chilometro/site/mailpages.py)
NAME = ("Datos de la semana", "This week's data")
MAX_PICKS = 2
CALM = ("2020-03-01", "2021-12-31")  # left out when measuring how unusual a change is

# Placeholders the sending step fills for each reader (chilometro.mail.render keeps them as they are).
UNSUBSCRIBE_LIST = "{{unsubscribe_list_url}}"
UNSUBSCRIBE_ALL = "{{unsubscribe_all_url}}"
MANAGE = "{{manage_url}}"

GREEN, RED = "up", "down"


# ---------------------------------------------------------------- the email's parts


@dataclass
class Release:
    title: str  # "Precios de productor (IPP de industrias), noviembre"
    meta: str  # "INE, jueves 24 dic, 9:00"
    value: list[str]  # the figure: a headline line and detail lines
    before: list[str]  # the same lines for the previous observation
    survey: str  # the survey median, or a dash
    url: str  # the figure's chart on the site
    has_survey: bool = False
    score: float = 0.0  # how unusual the figure was (surprise or change in standard deviations)
    order: int = 0  # importance: the order of SPECS
    main: bool = True  # whether its chart can be one of the week's picks (Spec.main and Spec.picture)
    chart: str = ""
    page: str = ""
    reading: str = ""  # a sentence on the figure for the chart picks
    short: str = ""  # the short name for the subject line
    before_period: str = ""  # the period the figure before is for: "octubre", "1 al 7 dic", "desde el 17 jun"


@dataclass
class Change:
    text: str
    tone: str = ""  # GREEN, RED or "" (unchanged)


@dataclass
class MarketRow:
    label: str
    dated: str  # "(23 dic)" when the last value is older than the table's last market day
    value: str
    week: Change
    year: Change
    url: str
    day: Change | None = None  # the change over one day: the evening close's first column (chilometro.mail.close)
    key: str = ""  # the Market's key


@dataclass
class MarketGroup:
    title: str
    rows: list[MarketRow]


@dataclass
class Coming:
    day: str
    time: str
    title: str
    source: str
    before: str
    survey: str
    url: str


@dataclass
class Pick:
    cid: str  # the chart's id on the site, without the language prefix: "chart-ppi"
    page: str
    title: str
    reading: str
    alt: str
    url: str
    image: str = ""  # the PNG's address, filled when the images are drawn
    kicker: str = ""  # "Con datos de esta semana: ..." over a chart with this week's news, else nothing
    what: str = ""  # the note under the chart: what is plotted (chilometro.mail.explain)
    points: list[str] = field(default_factory=list)  # the panel's reading as bullets
    methods: str = ""  # the Métodos topic that explains a chart the site computes, linked at the note's end
    years: int = 0  # the image shows only the chart's last years (0: the chart's own opening view)


@dataclass
class Weekly:
    lang: str
    issue: str  # the Saturday it goes out, ISO
    subject: str
    preheader: str
    kicker: str
    dateline: str
    lede: list[str]
    releases: list[Release]
    also: str
    releases_note: str
    picks: list[Pick]
    chile: list[MarketGroup]
    world: list[MarketGroup]
    markets_note: str
    coming: list[Coming]
    coming_note: str
    web_url: str
    site_url: str
    labels: dict[str, str] = field(default_factory=dict)
    footer: list[str] = field(default_factory=list)
    research: list[studies.Research] = field(default_factory=list)
    research_note: str = ""
    left_out: list[str] = field(default_factory=list)  # market rows with no value for their market's last trading day
    press: dict[str, str] = field(default_factory=dict)  # market key -> outlet, for the rows a report closed
    warnings: list[str] = field(default_factory=list)  # reports' closes left out, and why

    @property
    def any_survey(self) -> bool:
        """Whether any of the week's releases has a survey median: the email shows the survey column only then."""
        return any(r.has_survey for r in self.releases)

    def strings(self) -> list[str]:
        """Every text the email can show that the code wrote from the data, for the guard's number check. The
        research picks give their kicker and their declared figures, not their headlines and summaries, whose numbers
        must be declared (chilometro.mail.research)."""
        out = [self.subject, self.preheader, self.kicker, self.dateline, self.also, self.releases_note,
               self.markets_note, self.coming_note, self.research_note, *self.lede, *self.labels.values(),
               *self.footer]
        for r in self.releases:
            out += [r.title, r.meta, r.survey, r.reading, r.before_period, *r.value, *r.before]
        for p in self.picks:
            out += [p.title, p.reading, p.alt, p.kicker, p.what, *p.points]
        for g in self.chile + self.world:
            out.append(g.title)
            for row in g.rows:
                out += [row.label, row.dated, row.value, row.week.text, row.year.text]
        for c in self.coming:
            out += [c.day, c.time, c.title, c.source, c.before, c.survey]
        for p in self.research:
            out += p.strings()
        return [s for s in out if s]


# ---------------------------------------------------------------- small helpers


def _s(series: pd.Series | None) -> pd.Series | None:
    if series is None:
        return None
    clean = series.dropna().sort_index()
    return clean if not clean.empty else None


def _at(series: pd.Series | None, when) -> float:
    if series is None or when is None:
        return float("nan")
    value = series.get(pd.Timestamp(when), float("nan"))
    return float(value) if _ok(value) else float("nan")


def _on_or_before(series: pd.Series | None, when) -> tuple[pd.Timestamp | None, float]:
    if series is None:
        return None, float("nan")
    earlier = series[series.index <= pd.Timestamp(when)]
    return (earlier.index[-1], float(earlier.iloc[-1])) if not earlier.empty else (None, float("nan"))


def _previous(series: pd.Series | None, when) -> pd.Timestamp | None:
    if series is None or when is None:
        return None
    earlier = series.index[series.index < pd.Timestamp(when)]
    return earlier[-1] if len(earlier) else None


def _yoy(d: Data, key: str) -> pd.Series | None:
    s = _s(d(key))
    return _s(metrics.yoy(s, d.freq(key) or "MONTHLY")) if s is not None else None


def _change(d: Data, key: str) -> pd.Series | None:
    s = _s(d(key))
    return _s(metrics.pct_change(s, 1)) if s is not None else None


def calm(series: pd.Series | None) -> pd.Series | None:
    """The series without the pandemic months, whose swings would make every later change look small."""
    if series is None:
        return None
    return series[(series.index < CALM[0]) | (series.index > CALM[1])]


def change_score(measure: pd.Series | None, when) -> float:
    """How large the change to ``when`` was against the series' changes since 2010, in standard deviations."""
    if measure is None or when not in measure.index:
        return 0.0
    moves = calm(measure.diff().dropna())
    moves = moves[moves.index >= "2010-01-01"] if moves is not None else None
    if moves is None or len(moves) < 12 or not moves.std():
        return 0.0
    return abs(float(measure.diff().get(when, 0.0))) / float(moves.std())


def surprise_score(table: pd.DataFrame | None, when) -> float | None:
    """The surprise for ``when`` (actual minus survey) against the series' surprises, in standard deviations."""
    if table is None or table.empty:
        return None
    month = pd.Timestamp(when).to_period("M").to_timestamp()
    if month not in table.index:
        return None
    history = calm(table["surprise"])
    if history is None or len(history) < 12 or not history.std():
        return None
    return abs(float(table.loc[month, "surprise"])) / float(history.std())


def weekday_day(f: F, when) -> str:
    """'jueves 24 dic' / 'Thursday, Dec 24'."""
    when = pd.Timestamp(when)
    name, month = DAYS_FULL[f.lang.code][when.weekday()], f.lang.months[when.month - 1]
    return f"{name} {when.day} {month}" if f.es else f"{name}, {month} {when.day}"


def short(f: F, when) -> str:
    """'24 dic' / 'Dec 24'."""
    when = pd.Timestamp(when)
    month = f.lang.months[when.month - 1]
    return f"{when.day} {month}" if f.es else f"{month} {when.day}"


def clock(text: str) -> str:
    """'08:30' as '8:30'."""
    text = str(text or "").strip()
    return text[1:] if len(text) == 5 and text.startswith("0") else text


def chart_url(f: F, page: str, cid: str) -> str:
    """The chart on the site, in the email's language (CLAUDE.md: English links carry ?lang=en)."""
    base = SITE + (f"{page}/" if page else "")
    if not cid:
        return base + ("?lang=en" if not f.es else "")
    return base + ("?lang=en" if not f.es else "") + f"#{f.lang.code}-{cid}"


QUARTER = {"es": ("primer", "segundo", "tercer", "cuarto"), "en": ("first", "second", "third", "fourth")}


def quarter_words(f: F, when) -> str:
    return f.t(f"{QUARTER['es'][(when.month - 1) // 3]} trimestre", f"{QUARTER['en'][(when.month - 1) // 3]} quarter")


def month_words(f: F, when) -> str:
    return f.month_name(when)


def moving_quarter(f: F, when) -> str:
    """The ENE's moving quarter: 'septiembre a noviembre' / 'September to November'."""
    start = when - pd.DateOffset(months=2)
    return f.t(f"{f.month_name(start)} a {f.month_name(when)}", f"{f.month_name(start)} to {f.month_name(when)}")


# ---------------------------------------------------------------- the releases


@dataclass
class Spec:
    """A release the site follows: which calendar entries it matches, the series it brings and how to show it."""

    pattern: str  # folded calendar name, as in chilometro.releases
    key: str  # the series whose release date chilometro.releases knows
    name: tuple[str, str]
    short: tuple[str, str]
    measure: Callable[[Data], pd.Series | None]  # the headline measure over time
    lines: Callable[[Data, F, pd.Timestamp], list[str]]  # the figure for one observation
    period: Callable[[F, pd.Timestamp], str] = month_words
    page: str = ""
    chart: str = ""
    survey: Callable[[Data, F, pd.Timestamp], str] | None = None
    surprises: Callable[[Data], pd.DataFrame | None] | None = None
    main: bool = True  # a main release, whose chart can be one of the week's picks (not the weekly or experimental ones)
    picture: bool = True  # the linked chart shows the figure itself (the regional chart shows four-quarter growth)


def _pct_line(f: F, value: float, es: str, en: str, decimals: int = 1) -> str:
    return f"{f.pct(value, decimals, signed=True)} {f.t(es, en)}" if _ok(value) else ""


def _imacec_lines(d: Data, f: F, when) -> list[str]:
    total, nm = _yoy(d, "imacec"), _yoy(d, "imacec_nonmining")
    return [_pct_line(f, _at(total, when), "a/a", "y/y"),
            f.t(f"no minero {f.pct(_at(nm, when), 1, signed=True)}", f"non-mining {f.pct(_at(nm, when), 1, signed=True)}")
            if _ok(_at(nm, when)) else ""]


def _imacec_survey(d: Data, f: F, when) -> str:
    eee, nm = _s(d("eee_imacec")), _s(d("eee_imacec_nonmining"))
    survey = pd.Timestamp(when) + pd.DateOffset(months=1)  # the EEE of month m asks about m-1
    value, other = _at(eee, survey), _at(nm, survey)
    if not _ok(value):
        return ""
    extra = f.t(f", no minero {f.pct(other, 1, signed=True)}", f", non-mining {f.pct(other, 1, signed=True)}") \
        if _ok(other) else ""
    return f.t(f"EEE de {f.month_name(survey)}: {f.pct(value, 1, signed=True)}{extra}",
               f"{f.month_name(survey)} EEE: {f.pct(value, 1, signed=True)}{extra}")


def _imacec_table(d: Data):
    from chilometro.site.home import imacec_surprise_table

    return imacec_surprise_table(d)


def _cpi_lines(d: Data, f: F, when) -> list[str]:
    mom, yoy = _s(d("cpi_var")), _s(d("cpi_yoy"))
    return [_pct_line(f, _at(mom, when), "en el mes", "in the month"),
            _pct_line(f, _at(yoy, when), "en 12 meses", "over 12 months")]


def _cpi_survey(d: Data, f: F, when) -> str:
    eof = _s(d("eof_cpi"))
    if eof is None:
        return ""
    month = pd.Timestamp(when).to_period("M")
    rounds = eof[eof.index.to_period("M") == month]
    if rounds.empty:
        return ""
    day = rounds.index[-1]
    return f.t(f"EOF del {short(f, day)}: {f.pct(float(rounds.iloc[-1]), 1, signed=True)} en el mes",
               f"{short(f, day)} EOF: {f.pct(float(rounds.iloc[-1]), 1, signed=True)} in the month")


def _cpi_table(d: Data):
    from chilometro.site.home import cpi_surprise_table

    return cpi_surprise_table(d)


def _jobs_lines(d: Data, f: F, when) -> list[str]:
    rate = _s(d("unemployment_nsa"))
    value = _at(rate, when)
    year = _at(rate, pd.Timestamp(when) - pd.DateOffset(months=12))
    lines = [f.t(f"desocupación {f.pct(value)}", f"unemployment {f.pct(value)}") if _ok(value) else ""]
    if _ok(year):
        lines.append(f.t(f"{f.pp_between(value, year)} en un año", f"{f.pp_between(value, year)} in a year"))
    return lines


def _gdp_lines(d: Data, f: F, when) -> list[str]:
    yoy, sa = _yoy(d, "gdp_q"), _change(d, "gdp_sa")
    lines = [_pct_line(f, _at(yoy, when), "a/a", "y/y")]
    if _ok(_at(sa, when)):
        lines.append(f.t(f"desest. {f.pct(_at(sa, when), 1, signed=True)} t/t",
                         f"s.a. {f.pct(_at(sa, when), 1, signed=True)} q/q"))
    return lines


def _growth_lines(key: str, extra: list[tuple[str, str, str]] | None = None, month_key: str | None = None):
    """The 12-month change of ``key`` with detail lines: other series' 12-month changes ("minería", "mining") and the
    monthly change of ``month_key``."""

    def lines(d: Data, f: F, when) -> list[str]:
        out = [_pct_line(f, _at(_yoy(d, key), when), "a/a", "y/y")]
        if month_key:
            out.append(_pct_line(f, _at(_change(d, month_key), when), "en el mes", "in the month"))
        for other, es, en in extra or []:
            value = _at(_yoy(d, other), when)
            if _ok(value):
                out.append(f"{f.t(es, en)} {f.pct(value, 1, signed=True)}")
        return out

    return lines


def _money(f: F, value: float) -> str:
    return f.t(f"US${f.num(value, 0)} mill.", f"US${f.num(value, 0)} mn") if _ok(value) else ""


def _weekly_exports_lines(d: Data, f: F, when) -> list[str]:
    total, copper = _s(d("exports_weekly")), _s(d("exports_copper_weekly"))
    lines = [_money(f, _at(total, when))]
    if _ok(_at(copper, when)):
        lines.append(f.t(f"cobre {_money(f, _at(copper, when))}", f"copper {_money(f, _at(copper, when))}"))
    return lines


def _monthly_exports_lines(d: Data, f: F, when) -> list[str]:
    from chilometro.site.trade import monthly

    total, copper = monthly(d, "exports_total"), monthly(d, "exports_copper")
    month = pd.Timestamp(when).to_period("M").to_timestamp()
    lines = [_money(f, _at(total, month))]
    year = _at(total, month - pd.DateOffset(months=12))
    if _ok(year) and year > 0:
        lines.append(_pct_line(f, (_at(total, month) / year - 1) * 100, "a/a", "y/y"))
    if _ok(_at(copper, month)):
        lines.append(f.t(f"cobre {_money(f, _at(copper, month))}", f"copper {_money(f, _at(copper, month))}"))
    return lines


def _retail_measure(d: Data) -> pd.Series | None:
    """The 28-day change at each month's last day: each monthly release of the index ends on one."""
    from chilometro.site.home import retail_yoy

    daily = _s(retail_yoy(d))
    if daily is None:
        return None
    ends = daily.groupby(daily.index.to_period("M")).tail(1)
    return _s(ends[ends.index == ends.index.to_period("M").to_timestamp("M")])


def _retail_lines(d: Data, f: F, when) -> list[str]:
    return [_pct_line(f, _at(_retail_measure(d), when), "a/a", "y/y"), f.t("pesos corrientes", "current pesos")]


def _eee_lines(d: Data, f: F, when) -> list[str]:
    infl, tpm = _s(d("eee_infl_11m")), _s(d("eee_tpm_11m"))
    lines = [f.t(f"inflación en 11 meses {f.pct(_at(infl, when))}", f"inflation in 11 months {f.pct(_at(infl, when))}")
             if _ok(_at(infl, when)) else ""]
    if _ok(_at(tpm, when)):
        lines.append(f.t(f"TPM en 11 meses {f.pct(_at(tpm, when), 2)}", f"TPM in 11 months {f.pct(_at(tpm, when), 2)}"))
    return lines


def _eof_lines(d: Data, f: F, when) -> list[str]:
    cpi, tpm = _s(d("eof_cpi")), _s(d("eof_tpm"))
    lines = [f.t(f"IPC de {f.month_name(when)} {f.pct(_at(cpi, when), 1, signed=True)}",
                 f"{f.month_name(when)} CPI {f.pct(_at(cpi, when), 1, signed=True)}") if _ok(_at(cpi, when)) else ""]
    if _ok(_at(tpm, when)):
        lines.append(f.t(f"TPM en la próxima reunión {f.pct(_at(tpm, when), 2)}",
                         f"TPM at the next meeting {f.pct(_at(tpm, when), 2)}"))
    return lines


def _permits_lines(d: Data, f: F, when) -> list[str]:
    s = _s(d("permits_dwellings"))
    value = _at(s, when)
    lines = [f.t(f"{f.num(value, 0)} viviendas", f"{f.num(value, 0)} dwellings") if _ok(value) else ""]
    year = _at(s, pd.Timestamp(when) - pd.DateOffset(months=12))
    if _ok(year) and year > 0:
        lines.append(_pct_line(f, (value / year - 1) * 100, "a/a", "y/y"))
    return lines


def _tpm_measure(d: Data) -> pd.Series | None:
    tpm = _s(d("tpm"))
    if tpm is None:
        return None
    steps = tpm[tpm.diff().fillna(0) != 0]
    return steps if not steps.empty else None


def _rpm_lines(d: Data, f: F, when) -> list[str]:
    tpm = _s(d("tpm"))
    level = _at(tpm, when)
    before = _on_or_before(tpm, pd.Timestamp(when) - pd.Timedelta(days=1))[1]
    lines = [f"TPM {f.pct(level, 2)}" if _ok(level) else ""]
    if _ok(before):
        lines.append(f.bp((level - before) * 100))
    return lines


def _ipv_lines(d: Data, f: F, when) -> list[str]:
    return [_pct_line(f, _at(_yoy(d, "ipv"), when), "a/a", "y/y")]


def _regional_measure(d: Data) -> pd.Series | None:
    s = _s(d("gdp_regionalized"))
    return _yoy_quarterly(s)


def _yoy_quarterly(s: pd.Series | None) -> pd.Series | None:
    return _s(metrics.yoy(s, "QUARTERLY")) if s is not None else None


def _regional_lines(d: Data, f: F, when) -> list[str]:
    """The two regions that fell most and the one that grew most, in the quarter against a year earlier."""
    from chilometro.site.tracker_panels import GDP_REGIONS

    names = dict(GDP_REGIONS)
    rows = {}
    for code, _ in GDP_REGIONS:
        yoy = _yoy_quarterly(_s(d(f"gdp_r{code}")))
        if _ok(_at(yoy, when)):
            rows[code] = _at(yoy, when)
    if len(rows) < 12:
        return []
    ranked = sorted(rows.items(), key=lambda item: item[1])
    picked = [ranked[0], ranked[1], ranked[-1]]
    return [f"{names[code]} {f.pct(value, 1, signed=True)}" for code, value in picked]


def _regional_before(d: Data, f: F, when, now) -> list[str]:
    """The same regions as the latest quarter's lines, one quarter earlier (the email's "Antes")."""
    from chilometro.site.tracker_panels import GDP_REGIONS

    names = {v: k for k, v in GDP_REGIONS}
    out = []
    for line in _regional_lines(d, f, now):
        region = line.rsplit(" ", 1)[0]
        code = names.get(region)
        yoy = _yoy_quarterly(_s(d(f"gdp_r{code}"))) if code else None
        out.append(f"{region} {f.pct(_at(yoy, when), 1, signed=True)}" if _ok(_at(yoy, when)) else DASH)
    return out


def _invoices_lines(d: Data, f: F, when) -> list[str]:
    return [_pct_line(f, _at(_yoy(d, "invoices_total"), when), "a/a", "y/y"), f.t("pesos corrientes", "current pesos")]


def _wages_lines(d: Data, f: F, when) -> list[str]:
    nominal = _yoy(d, "wages_ir")
    lines = [_pct_line(f, _at(nominal, when), "a/a nominal", "y/y nominal")]
    cpi = _s(d("cpi_index"))
    wages = _s(d("wages_ir"))
    if cpi is not None and wages is not None:
        real = _s(metrics.yoy((wages / cpi.reindex(wages.index)).dropna(), "MONTHLY"))
        if _ok(_at(real, when)):
            lines.append(_pct_line(f, _at(real, when), "real", "real"))
    return lines


def _ppi_lines(d: Data, f: F, when) -> list[str]:
    return _growth_lines("ppi_total", month_key="ppi_total")(d, f, when)


SPECS: list[Spec] = [
    Spec("reunion de politica monetaria", "tpm", ("Reunión de Política Monetaria", "Monetary Policy Meeting"),
         ("la RPM", "the RPM"), _tpm_measure, _rpm_lines, period=lambda f, w: short(f, w), page="mercados",
         chart="chart-tpm-history"),
    Spec("precios al consumidor", "cpi_var", ("IPC", "CPI"), ("IPC", "CPI"), lambda d: _s(d("cpi_var")), _cpi_lines,
         page="inflacion", chart="chart-cpi-contributions", survey=_cpi_survey, surprises=_cpi_table),
    Spec("imacec", "imacec", ("Imacec", "IMACEC"), ("Imacec", "IMACEC"), lambda d: _yoy(d, "imacec"), _imacec_lines,
         page="actividad", chart="chart-imacec-changes", survey=_imacec_survey, surprises=_imacec_table),
    Spec("cuentas nacionales trimestrales", "gdp_q", ("PIB", "GDP"), ("PIB", "GDP"), lambda d: _yoy(d, "gdp_q"),
         _gdp_lines, period=quarter_words, page="actividad", chart="chart-gdp"),
    Spec("empleo nacional", "unemployment_nsa", ("Empleo Nacional", "Employment survey"), ("empleo", "jobs"),
         lambda d: _s(d("unemployment_nsa")), _jobs_lines, period=moving_quarter, page="empleo",
         chart="chart-unemployment-both"),
    Spec("comercio exterior -", "exports_total", ("Comercio exterior", "Foreign trade"), ("exportaciones", "exports"),
         lambda d: _yoy(d, "exports_total"), _monthly_exports_lines, page="comercio", chart="chart-exports-sector"),
    Spec("remuneraciones", "wages_ir", ("Remuneraciones", "Wages"), ("salarios", "wages"), lambda d: _yoy(d, "wages_ir"),
         _wages_lines, page="empleo", chart="chart-wages"),
    Spec("encuesta de expectativas economicas", "eee_infl_11m", ("Encuesta de Expectativas Económicas",
                                                                  "Economic Expectations Survey"),
         ("la EEE", "the EEE"), lambda d: _s(d("eee_infl_11m")), _eee_lines, page="inflacion", chart="chart-eee"),
    Spec("operadores financieros", "eof_cpi", ("Encuesta de Operadores Financieros", "Financial Traders' Survey"),
         ("la EOF", "the EOF"), lambda d: _s(d("eof_cpi")), _eof_lines, period=lambda f, w: short(f, w),
         page="mercados", chart="chart-policy-path"),
    Spec("precios de productor", "ppi_total", ("Precios de productor (IPP de industrias)", "Producer prices (industry PPI)"),
         ("precios de productor", "producer prices"), lambda d: _yoy(d, "ppi_total"), _ppi_lines, page="inflacion",
         chart="chart-ppi"),
    Spec("produccion industrial", "ine_industrial_production", ("Producción industrial (INE)", "Industrial production (INE)"),
         ("producción industrial", "industrial production"), lambda d: _yoy(d, "ine_industrial_production"),
         _growth_lines("ine_industrial_production", [("ine_mining_production", "minería", "mining"),
                                                     ("ine_manufacturing_production", "manufactura", "manufacturing")]),
         page="actividad", chart="chart-ine-production"),
    Spec("actividad del comercio", "ine_commerce_activity", ("Actividad del comercio (INE)", "Commerce activity (INE)"),
         ("comercio", "commerce"), lambda d: _yoy(d, "ine_commerce_activity"),
         _growth_lines("ine_commerce_activity", [("supermarket_sales_real", "supermercados", "supermarkets")]),
         page="actividad", chart="chart-ine-production"),
    Spec("pib regional trimestral", "gdp_r13", ("PIB regional real", "Real regional GDP"),
         ("PIB regional real", "real regional GDP"), _regional_measure, _regional_lines,
         period=lambda f, w: f.t(f"{quarter_words(f, w)}, frente a un año antes",
                                 f"{quarter_words(f, w)}, against a year earlier"),
         page="actividad", chart="chart-gdp-regions", picture=False),
    Spec("permisos de edificacion autorizada", "permits_dwellings", ("Permisos de edificación", "Building permits"),
         ("permisos de edificación", "building permits"), lambda d: _yoy(d, "permits_dwellings"), _permits_lines,
         page="actividad", chart="chart-permits-dwellings-change"),
    Spec("avisos laborales de internet", "iali", ("Avisos laborales en internet", "Internet job ads"),
         ("avisos laborales", "job ads"), lambda d: _yoy(d, "iali"), _growth_lines("iali"), page="empleo",
         chart="chart-jobads-yoy"),
    Spec("indice de precios de vivienda", "ipv", ("Precios de vivienda (IPV)", "House prices (IPV)"),
         ("precios de vivienda", "house prices"), lambda d: _yoy(d, "ipv"), _ipv_lines, period=quarter_words,
         page="actividad", chart="chart-ipv"),
    Spec("comercio exterior semanal", "exports_weekly", ("Exportaciones de bienes", "Goods exports"),
         ("exportaciones de la semana", "weekly exports"), lambda d: _s(d("exports_weekly")), _weekly_exports_lines,
         page="comercio", chart="chart-trade-weekly", main=False),
    Spec("ventas diarias del comercio minorista", "ivdcm", ("Ventas diarias del comercio minorista",
                                                             "Daily retail sales"),
         ("ventas del comercio", "retail sales"), _retail_measure, _retail_lines, page="actividad",
         chart="chart-retail", main=False),
    Spec("compraventas por actividad economica", "invoices_total", ("Compraventas con factura electrónica (CVAE)",
                                                                     "Sales with electronic invoices (CVAE)"),
         ("compraventas", "invoiced sales"), lambda d: _yoy(d, "invoices_total"), _invoices_lines, page="actividad",
         chart="chart-invoices", main=False),
]


def spec_for(release: str) -> Spec | None:
    name = _fold(release)
    return next((s for s in SPECS if s.pattern in name), None)


SOURCE_NAMES = {"BCCh": ("Banco Central", "Banco Central"), "INE": ("INE", "INE")}


def _source(f: F, source: str) -> str:
    es, en = SOURCE_NAMES.get(str(source), (str(source), str(source)))
    return f.t(es, en)


def _period_text(spec: Spec, f: F, when, d: Data) -> str:
    if spec.key == "exports_weekly":
        series = _s(d("exports_weekly"))
        start = _previous(series, when)
        first = (start + pd.Timedelta(days=1)) if start is not None else None
        if first is None:
            return short(f, when)
        if first.month == when.month:
            return f.t(f"{first.day} al {short(f, when)}", f"{f.lang.months[when.month - 1]} {first.day} to {when.day}")
        return f.t(f"{short(f, first)} al {short(f, when)}", f"{short(f, first)} to {short(f, when)}")
    if spec.key == "ivdcm":
        return f.t(f"28 días al {short(f, when)}", f"28 days to {short(f, when)}")
    return spec.period(f, when)


def _with_year(f: F, text: str, when, ref) -> str:
    """``text`` with ``when``'s year when it is not ``ref``'s: 'diciembre de 2025', '24 al 31 dic 2025',
    'December 2025', 'Dec 24 to 31, 2025', 'fourth quarter of 2025'."""
    when, ref = pd.Timestamp(when), pd.Timestamp(ref)
    if when.year == ref.year or str(when.year) in text or not text:
        return text
    last = text.split()[-1]
    if f.es:
        return f"{text} {when.year}" if last in f.lang.months else f"{text} de {when.year}"
    if last[-1:].isdigit():
        return f"{text}, {when.year}"
    return f"{text} of {when.year}" if last == "quarter" else f"{text} {when.year}"


def _before_period(spec: Spec, f: F, prev, now, d: Data) -> str:
    """The period of the figure before, which the email names under it: 'octubre', 'julio a septiembre',
    'segundo trimestre', '1 al 7 dic'."""
    text = quarter_words(f, prev) if spec.key == "gdp_r13" else _period_text(spec, f, prev, d)
    return _with_year(f, text, prev, now)


def _released(d: Data, spec: Spec, when) -> pd.Timestamp | None:
    day, _how = d.releases.lookup(spec.key, pd.Timestamp(when), d.freq(spec.key) or "MONTHLY")
    return pd.Timestamp(day) if day is not None else None


def _meta(f: F, entry) -> str:
    meta = f"{_source(f, entry['source'])}, {weekday_day(f, entry['when'])}"
    return meta + (f", {clock(entry['time'])}" if clock(entry.get("time", "")) else "")


def _rpm_row(d: Data, f: F, entry, spec: Spec) -> Release | None:
    """The policy rate the meeting set (in force from the next day) against the rate before and the median of the last
    financial traders' survey (EOF) taken in the three weeks before the meeting."""
    tpm = _s(d("tpm"))
    day = pd.Timestamp(entry["when"])
    if tpm is None:
        return None
    after = tpm[tpm.index > day]
    _, before = _on_or_before(tpm, day)
    if after.empty or not _ok(before):
        return None
    level = float(after.iloc[0])
    moved = (level - before) * 100
    upto = tpm[tpm.index <= day]
    since = upto[upto.diff().fillna(1) != 0].index[-1]  # the day the rate before took effect
    eof = _s(d("eof_tpm"))
    rounds = eof[(eof.index <= day) & (eof.index >= day - pd.Timedelta(days=21))] if eof is not None else None
    survey, score, has_survey = DASH, 0.0, False
    if rounds is not None and not rounds.empty:
        has_survey = True
        expected = float(rounds.iloc[-1])
        survey = f.t(f"EOF del {short(f, rounds.index[-1])}: {f.pct(expected, 2)}",
                     f"{short(f, rounds.index[-1])} EOF: {f.pct(expected, 2)}")
        score = abs(level - expected) / 0.25
    return Release(title=f"{f.t(*spec.name)}, {short(f, day)}", meta=_meta(f, entry),
                   value=[f"TPM {f.pct(level, 2)}", f.bp(moved)], before=[f"TPM {f.pct(before, 2)}"], survey=survey,
                   url=chart_url(f, spec.page, spec.chart), score=score, has_survey=has_survey,
                   order=SPECS.index(spec), chart=spec.chart, page=spec.page, short=f.t(*spec.short),
                   before_period=f.t(f"desde el {f.short_day(since)}", f"since {f.short_day(since)}"))


def release_rows(d: Data, f: F, start: pd.Timestamp, end: pd.Timestamp) -> tuple[list[Release], list[str]]:
    """The week's releases that update the site, as rows, and the names of those whose figures the data do not have
    yet (or that the email does not show)."""
    cal = d.calendar.copy()
    if cal.empty:
        return [], []
    cal["when"] = pd.to_datetime(cal["date"], errors="coerce")
    cal = cal[(cal["when"] >= start) & (cal["when"] <= end)].sort_values(["when", "time"])
    rows, missing, seen = [], [], set()
    for _, entry in cal.iterrows():
        if not updates_site(entry["release"]):
            continue
        spec = spec_for(entry["release"])
        if spec is None:
            missing.append(entry["release"])
            continue
        if spec.pattern in seen:
            continue
        if spec.key == "tpm":
            row = _rpm_row(d, f, entry, spec)
            if row is None:
                missing.append(entry["release"])
            else:
                seen.add(spec.pattern)
                rows.append(row)
            continue
        measure = spec.measure(d)
        if measure is None:
            continue
        when = measure.index[-1]
        day = _released(d, spec, when)
        if day is None or not (start <= day <= end):
            missing.append(entry["release"])  # the calendar lists it, the data do not have it yet
            continue
        seen.add(spec.pattern)
        prev = _previous(measure, when)
        lines = [x for x in spec.lines(d, f, when) if x]
        if spec.key == "gdp_r13":
            before = _regional_before(d, f, prev, when) if prev is not None else []
        else:
            before = [x for x in spec.lines(d, f, prev) if x and x not in lines] if prev is not None else []
        before_period = _before_period(spec, f, prev, when, d) if prev is not None and before else ""
        survey = spec.survey(d, f, when) if spec.survey else ""
        score = None
        if spec.surprises is not None:
            score = surprise_score(spec.surprises(d), when)
        if score is None:
            score = change_score(measure, when)
        meta = _meta(f, entry)
        rows.append(Release(
            title=f"{f.t(*spec.name)}, {_period_text(spec, f, when, d)}", meta=meta, value=lines, before=before,
            survey=survey or DASH, url=chart_url(f, spec.page, spec.chart), score=score, has_survey=bool(survey),
            order=SPECS.index(spec), main=spec.main and spec.picture, chart=spec.chart, page=spec.page,
            short=f.t(*spec.short), before_period=before_period))
    rows.sort(key=lambda r: r.order)
    return rows, missing


# ---------------------------------------------------------------- markets


@dataclass
class Market:
    key: str
    label: tuple[str, str]
    series: Callable[[Data], pd.Series | None]
    kind: str  # "pct", "bp" (rates in %), "bp_level" (spreads in bp) or "pts"
    decimals: int
    page: str
    chart: str
    prefix: str = ""
    suffix: str = ""
    inverted: bool = False  # rates, spreads and the VIX: a fall is green
    dated: bool = True  # a market close, held to its market's trading days (False: a rate in force, the TPM)
    calendar: str = "cl"  # the market's trading days (chilometro.mail.fresh): cl, london, nyse or us_bonds


def _shifted(key: str):
    """A Banco Central daily series moved back to its market day (it dates each value by the day it applies), from the
    whole series (Data.market): gold, which the site trims at today, keeps the value dated Monday, Friday's price."""
    return lambda d: _s(d.market(key))


def _euro(d: Data) -> pd.Series | None:
    parity = market_days(_s(d("fx_eur")))  # euros per dollar
    return (1 / parity) if parity is not None else None


def _embig_chile(d: Data) -> pd.Series | None:
    frame = d.embig()
    return _s(frame["chile"]) if frame is not None and "chile" in frame else None


def _licensed(name: str):
    def read(d: Data) -> pd.Series | None:
        from chilometro.globalmarkets import SOURCES

        return _s(d.licensed(SOURCES[name].key, SOURCES[name].name))

    return read


# Every row is a close of its market's last trading day on or before the email's day (chilometro.mail.fresh), from a
# source out by the time the email is built, or from a news report's close until the official one comes in
# (chilometro.mail.press): the IPSA, the S&P 500, the VIX and WTI. The 10-year rate is the swap, which the Banco Central
# posts the same evening, not the bond, whose yield comes a business day later. The EMBI, posted one or two business
# days later, is on the site and not in the emails.
CHILE = [
    (("Dólar, acciones y cobre", "Dollar, stocks and copper"), [
        Market("usd", ("Dólar observado", "Observed dollar"), _shifted("usd_observed"), "pct", 2, "mercados", "chart-usd",
               prefix="$"),
        Market("ipsa", ("IPSA", "IPSA"), lambda d: _s(d.ipsa_daily()), "pct", 2, "mercados", "chart-ipsa"),
        Market("copper", ("Cobre, US$ por libra", "Copper, US$ per pound"), lambda d: _s(d.copper()), "pct", 2,
               "mercados", "chart-copper", calendar="london"),
    ]),
    (("Tasas", "Rates"), [
        Market("tpm", ("Tasa de política monetaria", "Monetary policy rate"), lambda d: _s(d("tpm")), "bp", 2,
               "mercados", "chart-tpm-history", suffix="%", inverted=True, dated=False),
        Market("swap2", ("Swap a 2 años", "2-year swap"), lambda d: _s(d("spc_2y")), "bp", 2, "mercados",
               "chart-policy-path", suffix="%", inverted=True),
        Market("swap10", ("Swap a 10 años", "10-year swap"), lambda d: _s(d("spc_10y")), "bp", 2, "mercados",
               "chart-10y-parts", suffix="%", inverted=True),
    ]),
]

WORLD = [
    (("Acciones y volatilidad", "Stocks and volatility"), [
        Market("sp500", ("S&P 500", "S&P 500"), _licensed("sp500"), "pct", 2, "internacional", "chart-sp500",
               calendar="nyse"),
        Market("vix", ("Volatilidad, VIX", "Volatility, VIX"), _licensed("vix"), "pts", 1, "internacional", "chart-vix",
               inverted=True, calendar="nyse"),
    ]),
    (("Tasas de Estados Unidos", "US rates"), [
        Market("ust2", ("Tesoro a 2 años", "2-year Treasury"), lambda d: _s(d.us_yield("dgs2")), "bp", 2,
               "internacional", "chart-us-10y", suffix="%", inverted=True, calendar="us_bonds"),
        Market("ust10", ("Tesoro a 10 años", "10-year Treasury"), lambda d: _s(d.us_yield("dgs10")), "bp", 2,
               "internacional", "chart-us-10y", suffix="%", inverted=True, calendar="us_bonds"),
    ]),
    (("Monedas", "Currencies"), [
        Market("broad", ("Dólar global, índice de la Fed", "Broad dollar, Fed index"), lambda d: _s(d.broad_dollar()),
               "pct", 1, "internacional", "chart-usd-broad"),
        Market("eur", ("Euro, US$ por euro", "Euro, US$ per euro"), _euro, "pct", 4, "internacional",
               "chart-currencies"),
    ]),
    (("Materias primas", "Commodities"), [
        Market("gold", ("Oro, US$ por onza", "Gold, US$ per ounce"), _shifted("gold"), "pct", 0, "internacional",
               "chart-gold"),
        # The NYMEX settlement as a news report gave it, until the US EIA posts its Cushing spot price (oil_wti,
        # through the Banco Central), which it does once a week.
        Market("wti", ("Petróleo WTI, US$ por barril", "WTI oil, US$ per barrel"), lambda d: _s(d("oil_wti")), "pct", 2,
               "comercio", "chart-commodities", calendar="nyse"),
    ]),
]


def _value_text(f: F, m: Market, value: float) -> str:
    if m.kind == "bp_level":
        return f"{f.num(value, 0)} {f.t('pb', 'bp')}"
    return f"{m.prefix}{f.num(value, m.decimals)}{m.suffix}"


def _move(f: F, m: Market, now: float, then: float) -> Change:
    if not (_ok(now) and _ok(then)) or (m.kind == "pct" and not then):
        return Change(DASH)
    if m.kind == "pct":
        size = (now / then - 1) * 100
        text = f.pct(size, 1, signed=True)
        zero = f.num(abs(size), 1).strip("0.,") == ""
    elif m.kind in ("bp", "bp_level"):
        size = (now - then) * (100 if m.kind == "bp" else 1)
        text = f"{f.num(size, 0, signed=True)} {f.t('pb', 'bp')}"
        zero = f.num(abs(size), 0).strip("0.,") == ""
    else:
        size = now - then
        text = f"{f.num(size, 1, signed=True)} {f.t('pts', 'pts')}"
        zero = f.num(abs(size), 1).strip("0.,") == ""
    if zero:
        return Change(text, "")
    up = size > 0
    return Change(text, (RED if up else GREEN) if m.inverted else (GREEN if up else RED))


@dataclass
class Table:
    """An email's market tables: the groups of rows, the last market day among them, and what the note and the
    build's log say about the rows."""

    groups: list[MarketGroup]
    last_day: pd.Timestamp | None = None  # the last market day among the rows: the one the note names
    left_out: list[str] = field(default_factory=list)  # rows with no value for their market's last trading day
    closed: list[tuple[str, pd.Timestamp, str]] = field(default_factory=list)  # (label, day, calendar): shut since
    press: dict[str, str] = field(default_factory=dict)  # market key -> outlet of the rows a news report closed
    warnings: list[str] = field(default_factory=list)  # reports' closes left out, and why

    def keys(self) -> set[str]:
        """The keys of the markets the tables show."""
        return {r.key for g in self.groups for r in g.rows}


def row_series(d: Data, m: Market, day, today: dict | None = None, emails_dir=None
               ) -> tuple[pd.Series | None, reports.PressClose | None, str]:
    """A market's series for an email whose markets close on ``day``: the official one with the closes news reports
    gave on the days it lacks (those the emails kept before ``day``, checked, and ``today``'s report, the day's close,
    when it checks out), the report used on ``day`` if any, and why a report on ``day`` was left out."""
    official = m.series(d)
    if m.key not in reports.PRESS_KEYS:
        return official, None, ""
    before = reports.earlier(emails_dir, m.key, official, m.calendar, day)
    used, note = None, ""
    p = (today or {}).get(m.key)
    if p is not None:
        ok, note = reports.check(official, m.key, p, day, m.calendar, before)
        used = p if ok else None
    return reports.history(official, before, day, used), used, note


def _reported_before(p: reports.PressClose) -> float | None:
    """The close before the report's, as the change the report gave implies."""
    if p.points is not None:
        return p.value - p.points
    if p.change is not None and p.change > -100:
        return p.value / (1 + p.change / 100)
    return None


def _day_move(f: F, m: Market, s: pd.Series, when, value: float, used: reports.PressClose | None) -> Change:
    """The change over one day: against the market's previous trading day, else, for a report's close, the change the
    report gave, else against the last value before."""
    earlier = s[s.index < pd.Timestamp(when)]
    if earlier.empty:
        return Change(DASH)
    if used is not None and m.dated and earlier.index[-1] < previous_trading_day(m.calendar, when):
        before = _reported_before(used)
        if before is not None:
            return _move(f, m, value, before)
    return _move(f, m, value, float(earlier.iloc[-1]))


def market_table(d: Data, f: F, groups, day, year_ref, week_ref=None, today: dict | None = None, emails_dir=None,
                 one_day: bool = False) -> Table:
    """The market rows of an email whose markets close on ``day``. Each row is its series' last value on or before
    ``day``, which must be its market's last trading day on or before ``day`` (chilometro.mail.fresh): a row without
    it is left out and named in the note, never shown with an older value. A row a news report closed names the
    outlet in brackets (chilometro.mail.press), and one whose market shut before the table's last market day shows its
    own day there. Changes: against the value on or before ``week_ref`` (the weekly's Semana) or seven days before
    the row's own day (the close's 1 semana), against ``year_ref`` (En el año) and, with ``one_day``, over its
    market's last day (the close's 1 día). Rows whose series is missing are left out."""
    day = pd.Timestamp(day).normalize()
    table = Table([])
    computed = []
    for title, markets in groups:
        rows = []
        for m in markets:
            s, used, note = row_series(d, m, day, today, emails_dir)
            if note:
                table.warnings.append(note)
            when, value = _on_or_before(s, day)
            if when is None:
                continue
            if m.dated and when < last_trading_day(m.calendar, day):
                table.left_out.append(f.t(*m.label))
                continue
            rows.append((m, s, when, value, used if used is not None and when == day else None))
        computed.append((title, rows))
    days = [when for _, rows in computed for m, _, when, _, _ in rows if m.dated]
    table.last_day = max(days) if days else None
    for title, rows in computed:
        made = []
        for m, s, when, value, used in rows:
            dated = ""
            if used is not None:
                dated = f"({f.t('según', 'per')} {used.outlet})"
                table.press[m.key] = used.outlet
            elif m.dated and table.last_day is not None and when < table.last_day:
                dated = f"({short(f, when)})"
                table.closed.append((f.t(*m.label), when, m.calendar))
            _, week = _on_or_before(s, week_ref if week_ref is not None else when - pd.Timedelta(days=7))
            _, year = _on_or_before(s, year_ref)
            made.append(MarketRow(f.t(*m.label), dated, _value_text(f, m, value), _move(f, m, value, week),
                                  _move(f, m, value, year), chart_url(f, m.page, m.chart),
                                  day=_day_move(f, m, s, when, value, used) if one_day else None, key=m.key))
        if made:
            table.groups.append(MarketGroup(f.t(*title), made))
    return table


def _names(f: F, items: list[str]) -> str:
    items = list(dict.fromkeys(items))
    if len(items) < 2:
        return "".join(items)
    return ", ".join(items[:-1]) + f.t(" y ", " and ") + items[-1]


def rows_note(f: F, table: Table) -> str:
    """What the note says of the rows: the markets that did not trade on the table's last market day, whose rows
    carry their own day, and the rows left out for want of the day's value."""
    t = f.t
    parts = []
    if table.closed and table.last_day is not None:
        places = _names(f, [place(cal, f.lang.code) for _, _, cal in table.closed])
        day = f.long_day(table.last_day, year=False)
        several = len({cal for _, _, cal in table.closed}) > 1
        parts.append(t(f"{places} no {'operaron' if several else 'operó'} el {day}: "
                       f"{'esas filas llevan' if len(table.closed) > 1 else 'esa fila lleva'} entre paréntesis su "
                       f"último día.",
                       f"{places} did not trade on {day}: "
                       f"{'those rows carry their' if len(table.closed) > 1 else 'that row carries its'} last day in "
                       f"brackets."))
    if table.left_out and table.last_day is not None:
        names = _names(f, table.left_out)
        day = f.long_day(table.last_day, year=False)
        parts.append(t(f"Sin el dato del {day} al armar este correo, por eso no "
                       f"{'aparecen' if len(table.left_out) > 1 else 'aparece'}: {names}.",
                       f"No value for {day} when this email was built, so left out: {names}."))
    return " ".join(parts)


def markets_note(d: Data, f: F, last_day: pd.Timestamp | None, year_ref: pd.Timestamp, columns: str | None = None,
                 table: Table | None = None, compensation: bool = False) -> str:
    """The note under the market tables: what each row is and when it is from, then what the columns compare
    (``columns``, the weekly's Semana and En el año by default). ``table`` adds the markets shut on the last day, the
    rows left out (rows_note) and the rows a news report closed, and limits the sources named to the rows shown.
    ``compensation`` adds the swaps in UF."""
    t = f.t
    shown = table.keys() if table is not None else None
    press = table.press if table is not None else {}

    def has(*keys: str) -> bool:
        return shown is None or any(k in shown for k in keys)

    parts = [t("Cada fila abre su gráfico en Chilómetro.", "Each row opens its chart on Chilómetro.")]
    if last_day is not None:
        parts.append(t(f"Último dato al cierre del {f.long_day(last_day, year=False)}.",
                       f"Last value at the close on {f.long_day(last_day, year=False)}."))
    if table is not None:
        note = rows_note(f, table)
        if note:
            parts.append(note)
    if press:
        parts.append(t("Según un medio: el cierre del día que informó ese medio, hasta que llegue la cifra oficial.",
                       "Per an outlet: the day's close as that outlet reported it, until the official figure comes in."))
    observed = _s(d("usd_observed"))
    if has("usd", "eur") and observed is not None and last_day is not None:
        applies = observed.index[observed.index > last_day]
        if len(applies):
            day = applies[0]
            parts.append(t(f"Dólar observado y euro: los que el Banco Central calculó con los negocios de ese día, que "
                           f"rigen el {f.long_day(day, year=False)}.",
                           f"Observed dollar and euro: the rates the Banco Central computed from that day's trades, "
                           f"which apply on {f.long_day(day, year=False)}."))
    if has("ipsa") and "ipsa" not in press:
        if d.ipsa_source() == "cmf":
            parts.append(t("IPSA: estimación diaria a partir de un fondo indexado (CMF).",
                           "IPSA: daily estimate from an index fund (CMF)."))
        else:
            parts.append(t("IPSA: cierre oficial del boletín de la Bolsa de Santiago.",
                           "IPSA: official close in the Santiago exchange's bulletin."))
    if has("copper"):
        parts.append(t("Cobre: precio contado de la Bolsa de Metales de Londres, de La Rueda de Cochilco.",
                       "Copper: London Metal Exchange cash price, from Cochilco's La Rueda."))
    if compensation and has("spc_10y_uf", "comp10"):
        parts.append(t("Swaps: las tasas swap promedio cámara que el Banco Central publica el mismo día, en pesos y en "
                       "UF (real). La compensación inflacionaria es la diferencia entre ambas.",
                       "Swaps: the average interbank swap rates the Banco Central posts the same day, in pesos and in UF "
                       "(real). Inflation compensation is the difference between the two."))
    elif has("swap2", "swap10", "spc_360d", "spc_2y", "spc_10y"):
        parts.append(t("Swaps: las tasas swap promedio cámara que el Banco Central publica el mismo día.",
                       "Swaps: the average interbank swap rates the Banco Central posts the same day."))
    if has("ust2", "ust10"):
        parts.append(t("Tesoro: curva diaria del Tesoro de Estados Unidos.",
                       "Treasuries: the US Treasury's daily yield curve."))
    if has("broad"):
        parts.append(t("Dólar global: el índice amplio de la Reserva Federal, publicado los lunes, llevado día a día por "
                       "Chilómetro con sus ponderaciones y las paridades del Banco Central.",
                       "Broad dollar: the Federal Reserve's broad index, published on Mondays, carried day by day by "
                       "Chilómetro with its weights and the Banco Central's parities."))
    if has("gold"):
        parts.append(t("Oro: el Banco Central lo fecha el día hábil siguiente.",
                       "Gold: the Banco Central dates it the next business day."))
    if has("wti"):
        if "wti" in press:
            parts.append(t("Petróleo: el cierre del contrato WTI en Nueva York.",
                           "Oil: the WTI contract's settlement in New York."))
        else:
            parts.append(t("Petróleo: el precio spot en Cushing que la EIA de Estados Unidos publica una vez por semana.",
                           "Oil: the Cushing spot price the US EIA posts once a week."))
    parts.append(columns or t(
        f"Semana: frente al último dato de la semana anterior. En el año: frente al último dato de {year_ref.year}. "
        f"Colores en Semana: verde si suben precios, índices y monedas o bajan tasas, spreads y el VIX, rojo al revés.",
        f"Week: against the last value of the week before. Year: against the last value of {year_ref.year}. Colors in "
        f"Week: green when prices, indices and currencies rise or rates, spreads and the VIX fall, red the other way."))
    return " ".join(parts)


# ---------------------------------------------------------------- next week


def coming_rows(d: Data, f: F, start: pd.Timestamp, end: pd.Timestamp) -> list[Coming]:
    from chilometro.site.home import survey_expectation

    cal = d.calendar.copy()
    if cal.empty:
        return []
    cal["when"] = pd.to_datetime(cal["date"], errors="coerce")
    cal = cal[(cal["when"] >= start) & (cal["when"] <= end)].sort_values(["when", "time"])
    out = []
    for _, entry in cal.iterrows():
        if not updates_site(entry["release"]):
            continue
        spec = spec_for(entry["release"])
        before = ""
        url = SITE
        if spec is not None:
            measure = spec.measure(d)
            if measure is not None:
                when = measure.index[-1]
                lines = [x for x in spec.lines(d, f, when) if x]
                if lines:
                    label = _period_text(spec, f, when, d)
                    before = f.t(f"Antes: {', '.join(lines)} ({label}).", f"Before: {', '.join(lines)} ({label}).")
            url = chart_url(f, spec.page, spec.chart)
        out.append(Coming(weekday_day(f, entry["when"]), clock(entry.get("time", "")), entry["release"],
                          _source(f, entry["source"]), before, survey_expectation(d, entry["release"], f), url))
    return out


# ---------------------------------------------------------------- the picks


@dataclass(frozen=True)
class Figure:
    """A chart of the site the email can draw: its page and id, and its topic (two charts in one email never share
    one)."""

    page: str
    chart: str
    topic: str = ""
    years: int = 0  # when set, the image shows only the chart's last years (images.draw)


# Two charts an issue, among the site's charts that add something to the figure (a
# decomposition, a house measure, a comparison), never the plain line of a headline series, the composite indicators
# or the surprise charts. A chart whose data came out this week goes first, but only when the news was unusual
# (INTEREST): the release surprised its survey, or the figure moved more than usual. The rest of the issue takes the
# charts of general interest in turn, the one drawn longest ago first, so that nothing comes back every month.
INTEREST = 1.0  # standard deviations: a surprise or a change at least this unusual gets its chart first

# The charts for a release, by the series that dates it (SPECS' key): its topic and its charts, taken in turn.
RELEASE_FIGURES: dict[str, tuple[str, tuple[Figure, ...]]] = {
    "tpm": ("politica", (Figure("mercados", "chart-rules-expected"), Figure("internacional", "chart-peer-policy"))),
    "cpi_var": ("precios", (Figure("inflacion", "chart-cpi-contributions"), Figure("inflacion", "chart-underlying-median"),
                            Figure("inflacion", "chart-inflation-pace"), Figure("inflacion", "chart-sticky-flexible"))),
    "imacec": ("actividad", (Figure("actividad", "chart-imacec-sectors"),
                             Figure("actividad", "chart-gdp-tracker-yoy"))),
    "gdp_q": ("actividad", (Figure("actividad", "chart-gdp-contributions"),
                            Figure("actividad", "chart-national-income-level"), Figure("actividad", "chart-recession-gdp"))),
    "unemployment_nsa": ("empleo", (Figure("empleo", "chart-flows-levels"), Figure("empleo", "chart-employment-category"),
                                    Figure("empleo", "chart-unemployment-age"), Figure("empleo", "chart-sector-breadth"),
                                    Figure("empleo", "chart-unemployment-rise"), Figure("empleo", "chart-underutilization"))),
    "exports_total": ("externo", (Figure("comercio", "chart-exports-sector"), Figure("comercio", "chart-lithium-exports"))),
    "wages_ir": ("empleo", (Figure("empleo", "chart-ulc"), Figure("empleo", "chart-taxable-pay"))),
    "eee_infl_11m": ("actividad", (Figure("actividad", "chart-gdp-expectations"),)),
    "eof_cpi": ("politica", (Figure("mercados", "chart-policy-path"),)),
    "ppi_total": ("precios", (Figure("inflacion", "chart-ppi-imports"), Figure("inflacion", "chart-ppi"))),
    "ine_industrial_production": ("actividad", (Figure("actividad", "chart-ine-production"),)),
    "ine_commerce_activity": ("actividad", (Figure("actividad", "chart-ine-production"),)),
    "permits_dwellings": ("actividad", (Figure("actividad", "chart-permits-dwellings-change"),)),
    "iali": ("empleo", (Figure("empleo", "chart-tightness"), Figure("empleo", "chart-jobads-yoy"))),
    "ipv": ("credito", (Figure("actividad", "chart-house-wages"), Figure("actividad", "chart-ipv"))),
}

# The charts of general interest, none of them among the release charts above, in the order they first go out (topics
# interleaved).
FEATURED: tuple[Figure, ...] = (
    Figure("internacional", "chart-peso-drivers", "monedas"),
    Figure("riesgos", "chart-fci", "riesgo"),
    Figure("fiscal", "chart-fiscal-tax-parts", "fiscal"),
    Figure("empleo", "chart-beveridge", "empleo"),
    Figure("mercados", "chart-10y-parts", "tasas"),
    Figure("comercio", "chart-capital-flows", "externo"),
    Figure("inflacion", "chart-price-setting-page", "precios"),
    Figure("actividad", "chart-household-debt", "credito"),
    Figure("riesgos", "chart-risk-average", "riesgo"),
    Figure("internacional", "chart-tpm-fed", "mundo"),
    Figure("fiscal", "chart-debt-anchor", "fiscal"),
    Figure("empleo", "chart-labor-slack", "empleo"),
    Figure("inflacion", "chart-breakevens", "precios"),
    Figure("comercio", "chart-icce-shares", "externo"),
    Figure("mercados", "chart-bank-delinquency", "credito"),
    Figure("mercados", "chart-embig", "mundo"),
    Figure("fiscal", "chart-structural-balance", "fiscal"),
    Figure("empleo", "chart-dismissals", "empleo"),
    Figure("actividad", "chart-productivity", "actividad"),
    Figure("comercio", "chart-commodities", "externo"),
    Figure("mercados", "chart-lending-standards", "credito"),
    Figure("mercados", "chart-rer", "monedas"),
    Figure("comercio", "chart-niip", "externo"),
    Figure("fiscal", "chart-fiscal-spending-parts", "fiscal"),
    Figure("inflacion", "chart-tradables", "precios"),
)
WAIT_ISSUES = 8  # a chart drawn in one of the last eight issues waits, while another one can go
READING_CHARS = 420  # the panel's reading, cut at a sentence's end, to about this many characters
MAX_POINTS = 3  # bullets under a chart


@dataclass(frozen=True)
class Driver:
    """What says whether a chart of general interest has news this week: its series, and how to read it. A daily series
    always has news, and its move over the week is scored against its weekly moves. A monthly or quarterly one has news
    when its latest value came out this week (chilometro.releases), scored against its changes (``change_score``)."""

    series: Callable[[Data], pd.Series | None]
    daily: bool = False
    key: str = ""  # the series whose release date the site knows
    percent: bool = False  # weekly moves in percent (prices) rather than in points (rates and spreads)


def _standards(d: Data) -> pd.Series | None:
    parts = [d(f"bls_standards_{g}") for g in ("consumer", "mortgage", "large", "sme")]
    parts = [p for p in parts if p is not None]
    return _s(pd.concat(parts, axis=1).mean(axis=1)) if parts else None


def _breakeven(d: Data) -> pd.Series | None:
    from chilometro.site.home import breakeven_2y

    return _s(breakeven_2y(d))


DRIVERS: dict[str, Driver] = {
    "chart-peso-drivers": Driver(lambda d: _s(d.market("usd_observed")), daily=True, percent=True),
    "chart-10y-parts": Driver(lambda d: _s(d("bcp_10y")), daily=True),
    "chart-embig": Driver(_embig_chile, daily=True),
    "chart-breakevens": Driver(_breakeven, daily=True),
    "chart-debt-anchor": Driver(lambda d: _s(d("fiscal_debt_gdp")), key="fiscal_debt_gdp"),
    "chart-niip": Driver(lambda d: _s(d("niip_gdp")), key="niip_gdp"),
    "chart-rer": Driver(lambda d: _s(d("rer")), key="rer"),
    "chart-lending-standards": Driver(_standards, key="bls_standards_consumer"),
}


def weekly_score(series: pd.Series | None, end, week_ref, percent: bool = False) -> float:
    """A daily series' move from the last value on or before ``week_ref`` to the last on or before ``end``, against the
    standard deviation of its weekly moves since 2010 (without the pandemic months)."""
    if series is None or series.empty:
        return 0.0
    _, now = _on_or_before(series, end)
    _, then = _on_or_before(series, week_ref)
    if not (_ok(now) and _ok(then)) or (percent and not then):
        return 0.0
    weekly = series.resample("W-FRI").last().dropna()
    moves = (weekly.pct_change() * 100) if percent else weekly.diff()
    moves = calm(moves.dropna())
    moves = moves[moves.index >= "2010-01-01"] if moves is not None else None
    if moves is None or len(moves) < 52 or not moves.std():
        return 0.0
    move = (now / then - 1) * 100 if percent else now - then
    return abs(float(move)) / float(moves.std())


def news_score(d: Data, driver: Driver, start, end, week_ref) -> float | None:
    """How unusual this week's news on a chart of general interest was, or None when it had none."""
    series = driver.series(d)
    if series is None or series.empty:
        return None
    if driver.daily:
        when, _ = _on_or_before(series, end)
        if when is None or when < pd.Timestamp(start):
            return None
        return weekly_score(series, end, week_ref, driver.percent)
    when = series.index[-1]
    day, _ = d.releases.lookup(driver.key, when, d.freq(driver.key) or "MONTHLY")
    if day is None or not pd.Timestamp(start) <= pd.Timestamp(day) <= pd.Timestamp(end):
        return None
    return change_score(series, when)


def chart_history(issue, emails_dir=None, kind: str = "semana") -> dict[str, str]:
    """When each chart last went out in the emails of ``kind`` (the weekly's "semana", the evening close's
    "cierre"): the latest issue before ``issue`` whose meta.json lists it (ISO date)."""
    from chilometro.mail.archive import EMAILS

    base = Path(emails_dir or EMAILS) / kind
    day = pd.Timestamp(issue).strftime("%Y-%m-%d")
    out: dict[str, str] = {}
    for meta_path in sorted(base.glob("*/meta.json")):
        if meta_path.parent.name >= day:
            continue
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for cid in meta.get("charts", {}).get("es", []):
            out[cid] = max(out.get(cid, ""), meta_path.parent.name)
    return out


def _recent(issue) -> str:
    return (pd.Timestamp(issue) - pd.Timedelta(weeks=WAIT_ISSUES)).strftime("%Y-%m-%d")


def _turn(options, history: dict[str, str], issue, taken: set[str], topics: set[str]) -> Figure | None:
    """The option to draw now: not drawn in this issue, not on a topic already drawn, and among the rest the one
    drawn longest ago (never drawn first, then the options' order). One drawn in the last WAIT_ISSUES issues goes
    only when every other has too."""
    free = [o for o in options if o.chart not in taken and o.topic not in topics]
    if not free:
        return None
    rested = [o for o in free if history.get(o.chart, "") < _recent(issue)] or free
    return min(rested, key=lambda o: (history.get(o.chart, ""), options.index(o)))


def _clean(fragment: str) -> str:
    return re.sub(r"\s+", " ", htmlmod.unescape(re.sub(r"<[^>]+>", "", fragment))).strip()


SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ¿¡])")


def _shorten(text: str, limit: int = READING_CHARS) -> str:
    """Whole sentences up to about ``limit`` characters (at least the first)."""
    sentences = SENTENCE.split(text)
    out = sentences[0]
    for s in sentences[1:]:
        if len(out) + 1 + len(s) > limit:
            break
        out += " " + s
    return out


def points(reading: str, limit: int = MAX_POINTS) -> list[str]:
    """The reading as bullets, a sentence each, a short sentence kept with the one before it ("Entre los hombres,
    38,6%."), at most ``limit``."""
    out: list[str] = []
    for sentence in SENTENCE.split(reading.strip()) if reading.strip() else []:
        if out and len(sentence) < 40:
            out[-1] += " " + sentence
        else:
            out.append(sentence)
    return out[:limit]


def panel_text(site, f: F, page: str, cid: str) -> tuple[str, str]:
    """The title and the reading of the panel that holds a chart on the built site, in ``f``'s language: what the
    email says over the chart. Empty when there is no built site here (the tests) or the panel has no reading."""
    if site is None:
        return "", ""
    path = Path(site) / page / "index.html" if page else Path(site) / "index.html"
    try:
        page_html = path.read_text(encoding="utf-8")
    except OSError:
        return "", ""
    at = page_html.find(f'id="{f.lang.code}-{cid}"')
    start = page_html.rfind("<article", 0, at) if at >= 0 else -1
    if start < 0:
        return "", ""
    head = page_html[start:at]
    title = re.search(r"<h3[^>]*>(.*?)</h3>", head, re.S)
    reading = re.search(r'<p class="reading">(.*?)</p>', head, re.S)
    return (_clean(title.group(1)) if title else "", _shorten(_clean(reading.group(1))) if reading else "")


def _pick(f: F, fig: Figure, site, kicker: str = "", fallback_title: str = "", fallback_reading: str = "") -> Pick:
    from chilometro.mail.explain import methods_url, what

    title, reading = panel_text(site, f, fig.page, fig.chart)
    title = title or fallback_title or f.t("Un gráfico de Chilómetro", "A chart from Chilómetro")
    reading = reading or fallback_reading
    alt = f.t(f"Gráfico de Chilómetro: {title}.", f"Chilómetro chart: {title}.")
    return Pick(fig.chart, fig.page, title, reading, alt, chart_url(f, fig.page, fig.chart), kicker=kicker,
                what=what(f, fig.chart), points=points(reading), methods=methods_url(f, fig.chart), years=fig.years)


def picks(d: Data, f: F, releases: list[Release], readings: dict[str, str], history: dict[str, str] | None = None,
          issue=None, site=None, week: dict[str, pd.Timestamp] | None = None) -> list[Pick]:
    """The issue's two charts (MAX_PICKS). First the charts with news this week that was unusual (INTEREST standard
    deviations or more): the main releases that surprised their survey or moved more than usual (``Release.score``),
    each drawing one of its RELEASE_FIGURES in turn, and the charts of general interest whose data moved more than
    usual (DRIVERS), the most unusual first, none sent in the last WAIT_ISSUES issues. Then FEATURED in turn, the one
    drawn longest ago first. Never two charts on one topic. ``week`` holds the issue's bounds (week_bounds): the
    releases' days and the markets' week."""
    history = history or {}
    issue = pd.Timestamp(issue) if issue is not None else pd.Timestamp.today()
    week = week or week_bounds(issue)
    out: list[Pick] = []
    taken: set[str] = set()
    topics: set[str] = set()
    news: list[tuple[float, int, object]] = []
    for r in releases:
        if r.chart and r.main and r.score >= INTEREST:
            news.append((r.score, r.order, r))
    for i, fig in enumerate(FEATURED):
        driver = DRIVERS.get(fig.chart)
        score = news_score(d, driver, week["start"], week["market_end"], week["week_ref"]) if driver else None
        if score is not None and score >= INTEREST and history.get(fig.chart, "") < _recent(issue):
            news.append((score, 100 + i, fig))
    for _score, _order, item in sorted(news, key=lambda x: (-x[0], x[1])):
        if len(out) >= MAX_PICKS:
            break
        kicker = f.t("Con datos de esta semana", "With this week's data")
        if isinstance(item, Release):
            key = SPECS[item.order].key
            topic, options = RELEASE_FIGURES.get(key, ("", (Figure(item.page, item.chart),)))
            fig = _turn(tuple(Figure(o.page, o.chart, topic) for o in options), history, issue, taken, topics)
            if fig is None:
                continue
            out.append(_pick(f, fig, site, f"{kicker}: {item.title}", item.title, readings.get(item.chart, "")))
        else:
            fig = item
            if fig.chart in taken or fig.topic in topics:
                continue
            out.append(_pick(f, fig, site, kicker))
        taken.add(fig.chart)
        topics.add(fig.topic)
    while len(out) < MAX_PICKS:
        fig = _turn(FEATURED, history, issue, taken, topics)
        if fig is None:
            break
        out.append(_pick(f, fig, site))  # no kicker: the title says what it is
        taken.add(fig.chart)
        topics.add(fig.topic)
    return out


def readings_by_chart(d: Data, f: F, issue: pd.Timestamp) -> dict[str, str]:
    """The week note's sentences (chilometro.site.front), keyed by the chart of the release each one is about."""
    from chilometro.site import front

    start, end = issue - pd.Timedelta(days=front.WINDOW_DAYS), issue
    out = {}
    charts = {front._tpm: "chart-tpm-history", front._cpi: "chart-cpi-contributions", front._imacec: "chart-imacec-changes",
              front._gdp: "chart-gdp", front._jobs: "chart-unemployment-both", front._exports: "chart-exports-sector",
              front._eee: "chart-eee", front._eof: "chart-policy-path", front._regions: "chart-gdp-regions",
              front._retail: "chart-retail"}
    for item, chart in charts.items():
        try:
            got = item(d, f, start, end)
        except (KeyError, IndexError, ValueError, TypeError):
            got = None
        if got is not None:
            out[chart] = got[1]
    for key, chart, es, en, verbs in (
            ("ppi_total", "chart-ppi", "Los precios de productor (IPP de industrias) de {month}",
             "Producer prices (industry PPI)", front.RISE_PLURAL),
            ("wages_ir", "chart-wages", "Las remuneraciones nominales de {month}", "Nominal wages", front.RISE_PLURAL),
            ("iali", "chart-jobads-yoy", "Los avisos laborales en internet de {month}", "Internet job ads",
             front.GROW_PLURAL)):
        try:
            got = front._growth_sentence(d, f, start, end, key, es, en, verbs)
        except (KeyError, IndexError, ValueError, TypeError):
            got = None
        if got is not None:
            out[chart] = got[1]
    return out


# ---------------------------------------------------------------- the email


def week_bounds(issue) -> dict[str, pd.Timestamp]:
    """For a Saturday issue: the releases from the Saturday before to Friday, the markets' week ending Friday against
    the Friday before, the year against December 31 of the year before the week's last trading day (the issue of
    Saturday, January 2, 2027 covers a week that ended on December 31, so its year is 2026), and next week's Monday to
    Friday."""
    issue = pd.Timestamp(issue).normalize()
    friday = issue - pd.Timedelta(days=(issue.weekday() - 4) % 7)  # the Friday on or before the issue
    last = max(last_trading_day(c, friday) for c in ("cl", "nyse", "london"))
    return {
        "issue": issue,
        "start": issue - pd.Timedelta(days=7),
        "end": issue - pd.Timedelta(days=1),
        "market_end": friday,
        "week_ref": friday - pd.Timedelta(days=7),
        "year_ref": pd.Timestamp(last.year - 1, 12, 31),
        "next_start": friday + pd.Timedelta(days=3),
        "next_end": friday + pd.Timedelta(days=7),
    }


def _subject(f: F, releases: list[Release]) -> str:
    names = []
    for r in releases:
        if r.short and r.short not in names:
            names.append(r.short)
    if not names:
        return f.t(NAME[0], NAME[1])
    names = names[:3]
    joined = names[0] if len(names) == 1 else ", ".join(names[:-1]) + f.t(" y ", " and ") + names[-1]
    return f"{f.t(*NAME)}: {joined}"


def build_weekly(d: Data, lang: str, issue, research_path=None, site=None, emails_dir=None) -> Weekly:
    """The weekly email for the Saturday ``issue``, in ``lang`` ("es" or "en"), with the research picks approved for it
    in ``research_path`` (registry/research_picks.csv by default). ``site`` is the built site, which gives each chart
    its panel's title and reading, and ``emails_dir`` the issues kept so far (emails/), which say when each chart last
    went out."""
    from chilometro.site import front

    b = week_bounds(issue)
    f = F(ES if lang == "es" else EN, today=b["issue"])
    t = f.t
    releases, missing = release_rows(d, f, b["start"], b["end"])
    note = front.week_note(d, f, b["issue"])
    lede = list(note.items[:2]) if note is not None else []
    readings = readings_by_chart(d, f, b["issue"])
    for r in releases:
        r.reading = readings.get(r.chart, "")
    today = reports.load(_close_news(emails_dir, b["market_end"]))
    table = market_table(d, f, CHILE + WORLD, b["market_end"], b["year_ref"], b["week_ref"], today, emails_dir)
    chile_titles = {t(*title) for title, _ in CHILE}
    chile = [g for g in table.groups if g.title in chile_titles]
    world = [g for g in table.groups if g.title not in chile_titles]
    last_day = table.last_day
    also = ""
    if missing:
        listed = sorted(set(missing), key=missing.index)
        also = t("También se publicó: ", "Also released: ") + ", ".join(listed) + "."
    regional = any(r.chart == "chart-gdp-regions" for r in releases)
    releases_note = t("Antes: la cifra de la misma serie en el período anterior, que se indica junto a ella, con las "
                      "revisiones que tenga a la fecha.",
                      "Before: the same series' figure for the previous period, named next to it, with any revisions to "
                      "date.")
    if regional:
        releases_note += t(" Para el PIB regional real, las mismas regiones en el trimestre anterior.",
                           " For real regional GDP, the same regions in the previous quarter.")
    releases_note += t(" Cada título y cada cifra abren su gráfico en Chilómetro.",
                       " Each title and figure opens its chart on Chilómetro.")
    research = studies.for_issue(f, b["issue"], chart_url, research_path or studies.PICKS)
    coming = coming_rows(d, f, b["next_start"], b["next_end"])
    web = WEB + b["issue"].strftime("%Y-%m-%d") + ("/" if f.es else "/en/")
    dateline = f.long_day(b["issue"])
    dateline = dateline[0].upper() + dateline[1:]
    subject = _subject(f, releases)
    preheader = lede[0] if lede else t("Lo que se publicó en la semana, los mercados y lo que viene.",
                                       "What came out this week, the markets and what comes next.")
    labels = {
        "brand": SITE_NAME, "tagline": t(*SUBTITLE),
        "web": t("Leer en la web", "Read on the web"),
        "released": t("Lo que se publicó", "What came out"),
        "col_release": t("Publicación", "Release"), "col_value": t("Dato", "Figure"),
        "col_before": t("Antes", "Before"), "col_survey": t("Encuesta", "Survey"),
        "picks": t("Gráficos de la semana", "Charts of the week"), "see": t("Ver en Chilómetro", "See it on Chilómetro"),
        "methods": t("Detalles en Métodos", "Details in Methods"),
        "markets": t("Mercados en la semana", "Markets this week"), "chile": "Chile", "world": t("Mundo", "World"),
        "col_last": t("Último", "Last"), "col_week": t("Semana", "Week"), "col_year": t("En el año", "Year"),
        "coming": t("Próxima semana", "Next week"),
        "research": t("Investigación sobre Chile", "Research on Chile"),
        "dash": DASH,
        "none_coming": t("No hay publicaciones que actualicen Chilómetro la próxima semana.",
                         "No releases update Chilómetro next week."),
        "none_released": t("Esta semana no hubo publicaciones que actualicen Chilómetro.",
                           "No releases updated Chilómetro this week."),
    }
    footer = [
        t(f"Recibes {NAME[0]} porque te suscribiste en Chilómetro.", f"You get {NAME[1]} because you subscribed on Chilómetro."),
        t("Escrito con IA a partir de datos públicos, sin revisión humana antes del envío. Puede contener errores. Para "
          "corregir algo, responde este correo.",
          "Written with AI from public data, without human review before sending. It may contain mistakes. To correct "
          "something, reply to this email."),
        t("Fuentes: Banco Central de Chile, INE, Cochilco, Bolsa de Santiago, Banco Central de Reserva del Perú, Tesoro "
          "y Reserva Federal de Estados Unidos, Cboe y S&P Dow Jones Indices. Las transformaciones son de Chilómetro. No es "
          "asesoría financiera.",
          "Sources: Banco Central de Chile, INE, Cochilco, Santiago exchange, Banco Central de Reserva del Perú, US "
          "Treasury and Federal Reserve, Cboe and S&P Dow Jones Indices. Transformations are Chilómetro's. Not financial "
          "advice."),
        t("Chilómetro es un proyecto de Hriday Karnani.", "Chilómetro is a project by Hriday Karnani."),
    ]
    labels.update({
        "unsubscribe_list": t("Darte de baja de este correo", "Unsubscribe from this email"),
        "unsubscribe_all": t("de todos", "from all"),
        "manage": t("cambiar tus correos y el idioma", "change your emails and language"),
        "unsubscribe_all_long": t("Darte de baja de todos los correos de Chilómetro", "Unsubscribe from all Chilómetro emails"),
        "manage_long": t("Cambiar tus correos y el idioma", "Change your emails and language"),
        "forwarded": t("¿Te lo reenviaron?", "Forwarded to you?"),
        "subscribe": t("Suscríbete en Chilómetro", "Subscribe on Chilómetro"),
    })
    return Weekly(lang=lang, issue=b["issue"].strftime("%Y-%m-%d"), subject=subject, preheader=preheader,
                  kicker=t(*NAME), dateline=dateline, lede=lede, releases=releases, also=also,
                  releases_note=releases_note,
                  picks=picks(d, f, releases, readings, chart_history(b["issue"], emails_dir), b["issue"], site, b),
                  chile=chile, world=world,
                  markets_note=markets_note(d, f, last_day, b["year_ref"], table=table), coming=coming,
                  coming_note=t("Hora de Santiago. Encuesta: la mediana de la última encuesta del Banco Central que "
                                "pregunta por la cifra.",
                                "Santiago time. Survey: the median of the Banco Central's latest survey that asks "
                                "about the figure."),
                  web_url=web, site_url=SITE + ("?lang=en" if not f.es else ""), labels=labels, footer=footer,
                  research=research,
                  research_note=t("Elegida y resumida con IA a partir del documento. El resumen cuenta lo que "
                                  "encontraron los autores, no es una opinión de Chilómetro.",
                                  "Chosen and summarized with AI from the document. The summary reports what the "
                                  "authors found and is not Chilómetro's view.") if research else "",
                  left_out=table.left_out, press=table.press, warnings=table.warnings)


def _close_news(emails_dir, day) -> Path:
    """The news file kept with the evening close of ``day``, whose closes the weekly reuses for Friday's rows."""
    from chilometro.mail.archive import EMAILS, issue_dir

    return issue_dir(Path(emails_dir or EMAILS), "cierre", pd.Timestamp(day).strftime("%Y-%m-%d")) / "news.json"


def latest_issue(today) -> pd.Timestamp:
    """The Saturday on or before ``today``."""
    today = pd.Timestamp(today).normalize()
    return today - pd.Timedelta(days=(today.weekday() - 5) % 7)


__all__ = ["SPECS", "Weekly", "build_weekly", "latest_issue", "spec_for", "week_bounds"]
