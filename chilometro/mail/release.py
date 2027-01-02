"""Al publicarse: an email for each of the main releases, built once its figure reaches the site.

Five kinds, each a reader list of its own (registry/mail_lists.csv, the group "publicaciones"): the CPI ("ipc", INE,
8:00), the IMACEC ("imacec", Banco Central, 8:30), the employment survey ("empleo", INE, 9:00), quarterly GDP ("pib",
Banco Central, 8:30) and the monetary policy meeting ("rpm", Banco Central, 18:00). Each email holds:

- the figure in a short opening, against the median of the Banco Central's survey that asks about it (the EOF for the
  CPI, the EEE for the IMACEC, both for the meeting) or, where no survey asks, against the period before or a year
  earlier, with chips for the surprise and for who published it and when;
- the release's figures in one table, with the period before (a year earlier for the employment survey's moving
  quarters, as INE compares them) as the data show it today, revisions included;
- two or three of the site's charts on the release (``Kind.figures``: a decomposition, a house measure or a comparison,
  never the plain line of the headline series the table already gives), each under its panel's title on the built site,
  with the note on what is plotted (chilometro.mail.explain) and the panel's reading as bullets, as the weekly draws its
  charts;
- a meeting's vote by name when the statement names the members (a split decision, chilometro.rpm.parse_votes) and
  the dates that follow it: the minutes, as the statement gives them, the Banco Central's policy reports and the next
  decision, from the calendar;
- the text written with AI when the issue's folder holds it (chilometro.mail.reading): a reading of the release's
  figures, or a summary of the meeting's statement with a link to it, each marked as written with AI;
- the date of the next release of the same kind, when the calendar has it, and a link to the page.

Every other text is written here from the data and formatted through F, so the Spanish and English emails carry the
same figures. Non-mining activity comes first (CLAUDE.md rule 6), changes in INE's rates are the difference of the
published figures (rule 17), and the text describes what the numbers did without forecasting a decision (rule 13). The
AI's text is not among the figures the email's check accepts (``Flash.strings``), so each number it uses must be one
the email already shows, or, in a statement's summary, one its file declares.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from chilometro.calendar import _fold
from chilometro.mail import reading as ai_text
from chilometro.mail.archive import issue_dir
from chilometro.mail.weekly import (
    SITE_NAME,
    SUBTITLE,
    Figure,
    Pick,
    _at,
    _on_or_before,
    _pick,
    _previous,
    _s,
    _yoy,
    chart_url,
    clock,
    quarter_words,
)
from chilometro.rpm import read_votes
from chilometro.site.data import Data
from chilometro.site.fmt import DASH, EN, ES, SITE, F, _ok, shown

GROW = (("creció", "cayó", "no varió"), ("grew", "fell", "was unchanged"))
RISE_PLURAL = (("subieron", "bajaron", "no variaron"), ("rose", "fell", "were unchanged"))
GROW_PLURAL = (("aumentaron", "cayeron", "no variaron"), ("rose", "fell", "were unchanged"))
SOURCES = {"INE": ("el INE", "INE"), "BCCh": ("el Banco Central", "the Banco Central")}
EOF_DAYS = 21  # the traders' survey that counts for a meeting: the last one taken in the three weeks before it


@dataclass
class Row:
    """A row of the release's table: what it measures and one cell per column after the first."""

    label: str
    cells: list[str]
    url: str = ""
    strong: bool = False  # set in bold: a vote that differs from the decision


@dataclass
class Content:
    """What a kind's builder writes from the data for one release."""

    title: str  # "IPC de noviembre"
    lede: list[str]  # sentences of the opening paragraph
    chips: list[str]  # the surprise against the surveys, when one asks
    columns: list[str]
    rows: list[Row]
    note: str
    subject: str
    preheader: str


@dataclass(frozen=True)
class Kind:
    key: str  # the reader list and the archive's folder: emails/<key>/<date>/
    series: str  # the series that dates the release (chilometro.releases), "tpm" for the meeting
    pattern: str  # the release's name in the calendar, folded (as chilometro.mail.weekly.SPECS)
    source: str  # INE or BCCh
    page: str  # the site's page on the release
    figures: tuple[Figure, ...]  # the site's charts on the release, in the order the email shows them
    sources: tuple[str, str]  # the footer's sources line
    build: Callable[[Data, F, pd.Timestamp, pd.Timestamp], Content | None]
    time: str = ""  # the release's usual time, when the calendar's entry has none


@dataclass
class Flash:
    lang: str
    kind: str
    issue: str  # the release day, ISO
    subject: str
    preheader: str
    kicker: str  # "Al publicarse: IPC", the reader list's name
    title: str  # "IPC de noviembre"
    dateline: str
    lede: list[str]
    chips: list[str]
    columns: list[str]
    rows: list[Row]
    table_note: str
    picks: list[Pick]
    next_release: str
    page_url: str
    web_url: str
    site_url: str
    labels: dict[str, str] = field(default_factory=dict)
    footer: list[str] = field(default_factory=list)
    template: str = "release"  # site/templates/mail/release.html.j2 and release.txt.j2
    votes: list[Row] = field(default_factory=list)  # a meeting's vote by name (a split decision)
    dates: list[Row] = field(default_factory=list)  # a meeting's next dates: the minutes, reports, the next decision
    reading: list[str] = field(default_factory=list)  # written with AI from the email's figures (a data release)
    statement: list[str] = field(default_factory=list)  # the statement's summary, written with AI (a meeting)
    statement_url: str = ""
    declared: list[str] = field(default_factory=list)  # the numbers the statement's summary takes from the statement

    @property
    def releases(self) -> list:  # the weekly's releases, which the build script counts: none here
        return []

    @property
    def coming(self) -> list:
        return []

    def strings(self) -> list[str]:
        """Every text the email can show that the code wrote from the data, for the guard's number check, and the
        numbers a statement's summary declares. The AI's own text is left out, so its numbers are checked against
        these."""
        out = [self.subject, self.preheader, self.kicker, self.title, self.dateline, self.table_note, self.next_release,
               *self.lede, *self.chips, *self.columns, *self.labels.values(), *self.footer, *self.declared]
        for r in [*self.rows, *self.votes, *self.dates]:
            out += [r.label, *r.cells]
        for p in self.picks:
            out += [p.title, p.reading, p.alt, p.kicker, p.what, *p.points]
        return [s for s in out if s]


# ---------------------------------------------------------------- helpers


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:] if text else text


def hour(f: F, text: str) -> str:
    """A release's time as readers say it: '8:00' in Spanish, '8:00 a.m.' and '6:00 p.m.' in English."""
    text = clock(text)
    if f.es or not text[:1].isdigit() or ":" not in text:
        return text
    h, m = (int(x) for x in text.split(":", 1))
    return f"{(h - 1) % 12 + 1}:{m:02d} {'a.m.' if h < 12 else 'p.m.'}"


def _signed(f: F, value: float, decimals: int = 1) -> str:
    return f.pct(value, decimals, signed=True)


def _sa_change(d: Data, key: str) -> pd.Series | None:
    """The change on the period before of a seasonally adjusted series, %, as the Banco Central reports it."""
    s = _s(d(key))
    return _s(s.pct_change() * 100) if s is not None else None


def _gap_words(f: F, gap: float) -> tuple[str, int]:
    """The size of a surprise as printed ('0,2') and its sign as printed (0 when it prints as zero)."""
    size = f.num(abs(gap), 1)
    if not _ok(gap) or size.strip("0.,") == "":
        return size, 0
    return size, 1 if gap > 0 else -1


def _chip(f: F, gap: float, unit: str = "pp") -> str:
    """The surprise as a chip: '0,2 pp sobre lo esperado', '1,7 pp bajo lo esperado', 'Como se esperaba'; for the
    meeting, '+25 pb frente a las encuestas'."""
    if not _ok(gap):
        return ""
    if unit == "bp":
        if round(gap) == 0:
            return f.t("Como esperaban las encuestas", "As the surveys expected")
        return f.t(f"{f.bp(gap)} frente a las encuestas", f"{f.bp(gap)} against the surveys")
    size, sign = _gap_words(f, gap)
    if sign == 0:
        return f.t("Como se esperaba", "As expected")
    if sign > 0:
        return f.t(f"{size} pp sobre lo esperado", f"{size} pp above expectations")
    return f.t(f"{size} pp bajo lo esperado", f"{size} pp below expectations")


