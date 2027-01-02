"""The evening close, "Cierre de mercados", for business days in the evening, Santiago time.

It holds the day's markets in Chile and the world, each row with its change over one day, one week (seven days
before) and the year; a short lede on the day's moves; the day's news, from the news step's file when there is one
(``news.json`` in the issue's folder); one chart of the site; the day's releases that update the site, with the figure
before and the survey; and the next day's releases.

It is built from the site's data like the weekly (chilometro.mail.weekly), whose parts it reuses: the market rows and
their changes, the releases, the coming releases, the chart's title, note and reading. Every number is computed here
and formatted through F, so both languages carry the same figures. A row whose last value is older than the day's
carries its own market day in brackets. The text describes what the numbers did and never forecasts a policy decision
(CLAUDE.md rule 13).

Every row is a close of its market's last trading day on or before the day (chilometro.mail.fresh): a row without it
is left out and named in the note, never shown with an older value. The 10-year rates are the swaps, in pesos and in UF,
which the Banco Central posts that evening, not the bonds, whose yields come a business day later, and the EMBI, posted
one or two business days later, is on the site only. Four markets close after their official figures can reach the
close: the Santiago exchange posts the IPSA's bulletin the next morning, FRED posts the S&P 500 late at night, Cboe
updates the VIX near midnight and the US EIA posts WTI's spot price once a week. The news step gives their day's close
as a news report gave it (``closes`` in ``news.json``), which counts once it agrees with the market's value on its
previous trading day (chilometro.mail.press): the row then names the outlet. The official figure replaces it on the
site once it arrives.

The chart of the day is, in this order: a chart of a release out that day whose figure was unusual (as the weekly
judges it, ``INTEREST`` standard deviations or more); the market chart whose series moved most that day against its
daily moves since 2010, when the move was that unusual; else the market charts in turn, the one drawn longest ago in
the closes and the weekly first.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from chilometro.mail import press as reports
from chilometro.mail import weekly as w
from chilometro.mail.fresh import previous_trading_day
from chilometro.mail.weekly import (
    CHILE,
    DASH,
    INTEREST,
    RELEASE_FIGURES,
    SPECS,
    WORLD,
    Coming,
    Figure,
    Market,
    MarketGroup,
    Pick,
    Release,
    _embig_chile,
    _ok,
    _pick,
    _s,
    calm,
    chart_history,
    coming_rows,
    market_table,
    markets_note,
    release_rows,
    row_series,
    weekday_day,
)
from chilometro.site.brand import NAME as SITE_NAME
from chilometro.site.brand import SUBTITLE
from chilometro.site.data import Data
from chilometro.site.fmt import EN, ES, SITE, F

KIND = "cierre"  # emails/cierre/<date>/ and correo/cierre/<date>/ on the site
WEB = SITE + "correo/cierre/"
NAME = ("Cierre de mercados", "Market close")  # as the list in registry/mail_lists.csv
WAIT_CLOSES = 10  # business days: a chart drawn in the closes or the weekly that recently waits, while another can go
NEXT_DAYS = 10  # how far ahead to look for the next day with releases
MAX_NEWS = 5
PRESS_KEYS = reports.PRESS_KEYS  # the rows whose day's close may come from a news report (news.json, "closes")
PressClose = reports.PressClose
load_press = reports.load


# ---------------------------------------------------------------- the email's parts


@dataclass
class NewsItem:
    text: str
    outlet: str
    url: str
    figures: list[str] = field(default_factory=list)  # the numbers the text quotes, for the guard


@dataclass
class Close:
    lang: str
    issue: str  # the market day it closes, ISO
    subject: str
    preheader: str
    kicker: str
    dateline: str
    lede: list[str]
    news: list[NewsItem]
    news_note: str
    chile: list[MarketGroup]
    world: list[MarketGroup]
    markets_note: str
    pick: Pick | None
    releases: list[Release]
    also: str
    releases_note: str
    coming: list[Coming]
    coming_note: str
    web_url: str
    site_url: str
    labels: dict[str, str] = field(default_factory=dict)
    footer: list[str] = field(default_factory=list)
    template: str = "close"  # site/templates/mail/close.html.j2 and close.txt.j2
    press: dict[str, str] = field(default_factory=dict)  # market key -> outlet, for the rows the press closed
    warnings: list[str] = field(default_factory=list)  # for the build's log: press closes left out, and why
    left_out: list[str] = field(default_factory=list)  # rows with no value for their market's last trading day

    @property
    def picks(self) -> list[Pick]:
        """The chart as a list: the build script draws every email's charts alike."""
        return [self.pick] if self.pick is not None else []

    @property
    def any_survey(self) -> bool:
        return any(r.has_survey for r in self.releases)

    def strings(self) -> list[str]:
        """Every text the code wrote from the data, and the news items' declared figures, for the guard's number check:
        a news item's text may quote only the figures its item declares."""
        out = [self.subject, self.preheader, self.kicker, self.dateline, self.news_note, self.markets_note, self.also,
               self.releases_note, self.coming_note, *self.lede, *self.labels.values(), *self.footer, *MARKET_NAMES]
        for item in self.news:
            out += [item.outlet, *item.figures]
        for g in self.chile + self.world:
            out.append(g.title)
            for row in g.rows:
                out += [row.label, row.dated, row.value, row.week.text, row.year.text]
                if row.day is not None:
                    out.append(row.day.text)
        for p in self.picks:
            out += [p.title, p.reading, p.alt, p.kicker, p.what, *p.points]
        for r in self.releases:
            out += [r.title, r.meta, r.survey, r.reading, r.before_period, *r.value, *r.before]
        for c in self.coming:
            out += [c.day, c.time, c.title, c.source, c.before, c.survey]
        return [s for s in out if s]


