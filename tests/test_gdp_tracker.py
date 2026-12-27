"""Offline tests for the GDP tracker's 12-month change (chilometro.site.trackers.imacec_yoy). Every series here is
synthetic, made up for the tests."""

import numpy as np
import pandas as pd

from chilometro.site.trackers import gdp_tracker, imacec_yoy


class FakeData:
    """A stand-in for chilometro.site.data.Data: series by key."""

    def __init__(self, series: dict):
        self.series = series

    def __call__(self, key):
        return self.series.get(key)


def monthly(end: str) -> pd.Series:
    """A synthetic original IMACEC: a trend, a seasonal swing and some noise, January 2020 to ``end``."""
    idx = pd.date_range("2020-01-01", end, freq="MS")
    rng = np.random.default_rng(7)
    level = 100 * 1.002 ** np.arange(len(idx)) * (1 + 0.05 * np.sin(2 * np.pi * (idx.month - 1) / 12))
    return pd.Series(level * (1 + 0.01 * rng.standard_normal(len(idx))), index=idx)


def test_published_quarters_match_gdp_over_twelve_months():
    m = monthly("2026-09-01")
    gdp_q = m.groupby(m.index.to_period("Q")).sum() * 7.0  # synthetic: GDP proportional to the IMACEC's quarters
    gdp_q.index = gdp_q.index.to_timestamp()
    out = imacec_yoy(FakeData({"imacec": m}))
    official = (gdp_q / gdp_q.shift(4) - 1) * 100
    shared = out.index.intersection(official.dropna().index)
    assert len(shared) >= 20
    assert np.allclose(out[shared], official[shared])


def test_the_missing_months_carry_the_latest_twelve_month_change():
    m = monthly("2026-10-01")  # October alone in the last quarter
    out = imacec_yoy(FakeData({"imacec": m}))
    assert out.index[-1] == pd.Timestamp("2026-10-01")
    latest = (m["2026-10-01"] / m["2025-10-01"] - 1) * 100
    assert abs(out.iloc[-1] - latest) < 1e-9  # November and December grow as October did, so the quarter does too


def test_the_tracker_reports_the_original_series_and_official_gdp():
    m = monthly("2026-10-01")
    sa = m.rolling(12, min_periods=1).mean()  # synthetic stand-in for the seasonally adjusted series
    gdp_q = m[:"2026-09-01"].groupby(m[:"2026-09-01"].index.to_period("Q")).sum()
    gdp_q.index = gdp_q.index.to_timestamp()
    track = gdp_tracker(FakeData({"imacec": m, "imacec_sa": sa, "gdp_q": gdp_q}))
    assert abs(track["yoy"] - (m["2026-10-01"] / m["2025-10-01"] - 1) * 100) < 1e-9
    assert track["official_yoy"].index[-1] == pd.Timestamp("2026-07-01")
    assert abs(track["imacec_yoy"]["2026-07-01"] - track["official_yoy"]["2026-07-01"]) < 1e-9


def test_too_short_a_history_gives_nothing():
    assert imacec_yoy(FakeData({"imacec": monthly("2021-06-01")})) is None
    assert imacec_yoy(FakeData({})) is None