def _level_verb(f: F, now: float, before: float, decimals: int = 1) -> str:
    """'subió a 4,8%' / 'bajó a' / 'se mantuvo en', on the figures as printed."""
    a, b = shown(now, decimals), shown(before, decimals)
    if a > b:
        return f.t(f"subió a {f.pct(now, decimals)}", f"rose to {f.pct(now, decimals)}")
    if a < b:
        return f.t(f"bajó a {f.pct(now, decimals)}", f"fell to {f.pct(now, decimals)}")
    return f.t(f"se mantuvo en {f.pct(now, decimals)}", f"held at {f.pct(now, decimals)}")


def _tail(f: F, gap: float, expected: float) -> str:
    """The subject's ending: ', sobre el +0,4% esperado', ', bajo el ... esperado' or ', como se esperaba'."""
    if not _ok(gap):
        return ""
    _size, sign = _gap_words(f, gap)
    if sign == 0:
        return f.t(", como se esperaba", ", as expected")
    word = f.t("sobre", "above") if sign > 0 else f.t("bajo", "below")
    return f.t(f", {word} el {_signed(f, expected)} esperado", f", {word} the expected {_signed(f, expected)}")


# ---------------------------------------------------------------- the CPI


def _cpi(d: Data, f: F, when: pd.Timestamp, day: pd.Timestamp) -> Content | None:
    from chilometro.site.home import cpi_surprise_table
    from chilometro.site.underlying import underlying_median

    t = f.t
    mom, yoy, core = _s(d("cpi_var")), _s(d("cpi_yoy")), _s(d("cpi_core_sv_yoy"))
    sae, median = _yoy(d, "cpi_sae"), underlying_median(d)[0]
    prev = _previous(mom, when)
    if mom is None or prev is None:
        return None
    month, before = f.month_name(when), f.month_name(prev)
    now = _at(mom, when)
    table = cpi_surprise_table(d)
    expected, survey = float("nan"), None
    if table is not None and pd.Timestamp(when) in table.index:
        expected = float(table.loc[pd.Timestamp(when), "expected"])
        survey = pd.Timestamp(table.loc[pd.Timestamp(when), "survey"])
    gap = shown(now) - shown(expected) if _ok(expected) else float("nan")
    eof = t(f"la mediana de la Encuesta de Operadores Financieros del {f.long_day(survey, weekday=False, year=False)}",
            f"the median of the Financial Traders' Survey of {f.long_day(survey, weekday=False, year=False)}") \
        if survey is not None else ""
    first = t(f"Los precios {f.moved(now, *RISE_PLURAL)} en {month}", f"Prices {f.moved(now, *RISE_PLURAL)} in {month}")
    size, sign = _gap_words(f, gap)
    if survey is None or not _ok(gap):
        first += "."
    elif sign == 0:
        first += t(f", lo mismo que esperaba {eof}.", f", as {eof} expected.")
    else:
        first += t(f", {size} puntos {'más' if sign > 0 else 'menos'} que {eof}.",
                   f", {size} points {'more' if sign > 0 else 'less'} than {eof}.")
    y_now, y_prev = _at(yoy, when), _at(yoy, prev)
    second = t(f"La inflación en 12 meses {_level_verb(f, y_now, y_prev)}, desde {f.pct(y_prev)} en {before}.",
               f"Twelve-month inflation {_level_verb(f, y_now, y_prev)}, from {f.pct(y_prev)} in {before}.")
    c_now, c_prev = _at(core, when), _at(core, prev)
    third = t(f"Sin volátiles, {_level_verb(f, c_now, c_prev)}, desde {f.pct(c_prev)}.",
              f"Excluding volatile items, it {_level_verb(f, c_now, c_prev)}, from {f.pct(c_prev)}.") \
        if _ok(c_now) and _ok(c_prev) else ""
    page = "inflacion"
    rows = [
        Row(t("IPC, variación mensual", "CPI, monthly change"),
            [_signed(f, now), _signed(f, expected) if _ok(expected) else DASH, _signed(f, _at(mom, prev))],
            chart_url(f, page, "chart-cpi-surprise")),
        Row(t("IPC, variación en 12 meses", "CPI, 12-month change"), [f.pct(y_now), DASH, f.pct(y_prev)],
            chart_url(f, page, "chart-inflation-core")),
        Row(t("IPC sin volátiles, 12 meses", "CPI excluding volatile items, 12 months"),
            [f.pct(c_now), DASH, f.pct(c_prev)], chart_url(f, page, "chart-inflation-core")),
        Row(t("IPC sin alimentos ni energía (SAE), 12 meses", "CPI excluding food and energy (SAE), 12 months"),
            [f.pct(_at(sae, when)), DASH, f.pct(_at(sae, prev))], chart_url(f, page, "chart-inflation-core")),
        Row(t("Inflación subyacente: mediana de nueve lecturas", "Underlying inflation: median of nine readings"),
            [f.pct(_at(median, when)), DASH, f.pct(_at(median, prev))], chart_url(f, page, "chart-underlying-median")),
    ]
    note = t("Variaciones oficiales del INE. Sin volátiles: el IPC sin volátiles del Banco Central (empalme de la "
             "canasta 2023). ",
             "INE's official changes. Excluding volatile items: the Banco Central's CPI excluding volatile items (2023 "
             "basket splice). ")
    if survey is not None:
        note += t(f"Esperado: la mediana de la Encuesta de Operadores Financieros del Banco Central del "
                  f"{f.long_day(survey, weekday=False, year=False)}, que pregunta solo por la variación mensual. ",
                  f"Expected: the median of the Banco Central's Financial Traders' Survey of "
                  f"{f.long_day(survey, weekday=False, year=False)}, which asks only about the monthly change. ")
    note += t(f"{_cap(before)}: con las revisiones a la fecha. La mediana de nueve lecturas es una medida de "
              "Chilómetro, explicada en Métodos.",
              f"{_cap(before)}: with revisions to date. The median of nine readings is a Chilómetro measure, explained in "
              "Methods.")
    subject = t(f"IPC de {month}: {_signed(f, now)} en el mes{_tail(f, gap, expected)}",
                f"{_cap(month)} CPI: {_signed(f, now)} in the month{_tail(f, gap, expected)}")
    return Content(title=t(f"IPC de {month}", f"{_cap(month)} CPI"), lede=[x for x in (first, second, third) if x],
                   chips=[_chip(f, gap)] if _ok(gap) else [],
                   columns=["", _cap(month), t("Esperado", "Expected"), _cap(before)], rows=rows, note=note,
                   subject=subject, preheader=second)


# ---------------------------------------------------------------- the IMACEC