# ---------------------------------------------------------------- business days


def business_day(day) -> bool:
    """A weekday that is neither a public holiday nor a bank holiday in Chile (the holidays package: December 31 is a
    bank holiday, when the banks and the exchange close and the Banco Central computes no observed dollar): the days
    the close goes out."""
    import holidays

    day = pd.Timestamp(day)
    return day.weekday() < 5 and day.date() not in holidays.Chile(years=day.year, categories=("public", "bank"))


def latest_close(today) -> pd.Timestamp:
    """The business day on or before ``today``."""
    day = pd.Timestamp(today).normalize()
    while not business_day(day):
        day -= pd.Timedelta(days=1)
    return day


def next_business_day(day) -> pd.Timestamp:
    day = pd.Timestamp(day).normalize() + pd.Timedelta(days=1)
    while not business_day(day):
        day += pd.Timedelta(days=1)
    return day


# ---------------------------------------------------------------- markets


def _compensation_10y(d: Data) -> pd.Series | None:
    """The 10-year swap in pesos less the one in UF, on the days both were posted: inflation compensation the same
    evening (the bonds' comes a business day later)."""
    nominal, real = _s(d("spc_10y")), _s(d("spc_10y_uf"))
    if nominal is None or real is None:
        return None
    both = pd.concat([nominal, real], axis=1, join="inner").dropna()
    return _s(both.iloc[:, 0] - both.iloc[:, 1]) if not both.empty else None


def _rate(key: str, label: tuple[str, str], chart: str) -> Market:
    return Market(key, label, lambda d: _s(d(key)), "bp", 2, "mercados", chart, suffix="%", inverted=True)


