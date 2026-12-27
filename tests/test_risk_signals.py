"""The Riesgos audit of December 27, 2026: the recession signals' record judged only where GDP is known, the
unemployment rise joined to INE's published rate, copper and the real IPSA to the month to date, the stress section's
intro and the financial conditions index's change read from its printed levels. Offline: every series is synthetic."""

import dataclasses

import numpy as np
import pandas as pd

from chilometro.seasonal import adjust_rate
from chilometro.site.data import Data
from chilometro.site.fmt import EN, ES, F
from chilometro.site.labor_panels import published_rise, rise_from_low
from chilometro.site.risk import (
    LABELS,
    Signal,
    copper_by_month,
    indicators,
    real_ipsa,
    record,
    signals,
    unemployment_rise,
)
from chilometro.site.sections import stress_and_uncertainty
from chilometro.tidy import write_series
from test_fci import write_inputs


class FakeData:
    """Just enough of Data: series by key and the daily copper price."""

    def __init__(self, series: dict, copper: pd.Series | None = None):
        self.series, self._copper = series, copper

    def __call__(self, key):
        return self.series.get(key)

    def copper(self):
        return self._copper


def quarters_on(start: str, flags: list[int]) -> Signal:
    months = pd.date_range(start, periods=3 * len(flags), freq="MS")
    on = pd.Series([bool(f) for f in flags for _ in range(3)], index=months)
    return Signal("x", "x", "x", on, on.astype(float), "", 0)


def test_turns_before_the_gdp_record_are_not_judged():
    # Synthetic quarters from 1990Q1. Turns on in 1990Q2 (before GDP starts in 1996), in 1996Q2 (within a year of its
    # start: nothing says whether a peak came in 1995) and in 2004Q1 (no peak near it: a false alarm).
    flags = [0] * 80
    flags[1] = flags[25] = flags[56] = 1
    sig = quarters_on("1990-01-01", flags)
    peaks, last = [pd.Timestamp("2001-01-01")], pd.Timestamp("2009-10-01")
    assert record(sig, peaks, last).false_alarms == 3
    r = record(sig, peaks, last, pd.Timestamp("1996-01-01"))
    assert r.false_alarms == 1 and r.first == pd.Timestamp("1996-01-01")
    assert abs(r.share_on - 2 / 56 * 100) < 1e-9  # 1996Q1 to 2009Q4, on in two of the 56 quarters


def test_a_signal_on_from_its_first_quarter_has_no_turn_there():
    sig = quarters_on("2000-01-01", [1, 1] + [0] * 30)  # synthetic
    assert record(sig, [pd.Timestamp("2005-01-01")], pd.Timestamp("2007-10-01")).false_alarms == 0


def test_the_unemployment_rise_joins_ines_published_rate_to_the_history():
    rng = np.random.default_rng(3)
    hist_months = pd.date_range("1986-01-01", "2026-10-01", freq="MS")
    season = 0.4 * np.sin(2 * np.pi * hist_months.month / 12)
    hist = pd.Series(8 + np.cumsum(rng.normal(0, 0.08, len(hist_months))) + season, index=hist_months)  # synthetic
    pub_months = pd.date_range("2010-03-01", "2026-10-01", freq="MS")
    published = pd.Series(8 + np.cumsum(rng.normal(0, 0.1, len(pub_months))), index=pub_months)  # synthetic
    d = FakeData({"unemployment_hist": hist, "unemployment": published})
    rise = unemployment_rise(d)
    _, ines = published_rise(d)
    joined = ines.index[0]
    assert joined == pd.Timestamp("2011-03-01")
    after = rise[rise.index >= joined]
    assert list(after.index) == list(ines.index) and np.allclose(after.values, ines.values)
    house = rise_from_low(adjust_rate(hist).round(1)).round(1)
    before, expected = rise[rise.index < joined], house[house.index < joined]
    assert list(before.index) == list(expected.index) and np.allclose(before.values, expected.values)
    assert rise.index[0] < pd.Timestamp("1988-01-01")
    assert np.allclose(rise.values * 10, np.round(rise.values * 10))  # one decimal on both sides of the join


def test_copper_runs_to_the_month_to_date_with_cochilco():
    months = pd.date_range("2024-01-01", "2026-11-01", freq="MS")
    monthly = pd.Series(np.linspace(4.0, 6.0, len(months)), index=months)  # synthetic
    days = pd.bdate_range("2026-11-02", "2026-12-23")
    daily = pd.Series(np.where(days.month == 11, 9.9, 5.5), index=days)  # synthetic: its November differs on purpose
    c = copper_by_month(FakeData({"copper_lme_monthly": monthly}, copper=daily))
    assert c.index[-1] == pd.Timestamp("2026-12-01") and c.iloc[-1] == 5.5
    assert c[pd.Timestamp("2026-11-01")] == monthly.iloc[-1]  # the Banco Central's months are kept


def test_the_real_ipsa_reaches_the_month_to_date(tmp_path):
    write_inputs(tmp_path)  # synthetic: the BDE's monthly IPSA ends in October 2026, the CMF fund runs to December 15
    d = Data(tmp_path / "series")
    assert real_ipsa(d).index[-1] == pd.Timestamp("2026-12-01")
    ipsa = next(s for s in signals(d) if s.key == "ipsa")
    assert ipsa.value.index[-1] == pd.Timestamp("2026-12-01")
    drawdown = next(i for i in indicators(d) if i.key == "ipsa_drawdown")
    assert drawdown.series.index[-1] == pd.Timestamp("2026-12-01")
    assert LABELS["ipsa_drawdown"][1] == ("desde su máximo de 12 meses", "from its 12-month high")


def test_the_fci_change_is_the_difference_of_its_printed_levels(tmp_path):
    from chilometro.site.fci import conditions, driver_sentence

    write_inputs(tmp_path)
    c = conditions(Data(tmp_path / "series"))
    then = c.latest - pd.DateOffset(months=3)
    index = c.index.copy()
    index[c.latest], index[then] = -0.2449, -0.7051  # printed -0.24 and -0.71: +0.47, though they differ by 0.4602
    text = driver_sentence(F(EN), dataclasses.replace(c, index=index))
    assert "change of +0.47 " in text


def test_the_stress_section_introduces_both_panels(tmp_path):
    rng = np.random.default_rng(5)
    series = tmp_path / "series"
    days = pd.bdate_range("2008-01-02", "2026-12-09")
    fx = pd.Series(np.abs(rng.normal(0.2, 0.05, len(days))), index=days)  # synthetic
    sovereign = pd.Series(np.abs(rng.normal(0.2, 0.05, len(days))), index=days)  # synthetic
    write_series("stress_fx", fx.round(3), series)
    write_series("stress_sovereign", sovereign.round(3), series)
    write_series("stress_local", (fx + sovereign).round(3), series)
    every = pd.date_range("2012-01-30", "2026-12-18", freq="D")
    write_series("idie", pd.Series(100 + rng.normal(0, 10, len(every)), index=every).round(2), series)  # synthetic
    months = pd.date_range("1993-01-01", "2026-10-01", freq="MS")
    write_series("epu_chile", pd.Series(110 + rng.normal(0, 20, len(months)), index=months).round(1), series)  # synthetic
    d = Data(series)
    for lang, word in ((ES, "incertidumbre"), (EN, "uncertainty")):
        section = stress_and_uncertainty(d, F(lang))
        assert len(section.panels) == 2 and word in section.intro