def _imacec(d: Data, f: F, when: pd.Timestamp, day: pd.Timestamp) -> Content | None:
    from chilometro.site.home import imacec_surprise_table

    t = f.t
    total, nm, mining = _yoy(d, "imacec"), _yoy(d, "imacec_nonmining"), _yoy(d, "imacec_mining")
    sa, nm_sa = _sa_change(d, "imacec_sa"), _sa_change(d, "imacec_nonmining_sa")
    prev = _previous(total, when)
    if total is None or prev is None:
        return None
    month, before = f.month_name(when), f.month_name(prev)
    year = (pd.Timestamp(when) - pd.DateOffset(years=1)).year
    survey_month = pd.Timestamp(when) + pd.DateOffset(months=1)  # the EEE of month m asks about m-1
    table = imacec_surprise_table(d)
    expected = float(table.loc[pd.Timestamp(when), "expected"]) \
        if table is not None and pd.Timestamp(when) in table.index else float("nan")
    nm_expected = _at(_s(d("eee_imacec_nonmining")), survey_month)
    now, nm_now, mining_now = _at(total, when), _at(nm, when), _at(mining, when)
    gap = shown(now) - shown(expected) if _ok(expected) else float("nan")
    eee = t(f"la Encuesta de Expectativas Económicas de {f.month_name(survey_month)}",
            f"the {f.month_name(survey_month)} Economic Expectations Survey")
    first = t(f"El Imacec no minero {f.moved(nm_now, *GROW)} en {month} frente a {month} de {year}",
              f"Non-mining activity {f.moved(nm_now, *GROW)} in {month} from {month} {year}")
    if _ok(nm_expected):
        first += t(f", y la mediana de {eee} esperaba {_signed(f, nm_expected)}.",
                   f", against a median of {_signed(f, nm_expected)} in {eee}.")
    else:
        first += "."
    second = t(f"El Imacec total {f.moved(now, *GROW)}", f"The total IMACEC {f.moved(now, *GROW)}")
    size, sign = _gap_words(f, gap)
    if _ok(gap) and sign:
        second += t(f", {size} puntos {'más' if sign > 0 else 'menos'} que el {_signed(f, expected)} esperado",
                    f", {size} points {'more' if sign > 0 else 'less'} than the expected {_signed(f, expected)}")
    elif _ok(gap):
        second += t(", lo esperado", ", as expected")
    second += t(f", y el minero {f.moved(mining_now, *GROW)}.", f", and mining {f.moved(mining_now, *GROW)}.") \
        if _ok(mining_now) else "."
    sa_now, nm_sa_now = _at(sa, when), _at(nm_sa, when)
    third = t(f"Desestacionalizado y frente a {before}, el no minero {f.moved(nm_sa_now, *GROW)} y el total "
              f"{f.moved(sa_now, *GROW)}.",
              f"Seasonally adjusted and from {before}, non-mining activity {f.moved(nm_sa_now, *GROW)} and the total "
              f"{f.moved(sa_now, *GROW)}.") if _ok(sa_now) and _ok(nm_sa_now) else ""
    page = "actividad"
    changes, levels = chart_url(f, page, "chart-imacec-changes"), chart_url(f, page, "chart-imacec-levels")
    rows = [
        Row(t("Imacec no minero, 12 meses", "Non-mining IMACEC, 12 months"),
            [_signed(f, nm_now), _signed(f, nm_expected) if _ok(nm_expected) else DASH, _signed(f, _at(nm, prev))],
            changes),
        Row(t("Imacec, 12 meses", "IMACEC, 12 months"),
            [_signed(f, now), _signed(f, expected) if _ok(expected) else DASH, _signed(f, _at(total, prev))], changes),
        Row(t("Imacec minero, 12 meses", "Mining IMACEC, 12 months"),
            [_signed(f, mining_now), DASH, _signed(f, _at(mining, prev))], changes),
        Row(t("Imacec no minero desestacionalizado, en el mes", "Non-mining IMACEC, seasonally adjusted, on the month"),
            [_signed(f, nm_sa_now), DASH, _signed(f, _at(nm_sa, prev))], levels),
        Row(t("Imacec desestacionalizado, en el mes", "IMACEC, seasonally adjusted, on the month"),
            [_signed(f, sa_now), DASH, _signed(f, _at(sa, prev))], levels),
    ]
    note = t(f"Variaciones en 12 meses de las series originales y en el mes de las desestacionalizadas, como las informa "
             f"el Banco Central. Esperado: la mediana de la Encuesta de Expectativas Económicas de "
             f"{f.month_name(survey_month)}, que pregunta por el mes anterior. {_cap(before)}: con las revisiones a la "
             f"fecha.",
             f"Twelve-month changes of the original series and monthly changes of the seasonally adjusted ones, as the "
             f"Banco Central reports them. Expected: the median of the {f.month_name(survey_month)} Economic "
             f"Expectations Survey, which asks about the month before. {_cap(before)}: with revisions to date.")
    subject = t(f"Imacec de {month}: no minero {_signed(f, nm_now)}, total {_signed(f, now)} en 12 meses",
                f"{_cap(month)} IMACEC: non-mining {_signed(f, nm_now)}, total {_signed(f, now)} over 12 months")
    return Content(title=t(f"Imacec de {month}", f"{_cap(month)} IMACEC"), lede=[x for x in (first, second, third) if x],
                   chips=[_chip(f, gap)] if _ok(gap) else [],
                   columns=["", _cap(month), t("Esperado", "Expected"), _cap(before)], rows=rows, note=note,
                   subject=subject, preheader=second)


# ---------------------------------------------------------------- the employment survey


def _jobs(d: Data, f: F, when: pd.Timestamp, day: pd.Timestamp) -> Content | None:
    t = f.t
    rate, rate_sa = _s(d("unemployment_nsa")), _s(d("unemployment"))
    employed, force = _s(d("employed_nsa")), _s(d("labor_force_nsa"))
    if rate is None:
        return None
    year = pd.Timestamp(when) - pd.DateOffset(years=1)
    period, earlier = f.rolling_quarter(when), f.rolling_quarter(year)
    start = pd.Timestamp(when) - pd.DateOffset(months=2)
    spoken = t(f"{f.month_name(start)} a {f.month_name(when)}", f"{f.month_name(start)} to {f.month_name(when)}")
    now, before = _at(rate, when), _at(rate, year)
    change = f.pp_between(now, before)
    size, sign = _gap_words(f, shown(now) - shown(before))
    first = t(f"La tasa de desocupación fue {f.pct(now)} en el trimestre de {spoken}",
              f"The unemployment rate was {f.pct(now)} in the {spoken} quarter")
    first += (t(", la misma que un año antes.", ", the same as a year earlier.") if sign == 0 else
              t(f", {size} puntos {'más' if sign > 0 else 'menos'} que un año antes.",
                f", {size} points {'higher' if sign > 0 else 'lower'} than a year earlier."))
    e_now, e_before = _at(employed, when), _at(employed, year)
    l_now, l_before = _at(force, when), _at(force, year)
    second = ""
    if _ok(e_now) and _ok(e_before):
        growth = (e_now / e_before - 1) * 100
        people = f.num(abs(e_now - e_before), 0)
        more = t("más" if e_now > e_before else "menos", "more" if e_now > e_before else "fewer")
        second = t(f"Los ocupados {f.moved(growth, *GROW_PLURAL)} en 12 meses, {people} mil personas {more}",
                   f"Employment {f.moved(growth, *GROW)} over 12 months, {people} thousand people {more}")
        if _ok(l_now) and _ok(l_before):
            second += t(f", y la fuerza de trabajo {f.moved((l_now / l_before - 1) * 100, *GROW)}",
                        f", and the labor force {f.moved((l_now / l_before - 1) * 100, *GROW)}")
        second += "."
    sa_now = _at(rate_sa, when)
    sa_prev = _previous(rate_sa, when)
    third = t(f"Desestacionalizada, la tasa fue {f.pct(sa_now)}, frente a {f.pct(_at(rate_sa, sa_prev))} en "
              f"{f.rolling_quarter(sa_prev)}.",
              f"Seasonally adjusted, the rate was {f.pct(sa_now)}, against {f.pct(_at(rate_sa, sa_prev))} in "
              f"{f.rolling_quarter(sa_prev)}.") if _ok(sa_now) and sa_prev is not None else ""
    page = "empleo"
    url = chart_url(f, page, "chart-unemployment-both")
    rows = [Row(t("Tasa de desocupación", "Unemployment rate"), [f.pct(now), f.pct(before), change], url)]
    if _ok(sa_now) and _ok(_at(rate_sa, year)):
        rows.append(Row(t("Tasa de desocupación desestacionalizada", "Unemployment rate, seasonally adjusted"),
                        [f.pct(sa_now), f.pct(_at(rate_sa, year)), f.pp_between(sa_now, _at(rate_sa, year))], url))
    if _ok(e_now) and _ok(e_before):
        rows.append(Row(t("Ocupados, miles", "Employed, thousands"),
                        [f.num(e_now, 0), f.num(e_before, 0), _signed(f, (e_now / e_before - 1) * 100)],
                        chart_url(f, page, "chart-employment-category")))
    if _ok(l_now) and _ok(l_before):
        rows.append(Row(t("Fuerza de trabajo, miles", "Labor force, thousands"),
                        [f.num(l_now, 0), f.num(l_before, 0), _signed(f, (l_now / l_before - 1) * 100)], url))
    informal = d.ene("informality")
    if informal is not None and "informality_rate" in informal:
        i_now, i_before = _at(informal["informality_rate"], when), _at(informal["informality_rate"], year)
        if _ok(i_now) and _ok(i_before):
            rows.append(Row(t("Tasa de ocupación informal", "Informal employment rate"),
                            [f.pct(i_now), f.pct(i_before), f.pp_between(i_now, i_before)],
                            chart_url(f, page, "chart-informality")))
    note = t("Trimestres móviles, frente al mismo trimestre de un año antes, como los compara el INE. Las tasas van con un "
             "decimal y sus cambios son la diferencia de las cifras publicadas, como los informa el INE. Los ocupados y "
             "la fuerza de trabajo cambian en porcentaje.",
             "Moving quarters, against the same quarter a year earlier, as INE compares them. Rates have one decimal and "
             "their changes are the difference of the published figures, as INE reports them. Employment and the labor "
             "force change in percent.")
    subject = t(f"Empleo, {period}: desocupación de {f.pct(now)}, {change} en un año",
                f"Jobs, {period}: unemployment at {f.pct(now)}, {change} in a year")
    return Content(title=t(f"Empleo, {spoken}", f"Jobs, {spoken}"), lede=[x for x in (first, second, third) if x],
                   chips=[], columns=["", period, earlier, t("Cambio", "Change")], rows=rows, note=note,
                   subject=subject, preheader=second or first)


