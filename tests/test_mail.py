"""Offline tests for the weekly email (chilometro.mail). Every series and calendar row in the synthetic setups is made
up for the tests. The last tests build the weekly from the committed data, when the repository has them."""

import json
import re
from pathlib import Path

import pandas as pd
import pytest

from chilometro.mail import archive, guard
from chilometro.mail.render import render, visible_text
from chilometro.mail.weekly import (
    GREEN,
    MANAGE,
    RED,
    SPECS,
    UNSUBSCRIBE_ALL,
    UNSUBSCRIBE_LIST,
    Market,
    _move,
    _with_year,
    build_weekly,
    chart_url,
    latest_issue,
    market_table,
    spec_for,
    week_bounds,
)
from chilometro.site.data import Data
from chilometro.site.fmt import DASH, EN, ES, F
from chilometro.tidy import write_meta, write_series

ROOT = Path(__file__).resolve().parents[1]


def methods_topics() -> set[str]:
    """The ids of the Métodos page's topics, as chilometro/site/pages.py declares them."""
    return set(re.findall(r'Topic\("([a-z-]+)"', (ROOT / "chilometro" / "site" / "pages.py").read_text(encoding="utf-8")))


def monthly(start, values):
    return pd.Series(values, index=pd.date_range(start, periods=len(values), freq="MS"), dtype=float)


def setup(tmp_path, calendar_rows, extra=None):
    """A synthetic week: producer prices out on Thursday, December 24, 2026, a policy rate, a dollar and a 2-year swap."""
    root = tmp_path / "series"
    keys = {}

    def put(key, series, freq):
        write_series(key, series, root)
        keys[key] = freq

    days = pd.bdate_range("2025-12-01", "2026-12-28")
    put("usd_observed", pd.Series(range(900, 900 + len(days)), index=days, dtype=float), "DAILY")
    put("tpm", pd.Series([4.5] * (len(days) - 9) + [4.75] * 9, index=days), "DAILY")
    put("spc_2y", pd.Series([5.0] * (len(days) - 5) + [5.2] * 5, index=days), "DAILY")
    put("ppi_total", monthly("2024-01-01", [100.0 + i for i in range(34)] + [120.0]), "MONTHLY")
    for key, (series, freq) in (extra or {}).items():
        put(key, series, freq)
    meta = pd.DataFrame({"key": list(keys), "frequency": list(keys.values())}).assign(
        **{c: "" for c in ["code", "title_es", "title_en", "first_date", "last_date", "n_obs", "raw_sha256"]})
    meta["changed_at"] = "2026-12-24T15:00:00+00:00"
    write_meta(meta.set_index("key"), root)
    cal = tmp_path / "calendar.csv"
    pd.DataFrame([{"time": "", "category": "", "url": "", **row} for row in calendar_rows],
                 columns=["date", "time", "source", "category", "release", "url"]).to_csv(cal, index=False)
    return Data(root, cal, today=pd.Timestamp("2026-12-26"))


CALENDAR = [
    {"date": "2026-12-24", "time": "09:00", "source": "INE",
     "release": "Índices de Precios de Productor (IPP), período noviembre 2026"},
    {"date": "2026-12-30", "time": "09:00", "source": "INE",
     "release": "Empleo Nacional, período septiembre – noviembre 2026"},
    {"date": "2026-12-23", "time": "08:30", "source": "BCCh",
     "release": "Indicadores de Coyuntura Semanal (ICS)"},  # does not update the site: left out
]


def test_the_week_runs_from_saturday_to_friday():
    b = week_bounds("2026-12-26")
    assert b["start"] == pd.Timestamp("2026-12-19") and b["end"] == pd.Timestamp("2026-12-25")
    assert b["market_end"] == pd.Timestamp("2026-12-25") and b["week_ref"] == pd.Timestamp("2026-12-18")
    assert b["year_ref"] == pd.Timestamp("2025-12-31")
    assert (b["next_start"], b["next_end"]) == (pd.Timestamp("2026-12-28"), pd.Timestamp("2027-01-01"))
    assert latest_issue("2026-12-29") == pd.Timestamp("2026-12-26") and latest_issue("2026-12-26") == pd.Timestamp("2026-12-26")


