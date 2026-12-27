"""Offline tests for the currencies section (chilometro.site.currencies). Every quote here is synthetic."""

import pandas as pd

from chilometro.site.currencies import change_12m, currencies_section
from chilometro.site.data import Data
from chilometro.site.fmt import EN, ES, F
from chilometro.tidy import write_series


def quotes(start: float, end: float, days: pd.DatetimeIndex) -> pd.Series:
    """A quote per dollar moving in a straight line from ``start`` to ``end``."""
    return pd.Series([start + (end - start) * i / (len(days) - 1) for i in range(len(days))], index=days)


def write_all(root, moves):
    days = pd.bdate_range("2024-06-03", "2026-12-22")
    for key, (start, end) in moves.items():
        write_series(key, quotes(start, end, days), root)


MOVES = {  # units per dollar: a fall is a stronger currency
    "usd_observed": (950.0, 1000.0),  # weaker peso
    "fx_pen": (3.8, 3.6),
    "fx_cop": (4000.0, 3800.0),
    "fx_mxn": (18.0, 21.0),  # the weakest
    "fx_brl": (5.5, 4.5),  # the strongest
    "fx_eur": (0.95, 0.90),
    "fx_cny": (7.2, 7.1),
}


def test_change_12m_is_the_change_in_dollar_value():
    days = pd.bdate_range("2025-01-01", "2026-01-02")
    s = pd.Series(1000.0, index=days)
    s.iloc[-1] = 800.0  # 1,000 pesos per dollar a year earlier, 800 now: the peso is worth 25% more
    assert round(change_12m(s, days[-1]), 6) == 25.0


def test_reading_ranks_the_region(tmp_path):
    write_all(tmp_path / "series", MOVES)
    section = currencies_section(Data(tmp_path / "series"), F(ES))
    reading = section.panels[0].reading
    # The quotes dated Tuesday the 22nd (the day they apply) are Monday the 21st's market: the section names the market's day.
    assert reading.startswith("En los 12 meses al 21 dic 2026, el peso chileno se depreció ")
    assert "la de mejor desempeño fue el real brasileño (+" in reading and "la de peor, el peso mexicano (−" in reading
    assert " El euro se apreció " in reading
    english = currencies_section(Data(tmp_path / "series"), F(EN)).panels[0].reading
    assert "the Chilean peso lost " in english and "the Brazilian real did best" in english
    assert [row.label for row in section.bars[0].rows][0] == "Real brasileño"


def test_missing_currencies(tmp_path):
    write_all(tmp_path / "series", {k: v for k, v in MOVES.items() if k != "fx_brl"})
    assert currencies_section(Data(tmp_path / "series"), F(ES)) is None


def test_chart_refuses_a_fifth_color():
    import pytest

    from chilometro.site.charts import chart

    lines = [(str(i), pd.Series([1.0, 2.0], index=pd.to_datetime(["2026-01-01", "2026-02-01"])), i) for i in range(1, 6)]
    with pytest.raises(ValueError, match="color slot 5"):
        chart(F(ES), "chart-test", "Prueba", lines, since="2026-01-01")


def test_chart_opens_on_two_years_and_keeps_the_earlier_ones(tmp_path):
    write_all(tmp_path / "series", MOVES)
    section = currencies_section(Data(tmp_path / "series"), F(ES))
    spec = section.panels[0].charts[0].spec
    first = (pd.Timestamp("1970-01-01") + pd.Timedelta(days=spec["series"][0]["t"][0])).strftime("%Y-%m-%d")
    assert first == "2024-06-03"  # the range bar reaches back to the first day the four currencies share
    # The view opens two years before the last market day (December 21, 2026: the quotes dated the 22nd apply that day).
    assert spec["view"] == "2024-12-21" and spec["range"] is True
    base = section.panels[0].charts[0].title
    assert "23 dic 2024 = 100" in base


def test_drop_spikes_leaves_out_evident_errors_and_keeps_real_moves():
    from chilometro.site.currencies import drop_spikes

    days = pd.bdate_range("2000-08-01", periods=60)
    s = pd.Series([2200.0 + i for i in range(60)], index=days)  # synthetic: a calm, crawling currency
    s.iloc[30] = 22.1  # a misplaced decimal, as the database has for the Colombian peso on September 15, 2000
    s.iloc[40] = s.iloc[39] * 1.13  # one day 13% away and back, far beyond the usual daily move
    clean, dropped = drop_spikes(s)
    assert dropped == [days[30], days[40]] and len(clean) == 58
    devalued = pd.Series([3.4] * 30 + [5.0] * 30, index=days)  # synthetic: a devaluation that stays
    assert drop_spikes(devalued)[1] == []
    swings = pd.Series([5.0, 5.3, 4.9, 5.5, 5.0, 5.7, 5.2, 6.0, 5.4, 5.9] * 6, index=days)  # synthetic: a crisis's swings
    assert drop_spikes(swings)[1] == []


def test_the_note_names_the_quotes_left_out(tmp_path):
    days = pd.bdate_range("2024-06-03", "2026-12-22")
    write_all(tmp_path / "series", MOVES)
    cop = quotes(*MOVES["fx_cop"], days)
    cop[days[100]] = cop[days[100]] / 100  # synthetic: a misplaced decimal
    write_series("fx_cop", cop, tmp_path / "series")
    note = currencies_section(Data(tmp_path / "series"), F(ES)).panels[0].footnote
    # The quote the database dates days[100] is days[99]'s market, the date the chart and the note give it.
    assert "Se omiten cotizaciones aisladas" in note and f"peso colombiano, {F(ES).day(days[99])}" in note
    assert "aquí va en el día del mercado" in note


def test_quotes_dated_by_the_day_they_apply_are_shown_on_the_market_day(tmp_path):
    """The Banco Central dates a quote by the business day it applies: Monday the 28th's is Thursday the 24th's market
    (Friday the 25th a holiday). The section never names a day after the last market day."""
    days = pd.bdate_range("2024-06-03", "2026-12-24").append(pd.DatetimeIndex(["2026-12-28"]))
    days = days[days != pd.Timestamp("2026-12-25")]
    for key, (start, end) in MOVES.items():
        write_series(key, quotes(start, end, days), tmp_path / "series")
    section = currencies_section(Data(tmp_path / "series"), F(ES))
    assert section.panels[0].reading.startswith("En los 12 meses al 24 dic 2026, ")
    assert {row.period for row in section.bars[0].rows} == {"24 dic 2026"}