# ---------------------------------------------------------------- quarterly GDP


def _gdp(d: Data, f: F, when: pd.Timestamp, day: pd.Timestamp) -> Content | None:
    t = f.t
    yoy, sa, nm_sa = _yoy(d, "gdp_q"), _sa_change(d, "gdp_sa"), _sa_change(d, "gdp_nonmining_sa")
    demand, cons, inv = _yoy(d, "demand_domestic"), _yoy(d, "consumption_private"), _yoy(d, "investment")
    prev = _previous(yoy, when)
    if yoy is None or prev is None:
        return None
    quarter, before = quarter_words(f, when), quarter_words(f, prev)
    year = (pd.Timestamp(when) - pd.DateOffset(years=1)).year
    now, sa_now, nm_now = _at(yoy, when), _at(sa, when), _at(nm_sa, when)
    first = t(f"El PIB {f.moved(now, *GROW)} en el {quarter} frente al mismo trimestre de {year}.",
              f"GDP {f.moved(now, *GROW)} in the {quarter} from the same quarter of {year}.")
    second = ""
    if _ok(sa_now) and _ok(nm_now):
        annual = [((1 + x / 100) ** 4 - 1) * 100 for x in (nm_now, sa_now)]
        second = t(f"Desestacionalizado y frente al {before}, el PIB no minero {f.moved(nm_now, *GROW)} y el total "
                   f"{f.moved(sa_now, *GROW)} ({_signed(f, annual[0])} y {_signed(f, annual[1])} a tasa anualizada).",
                   f"Seasonally adjusted and from the {before}, non-mining GDP {f.moved(nm_now, *GROW)} and the total "
                   f"{f.moved(sa_now, *GROW)} ({_signed(f, annual[0])} and {_signed(f, annual[1])} at an annualized "
                   f"rate).")
    d_now, c_now, i_now = _at(demand, when), _at(cons, when), _at(inv, when)
    third = ""
    if _ok(d_now):
        third = t(f"La demanda interna {f.moved(d_now, *GROW)} frente a un año antes",
                  f"Domestic demand {f.moved(d_now, *GROW)} from a year earlier")
        if _ok(c_now) and _ok(i_now):
            third += t(f": el consumo privado {f.moved(c_now, *GROW)} y la inversión {f.moved(i_now, *GROW)}.",
                       f": private consumption {f.moved(c_now, *GROW)} and investment {f.moved(i_now, *GROW)}.")
        else:
            third += "."
    page = "actividad"
    url = chart_url(f, page, "chart-gdp")
    rows = [
        Row(t("PIB, frente a un año antes", "GDP, from a year earlier"), [_signed(f, now), _signed(f, _at(yoy, prev))],
            url),
        Row(t("PIB no minero desestacionalizado, frente al trimestre anterior",
              "Non-mining GDP, seasonally adjusted, from the quarter before"),
            [_signed(f, nm_now), _signed(f, _at(nm_sa, prev))], url),
        Row(t("PIB desestacionalizado, frente al trimestre anterior", "GDP, seasonally adjusted, from the quarter before"),
            [_signed(f, sa_now), _signed(f, _at(sa, prev))], url),
        Row(t("Demanda interna, frente a un año antes", "Domestic demand, from a year earlier"),
            [_signed(f, d_now), _signed(f, _at(demand, prev))], chart_url(f, page, "chart-demand")),
        Row(t("Consumo privado, frente a un año antes", "Private consumption, from a year earlier"),
            [_signed(f, c_now), _signed(f, _at(cons, prev))], chart_url(f, page, "chart-gdp-contributions")),
        Row(t("Inversión, frente a un año antes", "Investment, from a year earlier"),
            [_signed(f, i_now), _signed(f, _at(inv, prev))], chart_url(f, page, "chart-gdp-contributions")),
    ]
    period, earlier = f.period(when, "QUARTERLY"), f.period(prev, "QUARTERLY")
    note = t(f"Variaciones frente a un año antes de las series originales y frente al trimestre anterior de las "
             f"desestacionalizadas, como las informa el Banco Central. {earlier}: con las revisiones a la fecha. Ninguna "
             f"encuesta del Banco Central pregunta por el trimestre.",
             f"Changes from a year earlier of the original series and from the quarter before of the seasonally "
             f"adjusted ones, as the Banco Central reports them. {earlier}: with revisions to date. No Banco Central "
             f"survey asks about the quarter.")
    subject = t(f"PIB del {quarter}: {_signed(f, now)} frente a un año antes",
                f"GDP in the {quarter}: {_signed(f, now)} from a year earlier")
    return Content(title=t(f"PIB del {quarter} de {pd.Timestamp(when).year}",
                           f"GDP in the {quarter} of {pd.Timestamp(when).year}"),
                   lede=[x for x in (first, second, third) if x], chips=[], columns=["", period, earlier], rows=rows,
                   note=note, subject=subject, preheader=second or first)


# ---------------------------------------------------------------- the monetary policy meeting


@dataclass
class Meeting:
    day: pd.Timestamp
    level: float  # the rate set, in force from the next day
    before: float
    unanimous: str = ""  # "yes", "no" or "" (not read)
    dissent_bp: float = float("nan")  # what the minority asked for, basis points
    votes: list = field(default_factory=list)  # (role, surname, basis points) when the statement names them


def _meetings(d: Data) -> list[pd.Timestamp]:
    """The meetings the data know: the statements read (Data.rpm) and the calendar's meetings that the policy rate
    already reflects (the Banco Central dates the rate by the day it applies, the day after the meeting)."""
    days = set()
    table = d.rpm()
    if table is not None:
        days |= {pd.Timestamp(x).normalize() for x in table.index}
    tpm = _s(d("tpm"))
    cal = d.calendar
    if tpm is not None and cal is not None and not cal.empty:
        when = pd.to_datetime(cal["date"], errors="coerce")
        rows = cal[cal["release"].map(_fold).str.contains("reunion de politica monetaria", regex=False) & when.notna()]
        for day in pd.to_datetime(rows["date"]):
            if (tpm.index > day).any():
                days.add(pd.Timestamp(day).normalize())
    return sorted(days)