CLOSE_CHILE = [
    CHILE[0],  # the observed dollar, the IPSA and copper, as in the weekly
    (("Tasas", "Rates"), [
        # On the market's day, as the observed dollar: on a meeting's evening the rate it set, which applies from the
        # next business day, once the Banco Central's database has it.
        Market("tpm", ("Tasa de política monetaria", "Monetary policy rate"), lambda d: _s(d.market("tpm")), "bp", 2,
               "mercados", "chart-tpm-history", suffix="%", inverted=True, dated=False),
        _rate("spc_360d", ("Swap a 360 días", "360-day swap"), "chart-policy-path"),
        _rate("spc_2y", ("Swap a 2 años", "2-year swap"), "chart-policy-path"),
        _rate("spc_10y", ("Swap a 10 años", "10-year swap"), "chart-10y-parts"),
        _rate("spc_10y_uf", ("Swap en UF a 10 años, real", "10-year UF swap, real"), "chart-10y-parts"),
        Market("comp10", ("Compensación inflacionaria a 10 años", "10-year inflation compensation"), _compensation_10y,
               "bp", 2, "mercados", "chart-10y-parts", suffix="%", inverted=True),
    ]),
]
CLOSE_WORLD = WORLD
# The markets' names, which the news may use even on a day a row is missing ("S&P 500", "Tesoro a 10 años").
MARKET_NAMES = [name for groups in (CLOSE_CHILE, CLOSE_WORLD) for _, markets in groups for m in markets for name in m.label]


def _market(key: str) -> Market | None:
    return next((m for groups in (CLOSE_CHILE, CLOSE_WORLD) for _, markets in groups for m in markets if m.key == key),
                None)


def close_groups(d: Data, f: F, groups, day, year_ref, today: dict | None = None, emails_dir=None) -> w.Table:
    """The close's tables (weekly.market_table with the 1 día column): each row's change over its market's last day,
    against its last value on or before seven days before its own day (1 semana) and against the last value of last
    year (En el año). ``today`` holds the day's closes from the news reports (news.json's ``closes``)."""
    return market_table(d, f, groups, day, year_ref, None, today, emails_dir, one_day=True)


def _on_the_day(d: Data, key: str, day, today: dict | None = None, emails_dir=None) -> tuple[float, float] | None:
    """A market's value on ``day`` and its change over the market's last day, in percent, or None when the series has
    no value dated that day (the lede then says nothing of it). A report's close that checks out counts as the day's
    value, and its change is the one the report gave when the series lacks the market's previous trading day."""
    m = _market(key)
    if m is None:
        return None
    s, used, _ = row_series(d, m, day, today, emails_dir)
    day = pd.Timestamp(day)
    if s is None or day not in s.index:
        return None
    value = float(s.loc[day])
    earlier = s[s.index < day]
    if earlier.empty or not _ok(value):
        return None
    before = float(earlier.iloc[-1])
    if used is not None and earlier.index[-1] < previous_trading_day(m.calendar, day):
        before = w._reported_before(used)
    if before is None or not _ok(before) or not before:
        return None
    return value, (value / before - 1) * 100


UP_DOWN = (("subió", "bajó", "no varió"), ("rose", "fell", "was unchanged"))


def lede(d: Data, f: F, day, today: dict | None = None, emails_dir=None) -> list[str]:
    """The day's moves as one paragraph (a list of one, or none): the observed dollar the Banco Central computed with
    the day's trades, then the IPSA, copper and the S&P 500, each only when it has a value dated that day. The verbs
    follow the signs as printed."""
    t = f.t
    out = []
    dollar = _on_the_day(d, "usd", day)
    if dollar is not None:
        value, change = dollar
        moved = f.moved(change, *UP_DOWN)
        level = f"${f.num(value, 2)}"
        if "%" in moved:
            out.append(t(f"El dólar observado {moved}, a {level}.", f"The observed dollar {moved}, to {level}."))
        else:
            out.append(t(f"El dólar observado {moved}, en {level}.", f"The observed dollar {moved}, at {level}."))
    groups: list[tuple[str, list[tuple[str, str]]]] = []  # consecutive moves with the same verb share it
    for key, es, en in (("ipsa", "el IPSA", "the IPSA"), ("copper", "el cobre", "copper"),
                        ("sp500", "el S&P 500", "the S&P 500")):
        got = _on_the_day(d, key, day, today, emails_dir)
        if got is None:
            continue
        moved = f.moved(got[1], *UP_DOWN)
        verb, _, size = moved.rpartition(" ") if "%" in moved else (moved, "", "")
        if size and groups and groups[-1][0] == verb:
            groups[-1][1].append((t(es, en), size))
        else:
            groups.append((verb, [(t(es, en), size)]))
    clauses = []
    for verb, items in groups:
        (name, size), rest = items[0], items[1:]
        clause = f"{name} {verb} {size}".strip()
        for i, (other, other_size) in enumerate(rest):  # "el IPSA subió 0,2% y el cobre, 0,9%"
            joint = t(" y ", " and ") if i == len(rest) - 1 else ", "
            clause += joint + t(f"{other}, {other_size}", f"{other} {other_size}")
        clauses.append(clause)
    if clauses:
        if len(clauses) == 2:
            sentence = clauses[0] + t(", mientras ", ", while ") + clauses[1]
        else:
            sentence = ", ".join(clauses[:-1]) + (t(" y ", " and ") if len(clauses) > 1 else "") + clauses[-1]
        out.append(sentence[0].upper() + sentence[1:] + ".")
    return [" ".join(out)] if out else []


