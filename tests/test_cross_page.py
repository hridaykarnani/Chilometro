"""Offline tests for the cross-page check of December 27, 2026: the same figure reads the same wherever it appears
(value, date, unit and wording). Every series and file below is synthetic, made up for the tests."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from chilometro.site.data import Data
from chilometro.site.fmt import EN, ES, F, add_up
from chilometro.tidy import write_series


def monthly(values, start="2024-01-01"):
    return pd.Series(values, index=pd.date_range(start, periods=len(values), freq="MS"), dtype=float)


def quarterly(values, start="2024-01-01"):
    return pd.Series(values, index=pd.date_range(start, periods=len(values), freq="QS"), dtype=float)


# ---------------------------------------------------------------- printed parts add up


@pytest.mark.parametrize("total, parts", [
    (4.8, [1.464471, 0.615338, 0.831369, 1.447660, 0.476024]),  # November 2026's CPI contributions
    (3.5, [1.46, 0.61, 0.83, 1.45, -0.82]),
    (-0.3, [-0.25, -0.04, -0.01]),
    (2.0, [0.65, 0.65, 0.65, 0.05]),
])
def test_add_up_reaches_the_printed_total(total, parts):
    rounded = add_up(total, parts, 1)
    assert round(sum(rounded), 1) == round(total, 1)
    assert all(abs(r - p) < 0.1 + 1e-9 for r, p in zip(rounded, parts))  # no part moves a whole unit


def test_add_up_falls_back_to_plain_rounding_when_the_total_is_out_of_reach():
    assert add_up(9.9, [1.04, 1.04], 1) == [1.0, 1.0]


def test_front_page_sums_the_printed_volatile_contributions():
    """The Inflación page lists the five contributions and the front page sums the volatile ones: 0.8 + 1.4 + 0.5 is
    2.7 there and here, though the unrounded sum (2.755) would print 2.8."""
    from chilometro.site.cpi_parts import COMPONENTS, printed, volatile_sentence

    keys = [k for k, *_ in COMPONENTS]
    values = dict(zip(keys, [1.464471, 0.615338, 0.831369, 1.447660, 0.476024]))
    parts = pd.DataFrame([{**values, "total": sum(values.values()), "headline": 4.83486}],
                         index=[pd.Timestamp("2026-11-01")])
    headline, now = printed(parts, "2026-11-01", 4.8)
    assert headline == 4.8 and round(sum(now.values()), 1) == 4.8
    assert [now[k] for k in keys] == [1.5, 0.6, 0.8, 1.4, 0.5]
    assert volatile_sentence(F(ES), parts, "2026-11-01", 4.8) == (
        " De los 4,8 puntos porcentuales de inflación, los precios volátiles aportaron 2,7 (la energía, 1,4).")
    assert "volatile prices contributed 2.7 (energy, 1.4)" in volatile_sentence(F(EN), parts, "2026-11-01", 4.8)


# ---------------------------------------------------------------- one convention for the lending survey, bp for spreads


def test_lending_standards_read_alike_on_every_page():
    f, e = F(ES), F(EN)
    assert f.net_easier(7.15) == "7% neto más flexibles" and e.net_easier(7.15) == "7% net easier"
    assert f.net_easier(-9.1) == "9% neto más restrictivos" and e.net_easier(-9.1) == "9% net tighter"
    assert f.net_easier(0.2) == "sin cambio neto"
    from chilometro.site.fci import BY_KEY, natural_text

    # The index stores tightening less easing (up is tighter): the text gives the survey's own convention.
    assert natural_text(f, BY_KEY["lending_standards"], -7.15) == "7% neto más flexibles"
    assert natural_text(e, BY_KEY["lending_standards"], 9.1) == "9% net tighter"


def test_index_spreads_print_in_basis_points():
    from chilometro.site.fci import BY_KEY, natural_text, phrase

    f = F(ES)
    assert natural_text(f, BY_KEY["policy_gap"], 0.09) == "+9 pb"
    assert natural_text(f, BY_KEY["sov_spread"], 0.84) == "84 pb"  # a level that is always positive: no sign
    assert natural_text(F(EN), BY_KEY["mortgage_spread"], 1.43) == "143 bp"
    assert natural_text(f, BY_KEY["ebp"], 0.25).endswith(" pp")  # the excess bond premium stays in points
    assert phrase(f, BY_KEY["lending_standards"], 3.0, -7.0).startswith(
        "los estándares de la encuesta de crédito bancario pasaron de 3% neto más restrictivos a 7%")
    assert BY_KEY["policy_gap"].en == "Policy rate against the one expected in 23 months"


# ---------------------------------------------------------------- month-to-date averages say how far they reach


def test_month_to_date_names_the_last_day_only_while_the_month_runs():
    from chilometro.site.risk import month_to_date, period_text

    running = pd.Series(1.0, index=pd.bdate_range("2026-11-02", "2026-12-23"))
    done = pd.Series(1.0, index=pd.bdate_range("2026-10-01", "2026-11-30"))
    assert month_to_date(running) == pd.Timestamp("2026-12-23") and month_to_date(done) is None
    assert period_text(F(ES), pd.Timestamp("2026-12-01"), "MONTHLY", pd.Timestamp("2026-12-23")) == "dic 2026 hasta el 23"
    assert period_text(F(EN), pd.Timestamp("2026-12-01"), "MONTHLY", pd.Timestamp("2026-12-22")) == "Dec 2026 to the 22nd"
    assert period_text(F(ES), pd.Timestamp("2026-11-01"), "MONTHLY", pd.Timestamp("2026-12-23")) == "nov 2026"


def test_risk_curve_reads_in_basis_points_as_the_front_page_tile(tmp_path):
    from chilometro.site.risk import indicators, signals

    root = tmp_path / "series"
    days = pd.bdate_range("2014-01-01", "2026-12-11")
    write_series("bcp_10y", pd.Series(6.0, index=days), root)
    write_series("bcp_2y", pd.Series(5.11, index=days), root)
    d = Data(root)
    curve = [i for i in indicators(d) if i.key == "curve"][0]
    assert curve.unit == " pb" and curve.series.iloc[-1] == pytest.approx(89.0)
    assert curve.through == pd.Timestamp("2026-12-11")
    from chilometro.site.risk import value_text

    assert value_text(F(ES), curve, 89.0) == "+89 pb" and value_text(F(EN), curve, 89.0) == "+89 bp"
    signal = [s for s in signals(d) if s.key == "curve"][0]
    assert signal.unit == " pb" and signal.value.iloc[-1] == pytest.approx(89.0)


# ---------------------------------------------------------------- the 10-year Treasury, one source on every page


def test_long_rates_reach_the_par_curve_days_fred_does_not_have(tmp_path):
    from chilometro.site.long_rates import long_rates

    days = pd.bdate_range("2024-01-02", "2026-12-23")
    n = len(days)
    write_series("bcp_10y", pd.Series(np.linspace(5.0, 6.11, n), index=days), tmp_path / "series")
    write_series("bcu_10y", pd.Series(np.linspace(2.0, 2.76, n), index=days), tmp_path / "series")
    us = pd.Series(np.linspace(4.0, 5.03, n), index=days)
    fred = tmp_path / "fred"
    fred.mkdir(parents=True)
    pd.DataFrame({"date": days[:-2].strftime("%Y-%m-%d"), "value": us.iloc[:-2].round(6)}).to_csv(
        fred / "dgs10.csv", index=False)  # FRED ends two days early, as it posts a day late
    treasury = tmp_path / "treasury"
    treasury.mkdir()
    pd.DataFrame({"date": days[-2:].strftime("%Y-%m-%d"), "3m": 4.0, "2y": 4.6, "5y": 4.7, "10y": us.iloc[-2:].round(6),
                  "30y": 5.3, "posted": "2026-12-23T20:50:00Z"}).to_csv(treasury / "par_yields.csv", index=False)
    r = long_rates(Data(tmp_path / "series"))
    assert r.when == pd.Timestamp("2026-12-23") and r.us == pytest.approx(5.03)

    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "long_rates_rebuild", Path(__file__).resolve().parents[1] / "measures" / "long_rates" / "build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    rebuilt = module.build(tmp_path)
    assert rebuilt["long_us_10y"]["date"] == "2026-12-23"
    assert rebuilt["long_us_10y"]["value"] == pytest.approx(5.03)


# ---------------------------------------------------------------- readings that tie to the other pages


def test_composite_gives_ine_s_published_change_and_its_moving_quarter(tmp_path):
    from chilometro.site.composite import ACTIVITY, Composite, components_grid

    root = tmp_path / "series"
    rates = [8.0 + 0.0 * i for i in range(30)] + [8.448, 8.4, 8.4, 8.4, 8.4, 8.4, 8.4, 8.4, 8.4, 8.4, 8.4, 8.4, 9.977]
    # synthetic: 9.977 against 8.448 a year earlier, published as 10.0 and 8.4: +1.6 pp as INE reports it
    unemployment = monthly(rates, start="2023-04-01")  # the last month is Aug–Oct 2026
    write_series("unemployment", unemployment, root)
    write_series("employed_sa", monthly([9000 + i for i in range(len(rates))], start="2023-04-01"), root)
    component = [c for c in ACTIVITY if c.key == "unemployment_change"][0]
    change = component.build(Data(root))
    assert change.iloc[-1] == pytest.approx(1.6)
    assert component.moving_quarters and [c for c in ACTIVITY if c.key == "employment_yoy"][0].moving_quarters
    when = change.index[-1]
    grid = components_grid(F(ES), Composite(pd.Series([-0.9], index=[when]), pd.DataFrame({component.key: [-2.4]},
                                                                                          index=[when]),
                                            {component.key: change}, {}, [component]))
    assert grid.rows[0] == ["Tasa de desocupación, cambio en 12 meses", "+1,6 pp", "ago–oct 2026", "−2,4"]


def test_regional_reading_names_national_gdp_beside_the_sum_of_the_regions(tmp_path):
    from chilometro.site.tracker_panels import GDP_REGIONS, regional_gdp_section

    root = tmp_path / "series"
    base = [100.0, 101.0, 102.0, 103.0]
    for code, _ in GDP_REGIONS:
        write_series(f"gdp_r{code}", quarterly(base + base + [base[0] * 0.99]), root)
    write_series("gdp_regionalized", quarterly(base + base + [base[0] * 0.987]), root)  # synthetic: −1.3%
    write_series("gdp_q", quarterly(base + base + [base[0] * 0.989]), root)  # synthetic: −1.1%
    reading = regional_gdp_section(Data(root), F(ES)).panels[0].reading
    assert ("La suma de las regiones cayó 1,3%. El PIB nacional, que suma además los impuestos sobre los productos y lo "
            "extrarregional, cayó 1,1%.") in reading
    english = regional_gdp_section(Data(root), F(EN)).panels[0].reading
    assert "The sum of the regions fell 1.3%. National GDP, which also counts taxes on products" in english


def test_front_page_jobs_question_matches_the_empleo_page():
    from chilometro.site.fmt import F as Fmt

    import inspect

    from chilometro.site import home, sections

    assert "¿Cómo va el mercado laboral?" in inspect.getsource(home.q_labor)
    assert "¿Cómo va el mercado laboral?" in inspect.getsource(sections)
    assert "¿Cómo va la actividad?" in inspect.getsource(sections.activity_page)
    assert Fmt(ES).t("a", "b") == "a"


def test_recent_list_carries_the_policy_meeting_with_the_survey(tmp_path):
    from chilometro.site.home import recent_releases

    root = tmp_path / "series"
    days = pd.bdate_range("2026-11-02", "2026-12-24")
    tpm = pd.Series(4.5, index=days)
    tpm[tpm.index >= "2026-12-16"] = 4.75
    write_series("tpm", tpm, root)
    write_series("eof_tpm", pd.Series([4.5, 4.5], index=pd.to_datetime(["2026-11-25", "2026-12-10"])), root)
    bcch = tmp_path / "bcch"
    bcch.mkdir()
    pd.DataFrame({"date": ["2026-10-28", "2026-12-15"], "action": ["hold", "raise"], "change_bp": [0, 25],
                  "level": [4.5, 4.75]}).to_csv(bcch / "rpm.csv", index=False)
    items = recent_releases(Data(root), F(ES), pd.Timestamp("2026-12-27"))
    meeting = [r for r in items if r.page == "mercados"]
    assert len(meeting) == 1
    assert (meeting[0].label, meeting[0].value, meeting[0].period) == (
        "Tasa de política monetaria (TPM)", "4,75%", "desde el 16 dic 2026")
    assert meeting[0].expect == "esperado 4,50% (EOF)"
    english = [r for r in recent_releases(Data(root), F(EN), pd.Timestamp("2026-12-27")) if r.page == "mercados"]
    assert english[0].expect == "expected 4.50% (EOF)"


def test_debt_reading_reads_the_year_end_projection_against_the_latest_quarter():
    from chilometro.site.fiscal_parts import year_end_sentence

    gross = quarterly([42.35, 41.65, 42.80, 42.80, 43.2508, 41.5363, 42.41, 43.02, 44.7], start="2024-07-01")
    text = year_end_sentence(F(ES), gross, pd.Timestamp("2026-07-01"), 2026, 42.695)
    assert text == (" Esa proyección está 2,0 puntos bajo la razón del 3er trim. 2026. Un año antes, la razón pasó de "
                    "43,3% en el 3er trim. 2025 a 41,5% en el 4º trim. 2025.")
    assert year_end_sentence(F(ES), gross, pd.Timestamp("2026-07-01"), 2027, 42.695) == ""  # another year
    assert "That projection is 2.0 points below the ratio in Q3 2026." in year_end_sentence(
        F(EN), gross, pd.Timestamp("2026-07-01"), 2026, 42.695)


def test_measures_read_the_exchange_closes_for_the_month_to_date(tmp_path):
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "fci_rebuild", Path(__file__).resolve().parents[1] / "measures" / "financial_conditions" / "build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    write_series("ipsa", monthly([10000.0] * 11, start="2026-01-01"), tmp_path / "series")
    licensed = tmp_path / "licensed"
    licensed.mkdir()
    days = pd.bdate_range("2026-12-01", "2026-12-23")
    pd.DataFrame({"date": days.strftime("%Y-%m-%d"), "close": 10500.0, "change": 0.0}).to_csv(
        licensed / "ipsa_daily.csv", index=False)
    (licensed / "ipsa_daily.json").write_text(json.dumps({"source": "Bolsa de Santiago"}))
    out = module.ipsa_monthly(tmp_path, lambda s: s)
    assert out.index[-1] == pd.Timestamp("2026-12-01") and out.iloc[-1] == pytest.approx(10500.0)