def _meeting(d: Data, day: pd.Timestamp) -> Meeting | None:
    tpm = _s(d("tpm"))
    if tpm is None:
        return None
    _, before = _on_or_before(tpm, day)
    table = d.rpm()
    if table is not None and pd.Timestamp(day) in table.index:
        row = table.loc[pd.Timestamp(day)]
        row = row.iloc[-1] if isinstance(row, pd.DataFrame) else row
        level = float(row["level"])
        if not _ok(before):
            before = level - float(row.get("change_bp") or 0) / 100
        unanimous = str(row.get("unanimous") or "").strip().lower()
        unanimous = unanimous if unanimous in ("yes", "no") else ""
        dissent = row.get("dissent_bp")
        return Meeting(pd.Timestamp(day), level, before, unanimous, float(dissent) if _ok(dissent) else float("nan"),
                       read_votes(row.get("votes")))
    after = tpm[tpm.index > pd.Timestamp(day)]
    if after.empty or not _ok(before):
        return None
    return Meeting(pd.Timestamp(day), float(after.iloc[0]), before)


def _last_move(tpm: pd.Series, day: pd.Timestamp, sign: int) -> pd.Timestamp | None:
    """The last step of the rate in the direction of ``sign`` that took effect on or before ``day``."""
    steps = tpm.diff().dropna()
    steps = steps[(steps != 0) & (steps.index <= pd.Timestamp(day))]
    same = steps[steps > 0] if sign > 0 else steps[steps < 0]
    return same.index[-1] if not same.empty else None


def _eee_month(d: Data, day: pd.Timestamp) -> pd.Timestamp:
    """The Economic Expectations Survey out before the meeting: the month of the last EEE the calendar lists on or
    before the meeting's day, else the meeting's month when the meeting comes after the 12th (the survey comes out
    around the 10th), else the month before."""
    cal = d.calendar
    if cal is not None and not cal.empty:
        when = pd.to_datetime(cal["date"], errors="coerce")
        rows = when[cal["release"].map(_fold).str.contains("expectativas economicas", regex=False) &
                    (when <= day) & (when >= day - pd.Timedelta(days=45))]
        if not rows.empty:
            return rows.max().to_period("M").to_timestamp()
    month = pd.Timestamp(day).to_period("M").to_timestamp()
    return month if pd.Timestamp(day).day > 12 else month - pd.DateOffset(months=1)


ROLES_RUNNING_EN = {"Presidente": "Governor", "Presidenta": "Governor", "Vicepresidente": "Vice Governor",
                    "Vicepresidenta": "Vice Governor", "Consejero": "board member", "Consejera": "board member"}


def _dissenters(f: F, votes: list[tuple[str, str, int]], change_bp: int) -> tuple[str, bool] | None:
    """The members who voted otherwise, named as the statement names them ('el Vicepresidente Naudon'), and whether
    they are more than one, when they all asked for the same thing. None otherwise (the opening then says 'la
    minoría')."""
    others = [(role, name, bp) for role, name, bp in votes if bp != change_bp]
    if not others or len({bp for _, _, bp in others}) > 1 or len(others) == len(votes):
        return None
    if f.es:
        people = [f"{'la' if role.endswith('a') else 'el'} {role} {name}" for role, name, _ in others]
    else:
        people = [f"{ROLES_RUNNING_EN.get(role, role)} {name}" for role, name, _ in others]
    joined = people[0] if len(people) == 1 else ", ".join(people[:-1]) + f.t(" y ", " and ") + people[-1]
    return joined, len(people) > 1


def _rpm(d: Data, f: F, when: pd.Timestamp, day: pd.Timestamp) -> Content | None:
    t = f.t
    m = _meeting(d, day)
    tpm = _s(d("tpm"))
    if m is None or tpm is None:
        return None
    change = round((m.level - m.before) * 100)
    month = f.month_name(day)
    unit = t("puntos base", "basis points")
    if change > 0:
        did = t(f"subió la tasa de política monetaria en {change} {unit}, a {f.pct(m.level, 2)}",
                f"raised the monetary policy rate by {change} {unit}, to {f.pct(m.level, 2)}")
    elif change < 0:
        did = t(f"bajó la tasa de política monetaria en {-change} {unit}, a {f.pct(m.level, 2)}",
                f"cut the monetary policy rate by {-change} {unit}, to {f.pct(m.level, 2)}")
    else:
        did = t(f"mantuvo la tasa de política monetaria en {f.pct(m.level, 2)}",
                f"held the monetary policy rate at {f.pct(m.level, 2)}")
    first = t(f"El Consejo del Banco Central {did}", f"The Banco Central's board {did}")
    if change:
        last = _last_move(tpm, day, 1 if change > 0 else -1)
        if last is not None:
            first += t(f", su primera {'alza' if change > 0 else 'baja'} desde {f.month_name(last)} de {last.year}",
                       f", its first {'rise' if change > 0 else 'cut'} since {f.month_name(last)} {last.year}")
    first += "."
    eof = _s(d("eof_tpm"))
    rounds = eof[(eof.index <= day) & (eof.index >= day - pd.Timedelta(days=EOF_DAYS))] if eof is not None else None
    eof_day = rounds.index[-1] if rounds is not None and not rounds.empty else None
    eof_value = float(rounds.iloc[-1]) if eof_day is not None else float("nan")
    eee_month = _eee_month(d, day)
    eee_value = _at(_s(d("eee_tpm_next")), eee_month)
    surveys = []  # (name, value)
    if _ok(eee_value):
        surveys.append((t(f"la Encuesta de Expectativas Económicas de {f.month_name(eee_month)}",
                          f"the {f.month_name(eee_month)} Economic Expectations Survey"), eee_value))
    if eof_day is not None:
        surveys.append((t(f"la Encuesta de Operadores Financieros del {f.long_day(eof_day, weekday=False, year=False)}",
                          f"the Financial Traders' Survey of {f.long_day(eof_day, weekday=False, year=False)}"),
                        eof_value))
    second = ""
    if surveys and len({round(v, 2) for _, v in surveys}) == 1:
        value = surveys[0][1]
        names = t(" y ", " and ").join(n for n, _ in surveys)
        verb = t("esperaban" if len(surveys) > 1 else "esperaba", "expected")
        if abs(value - m.before) < 1e-9:
            second = t(f"Las medianas de {names} {verb} que se mantuviera en {f.pct(value, 2)}." if len(surveys) > 1
                       else f"La mediana de {names} esperaba que se mantuviera en {f.pct(value, 2)}.",
                       f"The medians of {names} expected it to stay at {f.pct(value, 2)}." if len(surveys) > 1
                       else f"The median of {names} expected it to stay at {f.pct(value, 2)}.")
        else:
            second = t(f"Las medianas de {names} esperaban {f.pct(value, 2)}." if len(surveys) > 1
                       else f"La mediana de {names} esperaba {f.pct(value, 2)}.",
                       f"The medians of {names} expected {f.pct(value, 2)}." if len(surveys) > 1
                       else f"The median of {names} expected {f.pct(value, 2)}.")
    elif surveys:
        parts = [t(f"la mediana de {n} esperaba {f.pct(v, 2)}", f"the median of {n} expected {f.pct(v, 2)}")
                 for n, v in surveys]
        second = _cap(t(" y ", " and ").join(parts)) + "."
    third = ""
    if m.unanimous == "yes":
        third = t("La decisión fue unánime.", "The decision was unanimous.")
    elif m.unanimous == "no":
        third = t("La decisión no fue unánime.", "The decision was not unanimous.")
        ask = m.dissent_bp
        if _ok(ask) and round(ask) != change:
            if round(ask) == 0:
                wish = t("por mantenerla", "to hold it")
            else:
                size = f.num(abs(ask), 0)
                wish = t(f"por {'subirla' if ask > 0 else 'bajarla'} {size} {unit}",
                         f"to {'raise' if ask > 0 else 'cut'} it by {size} {unit}")
            third = t(f"La decisión no fue unánime: la minoría votó {wish}.",
                      f"The decision was not unanimous: the minority voted {wish}.")
            named = _dissenters(f, m.votes, change)
            if named:
                who, many = named
                third = t(f"La decisión no fue unánime: {who} {'votaron' if many else 'votó'} {wish}.",
                          f"The decision was not unanimous: {who} voted {wish}.")
    expected = surveys[-1][1] if surveys else float("nan")  # the EOF, the latest survey, when there is one
    gap = (m.level - expected) * 100 if _ok(expected) else float("nan")
    page = "mercados"
    path = chart_url(f, page, "chart-policy-path")
    start = pd.Timestamp(day) + pd.Timedelta(days=1)
    rows = [Row(t(f"TPM decidida, desde el {f.short_day(start)}", f"Rate set, from {f.short_day(start)}"),
                [f.pct(m.level, 2)], chart_url(f, page, "chart-tpm-history")),
            Row(t("TPM antes de la reunión", "Rate before the meeting"), [f.pct(m.before, 2)],
                chart_url(f, page, "chart-tpm-history"))]
    if _ok(eee_value):
        rows.append(Row(t(f"Esperada: Encuesta de Expectativas Económicas de {f.month_name(eee_month)}",
                          f"Expected: {f.month_name(eee_month)} Economic Expectations Survey"), [f.pct(eee_value, 2)],
                        path))
    if eof_day is not None:
        rows.append(Row(t(f"Esperada: Encuesta de Operadores Financieros del {f.short_day(eof_day)}",
                          f"Expected: Financial Traders' Survey of {f.short_day(eof_day)}"), [f.pct(eof_value, 2)], path))
    # The swaps of the meeting's own day or none: an earlier day's rate is not shown in its place.
    missing = False
    for key, es, en in (("spc_90d", "Swap promedio cámara a 90 días", "90-day interbank swap"),
                        ("spc_360d", "Swap promedio cámara a 360 días", "360-day interbank swap")):
        swap_day, value = _on_or_before(_s(d(key)), day)
        if swap_day is not None and _ok(value) and swap_day == pd.Timestamp(day).normalize():
            rows.append(Row(t(f"{es}, {f.short_day(swap_day)}", f"{en}, {f.short_day(swap_day)}"), [f.pct(value, 2)],
                            path))
        else:
            missing = True
    note = t("Esperada: la mediana de la tasa que cada encuesta del Banco Central esperaba para esta reunión. Swaps: la "
             "tasa del día de la reunión, que el mercado fija antes del comunicado de las 18:00.",
             "Expected: the median rate each Banco Central survey expected for this meeting. Swaps: the rate on the "
             "meeting's day, which the market sets before the 6:00 p.m. statement.")
    if missing:
        note += t(" Los swaps de ese día no estaban publicados cuando se armó este correo.",
                  " That day's swaps were not out when this email was built.")
    verb = (t("sube", "rises") if change > 0 else t("baja", "falls")) if change else t("se mantiene", "holds")
    size = t(f" {abs(change)} pb,", f" {abs(change)} bp,") if change else ""
    subject = t(f"RPM de {month}: la TPM {verb}{size} {'a' if change else 'en'} {f.pct(m.level, 2)}",
                f"{_cap(month)} meeting: the policy rate {verb}{size} {'to' if change else 'at'} {f.pct(m.level, 2)}")
    return Content(title=t(f"Reunión de {month}", f"{_cap(month)} meeting"), lede=[x for x in (first, second, third) if x],
                   chips=[_chip(f, gap, "bp")] if _ok(gap) else [], columns=["", t("Tasa", "Rate")], rows=rows,
                   note=note, subject=subject, preheader=second or first)