def test_releases_match_the_calendar_by_name():
    assert spec_for("Índices de Precios de Productor (IPP), período noviembre 2026").key == "ppi_total"
    assert spec_for("IMACEC - noviembre 2026").key == "imacec"
    assert spec_for("Comercio exterior semanal").key == "exports_weekly"
    assert spec_for("Comercio exterior - noviembre 2026").key == "exports_total"
    assert spec_for("Indicadores de Coyuntura Semanal (ICS)") is None


def test_links_open_the_chart_in_the_emails_language():
    assert chart_url(F(ES), "inflacion", "chart-ppi") == "https://chilometro.cl/inflacion/#es-chart-ppi"
    assert chart_url(F(EN), "inflacion", "chart-ppi") == \
        "https://chilometro.cl/inflacion/?lang=en#en-chart-ppi"


def test_colors_follow_the_price_and_turn_around_for_rates():
    price = Market("x", ("x", "x"), lambda d: None, "pct", 2, "", "")
    rate = Market("y", ("y", "y"), lambda d: None, "bp", 2, "", "", suffix="%", inverted=True)
    f = F(ES)
    assert _move(f, price, 101.0, 100.0).text == "+1,0%" and _move(f, price, 101.0, 100.0).tone == GREEN
    assert _move(f, price, 99.0, 100.0).tone == RED
    assert _move(f, rate, 5.2, 5.0).text == "+20 pb" and _move(f, rate, 5.2, 5.0).tone == RED
    assert _move(f, rate, 4.9, 5.0).tone == GREEN and _move(f, rate, 5.0, 5.0).tone == ""
    assert _move(F(EN), rate, 5.2, 5.0).text == "+20 bp"


def test_the_weekly_holds_the_weeks_release_with_the_figure_before(tmp_path):
    d = setup(tmp_path, CALENDAR)
    w = build_weekly(d, "es", "2026-12-26")
    assert [r.title for r in w.releases] == ["Precios de productor (IPP de industrias), noviembre"]
    ppi = w.releases[0]
    assert ppi.meta == "INE, jueves 24 dic, 9:00"
    # November: 120 against 122 a year earlier (−1,6%), after October's 133 against 121 (+9,9%).
    assert ppi.value[0] == "−1,6% a/a" and ppi.before[0] == "+9,9% a/a"
    assert ppi.survey == DASH and not ppi.has_survey and not w.any_survey
    assert ppi.before_period == "octubre"
    assert ppi.url.endswith("inflacion/#es-chart-ppi")
    assert w.subject == "Datos de la semana: precios de productor"
    assert [c.title for c in w.coming] == ["Empleo Nacional, período septiembre – noviembre 2026"]
    assert w.coming[0].day == "miércoles 30 dic" and w.coming[0].time == "9:00"


def test_market_rows_compare_with_the_week_before_and_the_end_of_last_year(tmp_path):
    d = setup(tmp_path, CALENDAR)
    f = F(ES)
    b = week_bounds("2026-12-26")
    table = market_table(d, f, [(("Tasas", "Rates"), [
        Market("swap2", ("Swap a 2 años", "2-year swap"), lambda d: d("spc_2y"), "bp", 2, "mercados", "chart-x",
               suffix="%", inverted=True)])], b["market_end"], b["year_ref"], b["week_ref"])
    row = table.groups[0].rows[0]
    assert table.last_day == pd.Timestamp("2026-12-25") and row.value == "5,20%" and row.dated == ""
    assert row.week.text == "+20 pb" and row.week.tone == RED and row.year.text == "+20 pb"


