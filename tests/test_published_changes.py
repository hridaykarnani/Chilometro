"""Offline tests for the Empleo audit of December 27, 2026: changes in INE's rates are the difference of the published
figures, as INE reports them, the change in employment is INE's total, and the dismissal notices' 12-month sum names its
cause. Every series here is synthetic, made up for the tests (the unemployment rates copy the BDE's unrounded values of
Aug–Oct 2025 and 2026 so the rounding case is the real one)."""

import math

import pandas as pd

from chilometro.site.data import Data
from chilometro.site.fmt import EN, ES, F, shown, shown_series
from chilometro.tidy import write_series


def monthly(values, start):
    return pd.Series(values, index=pd.date_range(start, periods=len(values), freq="MS"), dtype=float)


def test_a_change_is_the_difference_of_the_printed_figures():
    es, en = F(ES), F(EN)
    # INE: 10.0% in Aug–Oct 2026 against 8.4% a year earlier is +1.6 pp, though the BDE's rates differ by 1.53.
    assert es.pp_between(9.977, 8.448) == "+1,6 pp" and en.pp_between(9.977, 8.448) == "+1.6 pp"
    assert es.pp(9.977 - 8.448) == "+1,5 pp"  # the unrounded difference the site used to print
    assert es.updown_between(9.858, 8.344) == "un alza de 1,6 puntos"
    assert en.updown_between(9.858, 8.344) == "up 1.6 points"
    assert es.pp_between(8.210, 8.205) == "sin cambio"  # Tarapacá: 8.2% both years
    assert es.pp_between(10.867, 7.633) == "+3,3 pp"  # Maule, as INE reported it (unrounded: 3.23)
    assert es.pp_between(4.75, 4.5, 2) == "+0,25 pp"
    assert math.isnan(shown(float("nan"))) and shown(9.977) == 10.0 and shown(6.05, 2) == 6.05
    assert list(shown_series(pd.Series([9.858, 8.344]))) == [9.9, 8.3]


def test_the_rise_from_the_low_uses_the_published_rate(tmp_path):
    from chilometro.site.labor_panels import published_rise, unemployment_rise_panel

    root = tmp_path / "series"
    # Synthetic SA rate: 8.6% for years, a low of 8.344 in Oct 2025, then up to 9.858 in Oct 2026.
    rate = monthly([8.6] * 24 + [8.344] + [8.6, 8.8, 9.0, 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7, 9.8, 9.858], "2023-10-01")
    write_series("unemployment", rate, root)
    _, rise = published_rise(Data(root))
    assert rise.iloc[-1] == 1.6  # 9.9 − 8.3, not 1.514
    reading = unemployment_rise_panel(Data(root), F(ES)).reading
    assert "de ago–oct 2026 (9,9%) está 1,6 puntos sobre su mínimo de los 12 meses anteriores (8,3%, ago–oct 2025)" in reading
    note = unemployment_rise_panel(Data(root), F(EN)).footnote
    assert "the seasonally adjusted rate INE publishes, to one decimal" in note


def test_the_jobs_page_gives_ines_change_in_the_unemployment_rate(tmp_path):
    from chilometro.site.home import labor_rows
    from chilometro.site.sections import jobs_page

    root = tmp_path / "series"
    write_series("unemployment", monthly([8.3] * 12 + [8.344] + [9.5] * 11 + [9.858], "2024-10-01"), root)
    write_series("unemployment_nsa", monthly([8.5] * 12 + [8.448] + [9.6] * 11 + [9.977], "2024-10-01"), root)
    page = jobs_page(Data(root), F(ES))
    reading = page.sections[0].panels[0].reading
    assert "fue 9,9% en ago–oct 2026, un alza de 1,6 puntos respecto de un año antes" in reading
    assert "La tasa sin desestacionalizar, la que destaca el INE, fue 10,0% (+1,6 pp en un año)." in reading
    rows = {r.label: r for r in labor_rows(Data(root), F(ES))}
    assert rows["Tasa de desocupación, sin desest."].change == "+1,6 pp en un año"
    assert rows["Tasa de desocupación, desest."].change == "+1,6 pp en un año"


def test_the_change_in_employment_is_ines_total_not_the_sum_of_rounded_categories(tmp_path):
    from chilometro.site.labor_panels import CATEGORIES, groups_section

    root = tmp_path / "series"
    months = 25
    # Synthetic categories rounded as the BDE rounds them: they add up to −35.5 thousand, INE's total to −35.4.
    changes = {"employed_wage_earners": -141.7, "employed_own_account": 106.9, "employed_employers": -1.7,
               "employed_domestic": -5.4, "employed_family": 6.4}
    levels = {"employed_wage_earners": 6950.0, "employed_own_account": 1882.0, "employed_employers": 288.0,
              "employed_domestic": 215.0, "employed_family": 51.4}
    for key, *_ in CATEGORIES:
        write_series(key, monthly([levels[key]] * (months - 1) + [levels[key] + changes[key]], "2024-10-01"), root)
    total = sum(levels.values())
    write_series("employed_nsa", monthly([total] * (months - 1) + [total - 35.4], "2024-10-01"), root)
    section = groups_section(Data(root), F(ES))
    panel = next(p for p in section.panels if p.title == "Ocupados por categoría")
    assert "Sumando empleadores, servicio doméstico y familiares no remunerados, la ocupación disminuyó en 35 mil personas." in panel.reading
    line = panel.charts[0].spec["series"][-1]
    assert line["kind"] == "total"
    assert "salvo por el redondeo de cada categoría" in panel.footnote


def test_the_dismissals_twelve_month_sum_names_its_cause(tmp_path):
    from chilometro.site.dismissals import dismissals_panel

    root = tmp_path / "series"
    root.mkdir(parents=True)
    dt = tmp_path / "dt"
    dt.mkdir()
    months = pd.date_range("2024-10-01", "2026-09-01", freq="MS")
    pd.DataFrame({"month": months.strftime("%Y-%m-%d"), "total": 200000, "art161": 40000, "total_yoy": 1.0,
                  "art161_yoy": 1.0, "report": "2026-09-01"}).to_csv(dt / "dismissals.csv", index=False)
    es, en = dismissals_panel(Data(root), F(ES)), dismissals_panel(Data(root), F(EN))
    assert "Por necesidades de la empresa, en los 12 meses a sept 2026 sumaron 480.000 trabajadores, 0,0% frente" in es.reading
    assert "For the firm's needs, the 12 months to Sep 2026 added up to 480,000 workers" in en.reading


def test_taxable_pay_bonuses_belong_to_the_superintendencias_series(tmp_path):
    from chilometro.site.taxable_pay import taxable_pay_panel

    root = tmp_path / "series"
    root.mkdir(parents=True)
    sp = tmp_path / "sp"
    sp.mkdir()
    months = pd.date_range("2023-01-01", "2026-05-01", freq="MS")
    pd.DataFrame({"month": months.strftime("%Y-%m-%d"), "avg_total": 1.2e6, "med_total": 9e5, "med_men": 1e6,
                  "med_women": 8e5}).to_csv(sp / "pay.csv", index=False)
    note = taxable_pay_panel(Data(root), F(ES)).footnote
    # The bonuses come before the INE sentence, so they read as the Superintendencia's, whose pay jumps in September
    # and December, not INE's index.
    assert note.index("Sube en septiembre y diciembre con los aguinaldos") < note.index("El índice del INE, en cambio")