def columns_note(f: F, year_ref: pd.Timestamp, news: bool = False, press: bool = False) -> str:
    closes = f.t("Según un medio: el cierre del día que informó ese medio, hasta que llegue la cifra oficial. ",
                 "Per an outlet: the day's close as that outlet reported it, until the official figure comes in. "
                 ) if press else ""
    dollar = f.t("Las noticias citan el último precio del dólar en el día, que puede moverse distinto del observado. ",
                 "News reports quote the dollar's last trade of the day, which can move differently from the observed "
                 "rate. ") if news else ""
    return closes + dollar + f.t(f"1 día: frente al dato anterior. 1 semana: frente al dato de siete días antes. En el año: frente al "
               f"último dato de {year_ref.year}. Colores en 1 día: verde si suben precios, índices y monedas o bajan "
               f"tasas, spreads y el VIX, rojo al revés.",
               f"1 day: against the value before. 1 week: against the value seven days earlier. Year: against the last "
               f"value of {year_ref.year}. Colors in 1 day: green when prices, indices and currencies rise or rates, "
               f"spreads and the VIX fall, red the other way.")


# ---------------------------------------------------------------- the chart of the day


@dataclass(frozen=True)
class Mover:
    """A market chart of the site, and the daily series whose move on the day says whether it has news."""

    figure: Figure
    series: Callable[[Data], pd.Series | None]
    percent: bool = False  # daily moves in percent (prices) rather than in points (rates and spreads)


# Charts that add something to the day's figures (a decomposition, a comparison, a house measure), never the plain line
# of a price. Each has its note in chilometro.mail.explain.
MOVERS: tuple[Mover, ...] = (
    Mover(Figure("internacional", "chart-peso-drivers", "monedas"), lambda d: _s(d.market("usd_observed")), True),
    Mover(Figure("mercados", "chart-policy-path", "politica"), lambda d: _s(d("spc_2y"))),
    Mover(Figure("mercados", "chart-10y-parts", "tasas"), lambda d: _s(d("spc_10y"))),
    Mover(Figure("comercio", "chart-commodities", "externo"), lambda d: _s(d.copper()), True),
    Mover(Figure("inflacion", "chart-breakevens", "precios"), w._breakeven),
    Mover(Figure("mercados", "chart-embig", "mundo"), _embig_chile),
)


def daily_score(series: pd.Series | None, day, percent: bool = False) -> float:
    """A daily series' move on ``day`` (from the observation before), against the standard deviation of its daily
    moves since 2010 without the pandemic months. Zero when the series has no value dated ``day``."""
    if series is None or series.empty or pd.Timestamp(day) not in series.index:
        return 0.0
    moves = (series.pct_change() * 100) if percent else series.diff()
    moves = moves.replace([float("inf"), float("-inf")], float("nan")).dropna()
    move = moves.get(pd.Timestamp(day))
    history = calm(moves)
    history = history[history.index >= "2010-01-01"] if history is not None else None
    if move is None or not _ok(move) or history is None or len(history) < 250 or not history.std():
        return 0.0
    return abs(float(move)) / float(history.std())


