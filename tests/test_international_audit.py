"""Offline tests for the Internacional audit of December 27, 2026: the Fed's and the ECB's policy rates carried past the
Banco Central's table by FRED's copies, real rates from the published figures, gold and copper on the market's day,
moving-quarter labels, and printed parts that add up. Every series below is synthetic, made up for the tests."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from chilometro.site.data import Data
from chilometro.site.fmt import EN, ES, F
from chilometro.tidy import write_series

ROOT = Path(__file__).resolve().parents[1]


def monthly(values, start):
    return pd.Series(values, index=pd.date_range(start, periods=len(values), freq="MS"), dtype=float)


def steps(days, start, moves):
    s = pd.Series(start, index=days)
    for when, change in moves:
        s[s.index >= when] += change
    return s


def write_fred(root: Path, name: str, series: pd.Series):
    folder = root / "fred"
    folder.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"date": series.index.strftime("%Y-%m-%d"), "value": series.to_numpy()}).to_csv(folder / f"{name}.csv",
                                                                                               index=False)


def write_rates(root: Path):
    """The Banco Central's table ends on Tuesday, December 22, 2026. The ECB raised its deposit rate twice in 2026 and a
    third time with effect from December 23, which only FRED's copy has (synthetic, shaped like December 2026)."""
    series = root / "series"
    days = pd.bdate_range("2024-01-01", "2026-12-22")
    write_series("tpm", steps(pd.bdate_range("2024-01-01", "2026-12-28"), 5.0, [("2025-01-10", -0.25), ("2026-12-16", 0.0)]),
                 series)
    write_series("us_policy_rate", steps(days, 3.75, [("2026-09-17", 0.25), ("2026-12-10", 0.25)]), series)
    write_series("intl_policy_eur", steps(days, 2.0, [("2026-06-11", 0.25), ("2026-09-17", 0.25)]), series)
    for code, rate, move in (("per", 4.25, ("2026-11-14", 0.25)), ("col", 12.25, ("2026-12-21", 0.25)),
                             ("mex", 6.5, ("2026-11-07", -0.25)), ("bra", 14.0, ("2026-06-19", -0.25))):
        write_series(f"intl_policy_{code}", steps(days, rate, [move]), series)
    every_day = pd.date_range("2024-01-01", "2026-12-27")
    write_fred(root, "ecbdfr", steps(every_day, 2.0, [("2026-06-11", 0.25), ("2026-09-17", 0.25), ("2026-12-23", 0.25)]))
    write_fred(root, "dfedtaru", steps(every_day, 3.75, [("2026-09-17", 0.25), ("2026-12-10", 0.25)]))
    write_series("cpi_yoy", monthly([4.5, 4.8], "2026-10-01"), series)
    for code, cpi in (("per", 6.27), ("col", 6.62), ("mex", 3.88), ("bra", 4.63), ("usa", 3.7), ("eur", 3.7), ("chn", 0.6)):
        write_series(f"intl_cpi_{code}", monthly([cpi, cpi], "2026-10-01"), series)


def test_fred_carries_the_ecb_rate_past_the_banco_centrals_table(tmp_path):
    from chilometro.site.sections import policy_rates

    write_rates(tmp_path)
    rates = policy_rates(Data(tmp_path / "series"))
    eur = rates["eur"]
    assert eur.loc[:"2026-12-22"].iloc[-1] == 2.5  # the Banco Central's table, as it was
    assert eur.index[-1] == pd.Timestamp("2026-12-27") and eur.iloc[-1] == 2.75  # FRED's days after it
    assert not eur.index.duplicated().any()
    assert rates["usa"].iloc[-1] == 4.25
    # Without FRED's files, the table alone.
    for name in ("ecbdfr", "dfedtaru"):
        (tmp_path / "fred" / f"{name}.csv").unlink()
    assert policy_rates(Data(tmp_path / "series"))["eur"].index[-1] == pd.Timestamp("2026-12-22")


def test_cycle_table_counts_the_ecbs_third_rise(tmp_path):
    from chilometro.site.sections import ECONOMIES, policy_cycle_table

    write_rates(tmp_path)
    f = F(ES)
    names = {k: f.t(es, en) for k, es, en in ECONOMIES}
    table, sentence = policy_cycle_table(Data(tmp_path / "series"), f, names)
    rows = {r.label: r for r in table.rows}
    assert rows["Zona euro"].value == "+75" and rows["Zona euro"].period == "3 alzas desde jun 2026"
    assert "estadísticas del BCE" in table.note and "FRED" in table.note


