"""Offline tests for the evening close (chilometro.mail.close). Every series, calendar row and news item in the synthetic
setups is made up for the tests. The last test builds the close from the committed data."""

import json
from pathlib import Path

import pandas as pd

from chilometro.mail import guard
from chilometro.mail.close import (
    KIND,
    MOVERS,
    build_close,
    business_day,
    chart_of_the_day,
    close_groups,
    daily_score,
    latest_close,
    load_news,
    news_path,
    next_business_day,
)
from chilometro.mail.render import render, visible_text
from chilometro.mail.weekly import RED, Market
from chilometro.site.data import Data
from chilometro.site.fmt import EN, ES, F
from chilometro.tidy import write_meta, write_series

ROOT = Path(__file__).resolve().parents[1]
DAY = pd.Timestamp("2026-12-24")


def setup(tmp_path) -> Data:
    """A synthetic close for Thursday, December 24, 2026: the observed dollar (dated by the day it applies, as the
    Banco Central does), the policy rate, a 2-year swap and producer prices out that morning."""
    root = tmp_path / "series"
    keys = {}

    def put(key, series, freq):
        write_series(key, series, root)
        keys[key] = freq

    days = pd.bdate_range("2025-11-03", "2026-12-28").delete(-2)  # Monday the 28th applies Thursday's trades
    put("usd_observed", pd.Series([900.0] * (len(days) - 1) + [889.2], index=days), "DAILY")
    put("tpm", pd.Series([4.5] * (len(days) - 7) + [4.75] * 7, index=days), "DAILY")
    swap = pd.bdate_range("2025-11-03", "2026-12-24")
    put("spc_2y", pd.Series([5.0] * (len(swap) - 1) + [5.1], index=swap), "DAILY")
    put("ppi_total", pd.Series([100.0 + i for i in range(34)] + [120.0],
                               index=pd.date_range("2024-01-01", periods=35, freq="MS")), "MONTHLY")
    meta = pd.DataFrame({"key": list(keys), "frequency": list(keys.values())}).assign(
        **{c: "" for c in ["code", "title_es", "title_en", "first_date", "last_date", "n_obs", "raw_sha256"]})
    meta["changed_at"] = "2026-12-24T22:00:00+00:00"
    write_meta(meta.set_index("key"), root)
    cal = tmp_path / "calendar.csv"
    rows = [
        {"date": "2026-12-24", "time": "09:00", "source": "INE",
         "release": "Índices de Precios de Productor (IPP), período noviembre 2026"},
        {"date": "2026-12-30", "time": "09:00", "source": "INE",
         "release": "Empleo Nacional, período septiembre – noviembre 2026"},
    ]
    pd.DataFrame([{"category": "", "url": "", **r} for r in rows],
                 columns=["date", "time", "source", "category", "release", "url"]).to_csv(cal, index=False)
    return Data(root, cal, today=DAY)


def test_the_close_goes_out_on_business_days():
    assert business_day("2026-12-24") and not business_day("2026-12-25")  # Christmas
    assert not business_day("2026-12-26") and not business_day("2027-01-01")
    assert latest_close("2026-12-27") == DAY  # Sunday: the Thursday before
    assert next_business_day(DAY) == pd.Timestamp("2026-12-28")


def test_each_row_moves_over_a_day_a_week_and_the_year(tmp_path):
    d = setup(tmp_path)
    f = F(ES, today=DAY)
    markets = [(("Prueba", "Test"), [
        Market("usd", ("Dólar observado", "Observed dollar"), lambda d: d.market("usd_observed"), "pct", 2,
               "mercados", "chart-usd", prefix="$"),
        Market("swap2", ("Swap a 2 años", "2-year swap"), lambda d: d("spc_2y"), "bp", 2, "mercados",
               "chart-policy-path", suffix="%", inverted=True),
    ])]
    groups, last = close_groups(d, f, markets, DAY, pd.Timestamp("2025-12-31"))
    usd, swap = groups[0].rows
    assert last == DAY
    # The value dated Monday the 28th is Thursday's: it closes the 24th, 1.2% below the day before.
    assert usd.value == "$889,20" and usd.day.text == "−1,2%" and usd.day.tone == RED
    assert swap.day.text == "+10 pb" and swap.day.tone == RED  # a rate that rises is red
    assert swap.week.text == "+10 pb" and swap.dated == ""
    # The day before, nothing moved: no color.
    groups, _ = close_groups(d, f, markets, pd.Timestamp("2026-12-23"), pd.Timestamp("2025-12-31"))
    assert groups[0].rows[0].day.text == "0,0%" and groups[0].rows[0].day.tone == ""