def _history(day, emails_dir) -> dict[str, str]:
    """When each chart last went out, in the closes or the weekly (a reader of both should not get one twice in a
    few days)."""
    out = chart_history(day, emails_dir, KIND)
    for cid, when in chart_history(day, emails_dir, "semana").items():
        out[cid] = max(out.get(cid, ""), when)
    return out


def _recent(day) -> str:
    return (pd.Timestamp(day) - pd.tseries.offsets.BDay(WAIT_CLOSES)).strftime("%Y-%m-%d")


def chart_of_the_day(d: Data, f: F, day, releases: list[Release], history: dict[str, str] | None = None, site=None
                     ) -> Pick | None:
    """The close's chart: the chart of a release out that day whose figure was unusual (INTEREST or more, in turn
    among its RELEASE_FIGURES), else the market chart whose series moved most unusually that day (INTEREST or more),
    else the market charts in turn, the one drawn longest ago first. A chart drawn in the last WAIT_CLOSES business
    days goes only when no other can."""
    t = f.t
    history = history or {}
    recent = _recent(day)

    def rested(options):
        fresh = [o for o in options if history.get(o.chart, "") < recent]
        return min(fresh or options, key=lambda o: (history.get(o.chart, ""), options.index(o))) if options else None

    for r in sorted(releases, key=lambda r: (-r.score, r.order)):
        if not (r.chart and r.main and r.score >= INTEREST):
            continue
        _topic, options = RELEASE_FIGURES.get(SPECS[r.order].key, ("", (Figure(r.page, r.chart),)))
        fig = rested(list(options))
        if fig is not None:
            return _pick(f, fig, site, t(f"Con datos de hoy: {r.title}", f"With today's data: {r.title}"), r.title,
                         r.reading)
    scored = []
    for i, mover in enumerate(MOVERS):
        try:
            series = mover.series(d)
        except (KeyError, ValueError, TypeError):
            series = None
        scored.append((daily_score(series, day, mover.percent), -i, mover))
    moved = [x for x in scored if x[0] >= INTEREST and history.get(x[2].figure.chart, "") < recent]
    if moved:
        return _pick(f, max(moved, key=lambda x: (x[0], x[1]))[2].figure, site, t("Con datos de hoy", "With today's data"))
    fig = rested([m.figure for m in MOVERS])
    return _pick(f, fig, site) if fig is not None else None


# ---------------------------------------------------------------- news


def news_path(emails_dir, day) -> Path:
    from chilometro.mail.archive import EMAILS, issue_dir

    return issue_dir(Path(emails_dir or EMAILS), KIND, pd.Timestamp(day).strftime("%Y-%m-%d")) / "news.json"


def load_news(path, lang: str) -> list[NewsItem]:
    """The news step's items for the day in ``lang``, [] without a file (the format is in chilometro.mail.news). Items
    without text, or whose link is not an https address of an outlet in ``news.OUTLETS``, are left out, and at most
    MAX_NEWS are kept."""
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    from chilometro.mail.news import OUTLETS, _host_ok

    out = []
    for item in raw.get("items", []) if isinstance(raw, dict) else []:
        if not isinstance(item, dict):
            continue
        text, url = str(item.get(lang) or "").strip(), str(item.get("url") or "").strip()
        outlet = str(item.get("outlet") or "").strip()
        if not text or not url.startswith("https://") or outlet not in OUTLETS or not _host_ok(url, OUTLETS[outlet]):
            continue
        figures = item.get("figures") or {}
        figures = figures.get(lang, []) if isinstance(figures, dict) else figures
        out.append(NewsItem(text, outlet, url, [str(x) for x in figures]))
    return out[:MAX_NEWS]