def test_real_rates_are_the_difference_of_the_published_figures(tmp_path):
    from chilometro.site.sections import international_page

    write_rates(tmp_path)
    page = international_page(Data(tmp_path / "series"), F(ES))
    table = next(s for s in page.sections if s.id == "tasas").bars[0]
    rows = {r.label: r for r in table.rows}
    assert rows["Brasil"].value == "+9,12" and rows["Brasil"].period == "13,75% menos 4,63% (nov)"
    assert rows["Chile"].value == "−0,05" and rows["Chile"].period == "4,75% menos 4,8% (nov)"  # one decimal: "0,0"
    assert rows["Estados Unidos"].value == "+0,55" and rows["Zona euro"].value == "−0,95"  # 2.75 from FRED, minus 3.7
    assert rows["Perú"].period == "4,50% menos 6,27% (nov)"


def test_region_rates_are_given_on_a_day_every_series_reaches(tmp_path):
    from chilometro.site.sections import international_page

    write_rates(tmp_path)
    for lang, text in ((ES, "Tasas de política vigentes el 22 dic 2026: Chile 4,75%, Perú 4,50%, Colombia 12,50%, México 6,25%."),
                       (EN, "Policy rates in force on Dec 22, 2026: Chile 4.75%, Peru 4.50%, Colombia 12.50%, Mexico 6.25%.")):
        page = international_page(Data(tmp_path / "series"), F(lang))
        panel = next(s for s in page.sections if s.id == "tasas").panels[0]
        assert panel.reading.startswith(text)


def test_unemployment_labels_moving_quarters_and_lima(tmp_path):
    from chilometro.site.sections import international_page

    series = tmp_path / "series"
    for key in ("unemployment", "intl_unemp_per", "intl_unemp_bra", "intl_unemp_col", "intl_unemp_mex", "intl_unemp_usa"):
        write_series(key, monthly([5.0, 5.1], "2026-09-01"), series)
    page = international_page(Data(series), F(ES))
    rows = {r.label: r for r in next(s for s in page.sections if s.id == "desempleo").bars[0].rows}
    assert rows["Chile"].period == "ago–oct 2026" and rows["Brasil"].period == "ago–oct 2026"
    assert rows["Perú (Lima)"].period == "ago–oct 2026" and rows["Colombia"].period == "oct 2026"


def test_gold_is_on_the_market_day(tmp_path):
    """The Banco Central dates gold by the business day it applies: the value dated Monday the 28th is Thursday the
    24th's price. The site shows it on the 24th, even on the 27th, when the 28th has not come."""
    from chilometro.site.world import world_series

    days = pd.DatetimeIndex(["2025-12-22", "2025-12-23", "2025-12-24", "2025-12-26", "2026-12-22", "2026-12-23",
                             "2026-12-24", "2026-12-28"])
    write_series("gold", pd.Series([4400.0, 4450.0, 4480.0, 4500.0, 3590.0, 3600.0, 3604.0, 3632.0], index=days),
                 tmp_path / "series")
    gold = world_series(Data(tmp_path / "series", today="2026-12-27"))["gold"]
    assert gold.index[-1] == pd.Timestamp("2026-12-24") and gold.iloc[-1] == 3632.0
    assert gold.loc["2026-12-23"] == 3604.0


def test_the_printed_parts_add_up():
    from chilometro.site.peso_drivers import printed_parts

    total, parts = printed_parts(-10.259, {"dollar": -5.238, "copper": 0.276, "other": -5.297})
    assert total == -10.3 and parts == {"dollar": -5.2, "copper": 0.3, "other": -5.4}  # not −5.3: −10.3 = −5.2 + 0.3 − 5.4
    total, parts = printed_parts(-10.259, {"dollar": -4.878, "copper": 0.040, "other": -5.421})
    assert parts["copper"] == 0.0 and round(parts["dollar"] + parts["copper"] + parts["other"], 1) == total


