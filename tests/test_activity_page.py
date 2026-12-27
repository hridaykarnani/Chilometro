"""Offline tests for the Actividad page's IMACEC and GDP readings (chilometro.site.sections.activity_page). Every series
here is synthetic, made up for the tests."""

import re

import numpy as np
import pandas as pd

from chilometro.site.data import Data
from chilometro.site.fmt import EN, ES, F
from chilometro.site.sections import activity_page
from chilometro.tidy import write_series


def monthly(values, start="2023-01-01"):
    return pd.Series(values, index=pd.date_range(start, periods=len(values), freq="MS"), dtype=float)


def quarterly(values, start="2023-01-01"):
    return pd.Series(values, index=pd.date_range(start, periods=len(values), freq="QS"), dtype=float)


def write_imacec(root, falling=False):
    n = 46  # January 2023 to October 2026
    trend = 100 * 1.002 ** np.arange(n)
    season = 1 + 0.04 * np.sin(2 * np.pi * np.arange(n) / 12)
    sa_nm = trend.copy()
    if falling:  # synthetic: the adjusted non-mining series falls over the last three months
        sa_nm[-3:] = sa_nm[-4] * np.array([0.995, 0.99, 0.985])
    write_series("imacec_nonmining_sa", monthly(sa_nm), root)
    write_series("imacec_nonmining", monthly(trend * season), root)
    write_series("imacec_sa", monthly(trend), root)
    write_series("imacec", monthly(trend * season), root)
    mining = 100 * 0.995 ** np.arange(n) * (1 + 0.1 * np.cos(2 * np.pi * np.arange(n) / 12))
    write_series("imacec_mining", monthly(mining), root)  # synthetic: the original series swings with the season
    write_series("imacec_mining_sa", monthly(100 * 0.995 ** np.arange(n)), root)
    return mining


def section(page, sid):
    return next(s for s in page.sections if s.id == sid)


def test_mining_twelve_month_change_comes_from_the_original_series(tmp_path):
    mining = write_imacec(tmp_path / "series")
    page = activity_page(Data(tmp_path / "series"), F(ES))
    grid = section(page, "imacec").grids[0]
    expected = (mining[-1] / mining[-13] - 1) * 100
    assert grid.rows[2][3] == F(ES).pct(expected, signed=True)
    assert grid.note == "12 meses: series originales, como las informa el Banco Central."
    switch = section(page, "imacec").panels[0].charts[0]
    titles = [re.sub("<[^>]+>", "", v.chart.title if hasattr(v, "chart") else v.title) for v in switch.views]
    assert "Imacec, variación en 12 meses, %" in titles


def test_the_reading_says_whether_the_three_month_pace_rose_or_fell(tmp_path):
    write_imacec(tmp_path / "series", falling=True)
    reading = section(activity_page(Data(tmp_path / "series"), F(ES)), "imacec").panels[0].reading
    assert "En los últimos tres meses cayó a un ritmo anualizado de " in reading and "creció a un ritmo" not in reading
    english = section(activity_page(Data(tmp_path / "series"), F(EN)), "imacec").panels[0].reading
    assert "it shrank at a " in english


def test_gdp_reading_names_the_series_of_each_figure(tmp_path):
    root = tmp_path / "series"
    write_series("gdp_q", quarterly([100, 98, 101, 104, 101, 99, 102, 105, 100.0, 97.9, 101.0, 103.8, 99.9, 96.8, 99.9]),
                 root)  # synthetic: the original series falls 1.1% against a year earlier in the last quarter
    write_series("gdp_sa", quarterly([100 + i * 0.4 for i in range(14)] + [104.2 * 0.982]), root)
    write_series("gdp_nonmining_sa", quarterly([100 + i * 0.5 for i in range(15)]), root)
    reading = section(activity_page(Data(root), F(ES)), "pib").panels[0].reading
    # The verbs follow the signs, and the seasonally adjusted change on the quarter is not annualized, as the Banco
    # Central reports it and the front page's tile gives it, with the annualized rate beside it.
    assert reading.startswith("En el 3er trim. 2026, el PIB cayó 1,1% frente al mismo trimestre de un año antes. "
                              "Desestacionalizado, cayó 2,7% respecto del trimestre anterior (−10,5% a tasa anualizada). ")
    assert "El PIB no minero desestacionalizado creció 0,5% (+1,9% anualizado)." in reading
    assert "varió" not in reading
