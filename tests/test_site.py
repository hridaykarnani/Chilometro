"""Offline tests for the site build. The synthetic series and calendar rows are made up for the tests."""

import json
import re
from datetime import datetime, timezone

import pandas as pd
import pytest

from chilometro import site
from chilometro.tidy import write_meta, write_series

NOW = datetime(2026, 12, 23, 12, tzinfo=timezone.utc)


PAGES = ["actividad", "empleo", "inflacion", "mercados", "internacional", "calendario", "metodos", "acerca"]


def test_page_builds_with_no_data(tmp_path):
    path = site.build(tmp_path / "series", tmp_path / "out", now=NOW, calendar_path=tmp_path / "none.csv")
    page = path.read_text()
    assert page.count('class="tile"') == 30  # fifteen per language
    assert page.count('class="q-card q-row"') == 8  # the four questions per language
    # The name and subtitle in both languages, the old name and tagline gone, and the typeface served beside the pages.
    assert '<span class="wordmark-text">Chilómetro</span></a>' in page and "Métricas de la economía chilena" in page
    assert "Metrics of the Chilean economy" in page and 'class="brand-mark"' in page
    assert "pulso de la economía" not in page
    assert (tmp_path / "out" / "fonts" / "archivo-latin.woff2").exists() and (tmp_path / "out" / "fonts" / "OFL.txt").exists()
    assert 'url("fonts/archivo-latin.woff2")' in page
    assert 'url("../fonts/archivo-latin.woff2")' in (tmp_path / "out" / "inflacion" / "index.html").read_text()
    assert '<div class="lang-version" lang="es">' in page
    assert '<div class="lang-version" lang="en" hidden>' in page
    assert not re.search(r"\bnan\b", page, re.IGNORECASE)
    for slug in PAGES:
        sub = (tmp_path / "out" / slug / "index.html").read_text()
        assert '<div class="lang-version" lang="en" hidden>' in sub
        assert not re.search(r"\bnan\b", sub, re.IGNORECASE), slug


def test_menu_links_every_page_in_both_languages(tmp_path):
    site.build(tmp_path / "series", tmp_path / "out", now=NOW, calendar_path=tmp_path / "none.csv")
    home = (tmp_path / "out" / "index.html").read_text()
    spanish, english = home.split('<div class="lang-version" lang="en" hidden>')
    assert '<a href="./" aria-current="page">Inicio</a>' in spanish
    assert '<a href="inflacion/">Inflación</a>' in spanish and '<a href="metodos/">Métodos</a>' in spanish
    assert '<a href="./?lang=en" aria-current="page">Home</a>' in english
    assert '<a href="inflacion/?lang=en">Inflation</a>' in english
    page = (tmp_path / "out" / "inflacion" / "index.html").read_text()
    spanish, english = page.split('<div class="lang-version" lang="en" hidden>')
    assert '<a href="../">Inicio</a>' in spanish and '<a href="../inflacion/" aria-current="page">Inflación</a>' in spanish
    assert '<a href="../mercados/?lang=en">Markets</a>' in english
    # In-page sections: plain ids in Spanish, "en-" in English, each listed in the page's sub-menu.
    assert 'id="sorpresas"' not in spanish or '<a href="#sorpresas">' in spanish
    assert '<a href="#subyacente">IPC y subyacente</a>' in spanish and 'id="subyacente"' in spanish
    assert '<a href="#en-subyacente">CPI and core</a>' in english and 'id="en-subyacente"' in english
    # Each page names its own address, and the sitemap lists every page once.
    assert '<link rel="canonical" href="https://chilometro.cl/inflacion/">' in page
    sitemap = (tmp_path / "out" / "sitemap.xml").read_text()
    locs = [line.split("<loc>")[1].split("</loc>")[0] for line in sitemap.splitlines() if "<loc>" in line]
    assert locs[0] == "https://chilometro.cl/" and len(locs) == len(set(locs))
    assert "https://chilometro.cl/metodos/" in locs and "https://chilometro.cl/calendario/" in locs
    # At its domain's root the site serves a robots.txt that names the sitemap (December 27, 2026).
    robots = (tmp_path / "out" / "robots.txt").read_text()
    assert robots.startswith("User-agent: *\nAllow: /\n") and "Sitemap: https://chilometro.cl/sitemap.xml" in robots