def test_the_dollar_is_dated_by_its_market_day(tmp_path):
    """The Banco Central dates the observed dollar by the day it applies: the email moves it back to the day of the
    trades it averages."""
    d = setup(tmp_path, CALENDAR)
    w = build_weekly(d, "es", "2026-12-26")
    dollar = next(r for g in w.chile for r in g.rows if r.label == "Dólar observado")
    days = pd.bdate_range("2025-12-01", "2026-12-28")
    # The value dated Monday, December 28 applies then and averages Friday 25's trades in this synthetic series.
    assert dollar.value == "$" + F(ES).num(900 + len(days) - 1, 2)
    assert "rigen el lunes 28 de diciembre" in w.markets_note


def test_a_policy_meeting_shows_the_rate_it_set(tmp_path):
    rows = [{"date": "2026-12-15", "time": "18:00", "source": "BCCh",
             "release": "Reunión de Política Monetaria (RPM) - Comunicado"}]
    days = pd.bdate_range("2025-12-01", "2026-12-28")
    extra = {"tpm": (pd.Series([4.5] * (len(days) - 9) + [4.75] * 9, index=days), "DAILY"),
             "eof_tpm": (pd.Series([4.5], index=[pd.Timestamp("2026-12-10")]), "DAILY")}
    d = setup(tmp_path, rows, extra)
    w = build_weekly(d, "es", "2026-12-19")
    rpm = w.releases[0]
    assert rpm.value == ["TPM 4,75%", "+25 pb"] and rpm.before == ["TPM 4,50%"]
    assert rpm.survey == "EOF del 10 dic: 4,50%" and rpm.has_survey and w.any_survey
    assert rpm.before_period == "desde el 1 dic 2025"  # the rate before took effect on the series' first day
    assert ">Encuesta</th>" in render(w).html


def test_the_figure_before_names_its_period_with_the_year_when_it_changes():
    es, en = F(ES), F(EN)
    dec, jan = pd.Timestamp("2025-12-01"), pd.Timestamp("2026-01-01")
    assert _with_year(es, "diciembre", dec, jan) == "diciembre de 2025"
    assert _with_year(es, "24 al 31 dic", dec, jan) == "24 al 31 dic 2025"
    assert _with_year(es, "cuarto trimestre", dec, jan) == "cuarto trimestre de 2025"
    assert _with_year(en, "December", dec, jan) == "December 2025"
    assert _with_year(en, "Dec 24 to 31", dec, jan) == "Dec 24 to 31, 2025"
    assert _with_year(en, "fourth quarter", dec, jan) == "fourth quarter of 2025"
    assert _with_year(es, "noviembre", pd.Timestamp("2026-11-01"), pd.Timestamp("2026-12-01")) == "noviembre"
    assert len(SPECS) == len({s.pattern for s in SPECS})


def test_the_guard_refuses_what_the_site_refuses():
    allowed = ["+19,7% a/a", "jueves 24 dic, 9:00"]
    assert guard.problems("Los precios subieron 19,7% el jueves 24 a las 9:00.", allowed) == []
    assert any("semicolon" in p for p in guard.problems("Uno; dos.", allowed))
    assert any("forecast" in p for p in guard.problems("El Banco Central subirá la tasa.", allowed))
    assert any("forecast" in p for p in guard.problems("The Fed will cut rates.", allowed))
    assert guard.unknown_numbers("Subieron 19,7% y luego 3,1%.", allowed) == {"3,1"}
    assert guard.unknown_numbers("Ver https://x.cl/2026-12-26/ abajo.", allowed) == set()
    assert any("placeholder" in p for p in guard.problems("Baja: {{manage_url}}", None, reader_copy=True))