# ---------------------------------------------------------------- the kinds

BCCH_SOURCE = ("Fuente: Banco Central de Chile.", "Source: Banco Central de Chile.")
# Each kind's charts, in the order the email shows them. A decomposition among them shows its last three years, as in
# every email (chilometro.mail.images.STACK_YEARS).
KINDS: dict[str, Kind] = {
    "ipc": Kind("ipc", "cpi_var", "precios al consumidor", "INE", "inflacion",
                (Figure("inflacion", "chart-cpi-contributions"), Figure("inflacion", "chart-inflation-pace"),
                 Figure("inflacion", "chart-underlying-median")),
                ("Fuentes: INE y Banco Central de Chile.", "Sources: INE and Banco Central de Chile."), _cpi, "08:00"),
    "imacec": Kind("imacec", "imacec", "imacec", "BCCh", "actividad",
                   (Figure("actividad", "chart-imacec-sectors"), Figure("actividad", "chart-gdp-tracker-yoy"),
                    Figure("actividad", "chart-imacec-levels")),
                   BCCH_SOURCE, _imacec, "08:30"),
    "empleo": Kind("empleo", "unemployment_nsa", "empleo nacional", "INE", "empleo",
                   (Figure("empleo", "chart-employment-category"), Figure("empleo", "chart-unemployment-age"),
                    Figure("empleo", "chart-unemployment-rise")),
                   ("Fuentes: INE y Banco Central de Chile.", "Sources: INE and Banco Central de Chile."), _jobs, "09:00"),
    "pib": Kind("pib", "gdp_q", "cuentas nacionales trimestrales", "BCCh", "actividad",
                (Figure("actividad", "chart-gdp-contributions"), Figure("actividad", "chart-national-income-level"),
                 Figure("actividad", "chart-recession-gdp")), BCCH_SOURCE, _gdp, "08:30"),
    "rpm": Kind("rpm", "tpm", "reunion de politica monetaria", "BCCh", "mercados",
                (Figure("mercados", "chart-policy-path"), Figure("mercados", "chart-rules-expected"),
                 Figure("internacional", "chart-peer-policy")), BCCH_SOURCE, _rpm, "18:00"),
}
PAGES = {"inflacion": ("Inflación", "Inflation"), "actividad": ("Actividad", "Activity"), "empleo": ("Empleo", "Jobs"),
         "mercados": ("Mercados", "Markets")}


def names() -> dict[str, tuple[str, str]]:
    """Each kind's name as its reader list gives it (registry/mail_lists.csv): 'Al publicarse: IPC'."""
    from chilometro.mail.readers import load_lists

    lists = load_lists(everything=True)
    return {key: (lists[key]["name_es"], lists[key]["name_en"]) for key in KINDS if key in lists}


def web(kind: str) -> str:
    """Where a kind's web copies are published: <web><date>/ (Spanish) and <web><date>/en/."""
    return SITE + f"correo/{kind}/"


# ---------------------------------------------------------------- which release


def _measure(d: Data, key: str) -> pd.Series | None:
    return {"ipc": lambda: _s(d("cpi_var")), "imacec": lambda: _yoy(d, "imacec"),
            "empleo": lambda: _s(d("unemployment_nsa")), "pib": lambda: _yoy(d, "gdp_q")}[key]()


def release_of(d: Data, key: str, day=None) -> tuple[pd.Timestamp, pd.Timestamp] | None:
    """The observation an email of ``key`` is about and the day it came out: the latest the data have, or the one
    released on ``day``. For the meeting, the meeting's day both times."""
    kind = KINDS[key]
    if key == "rpm":
        days = _meetings(d)
        if day is not None:
            days = [x for x in days if x == pd.Timestamp(day).normalize()]
        return (days[-1], days[-1]) if days else None
    measure = _measure(d, key)
    if measure is None or measure.empty:
        return None
    for when in reversed(list(measure.index[-8:])):
        released, _how = d.releases.lookup(kind.series, pd.Timestamp(when), d.freq(kind.series) or "MONTHLY")
        if released is None:
            continue
        released = pd.Timestamp(released).normalize()
        if day is None or released == pd.Timestamp(day).normalize():
            return pd.Timestamp(when), released
    return None


def _entries(d: Data, kind: Kind) -> pd.DataFrame:
    cal = d.calendar
    if cal is None or cal.empty:
        return pd.DataFrame(columns=["when", "time"])
    found = cal[cal["release"].map(_fold).str.contains(kind.pattern, regex=False)].copy()
    found["when"] = pd.to_datetime(found["date"], errors="coerce")
    return found.dropna(subset=["when"]).sort_values("when")


def release_time(d: Data, kind: Kind, day: pd.Timestamp) -> str:
    """The release's time on ``day`` from the calendar ('8:00'), else its usual time."""
    found = _entries(d, kind)
    found = found[found["when"] == pd.Timestamp(day).normalize()]
    text = str(found.iloc[0].get("time") or "") if not found.empty else ""
    return clock(text if text[:2].isdigit() else kind.time)  # formatted for the reader by ``hour``