def test_menu_items_carry_their_pages_sections():
    from chilometro.site.pages import nav

    menus = {"inflacion": [("subyacente", "IPC y subyacente"), ("datos", "Últimos datos")], "riesgos": [("monitor", "Monitor")],
             "actividad": [(f"s{i}", f"Sección {i}") for i in range(17)]}
    items = {n.slug: n for n in nav("../", "mercados", "es", menus)}
    assert [s.href for s in items["inflacion"].sections] == ["../inflacion/#subyacente", "../inflacion/#datos"]
    assert items["inflacion"].toggle == "Secciones de la página Inflación" and items["inflacion"].rows == 2
    assert not items["riesgos"].sections and not items[""].sections  # one section, or none: no dropdown
    assert items["actividad"].rows == 9  # 17 sections in two columns, read down the first
    english = {n.slug: n for n in nav("../", "inflacion", "en", menus)}
    assert [s.href for s in english["inflacion"].sections] == ["#en-subyacente", "#en-datos"]  # on its own page
    assert english["actividad"].sections[0].href == "../actividad/?lang=en#en-s0"
    assert english["inflacion"].toggle == "Sections of the Inflation page"


def test_pages_set_their_sections_in_the_agreed_order():
    """Each page's sections follow SECTION_ORDER, most important first, and the list places every section a page
    builds. The financial conditions index and the stress and uncertainty indices are on Riesgos, not Mercados."""
    from pathlib import Path

    from chilometro.site.data import Data
    from chilometro.site.fmt import ES, F
    from chilometro.site.sections import SECTION_ORDER, section_pages

    root = Path(__file__).resolve().parents[1]
    if not (root / "data" / "series" / "_meta.csv").exists():
        pytest.skip("no committed data")
    d = Data(root / "data" / "series", root / "registry" / "calendar.csv", today=pd.Timestamp("2026-12-27").date())
    pages = {page.slug: [sec.id for sec in page.sections] for page in section_pages(d, F(ES))}
    for slug, ids in pages.items():
        order = SECTION_ORDER[slug]
        assert set(ids) <= set(order), (slug, sorted(set(ids) - set(order)))
        assert ids == [sid for sid in order if sid in ids], slug
        assert "datos" not in ids or ids[-1] == "datos", slug
    assert "condiciones" in pages["riesgos"] and "estres" in pages["riesgos"]
    assert "condiciones" not in pages["mercados"] and "estres" not in pages["mercados"]
    assert pages["internacional"][0] == "mercados-globales"  # world markets first


def test_every_dropdown_link_reaches_a_section_in_its_language(tmp_path):
    """The menu's dropdowns: on every page, each page's sections under its name, linking to an id that exists there in
    the same language, with a button for the keyboard that starts hidden (charts.js shows it) and names the panel it
    opens."""
    from pathlib import Path
    from urllib.parse import urljoin, urlsplit

    root = Path(__file__).resolve().parents[1]
    if not (root / "data" / "series" / "_meta.csv").exists():
        pytest.skip("no committed data")  # without data, the pages have too few sections for most dropdowns
    out = tmp_path / "out"
    site.build(root / "data" / "series", out, now=NOW, calendar_path=root / "registry" / "calendar.csv")
    marker = '<div class="lang-version" lang="en" hidden>'
    halves = {}
    for path in out.rglob("index.html"):
        text, slug = path.read_text(), path.parent.relative_to(out).as_posix()
        if marker not in text:  # the emails' web copies (correo/<kind>/<date>/) are not site pages
            continue
        spanish, english = text.split(marker)
        halves[("" if slug == "." else slug + "/")] = {"es": spanish, "en": english}
    checked = 0
    for folder, versions in halves.items():
        for lang, html in versions.items():
            nav_html = html[html.index('<nav class="site-nav"'):html.index("</nav>")]
            drops = re.findall(r'<li class="has-drop"><a href="([^"]*)"[^>]*>([^<]+)</a><button type="button" '
                               r'class="drop-toggle" aria-expanded="false" aria-controls="([^"]+)" aria-label="([^"]+)" '
                               r'hidden>.*?<div class="nav-drop" id="([^"]+)">(.*?)</div>', nav_html, re.S)
            assert [label for _, label, *_ in drops] == (
                ["Actividad", "Empleo", "Inflación", "Mercados", "Comercio", "Fiscal", "Riesgos", "Internacional", "Métodos",
                 "Acerca de"] if lang == "es" else
                ["Activity", "Jobs", "Inflation", "Markets", "Trade", "Fiscal", "Risks", "International", "Methods", "About"])
            for page_href, label, controls, toggle, panel, links in drops:
                assert controls == panel and panel.startswith("en-menu-" if lang == "en" else "menu-")
                assert label in toggle and ";" not in toggle
                assert len(re.findall(rf'id="{panel}"', html)) == 1
                for href in re.findall(r'<a href="([^"]+)">', links):
                    target = urlsplit(urljoin("https://x/" + folder, href))
                    if href.startswith("#"):
                        assert urljoin("https://x/" + folder, page_href).split("?")[0] == "https://x/" + folder
                    else:
                        assert (target.query == "lang=en") == (lang == "en"), href
                    page = halves[target.path.lstrip("/")][lang]
                    assert target.fragment.startswith("en-") == (lang == "en"), href
                    assert f'id="{target.fragment}"' in page, (folder, href)
                    checked += 1
    assert checked > 500


