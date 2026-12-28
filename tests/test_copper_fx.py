"""Offline tests for the chart of copper, the observed dollar and the real exchange rate since 1990 on Mercados, Peso y
cobre, with a picker. Every series here is synthetic, made up for the tests."""

import numpy as np
import pandas as pd
import pytest

from chilometro.site.copper_fx import (
    KEY,
    SERIES,
    START,
    copper_fx_charts,
    correlation,
    monthly,
    partial_month,
    reading,
)
from chilometro.site.data import Data
from chilometro.site.fmt import EN, ES, F
from chilometro.tidy import write_series

TODAY = pd.Timestamp("2026-12-16")


def write_data(root, last_day="2026-12-15"):
    """Synthetic data: copper's monthly average from 1985 to November 2026 (it doubles over the period and rises 20% in
    the last year), its daily price in December 2026, the observed dollar every weekday from 1988 to ``last_day``
    (it falls when copper rises) and the real exchange rate by month from 1986 to November 2026."""
    months = pd.date_range("1985-01-01", "2026-11-01", freq="MS")
    trend = np.linspace(0.0, 1.0, len(months))
    wave = np.sin(np.arange(len(months)) / 9.0)
    copper = pd.Series(1.0 + trend + 0.3 * wave, index=months)
    copper.iloc[-12:] = copper.iloc[-13] * np.linspace(1.0, 1.2, 12)
    write_series("copper_lme_monthly", copper, root)
    write_series("copper_lme", pd.Series(float(copper.iloc[-1]) * 1.01,
                                         index=pd.bdate_range("2026-12-01", "2026-12-15")), root)
    days = pd.bdate_range("1988-01-04", last_day)
    by_month = pd.Series(500.0 - 100.0 * wave, index=months)
    dollar = by_month.reindex(days.to_period("M").to_timestamp(), method="ffill").to_numpy()
    write_series("usd_observed", pd.Series(dollar, index=days).ffill(), root)
    rer = pd.Series(100.0 - 10.0 * wave[12:], index=months[12:])
    write_series("rer", rer, root)


@pytest.fixture
def data(tmp_path):
    root = tmp_path / "series"
    write_data(root)
    return Data(root, today=TODAY)


def test_the_series_are_monthly_averages_from_their_sources(data):
    series = monthly(data)
    assert set(series) == {code for code, *_ in SERIES}
    assert series["copper"].index[0] == pd.Timestamp("1985-01-01")  # the Banco Central's monthly average reaches back
    assert series["copper"].index[-1] == pd.Timestamp("2026-12-01")  # then the daily price, December to date
    assert series["usd"].index[-1] == pd.Timestamp("2026-12-01")
    assert series["rer"].index[-1] == pd.Timestamp("2026-11-01")


def test_a_month_not_over_is_marked_partial_and_drawn_dotted(data):
    assert partial_month(data) == pd.Timestamp("2026-12-01")
    picker, switch = copper_fx_charts(data, F(ES))
    for view in switch.views:
        assert view.spec["dashFrom"] == "2026-12-01"
        assert view.spec["projected"] == "parcial"
        assert view.table_rows[0][0] == "dic 2026 (parcial)"


def test_a_finished_month_is_not_partial(tmp_path):
    root = tmp_path / "series"
    write_data(root)
    write_series("copper_lme", pd.Series(5.0, index=pd.bdate_range("2026-12-01", "2026-12-31")), root)
    write_series("usd_observed", pd.Series(900.0, index=pd.bdate_range("2026-01-01", "2026-12-31")), root)
    assert partial_month(Data(root, today=pd.Timestamp("2027-01-02"))) is None


def test_the_charts_start_in_1990_and_carry_every_series_for_the_picker(data):
    picker, switch = copper_fx_charts(data, F(ES))
    assert switch.labels == ["Nivel", "Variación en 12 meses"]
    for view in switch.views:
        assert view.spec["view"] == START  # it opens on the whole history
        assert view.spec["picker"] == KEY
        assert [p["code"] for p in view.spec["pool"]] == ["usd", "copper", "rer"]
        first_day = min(p["t"][0] for p in view.spec["pool"])  # days from 1970-01-01
        assert pd.Timestamp("1970-01-01") + pd.Timedelta(days=first_day) >= pd.Timestamp(START)
        assert [s["slot"] for s in view.spec["series"]] == [1, 2, 3]
    assert picker.target == switch.key and picker.max == 3
    assert picker.slot_map == "usd:1,copper:2,rer:3"  # a series put back takes its own color
    assert picker.default == "usd,copper,rer"


def test_the_level_view_is_an_index_of_each_series_2019_average(data):
    picker, switch = copper_fx_charts(data, F(EN))
    level = switch.views[0]
    assert level.spec["y"]["title"] == "Index, 2019 average = 100"
    copper = next(p for p in level.spec["pool"] if p["code"] == "copper")
    days = np.cumsum(copper["t"])
    dates = pd.Timestamp("1970-01-01") + pd.to_timedelta(days, unit="D")
    values = pd.Series(copper["v"], index=dates)
    assert values[values.index.year == 2019].mean() == pytest.approx(100.0, abs=0.01)


def test_the_reading_gives_the_changes_and_the_correlation_in_two_sentences(data):
    """Short, so the panel ends near the real exchange rate's beside it: the levels are in the panels above and the
    chart marks December to date, so the reading names neither."""
    es, en = reading(data, F(ES)), reading(data, F(EN))
    assert es.startswith("En nov 2026, frente a un año antes, ")
    assert en.startswith("In Nov 2026, from a year earlier, ")
    assert "Desde 1990" in es and "correlación de sus variaciones" in es and "Since 1990" in en
    assert "US$" not in es and "promedia" not in es and "hasta el" not in es and "dic 2026" not in es
    assert es.count(". ") == 1 and en.count(". ") == 1  # two sentences
    assert ";" not in es and ";" not in en


def test_the_correlation_leaves_out_a_month_to_date():
    months = pd.date_range("1990-01-01", periods=60, freq="MS")
    a = pd.Series(np.arange(60.0), index=months)
    b = -a.copy()
    b.iloc[-1] = 1000.0  # a month to date far off the line
    assert correlation(a, b) > -0.99
    assert correlation(a, b, partial=months[-1]) == pytest.approx(-1.0)