def test_the_close_holds_the_days_release_and_the_next_day_with_releases(tmp_path):
    d = setup(tmp_path)
    for lang in ("es", "en"):
        c = build_close(d, lang, DAY, emails_dir=tmp_path / "emails")
        assert [r.title.split(",")[0] for r in c.releases] == [
            "Precios de productor (IPP de industrias)" if lang == "es" else "Producer prices (industry PPI)"]
        assert [x.title for x in c.coming] == ["Empleo Nacional, período septiembre – noviembre 2026"]
        mail = render(c)
        assert guard.problems(visible_text(mail.html), c.strings()) == []
        assert guard.problems(mail.text, c.strings()) == []
        assert ";" not in visible_text(mail.html)
    es = build_close(d, "es", DAY, emails_dir=tmp_path / "emails")
    assert es.subject.startswith("Cierre del jueves 24 dic: dólar observado $889,20 (−1,2%)")
    assert es.lede[0] == "El dólar observado bajó 1,2%, a $889,20."
    assert es.kicker == "Cierre de mercados" and es.web_url.endswith("/correo/cierre/2026-12-24/")
    assert "1 día" in visible_text(render(es).html)
    # The policy rate is the one set on the market's day: 4,75% from the 16th, dated the 15th.
    rate = next(r for g in es.chile for r in g.rows if r.label == "Tasa de política monetaria")
    assert rate.value == "4,75%"


def test_news_come_from_the_news_steps_file(tmp_path):
    d = setup(tmp_path)
    path = news_path(tmp_path / "emails", DAY)
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"items": [
        {"scope": "mundo", "es": "Wall Street cerró al alza, con el S&P 500 subiendo 0,7%.",
         "en": "Wall Street closed higher, the S&P 500 up 0.7%.",
         "outlet": "Reuters", "url": "https://www.reuters.com/markets/prueba", "figures": {"es": ["0,7%"], "en": ["0.7%"]}},
        {"scope": "chile", "es": "Sin enlace seguro.", "en": "No safe link.", "outlet": "Emol", "url": "http://www.emol.com/"},
        {"scope": "chile", "es": "Un medio que no está en la lista.", "en": "An outlet not on the list.",
         "outlet": "Otro", "url": "https://example.com/nota"},
    ]}), encoding="utf-8")
    assert [n.outlet for n in load_news(path, "es")] == ["Reuters"]
    assert load_news(tmp_path / "none.json", "es") == []
    for lang in ("es", "en"):
        c = build_close(d, lang, DAY, emails_dir=tmp_path / "emails")
        mail = render(c)
        assert len(c.news) == 1 and "reuters.com/markets/prueba" in mail.html
        assert guard.problems(visible_text(mail.html), c.strings()) == []
    es = build_close(d, "es", DAY, emails_dir=tmp_path / "emails")
    assert "y de las notas enlazadas" in es.footer[1]
    # A figure the news item does not declare stops the email.
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["items"][0]["figures"] = {"es": [], "en": []}
    path.write_text(json.dumps(raw), encoding="utf-8")
    es = build_close(d, "es", DAY, emails_dir=tmp_path / "emails")
    assert guard.problems(visible_text(render(es).html), es.strings())