def test_the_email_keeps_the_readers_links_and_the_web_copy_does_not(tmp_path):
    d = setup(tmp_path, CALENDAR)
    w = build_weekly(d, "es", "2026-12-26")
    mail, web = render(w), render(w, web_copy=True)
    for placeholder in (UNSUBSCRIBE_LIST, UNSUBSCRIBE_ALL, MANAGE):
        assert placeholder in mail.html and placeholder in mail.text
        assert placeholder not in web.html
    assert guard.problems(visible_text(mail.html), w.strings()) == []
    assert guard.problems(mail.text, w.strings()) == []
    assert "<style>" not in visible_text(mail.html) and "Datos de la semana" in visible_text(mail.html)
    # Links are not underlined, the survey column shows only when a release has a survey (none here), and a line
    # says the titles and figures open their charts.
    assert "dotted" not in mail.html and ">Encuesta</th>" not in mail.html
    assert "Cada título y cada cifra abren su gráfico en Chilómetro." in w.releases_note
    assert "Antes (octubre): " in mail.text


def test_an_issue_is_kept_and_its_web_copy_published(tmp_path):
    d = setup(tmp_path, CALENDAR)
    letters = {lang: build_weekly(d, lang, "2026-12-26") for lang in ("es", "en")}
    folder = archive.issue_dir(tmp_path / "emails", "semana", "2026-12-26")
    archive.write_issue(folder, {k: render(v) for k, v in letters.items()},
                        {k: render(v, web_copy=True) for k, v in letters.items()}, {"issue": "2026-12-26"})
    (folder / "img").mkdir()
    (folder / "img" / "chart-ppi-es.png").write_bytes(b"\x89PNG synthetic")
    copied = archive.publish(tmp_path / "emails", tmp_path / "site")
    names = sorted(p.relative_to(tmp_path / "site").as_posix() for p in copied)
    assert names == ["correo/semana/2026-12-26/en/index.html", "correo/semana/2026-12-26/img/chart-ppi-es.png",
                     "correo/semana/2026-12-26/index.html"]


@pytest.mark.skipif(not (ROOT / "data" / "series" / "_meta.csv").exists(), reason="no committed data")
def test_the_weekly_builds_from_the_committed_data():
    d = Data(ROOT / "data" / "series", ROOT / "registry" / "calendar.csv")
    issue = latest_issue(pd.Timestamp.today())
    for lang in ("es", "en"):
        w = build_weekly(d, lang, issue)
        mail = render(w)
        assert guard.problems(visible_text(mail.html), w.strings()) == []
        assert guard.problems(mail.text, w.strings()) == []
        assert w.chile and w.subject
    es, en = build_weekly(d, "es", issue), build_weekly(d, "en", issue)
    assert len(es.releases) == len(en.releases) and len(es.coming) == len(en.coming)
    assert [len(g.rows) for g in es.chile + es.world] == [len(g.rows) for g in en.chile + en.world]


def test_the_charts_take_turns_and_two_never_share_a_topic(tmp_path):
    from chilometro.mail.weekly import FEATURED, RELEASE_FIGURES, WAIT_ISSUES, Figure, _turn, chart_history

    options = (Figure("p", "chart-a", "x"), Figure("p", "chart-b", "x"), Figure("p", "chart-c", "y"))
    issue = pd.Timestamp("2027-03-06")
    # Never drawn first, in the list's order, then the one drawn longest ago.
    assert _turn(options, {}, issue, set(), set()).chart == "chart-a"
    history = {"chart-a": "2026-01-03", "chart-b": "2025-06-07"}
    assert _turn(options, history, issue, set(), set()).chart == "chart-c"
    assert _turn(options[:2], history, issue, set(), set()).chart == "chart-b"
    # A chart drawn within WAIT_ISSUES issues waits while another can go, and a topic already drawn is skipped.
    recent = (issue - pd.Timedelta(weeks=WAIT_ISSUES - 1)).strftime("%Y-%m-%d")
    assert _turn(options[:2], {"chart-a": recent, "chart-b": recent[:-2] + "01"}, issue, set(), set()) is not None
    assert _turn(options, {}, issue, {"chart-a"}, {"y"}).chart == "chart-b"
    assert _turn(options, {}, issue, set(), {"x", "y"}) is None
    # The lists hold no composite indicator, no surprise chart and no chart twice, and the charts of general interest
    # are none of the release charts.
    released = {fg.chart for _, figs in RELEASE_FIGURES.values() for fg in figs}
    every = sorted(released) + [fg.chart for fg in FEATURED]
    assert not [c for c in every if "composite" in c or "surprise" in c]
    assert len({fg.chart for fg in FEATURED}) == len(FEATURED)
    assert not released & {fg.chart for fg in FEATURED}
    assert not {"chart-copper-volume", "chart-cpi-trend", "chart-eee", "chart-trade-prices"} & set(every)
    # The history is read from the issues kept before this one (emails/semana/<date>/meta.json).
    for day, charts in (("2026-12-19", ["chart-ppi"]), ("2026-12-26", ["chart-cpi-contributions"]),
                        ("2027-01-02", ["chart-ppi", "chart-peso-drivers"])):
        folder = tmp_path / "semana" / day
        folder.mkdir(parents=True)
        (folder / "meta.json").write_text(json.dumps({"charts": {"es": charts, "en": charts}}))
    assert chart_history("2027-01-02", tmp_path) == {"chart-ppi": "2026-12-19", "chart-cpi-contributions": "2026-12-26"}