def synthetic_monthly(start, values):
    return pd.Series(values, index=pd.date_range(start, periods=len(values), freq="MS"), dtype=float)


def test_page_uses_the_series_it_finds(tmp_path):
    root = tmp_path / "series"
    write_series("cpi_yoy", synthetic_monthly("2025-01-01", [4.0] * 22 + [4.8]), root)
    write_series("cpi_var", synthetic_monthly("2025-01-01", [0.3] * 22 + [0.6]), root)
    tpm_idx = pd.date_range("2026-12-01", "2026-12-23", freq="D")
    write_series("tpm", pd.Series([4.5] * 15 + [4.75] * 8, index=tpm_idx), root)
    meta = pd.DataFrame(
        {"key": ["cpi_yoy", "cpi_var", "tpm"], "frequency": ["MONTHLY", "MONTHLY", "DAILY"]}
    ).assign(**{c: "" for c in ["code", "title_es", "title_en", "first_date", "last_date", "n_obs", "raw_sha256"]})
    meta["changed_at"] = "2026-12-23T00:08:00+00:00"
    write_meta(meta.set_index("key"), root)
    page = site.build(root, tmp_path / "out", now=NOW).read_text()
    # A change carries what it is measured against, small beside the number, with the words on hover.
    assert ('<p class="tile-value">4.8%<abbr class="tile-basis" title="against the same month a year earlier">y/y</abbr>'
            '</p>') in page
    assert ('<p class="tile-value">4,8%<abbr class="tile-basis" title="frente al mismo mes del año anterior">a/a</abbr>'
            '</p>') in page
    assert "<span>+0,6% m/m</span>" in page and "<span>+0.6% m/m</span>" in page
    assert "a/a: frente al mismo período del año anterior." in page and "y/y: against the same period a year earlier." in page
    assert '<p class="tile-value">4,75%</p>' in page  # a level, not a change: no mark
    assert "+25 bp, effective Dec 16, 2026" in page
    assert "+25 pb, vigente desde el 16 dic 2026" in page
    assert "Data as of Dec 23, 2026, 00:08 UTC" in page and "Datos al 23 dic 2026, 00:08 UTC" in page
    assert page.index('lang="es"') < page.index('lang="en" hidden')
    for spec in re.findall(r'<script type="application/json" class="chart-spec">(.*?)</script>', page, re.S):
        json.loads(spec)


def test_the_dateline_counts_a_check_without_new_data(tmp_path):
    # The BDE last changed on Wednesday evening in Santiago; Thursday's 05:45 pull found nothing new. The dateline is
    # Thursday's, the day the sources were last checked. Synthetic data.
    from chilometro.tidy import write_checked

    root = tmp_path / "series"
    write_series("tpm", pd.Series([4.75] * 3, index=pd.date_range("2026-12-21", periods=3, freq="D")), root)
    meta = pd.DataFrame({"key": ["tpm"], "frequency": ["DAILY"]}).assign(
        **{c: "" for c in ["code", "title_es", "title_en", "first_date", "last_date", "n_obs", "raw_sha256"]})
    meta["changed_at"] = "2026-12-23T22:18:00+00:00"
    write_meta(meta.set_index("key"), root)
    now = datetime(2026, 12, 24, 8, 50, tzinfo=timezone.utc)
    before = site.build(root, tmp_path / "before", now=now).read_text()
    assert "Datos al miércoles 23 de diciembre de 2026" in before
    write_checked("2026-12-24T08:46:00+00:00", 1, 0, 0, root)
    page = site.build(root, tmp_path / "out", now=now).read_text()
    assert "Datos al jueves 24 de diciembre de 2026" in page and "Data as of Thursday, December 24, 2026" in page
    assert "Datos al 24 dic 2026, 08:46 UTC" in page  # the footer agrees
    # A check older than the last change does not move the date back.
    write_checked("2026-12-23T12:00:00+00:00", 1, 0, 0, root)
    assert "Datos al miércoles 23 de diciembre de 2026" in site.build(root, tmp_path / "old", now=now).read_text()