# ---------------------------------------------------------------- the email


def _next_releases(d: Data, f: F, day) -> list[Coming]:
    """The releases that update the site on the first day after ``day`` that has any (up to NEXT_DAYS ahead)."""
    for k in range(1, NEXT_DAYS + 1):
        when = pd.Timestamp(day) + pd.Timedelta(days=k)
        rows = coming_rows(d, f, when, when)
        if rows:
            return rows
    return []


def _subject(f: F, d: Data, day, today: dict | None = None, emails_dir=None) -> str:
    t = f.t
    name = t(f"Cierre del {weekday_day(f, day)}", f"Close for {weekday_day(f, day)}")
    parts = []
    dollar = _on_the_day(d, "usd", day)
    if dollar is not None:
        parts.append(t("dólar observado", "observed dollar") +
                     f" ${f.num(dollar[0], 2)} ({f.pct(dollar[1], 1, signed=True)})")
    for key, label in (("ipsa", "IPSA"), ("sp500", "S&P 500")):
        got = _on_the_day(d, key, day, today, emails_dir)
        if got is not None:
            parts.append(f"{label} {f.pct(got[1], 1, signed=True)}")
    return f"{name}: {', '.join(parts)}" if parts else name


def build_close(d: Data, lang: str, day, site=None, emails_dir=None) -> Close:
    """The evening close for the market ``day``, in ``lang`` ("es" or "en"). ``site`` is the built site, which gives
    the chart its panel's title and reading, and ``emails_dir`` the emails kept so far (emails/), which hold the day's
    news file and say when each chart last went out."""
    day = pd.Timestamp(day).normalize()
    f = F(ES if lang == "es" else EN, today=day)
    t = f.t
    year_ref = pd.Timestamp(day.year - 1, 12, 31)
    today = reports.load(news_path(emails_dir, day))
    table = close_groups(d, f, CLOSE_CHILE + CLOSE_WORLD, day, year_ref, today, emails_dir)
    chile_titles = {t(*title) for title, _ in CLOSE_CHILE}
    chile = [g for g in table.groups if g.title in chile_titles]
    world = [g for g in table.groups if g.title not in chile_titles]
    last_day = table.last_day
    releases, missing = release_rows(d, f, day, day)
    also = ""
    if missing:
        listed = sorted(set(missing), key=missing.index)
        also = t("También se publicó: ", "Also released: ") + ", ".join(listed) + "."
    news = load_news(news_path(emails_dir, day), lang)
    stamp = day.strftime("%Y-%m-%d")
    dateline = f.long_day(day)
    opening = lede(d, f, day, today, emails_dir)
    labels = {
        "brand": SITE_NAME, "tagline": t(*SUBTITLE), "web": t("Leer en la web", "Read on the web"),
        "news": t("Noticias del día", "Today's news"),
        "markets": t("Mercados", "Markets"), "chile": "Chile", "world": t("Mundo", "World"),
        "col_last": t("Último", "Last"), "col_day": t("1 día", "1 day"), "col_week": t("1 semana", "1 week"),
        "col_year": t("En el año", "Year"),
        "pick": t("Gráfico del día", "Chart of the day"), "see": t("Ver en Chilómetro", "See it on Chilómetro"),
        "methods": t("Detalles en Métodos", "Details in Methods"),
        "released": t("Hoy se publicó", "Out today"),
        "col_value": t("Dato", "Figure"), "col_before": t("Antes", "Before"), "col_survey": t("Encuesta", "Survey"),
        "coming": t("Próximas publicaciones", "Coming up"),
        "none_coming": t("No hay publicaciones que actualicen Chilómetro en los próximos días.",
                         "No releases update Chilómetro in the next few days."),
        "dash": DASH,
        "unsubscribe_list": t("Darte de baja de este correo", "Unsubscribe from this email"),
        "unsubscribe_all": t("de todos", "from all"),
        "manage": t("cambiar tus correos y el idioma", "change your emails and language"),
        "unsubscribe_all_long": t("Darte de baja de todos los correos de Chilómetro", "Unsubscribe from all Chilómetro emails"),
        "manage_long": t("Cambiar tus correos y el idioma", "Change your emails and language"),
        "forwarded": t("¿Te lo reenviaron?", "Forwarded to you?"),
        "subscribe": t("Suscríbete en Chilómetro", "Subscribe on Chilómetro"),
    }
    footer = [
        t(f"Recibes {NAME[0]} porque te suscribiste en Chilómetro.", f"You get {NAME[1]} because you subscribed on Chilómetro."),
        t("Escrito con IA a partir de datos públicos" + (" y de las notas enlazadas" if news else "") +
          ", sin revisión humana antes del envío. Puede contener errores. Para corregir algo, responde este correo.",
          "Written with AI from public data" + (" and the linked stories" if news else "") +
          ", without human review before sending. It may contain mistakes. To correct something, reply to this email."),
        t("Fuentes: Banco Central de Chile, INE, Cochilco, Bolsa de Santiago, Banco Central de Reserva del Perú, Tesoro "
          "y Reserva Federal de Estados Unidos, Cboe y S&P Dow Jones Indices" +
          (", y para las noticias cada medio enlazado" if news else "") +
          ". Las transformaciones son de Chilómetro. No es asesoría financiera.",
          "Sources: Banco Central de Chile, INE, Cochilco, Santiago exchange, Banco Central de Reserva del Perú, US "
          "Treasury and Federal Reserve, Cboe and S&P Dow Jones Indices" +
          (", and for the news each linked outlet" if news else "") +
          ". Transformations are Chilómetro's. Not financial advice."),
        t("Chilómetro es un proyecto de Hriday Karnani.", "Chilómetro is a project by Hriday Karnani."),
    ]
    releases_note = t("Antes: la cifra de la misma serie en el período anterior, que se indica junto a ella, con las "
                      "revisiones que tenga a la fecha. Cada título y cada cifra abren su gráfico en Chilómetro.",
                      "Before: the same series' figure for the previous period, named next to it, with any revisions to "
                      "date. Each title and figure opens its chart on Chilómetro.")
    return Close(
        lang=lang, issue=stamp, subject=_subject(f, d, day, today, emails_dir),
        preheader=opening[0] if opening else t("Los mercados del día, lo que se publicó y lo que viene.",
                                               "The day's markets, what came out and what comes next."),
        kicker=t(*NAME), dateline=dateline[0].upper() + dateline[1:], lede=opening, news=news,
        news_note=t("Resumidas con IA, con enlace a cada nota", "Summarized with AI, with a link to each story")
        if news else "",
        chile=chile, world=world,
        markets_note=markets_note(d, f, last_day, year_ref, columns_note(f, year_ref, bool(news), bool(table.press)),
                                  table=table, compensation=True),
        pick=chart_of_the_day(d, f, day, releases, _history(day, emails_dir), site),
        releases=releases, also=also, releases_note=releases_note if releases else "",
        coming=_next_releases(d, f, day),
        coming_note=t("Hora de Santiago. Encuesta: la mediana de la última encuesta del Banco Central que pregunta por "
                      "la cifra.",
                      "Santiago time. Survey: the median of the Banco Central's latest survey that asks about the "
                      "figure."),
        web_url=WEB + stamp + ("/" if f.es else "/en/"), site_url=SITE + ("?lang=en" if not f.es else ""),
        labels=labels, footer=footer, press=table.press, warnings=table.warnings, left_out=table.left_out)


__all__ = [
    "CLOSE_CHILE",
    "CLOSE_WORLD",
    "KIND",
    "MOVERS",
    "Close",
    "PressClose",
    "build_close",
    "business_day",
    "chart_of_the_day",
    "close_groups",
    "daily_score",
    "latest_close",
    "lede",
    "load_news",
    "load_press",
    "news_path",
    "next_business_day",
]