def test_the_chart_of_the_day_follows_the_news_then_takes_turns(tmp_path):
    d = setup(tmp_path)
    f = F(ES, today=DAY)
    # A release with an unusual figure that day draws its chart.
    c = build_close(d, "es", DAY, emails_dir=tmp_path / "emails")
    assert c.pick is not None and c.pick.kicker.startswith("Con datos de hoy: Precios de productor")
    # Without one, and with no unusual move, the market charts take turns: the one drawn longest ago first.
    drawn = {m.figure.chart: "2026-12-2" + str(i) for i, m in enumerate(MOVERS[:3])}
    pick = chart_of_the_day(d, f, DAY, [], drawn)
    assert pick.cid == MOVERS[3].figure.chart and pick.kicker == ""
    every = {m.figure.chart: "2026-12-1" + str(i) for i, m in enumerate(MOVERS)}
    assert chart_of_the_day(d, f, DAY, [], every).cid == MOVERS[0].figure.chart  # all recent: the oldest goes
    # The closes and the weekly share their record of what went out (emails/<kind>/<date>/meta.json).
    for kind, day, chart in ((KIND, "2026-12-23", MOVERS[0].figure.chart), ("semana", "2026-12-19", MOVERS[1].figure.chart)):
        folder = tmp_path / "emails" / kind / day
        folder.mkdir(parents=True)
        (folder / "meta.json").write_text(json.dumps({"charts": {"es": [chart]}}), encoding="utf-8")
    from chilometro.mail.close import _history

    assert _history(DAY, tmp_path / "emails") == {MOVERS[0].figure.chart: "2026-12-23",
                                                   MOVERS[1].figure.chart: "2026-12-19"}


def test_the_lede_drops_a_repeated_verb(tmp_path):
    from chilometro.mail import close

    d = setup(tmp_path)
    moves = {"ipsa": (100.2, 0.2), "copper": (5.42, 0.9), "sp500": (7000.0, -0.7)}
    original = close._on_the_day
    try:
        close._on_the_day = lambda d, groups, key, day: moves.get(key) if key != "usd" else original(d, groups, key, day)
        es = close.lede(d, F(ES, today=DAY), DAY)[0]
        en = close.lede(d, F(EN, today=DAY), DAY)[0]
    finally:
        close._on_the_day = original
    assert es.endswith("El IPSA subió 0,2% y el cobre, 0,9%, mientras el S&P 500 bajó 0,7%.")
    assert en.endswith("The IPSA rose 0.2% and copper 0.9%, while the S&P 500 fell 0.7%.")


def test_a_move_is_scored_against_the_series_daily_moves():
    days = pd.bdate_range("2010-01-04", "2026-12-24")
    calm = pd.Series([100.0 + (i % 2) for i in range(len(days))], index=days)  # synthetic: up 1, down 1
    assert daily_score(calm, DAY) == 1.0 / calm.diff().loc["2010":].pipe(
        lambda m: m[(m.index < "2020-03-01") | (m.index > "2021-12-31")]).std() * abs(calm.diff().loc[DAY])
    jump = calm.copy()
    jump.loc[DAY] = jump.iloc[-2] + 5
    assert daily_score(jump, DAY) > 4
    assert daily_score(jump, "2026-12-25") == 0.0  # no value that day
    assert daily_score(None, DAY) == 0.0


def test_every_market_chart_says_what_it_shows():
    from chilometro.mail.explain import WHAT

    assert sorted({m.figure.chart for m in MOVERS} - set(WHAT)) == []


def test_the_close_builds_from_the_committed_data():
    d = Data(ROOT / "data" / "series", ROOT / "registry" / "calendar.csv", today=DAY)
    es, en = build_close(d, "es", DAY), build_close(d, "en", DAY)
    for c in (es, en):
        mail = render(c)
        assert guard.problems(visible_text(mail.html), c.strings()) == []
        assert guard.problems(mail.text, c.strings()) == []
        assert c.chile and c.subject and c.pick is not None
    assert [len(g.rows) for g in es.chile + es.world] == [len(g.rows) for g in en.chile + en.world]
    assert all(r.day is not None for g in es.chile + es.world for r in g.rows)