def test_chart_json_cannot_close_its_script_tag():
    chart = site.Chart("x", "t", {"series": [{"name": "</script><b>"}]}, [], [])
    assert "</script>" not in str(chart.spec_json)
    assert json.loads(str(chart.spec_json))["series"][0]["name"] == "</script><b>"


def test_coming_up_lists_key_releases_only(tmp_path):
    cal = tmp_path / "calendar.csv"
    pd.DataFrame([
        {"date": "2026-12-24", "time": "09:00", "source": "INE", "category": "", "url": "",
         "release": "Índice de Precios de Productor (IPP), período noviembre 2026"},
        {"date": "2026-12-28", "time": "", "source": "BCCh", "category": "", "url": "", "release": "Indicadores de Coyuntura Semanal (ICS)"},
        {"date": "2026-12-29", "time": "", "source": "BCCh", "category": "", "url": "", "release": "Comercio exterior semanal"},
        {"date": "2027-03-01", "time": "", "source": "BCCh", "category": "", "url": "", "release": "IMACEC - enero 2027"},
    ]).to_csv(cal, index=False)
    items = site.upcoming(cal, datetime(2026, 12, 23).date())
    # The weekly trade figures feed the Comercio page; the weekly business indicators do not.
    assert [i.release[:30] for i in items] == ["Índice de Precios de Productor", "Comercio exterior semanal"]
    assert items[0].day == "Thu Dec 24" and items[0].time == "09:00"


def test_spanish_formats():
    f = site.F(site.ES)
    assert f.num(1010.87, 2) == "1.010,87"
    assert f.pct(-1.0, signed=True) == "−1,0%"
    assert f.bp(25) == "+25 pb" and f.bp(0.2) == "sin cambio"
    assert f.period(pd.Timestamp("2026-07-01"), "QUARTERLY") == "3er trim. 2026"
    assert f.day(pd.Timestamp("2026-12-16")) == "16 dic 2026"
    assert f.rolling_quarter(pd.Timestamp("2027-01-01")) == "nov 2026–ene 2027"
    assert f.updown(1.5) == "un alza de 1,5 puntos"
    en = site.F(site.EN)
    assert en.num(1010.87, 2) == "1,010.87" and en.updown(-0.3) == "down 0.3 points"