def next_release(d: Data, f: F, kind: Kind, after: pd.Timestamp) -> str:
    """'Próxima publicación: jueves 7 de enero de 2027, 8:00.' from the calendar, or "" when it has none yet."""
    found = _entries(d, kind)
    found = found[found["when"] > pd.Timestamp(after).normalize()]
    if found.empty:
        return ""
    entry = found.iloc[0]
    at = hour(f, str(entry.get("time") or ""))
    where = f.t(f", {at}, hora de Santiago", f", {at} Santiago time") if at[:1].isdigit() else ""
    day = f.long_day(entry["when"]) + where
    if kind.key == "rpm":
        return f.t(f"Próxima reunión: decisión el {day}.", f"Next meeting: decision on {day}.")
    return f.t(f"Próxima publicación: {day}.", f"Next release: {day}.")


# ---------------------------------------------------------------- what the charts and the meeting add


def _tracker_points(d: Data, f: F) -> list[str]:
    """The GDP tracker over 12 months, for its chart of 12-month changes (the site's panel reads both of its charts):
    what the IMACEC out so far implies for the quarter against a year earlier, and how the last published quarter's
    GDP compared with the IMACEC of its months."""
    from chilometro.site.trackers import gdp_tracker

    track = gdp_tracker(d)
    if track is None or not _ok(track.get("yoy")):
        return []
    t = f.t
    quarter = f.period(track["quarter"], "QUARTERLY")
    months = int(track["months"])
    value = track["yoy"]
    size = f.pct(abs(value), 1)
    if f.num(abs(value), 1).strip("0.,") == "":
        level = t("igual al de un año antes", "the same as a year earlier")
    else:
        level = t(f"{size} {'más alto' if value > 0 else 'más bajo'} que un año antes",
                  f"{size} {'higher' if value > 0 else 'lower'} than a year earlier")
    if track.get("published"):
        first = t(f"El PIB del {quarter} ya está publicado: {f.moved(value, GROW[0], GROW[1])} en 12 meses.",
                  f"GDP for {quarter} is already out: it {f.moved(value, GROW[0], GROW[1])} over 12 months.")
    elif months >= 3:
        first = t(f"Con los 3 meses del {quarter} publicados, el Imacec implica un PIB {level}.",
                  f"With the 3 months of {quarter} out, the IMACEC implies GDP {level}.")
    else:
        last_month = f.month_name(track["last_month"])  # a month of the quarter just named
        first = t(f"Con {months} de los 3 meses del {quarter} publicados, el Imacec implica un PIB {level}, si los meses "
                  f"que faltan crecen frente a un año antes lo mismo que {last_month}.",
                  f"With {months} of the 3 months of {quarter} out, the IMACEC implies GDP {level}, if the missing months "
                  f"grow as much against a year earlier as {last_month} did.")
    out = [first]
    official, tracked = track.get("official_yoy"), track.get("imacec_yoy")
    if official is not None and not official.empty and tracked is not None:
        q = official.index[-1]
        gdp, imacec = float(official.iloc[-1]), float(tracked.get(q, float("nan")))
        if q != track["quarter"] and _ok(imacec):
            when = f.period(q, "QUARTERLY")
            gdp_moved, imacec_moved = f.moved(gdp, GROW[0], GROW[1]), f.moved(imacec, GROW[0], GROW[1])
            if gdp_moved == imacec_moved:
                out.append(t(f"En el {when}, el PIB oficial {gdp_moved} en 12 meses, lo mismo que el Imacec de esos "
                             f"tres meses.",
                             f"In {when}, official GDP {gdp_moved} over 12 months, as did the IMACEC for those three "
                             f"months."))
            else:
                out.append(t(f"En el {when}, el PIB oficial {gdp_moved} en 12 meses y el Imacec de esos tres meses "
                             f"{imacec_moved}.",
                             f"In {when}, official GDP {gdp_moved} over 12 months and the IMACEC for those three months "
                             f"{imacec_moved}."))
    return out


ROLES_EN = {"Presidente": "Governor", "Presidenta": "Governor", "Vicepresidente": "Vice Governor",
            "Vicepresidenta": "Vice Governor", "Consejero": "Board member", "Consejera": "Board member"}


def _statement_row(d: Data, day: pd.Timestamp) -> pd.Series | None:
    """The meeting's row in the statements' table (data/bcch/rpm.csv), None before its statement is read."""
    table = d.rpm()
    if table is None or pd.Timestamp(day) not in table.index:
        return None
    row = table.loc[pd.Timestamp(day)]
    return row.iloc[-1] if isinstance(row, pd.DataFrame) else row


def _vote_rows(f: F, votes: list[tuple[str, str, int]], change_bp: int) -> list[Row]:
    """The vote by name as the statement gives it, a split decision only: each member's role and surname and what they
    voted for, the votes that differ from the decision in bold."""
    if len(votes) < 2 or all(bp == change_bp for _, _, bp in votes):
        return []
    rows = []
    for role, name, bp in votes:
        if bp == 0:
            what = f.t("Mantener", "Hold")
        else:
            what = f.t(f"{'Subir' if bp > 0 else 'Bajar'} {abs(bp)} pb", f"{'Raise' if bp > 0 else 'Cut'} {abs(bp)} bp")
        rows.append(Row(f.t(f"{role} {name}", f"{ROLES_EN.get(role, role)} {name}"), [what], strong=bp != change_bp))
    return rows


# The Banco Central's policy calendar (registry/policy_calendar.csv, through the calendar): what each entry is called in
# the dates after a meeting, by its folded name.
POLICY_EVENTS = (("informe de politica monetaria", ("Informe de Política Monetaria", "Monetary Policy Report")),
                 ("informe de estabilidad financiera", ("Informe de Estabilidad Financiera", "Financial Stability Report")),
                 ("reunion de politica financiera", ("Comunicado de la Reunión de Política Financiera",
                                                     "Financial Policy Meeting statement")),
                 ("reunion de politica monetaria", ("Decisión de la próxima reunión", "The next meeting's decision")))


def _when(f: F, moment: pd.Timestamp, day: pd.Timestamp, time: str = "") -> str:
    """'Miércoles 23 de diciembre, 8:30' (the year when it is not the meeting's)."""
    text = _cap(f.long_day(moment, year=moment.year != pd.Timestamp(day).year))
    return f"{text}, {hour(f, time)}" if time[:1].isdigit() else text


def _meeting_dates(d: Data, f: F, day: pd.Timestamp, row: pd.Series | None) -> list[Row]:
    """What follows a meeting, in order, up to the next meeting's decision: the minutes, on the day and hour its
    statement gives, and the Banco Central's policy reports and meetings from the calendar."""
    day = pd.Timestamp(day).normalize()
    found: list[tuple[pd.Timestamp, Row]] = []
    minutes = pd.to_datetime(row.get("minutes_at"), errors="coerce") if row is not None else pd.NaT
    if pd.notna(minutes) and minutes.normalize() > day:
        found.append((minutes, Row(_when(f, minutes, day, minutes.strftime("%H:%M")),
                                   [f.t("Minuta de esta reunión", "This meeting's minutes")])))
    cal = d.calendar
    if cal is not None and not cal.empty:
        when = pd.to_datetime(cal["date"], errors="coerce")
        names = cal["release"].astype(str).map(_fold)
        last = None
        for i in when[when > day].sort_values().index:
            name = next((label for pattern, label in POLICY_EVENTS if pattern in names[i]), None)
            if name is None:
                continue
            time = str(cal.loc[i].get("time") or "").strip()
            hours = int(time.split(":")[0]) if time[:1].isdigit() else 0
            found.append((when[i] + pd.Timedelta(hours=hours), Row(_when(f, when[i], day, time), [f.t(*name)])))
            if "reunion de politica monetaria" in names[i]:
                last = when[i]
                break
        if last is not None:
            found = [(moment, r) for moment, r in found if moment.normalize() <= last]
    return [r for _, r in sorted(found, key=lambda x: x[0])]


# ---------------------------------------------------------------- the email