def write_peso_markets(root: Path, seed=3):
    """The broad dollar, the Banco Central's copper and observed dollar (dated the business day after the market's),
    and Cochilco's LME cash price from 2024 on a different level, so a level splice would show in the week it starts."""
    from pandas.tseries.offsets import BDay

    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2020-01-01", "2026-12-18")
    log_dollar = np.cumsum(rng.normal(0, 0.003, len(days))) + np.log(110)
    log_copper = np.cumsum(rng.normal(0, 0.012, len(days))) + np.log(4)
    log_peso = -1.1 * (log_dollar - log_dollar[0]) + 0.25 * (log_copper - log_copper[0]) \
        + np.cumsum(rng.normal(0, 0.002, len(days))) + np.log(1 / 800)
    write_fred(root, "dtwexbgs", pd.Series(np.exp(log_dollar), index=days))
    write_series("usd_observed", pd.Series(1 / np.exp(log_peso), index=days + BDay(1)), root / "series")
    write_series("copper_lme", pd.Series(np.exp(log_copper) * 1.04, index=days + BDay(1)), root / "series")
    lme = days[days >= "2024-01-02"]
    folder = root / "cochilco"
    folder.mkdir(parents=True, exist_ok=True)
    cash = np.exp(log_copper[days >= "2024-01-02"]) * 100
    pd.DataFrame({"date": lme.strftime("%Y-%m-%d"), "cash_clb": cash, "three_month_clb": cash, "cash_usd_t": cash * 22.0462,
                  "three_month_usd_t": cash * 22.0462, "kind": "diaria"}).to_csv(folder / "copper.csv", index=False)


def test_peso_model_uses_cochilcos_copper_chained_to_the_banco_centrals(tmp_path):
    from chilometro.site.peso_drivers import copper_by_market_day, peso_measures, peso_split

    write_peso_markets(tmp_path)
    d = Data(tmp_path / "series")
    copper = copper_by_market_day(d)
    lme = d.copper()
    assert copper.loc["2024-01-02":].equals(lme.loc["2024-01-02":])  # Cochilco's price from its first day
    # Before it, the Banco Central's price on the market's day, scaled to meet Cochilco's: its changes are unchanged
    # and the week across the splice is the chain of the two.
    before = copper.loc[:"2023-12-29"]
    raw = d.market("copper_lme").loc[:"2023-12-29"]
    assert np.allclose(np.diff(np.log(before.to_numpy())), np.diff(np.log(raw.to_numpy())))
    assert before.iloc[-1] == pytest.approx(lme.loc["2024-01-02"] * raw.iloc[-1] / d.market("copper_lme").loc["2024-01-02"])
    s = peso_split(d)
    assert s.betas["copper"] == pytest.approx(0.25, abs=0.03)
    spec = importlib.util.spec_from_file_location("peso_rebuild", ROOT / "measures" / "peso_attribution" / "build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    site, rebuilt = peso_measures(d), module.build(tmp_path)
    for key in site:
        assert site[key]["value"] == pytest.approx(rebuilt[key]["value"], abs=1e-9), key


def test_reading_says_when_a_factor_barely_moved_the_peso(tmp_path, monkeypatch):
    from chilometro.site import peso_drivers

    write_peso_markets(tmp_path)
    d = Data(tmp_path / "series")
    s = peso_drivers.peso_split(d)
    s.total, s.parts = -10.259, {"dollar": -4.878, "copper": 0.040, "other": -5.421}
    monkeypatch.setattr(peso_drivers, "peso_split", lambda _: s)
    es = peso_drivers.peso_panel(d, F(ES)).reading
    en = peso_drivers.peso_panel(d, F(EN)).reading
    assert "el peso perdió 10,3% frente al dólar" in es and "le restó 4,9 puntos y el cobre (" in es
    assert ") casi no lo movió. Los demás factores, que el modelo no separa, le restaron 5,4 puntos." in es
    assert ") barely moved it. Other factors, which the model does not separate, subtracted 5.4 points." in en


def test_the_weekly_email_reads_gold_on_the_market_day_too(tmp_path):
    """The site trims gold at today (Data.DATED_AHEAD): the email's market table reads the whole series moved to the
    market's day, so on Saturday the 26th it has Thursday the 24th's price, dated Monday the 28th in the database."""
    from chilometro.mail.weekly import _shifted

    days = pd.DatetimeIndex(["2026-12-22", "2026-12-23", "2026-12-24", "2026-12-28"])
    write_series("gold", pd.Series([3590.0, 3600.0, 3604.0, 3632.0], index=days), tmp_path / "series")
    gold = _shifted("gold")(Data(tmp_path / "series", today="2026-12-26"))
    assert gold.index[-1] == pd.Timestamp("2026-12-24") and gold.iloc[-1] == 3632.0