def test_readings_say_when_each_figure_was_released(tmp_path):
    root = tmp_path / "series"
    write_series("cpi_yoy", synthetic_monthly("2025-01-01", [4.0] * 22 + [4.8]), root)
    write_series("cpi_var", synthetic_monthly("2025-01-01", [0.3] * 22 + [0.6]), root)
    write_series("eof_cpi", pd.Series([0.4, 0.5], index=pd.to_datetime(["2026-11-11", "2026-12-10"])), root)
    tpm_idx = pd.date_range("2026-12-01", "2026-12-23", freq="D")
    write_series("tpm", pd.Series([4.5] * 15 + [4.75] * 8, index=tpm_idx), root)
    meta = pd.DataFrame({"key": ["cpi_yoy", "cpi_var", "eof_cpi", "tpm"],
                         "frequency": ["MONTHLY", "MONTHLY", "DAILY", "DAILY"]})
    meta = meta.assign(**{c: "" for c in ["code", "title_es", "title_en", "first_date", "last_date", "n_obs", "raw_sha256",
                                          "changed_at", "last_seen"]})
    write_meta(meta.set_index("key"), root)
    cal = tmp_path / "calendar.csv"
    pd.DataFrame([
        {"date": "2026-12-07", "time": "08:00", "source": "INE", "category": "", "url": "",
         "release": "Índice de Precios al Consumidor (IPC), período noviembre 2026"},
        {"date": "2026-11-11", "time": "", "source": "BCCh", "category": "", "url": "",
         "release": "Encuesta de Operadores Financieros (EOF) pre RPM noviembre"},
    ]).to_csv(cal, index=False)
    site.build(root, tmp_path / "out", now=NOW, calendar_path=cal)
    home = (tmp_path / "out" / "index.html").read_text()
    spanish, english = home.split('<div class="lang-version" lang="en" hidden>')
    assert '<th scope="col">Publicado</th>' in spanish and '<th scope="col">Released</th>' in english
    assert re.search(r'IPC, variación en 12 meses.*?<td class="released" data-label="Publicado:">7 dic</td>', spanish, re.S)
    assert re.search(r'CPI, 12-month change.*?<td class="released" data-label="Released:">Dec 7</td>', english, re.S)
    assert re.search(r'Policy rate \(TPM\)</th>.*?<td class="released" data-label="Released:">daily</td>', english, re.S)
    # The front page carries the week's note and no release lists; "Just out" moved to the calendar,
    # where it lists the figures released in the last three weeks, not the daily ones.
    assert "Recién publicado" not in spanish and "Próximas publicaciones" not in spanish
    assert "subió la tasa de política monetaria de 4,50% a 4,75%" in spanish
    assert spanish.index('class="week-note"') < spanish.index("Cifras principales")
    calendar = (tmp_path / "out" / "calendario" / "index.html").read_text().split('<div class="lang-version" lang="en" hidden>')[0]
    just_out = calendar[calendar.index("Recién publicado"):calendar.index("Diciembre 2026") if "Diciembre 2026" in calendar else None]
    assert "lun 7 dic" in just_out and "IPC, variación en 12 meses" in just_out and "TPM" not in just_out
    # The CPI surprise: November's 0.6% against the 0.4% traders expected on November 11, as bars.
    inflation = (tmp_path / "out" / "inflacion" / "index.html").read_text()
    assert "una sorpresa de +0,2 pp" in inflation and "a +0.2 pp surprise" in inflation
    specs = [json.loads(x) for x in re.findall(r'<script type="application/json" class="chart-spec">(.*?)</script>', inflation, re.S)]
    bars = [s for s in specs if any(series["kind"] == "bars" for series in s["series"])]
    assert bars and bars[0]["y"]["signed"] is True


def test_bar_tables_put_zero_where_the_values_cross_it():
    from chilometro.site.sections import bar_table

    table = bar_table(site.F(site.EN), "t", [("Chile", -1.0, "Q3 2026", True), ("Peru", 3.0, "Q3 2026", False),
                                             ("Brazil", float("nan"), "", False)])
    assert [r.label for r in table.rows] == ["Peru", "Chile", "Brazil"]  # largest first, missing last
    assert table.zero == 25.0
    peru, chile, brazil = table.rows
    assert (peru.left, peru.width, peru.negative) == (25.0, 75.0, False)
    assert (chile.left, chile.width, chile.negative, chile.highlight) == (0.0, 25.0, True, True)
    assert brazil.value == "–" and brazil.width == 0


def test_a_bar_table_can_carry_a_second_measure_on_the_same_scale():
    from chilometro.site.sections import bar_table

    table = bar_table(site.F(site.EN), "t", [("A", 2.0, "", False, -2.0), ("B", 1.0, "", False, 4.0),
                                             ("C", 0.5, "", False)], second_head="Second", legend=("Bar", "Dot"))
    a, b, c = table.rows
    assert round(table.zero, 2) == 33.33  # the scale runs from −2 to 4, the second measure's range included
    assert (a.left, a.width, a.mark, a.second) == (33.33, 33.33, 0.0, "−2.0%")
    assert (b.mark, b.second) == (100.0, "+4.0%")
    assert c.mark is None and c.second == "–"  # a row without the second measure shows a dash in its column