def build_release(d: Data, lang: str, key: str, day=None, site=None, emails_dir=None) -> Flash | None:
    """The email of kind ``key`` (KINDS) for the release on ``day`` (default: the latest the data have), in ``lang``
    ("es" or "en"), with each chart's title and reading from the built ``site``, and the text written with AI from
    reading.json in the issue's folder under ``emails_dir`` (emails/<kind>/<date>/), when there is one. None when the
    data have no such release."""
    kind = KINDS[key]
    found = release_of(d, key, day)
    if found is None:
        return None
    when, released = found
    f = F(ES if lang == "es" else EN, today=released)
    t = f.t
    content = kind.build(d, f, when, released)
    if content is None:
        return None
    at = hour(f, release_time(d, kind, released))
    who = t(*SOURCES.get(kind.source, (kind.source, kind.source)))
    if key == "rpm":
        published = t(f"Comunicado de las {at}", f"Statement at {at}")
    else:
        published = t(f"Publicado por {who} a las {at}", f"Released by {who} at {at}") if at else \
            t(f"Publicado por {who}", f"Released by {who}")
    name = t(*names().get(key, (key, key)))
    stamp = released.strftime("%Y-%m-%d")
    page = t(*PAGES[kind.page])
    labels = {
        "brand": SITE_NAME, "tagline": t(*SUBTITLE), "web": t("Leer en la web", "Read on the web"),
        "figures": t("Las cifras", "The figures"), "charts": t("En gráficos", "In charts"),
        "see": t("Ver en Chilómetro", "See it on Chilómetro"), "methods": t("Detalles en Métodos", "Details in Methods"),
        "page": t(f"Todo sobre {page.lower()} en Chilómetro", f"More on {page.lower()} on Chilómetro")
        if kind.page != "mercados" else t("La política monetaria en Chilómetro", "Monetary policy on Chilómetro"),
        "dash": DASH,
        "unsubscribe_list": t("Darte de baja de este correo", "Unsubscribe from this email"),
        "unsubscribe_all": t("de todos", "from all"),
        "manage": t("cambiar tus correos y el idioma", "change your emails and language"),
        "unsubscribe_all_long": t("Darte de baja de todos los correos de Chilómetro", "Unsubscribe from all Chilómetro emails"),
        "manage_long": t("Cambiar tus correos y el idioma", "Change your emails and language"),
        "forwarded": t("¿Te lo reenviaron?", "Forwarded to you?"),
        "subscribe": t("Suscríbete en Chilómetro", "Subscribe on Chilómetro"),
        "votes": t("Cómo votó el Consejo", "How the board voted"), "member": t("Integrante", "Member"),
        "vote": t("Voto", "Vote"), "dates": t("Próximas fechas", "Coming up"),
        "statement": t("Lo que dice el comunicado", "What the statement says"),
        "statement_tag": t("Resumido con IA", "Summarized with AI"),
        "read_statement": t("Leer el comunicado", "Read the statement (in Spanish)"),
        "reading": t("Lectura", "Our reading"),
        "reading_tag": t("Escrita con IA a partir de las cifras de este correo", "Written with AI from this email's figures"),
    }
    picks = []
    for fig in kind.figures:
        pick = _pick(f, fig, site)
        if fig.chart == "chart-gdp-tracker-yoy":  # the panel reads both of the tracker's charts: this one is over 12 months
            pick.points = _tracker_points(d, f) or pick.points
        picks.append(pick)
    paragraphs, declared = [], []
    if emails_dir is not None:
        paragraphs, declared = ai_text.load(issue_dir(Path(emails_dir), key, stamp) / "reading.json", key, lang)
    votes, dates, statement_url = [], [], ""
    if key == "rpm":
        row = _statement_row(d, released)
        if row is not None:
            change = row.get("change_bp")
            votes = _vote_rows(f, read_votes(row.get("votes")), int(change) if _ok(change) else 0)
            url = str(row.get("url") or "")
            statement_url = url if url.startswith("https://") else ""
        dates = _meeting_dates(d, f, released, row)
    statement = paragraphs if key == "rpm" and statement_url else []
    reading = paragraphs if key != "rpm" else []
    review = t("Puede contener errores. Para corregir algo, responde este correo.",
               "It may contain mistakes. To correct something, reply to this email.")
    if reading:
        ai_line = t("Las cifras, la tabla y los gráficos los escribe el código de Chilómetro a partir de datos públicos. "
                    "La lectura está escrita con IA a partir de esas cifras, sin revisión humana antes del envío. ",
                    "The figures, the table and the charts come from Chilómetro's code and public data. The reading "
                    "is written with AI from those figures, without human review before sending. ") + review
    elif statement:
        ai_line = t("Este correo describe la decisión y no anticipa las próximas. El resumen del comunicado está escrito "
                    "con IA, sin revisión humana antes del envío. ",
                    "This email describes the decision and does not anticipate the next ones. The statement's summary "
                    "is written with AI, without human review before sending. ") + review
    else:
        ai_line = t("Escrito con IA a partir de datos públicos, sin revisión humana antes del envío. ",
                    "Written with AI from public data, without human review before sending. ") + review
    footer = [
        t(f"Recibes {name} porque te suscribiste en Chilómetro.", f"You get {name} because you subscribed on Chilómetro."),
        ai_line,
        t(f"{kind.sources[0]} Las transformaciones son de Chilómetro. No es asesoría financiera.",
          f"{kind.sources[1]} Transformations are Chilómetro's. Not financial advice."),
        t("Chilómetro es un proyecto de Hriday Karnani.", "Chilómetro is a project by Hriday Karnani."),
    ]
    dateline = _cap(f.long_day(released))
    return Flash(lang=lang, kind=key, issue=stamp, subject=content.subject, preheader=content.preheader, kicker=name,
                 title=content.title, dateline=dateline, lede=[" ".join(content.lede)],
                 chips=[*content.chips, published], columns=content.columns, rows=content.rows,
                 table_note=content.note, picks=picks,
                 next_release="" if dates else next_release(d, f, kind, released),
                 page_url=chart_url(f, kind.page, ""), web_url=web(key) + stamp + ("/" if f.es else "/en/"),
                 site_url=SITE + ("?lang=en" if not f.es else ""), labels=labels, footer=footer, votes=votes,
                 dates=dates, reading=reading, statement=statement, statement_url=statement_url,
                 declared=declared if statement else [])


# How far back the status looks for a release whose email is not kept: one that both runs of its day missed is caught
# later, a Friday's on Monday or, after a Monday holiday, on Tuesday.
RECENT_DAYS = 4


@dataclass
class Status:
    """Where a release email stands on a day: the calendar's time for a release of its kind that day (empty when the
    calendar lists none), the day of its latest release the data have from the last RECENT_DAYS days (None without
    one), and whether that release's issue and its text written with AI are kept."""

    kind: str
    calendar: str
    released: pd.Timestamp | None
    kept: bool
    reading: bool

    @property
    def todo(self) -> bool:
        return self.released is not None and not self.kept


def status(d: Data, day, emails_dir, recent: int = RECENT_DAYS) -> list[Status]:
    """Each kind's Status on ``day`` (scripts/release_status.py, for the scheduled task that writes the texts)."""
    day = pd.Timestamp(day).normalize()
    out = []
    for key, kind in KINDS.items():
        found = _entries(d, kind)
        found = found[found["when"] == day]
        text = str(found.iloc[0].get("time") or "") if not found.empty else ""
        time = (clock(text) if text[:2].isdigit() else "listed") if not found.empty else ""
        released = next((x for x in pd.date_range(end=day, periods=recent + 1)[::-1]
                         if release_of(d, key, x) is not None), None)
        folder = issue_dir(Path(emails_dir), key, f"{released:%Y-%m-%d}") if released is not None else None
        out.append(Status(key, time, released, folder is not None and (folder / "meta.json").exists(),
                          folder is not None and (folder / "reading.json").exists()))
    return out


def latest_day(d: Data, key: str) -> pd.Timestamp | None:
    """The day of the latest release of ``key`` the data have."""
    found = release_of(d, key)
    return found[1] if found is not None else None


__all__ = ["KINDS", "RECENT_DAYS", "Flash", "Status", "build_release", "latest_day", "release_of", "status", "web"]