def test_a_chart_takes_its_panels_title_and_reading_from_the_built_site(tmp_path):
    from chilometro.mail.weekly import READING_CHARS, panel_text

    page = tmp_path / "internacional"
    page.mkdir()
    sentences = " ".join(f"Frase número {i} con algo de texto para llenar la lectura del panel." for i in range(1, 9))
    page.joinpath("index.html").write_text(  # synthetic page, built here for the test
        '<article class="q-card" id="monedas-2"><h3>Qué movió el peso</h3><p class="reading">' + sentences +
        '</p><figure class="chart"><div class="chart-body" id="es-chart-peso-drivers"></div></figure></article>'
        '<article class="q-card" id="en-monedas-2"><h3>What moved the peso</h3><p class="reading">One &amp; two.</p>'
        '<figure class="chart"><div class="chart-body" id="en-chart-peso-drivers"></div></figure></article>',
        encoding="utf-8")
    title, reading = panel_text(tmp_path, F(ES), "internacional", "chart-peso-drivers")
    assert title == "Qué movió el peso" and reading.startswith("Frase número 1 ") and reading.endswith(".")
    assert len(reading) <= READING_CHARS and "Frase número 8" not in reading
    assert panel_text(tmp_path, F(EN), "internacional", "chart-peso-drivers") == ("What moved the peso", "One & two.")
    assert panel_text(tmp_path, F(ES), "internacional", "chart-missing") == ("", "")
    assert panel_text(None, F(ES), "internacional", "chart-peso-drivers") == ("", "")


def test_every_chart_the_email_can_draw_says_what_it_shows():
    """Each chart in the weekly's lists has a plain-words description in both languages (chilometro.mail.explain),
    which the guard accepts: no semicolon, no forecast of a decision."""
    from chilometro.mail.explain import WHAT, what
    from chilometro.mail.weekly import FEATURED, RELEASE_FIGURES

    charts = {fg.chart for _, figs in RELEASE_FIGURES.values() for fg in figs} | {fg.chart for fg in FEATURED}
    assert sorted(charts - set(WHAT)) == []
    for cid in charts:
        for lang in (ES, EN):
            text = what(F(lang), cid)
            assert text and guard.problems(text) == [], (cid, lang.code)
            # A note says what is plotted, short, and never how to read it: that is the bullets' job.
            assert len(text) <= 300, (cid, lang.code, len(text))
            assert not re.search(r"\b(muestra|sirve|suelen?|shows|tends? to)\b", text, re.I), (cid, lang.code)
    assert what(F(ES), "chart-unknown") == ""
    # Every Métodos link names a topic the site builds, in the email's language.
    from chilometro.mail.explain import METHODS, methods_url

    assert set(METHODS) <= charts
    built = methods_topics()
    assert {topic for topic in METHODS.values()} <= built
    assert methods_url(F(EN), "chart-peso-drivers") == "https://chilometro.cl/metodos/?lang=en#en-peso"
    assert methods_url(F(ES), "chart-ppi") == ""