def test_division_contributions_add_up_to_the_headline(tmp_path):
    """Synthetic: 13 division indices and weights; the contributions must sum to the weighted index's change."""
    from chilometro.site.data import Data
    from chilometro.site.sections import division_contributions, headline_from_divisions

    root = tmp_path / "series"
    months = pd.date_range("2023-01-01", "2026-11-01", freq="MS")
    keys = []
    for n in range(1, 14):
        growth = 1 + 0.002 * n  # each division grows at its own monthly rate
        write_series(f"cpi_div{n:02d}", pd.Series([100 * growth ** i for i in range(len(months))], index=months), root)
        write_series(f"cpi_w{n:02d}", pd.Series([float(n)] * 3, index=months[:3]), root)
        keys += [f"cpi_div{n:02d}", f"cpi_w{n:02d}"]
    meta = pd.DataFrame({"key": keys, "frequency": "MONTHLY"}).assign(
        **{c: "" for c in ["code", "title_es", "title_en", "first_date", "last_date", "n_obs", "raw_sha256", "changed_at"]})
    write_meta(meta.set_index("key"), root)
    d = Data(root)
    month, rows = division_contributions(d)
    assert month == pd.Timestamp("2026-11-01") and len(rows) == 13
    headline = headline_from_divisions(d)
    assert sum(r[3] for r in rows) == pytest.approx(headline.iloc[-1], abs=1e-9)
    assert rows[12][2] > rows[0][2]  # division 13 grew fastest


def test_build_with_the_committed_data(tmp_path):
    """The whole site from the data files in the repository (offline): every page builds in both languages."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    series = root / "data" / "series"
    if not (series / "_meta.csv").exists():
        pytest.skip("no committed data")
    calendar = root / "registry" / "calendar.csv"
    site.build(series, tmp_path / "out", now=NOW, calendar_path=calendar if calendar.exists() else None)
    for slug in ["", *PAGES, "comercio", "fiscal"]:
        page = (tmp_path / "out" / slug / "index.html").read_text()
        assert 'lang="es"' in page and 'lang="en"' in page
        for spec in re.findall(r'<script type="application/json" class="chart-spec">(.*?)</script>', page, re.S):
            json.loads(spec)
        # Every chart offers its image and a link to it (charts.js shows the buttons).
        assert page.count('<figure class="chart"') == page.count('data-tool="png"') == page.count('data-tool="link"')
    layout = section_layout(tmp_path / "out")
    # A panel and its table share a row, and a panel alone in its section sets its charts two to a row.
    assert layout["inflacion/combustibles"]["cell"] and layout["inflacion/sorpresas"]["cell"]
    assert layout["empleo/grupos"]["cell"]
    for key in ("empleo/informalidad", "empleo/flujos", "mercados/tasas", "comercio/exportaciones",
                "comercio/importaciones", "fiscal/balance"):
        assert layout[key]["row"], key


def section_layout(out) -> dict:
    """For each Spanish section of the built site: whether a table sits in the panels' grid and whether a panel sets its
    charts in a row."""
    from bs4 import BeautifulSoup

    found = {}
    for page in out.rglob("index.html"):
        slug = page.parent.name
        soup = BeautifulSoup(page.read_text(), "html.parser")
        for section in soup.select("section.page-section[id]"):
            if section["id"].startswith("en-"):
                continue
            found[f"{slug}/{section['id']}"] = {"cell": section.select_one(".q-grid > .q-cell") is not None,
                                                "row": section.select_one(".q-card > .figs-row") is not None}
    return found


class ReaderText:
    """Collects what a reader can see or hear on a page: text outside scripts and styles, labels and titles, and the
    strings inside the JSON the page's scripts turn into charts and search results."""

    LABELS = {"title", "aria-label", "alt", "placeholder", "content"}

    def __init__(self, page: str):
        from html.parser import HTMLParser

        self.texts: list[str] = []
        collector = self

        class Parser(HTMLParser):
            script: list[str] | None = None

            def handle_starttag(self, tag, attrs):
                collector.texts += [v for k, v in attrs if v and k in collector.LABELS]
                if tag in ("script", "style"):
                    self.script = [] if dict(attrs).get("type", "").endswith("json") else None
                    self.skip = True

            def handle_endtag(self, tag):
                if tag in ("script", "style"):
                    if self.script is not None:
                        collector.strings(json.loads("".join(self.script)))
                    self.script, self.skip = None, False

            def handle_data(self, data):
                if getattr(self, "skip", False):
                    if self.script is not None:
                        self.script.append(data)
                else:
                    collector.texts.append(data)

        Parser(convert_charrefs=True).feed(page)

    def strings(self, value):
        if isinstance(value, str):
            self.texts.append(value)
        elif isinstance(value, dict):
            for v in value.values():
                self.strings(v)
        elif isinstance(value, list):
            for v in value:
                self.strings(v)