def test_the_reading_becomes_bullets():
    from chilometro.mail.weekly import points

    reading = ("Entre may–jul y ago–oct 2026, 3,6% de los ocupados quedó desocupado. Son unas 338 mil personas. "
               "Entre las mujeres desocupadas, 31,8% encontró empleo. Entre los hombres, 38,6%. Del trimestre anterior "
               "al siguiente, la tasa bajó. Esa tasa es la más baja desde 2020.")
    out = points(reading)
    assert len(out) == 3
    assert out[0].endswith("quedó desocupado. Son unas 338 mil personas.")  # a short sentence joins the one before
    assert out[1] == "Entre las mujeres desocupadas, 31,8% encontró empleo. Entre los hombres, 38,6%."
    assert points("") == []


def test_news_goes_first_only_when_it_is_unusual():
    """A main release gets its chart before the rotation only when it surprised or moved at least INTEREST standard
    deviations, and a chart of general interest whose daily data moved that much this week goes first too."""
    from chilometro.mail.weekly import FEATURED, INTEREST, Release, picks, weekly_score

    d = Data(ROOT / "data" / "series") if (ROOT / "data" / "series").exists() else None
    if d is None:
        pytest.skip("no committed data")
    f = F(ES)
    issue = pd.Timestamp("2026-12-26")
    cpi = SPECS.index(next(s for s in SPECS if s.key == "cpi_var"))
    calm_cpi = Release("IPC, noviembre", "", ["0,6%"], [], DASH, "", score=INTEREST / 2, order=cpi,
                       chart="chart-cpi-contributions", page="inflacion")
    loud_cpi = Release("IPC, noviembre", "", ["0,6%"], [], DASH, "", score=INTEREST * 2, order=cpi,
                       chart="chart-cpi-contributions", page="inflacion")
    quiet = picks(d, f, [calm_cpi], {}, {}, issue)
    assert len(quiet) == 2 and not {p.cid for p in quiet} & {"chart-cpi-contributions", "chart-underlying-median",
                                                             "chart-inflation-pace", "chart-sticky-flexible"}
    loud = picks(d, f, [loud_cpi], {}, {}, issue)
    assert loud[0].cid == "chart-cpi-contributions" and loud[0].kicker.endswith("IPC, noviembre")
    assert loud[0].what and loud[1].what and loud[0].cid != loud[1].cid
    # A chart of general interest goes without a kicker, and a chart the site
    # computes ends its note with a link to the Métodos topic that explains it.
    assert quiet[0].cid == "chart-peso-drivers" and quiet[0].kicker == ""
    assert quiet[0].methods == "https://chilometro.cl/metodos/#peso"
    # A daily series' weekly move, in standard deviations of its weekly moves (synthetic: steps of 1, then a jump of 5).
    days = pd.bdate_range("2015-01-01", "2026-12-25")
    walk = pd.Series([(i // 5) % 2 for i in range(len(days))], index=days, dtype=float).cumsum()
    walk.iloc[-3:] += 5
    assert weekly_score(walk, pd.Timestamp("2026-12-25"), pd.Timestamp("2026-12-18")) > 3
    assert [fg.chart for fg in FEATURED][:2] == ["chart-peso-drivers", "chart-fci"]


def test_the_year_column_is_the_year_of_the_weeks_last_trading_day():
    """The issue of Saturday, January 2, 2027 covers a week whose markets last traded on December 31, 2026 (New Year's
    Day shut them all): its year column compares with the end of 2025, not with the end of 2026."""
    assert week_bounds("2027-01-02")["year_ref"] == pd.Timestamp("2025-12-31")
    assert week_bounds("2027-01-09")["year_ref"] == pd.Timestamp("2026-12-31")
    assert week_bounds("2026-12-26")["year_ref"] == pd.Timestamp("2025-12-31")