SIGNED_VERB = re.compile(r"\b(vari(?:ó|o|aron|ado)|changed)\s+[+−-]\d")


def test_no_semicolons_in_what_readers_see(tmp_path):
    """Semicolons read as machine-written: every sentence on the site is written without them, in both languages. A
    verb follows the sign of the change it reports ("cayó 1,1%", not "varió −1,1%"), as the same figure reads on every
    page. The README names it outside its opening, and
    the README and the site together name it at most five times."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    series = root / "data" / "series"
    if not (series / "_meta.csv").exists():
        pytest.skip("no committed data")
    calendar = root / "registry" / "calendar.csv"
    out = tmp_path / "out"
    site.build(series, out, now=NOW, calendar_path=calendar if calendar.exists() else None)
    credits = re.compile(r"credited site|credited site", re.IGNORECASE)
    found, named, signed = [], {}, []
    for page in sorted(out.rglob("*.html")):
        where = page.relative_to(out).as_posix()
        html = page.read_text()
        for text in ReaderText(html).texts:
            if ";" in text:
                found.append(f"{where}: {text.strip()[:120]}")
            for m in SIGNED_VERB.finditer(text):
                signed.append(f"{where}: {text[max(0, m.start() - 60):m.end() + 20]}")
        if credits.search(html):  # the whole source: text, links, inlined styles and scripts
            named[where] = len(credits.findall(html))
    assert not found, "\n".join(found[:20])
    assert not signed, "\n".join(signed[:20])
    allowed = {"metodos/index.html": 2}  # one sentence, in each language
    assert all(n <= allowed.get(where, 0) for where, n in named.items()), named
    readme = re.sub(r"\]\(https?://[^)]*\)", "]", (root / "README.md").read_text(encoding="utf-8"))  # a link's text, once
    assert not credits.search(readme.split("\n## ")[0]), "the README's opening names it"
    assert len(credits.findall(readme)) + sum(named.values()) / 2 <= 5, (len(credits.findall(readme)), named)


def test_reader_text_finds_semicolons_in_labels_and_chart_specs():
    page = ('<p>Uno, dos.</p><span aria-label="a; b"></span><style>p { color: red; }</style>'
            '<script>var x = 1;</script><script type="application/json">{"title": "c; d", "n": 1}</script>')
    texts = ReaderText(page).texts
    assert "a; b" in texts and "c; d" in texts
    assert not any("color" in t or "var x" in t for t in texts)


def test_charts_offer_their_data_as_csv(tmp_path):
    root = tmp_path / "series"
    write_series("cpi_yoy", synthetic_monthly("2017-01-01", [3.0] * 110 + [4.8]), root)
    site.build(root, tmp_path / "out", now=NOW, calendar_path=tmp_path / "none.csv")
    home = (tmp_path / "out" / "index.html").read_text()
    links = re.findall(r'<a href="datos/([^"]+\.csv)" download>', home)
    assert "es-chart-inflation.csv" in links and "en-chart-inflation.csv" in links
    text = (tmp_path / "out" / "datos" / "es-chart-inflation.csv").read_text().splitlines()
    assert text[0].startswith("fecha,") and text[-1].endswith(",4.8")
    english = (tmp_path / "out" / "datos" / "en-chart-inflation.csv").read_text().splitlines()
    assert english[0].startswith("date,")


def test_licensed_ipsa_closes_are_not_offered_for_download(tmp_path):
    from chilometro.site.charts import chart
    from chilometro.site.fmt import EN, F as Fmt

    s = pd.Series([1.0, 2.0], index=pd.to_datetime(["2026-12-21", "2026-12-22"]))
    assert chart(Fmt(EN), "x", "t", [("IPSA", s, 1)], since="2026-01-01", download=False).csv == ""
    assert chart(Fmt(EN), "x", "t", [("IPSA", s, 1)], since="2026-01-01").csv.startswith("date,IPSA")


def test_every_release_the_site_uses_links_to_a_page(tmp_path):
    from chilometro.releases import RULES
    from chilometro.site.home import RELEASE_PAGES, release_page

    assert {rule.pattern for rule in RULES.values()} <= set(RELEASE_PAGES)
    assert release_page("IMACEC - noviembre 2026") == "actividad"
    assert release_page("Encuesta de Crédito Bancario (ECB) 4to trimestre 2026") == "mercados"
    assert release_page("Encuesta Mensual de Alojamiento Turístico (EMAT)") == "actividad"
    assert release_page("Molienda de Trigo, período noviembre 2026") == ""
    cal = tmp_path / "calendar.csv"
    pd.DataFrame([{"date": "2026-12-28", "time": "", "source": "BCCh", "category": "", "url": "",
                   "release": "IMACEC - noviembre 2026"}]).to_csv(cal, index=False)
    site.build(tmp_path / "series", tmp_path / "out", now=NOW, calendar_path=cal)
    calendar = (tmp_path / "out" / "calendario" / "index.html").read_text()
    assert '<a href="../actividad/">IMACEC - noviembre 2026</a>' in calendar
    assert '<a href="../actividad/?lang=en">IMACEC - noviembre 2026</a>' in calendar


def test_calendar_ics_lists_the_sites_releases(tmp_path):
    from chilometro.site.ics import calendar_ics

    cal = tmp_path / "calendar.csv"
    pd.DataFrame([  # synthetic rows
        {"date": "2026-12-28", "time": "", "source": "BCCh", "category": "", "url": "", "release": "IMACEC - noviembre 2026"},
        {"date": "2026-12-30", "time": "09:00", "source": "INE", "category": "", "url": "",
         "release": "Boletín Empleo Nacional, trimestre septiembre-noviembre 2026, con un nombre largo que obliga a plegar la línea"},
        {"date": "2026-12-29", "time": "", "source": "INE", "category": "", "url": "", "release": "Encuesta de turismo"},
    ]).to_csv(cal, index=False)
    text = calendar_ics(cal, pd.Timestamp("2026-12-23").date(), now=NOW)
    assert text.startswith("BEGIN:VCALENDAR\r\n") and text.endswith("END:VCALENDAR\r\n")
    assert text.count("BEGIN:VEVENT") == 2 and "turismo" not in text
    assert "DTSTART;VALUE=DATE:20261228" in text and "DTSTART;TZID=America/Santiago:20261230T090000" in text
    assert all(len(line.encode("utf-8")) <= 75 for line in text.split("\r\n"))
    assert "URL:https://chilometro.cl/actividad/" in text


def test_methods_page_says_how_far_each_source_reaches(tmp_path):
    import json

    from chilometro.site.pages import methods_page

    root = tmp_path / "data"
    (root / "series").mkdir(parents=True)
    (root / "sp").mkdir()
    (root / "sp" / "source.json").write_text(json.dumps({"last_month": "2026-05", "retrieved_at": "2026-12-23T02:11:58+00:00"}))  # synthetic
    d = site.Data(root / "series")
    page = methods_page(site.F(site.ES), d)
    status = next(topic for topic in page.topics if topic.id == "estado")
    assert status.items == ["Superintendencia de Pensiones, cotizantes: hasta may 2026 (unos siete meses de rezago)."]
    assert page.topics[-1].id == "estado"  # who makes the site is on Acerca de


def test_about_page_takes_suggestions_by_email(tmp_path):
    site.build(tmp_path / "series", tmp_path / "out", now=NOW, calendar_path=tmp_path / "none.csv")
    page = (tmp_path / "out" / "acerca" / "index.html").read_text()
    spanish, english = page.split('<div class="lang-version" lang="en" hidden>')
    for version, anchor, back in ((spanish, "", "acerca/?enviado=1#sugerencias"),
                                  (english, "en-", "acerca/?lang=en&amp;enviado=1#en-sugerencias")):
        assert f'<section id="{anchor}sugerencias"' in version
        assert '<form class="contact-form" action="https://formsubmit.co/datos@chilometro.cl" method="POST"' in version
        assert f'name="_next" value="https://chilometro.cl/{back}"' in version
        for field in ('name="nombre"', 'name="email" type="email"', 'name="tipo"', 'name="pagina"', 'name="mensaje"'):
            assert field in version, field
        assert version.count(" required") == 3  # name, email and message
        assert 'name="_honey"' in version and 'class="form-thanks" role="status" hidden' in version
    assert "trabajo en curso" in spanish and "work in progress" in english
    for built in (tmp_path / "out").rglob("*.html"):  # the author's own address stays off the site
        assert "gmail.com" not in built.read_text(), built
    assert "<option>Todo el sitio</option>" in spanish and "<option>Activity</option>" in english
