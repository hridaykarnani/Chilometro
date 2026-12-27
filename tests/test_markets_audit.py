"""The Mercados audit of December 27, 2026: values the Banco Central dates ahead, each yield with its own day, the
credit readings with their month and the policy reading on a decision's evening. Every series here is synthetic."""

from datetime import date

import pandas as pd

from chilometro.site.data import Data
from chilometro.site.fmt import EN, ES, F
from chilometro.tidy import write_series


def daily(values: dict) -> pd.Series:
    return pd.Series(list(values.values()), index=pd.DatetimeIndex(pd.to_datetime(list(values))), dtype=float)


def test_a_value_dated_after_today_is_for_that_day():
    # Sunday, December 27, 2026: the observed dollar the Banco Central published on Thursday is Monday's.
    es, en = F(ES, today=date(2026, 12, 27)), F(EN, today=date(2026, 12, 27))
    assert es.applies(pd.Timestamp("2026-12-28")) == "para el 28 dic 2026"
    assert en.applies(pd.Timestamp("2026-12-28")) == "for Dec 28, 2026"
    assert es.applies(pd.Timestamp("2026-12-24")) == "24 dic 2026"
    assert F(ES).applies(pd.Timestamp("2026-12-28")) == "28 dic 2026"  # without a today, the day itself


def test_the_observed_dollar_names_its_day_and_its_trades():
    from chilometro.site.sections import observed_dollar_sentence

    usd = daily({"2026-12-23": 1010.87, "2026-12-24": 1017.05, "2026-12-28": 1015.18})
    es = observed_dollar_sentence(F(ES, today=date(2026, 12, 27)), usd)
    assert es == "El dólar observado para el 28 dic 2026 es $1.015,18, el promedio de las operaciones del 24 dic 2026."
    en = observed_dollar_sentence(F(EN, today=date(2026, 12, 28)), usd)
    assert en == "The observed dollar of Dec 28, 2026 is $1,015.18, the average of the trades on Dec 24, 2026."


def test_a_bond_that_did_not_trade_gets_its_own_day():
    from chilometro.site.sections import yields_sentence

    f = F(ES)
    ten, real = (pd.Timestamp("2026-12-23"), 6.11), (pd.Timestamp("2026-12-23"), 2.76)
    two = (pd.Timestamp("2026-12-16"), 5.25)
    assert yields_sentence(f, ten, two, real) == (
        "Al 23 dic 2026, la tasa nominal a 10 años era 6,11% y la real a 10 años (UF) 2,76%. La tasa nominal a 2 años "
        "era 5,25% el 16 dic 2026, el último día con transacciones.")
    same = yields_sentence(F(EN), ten, (pd.Timestamp("2026-12-23"), 5.3), real)
    assert same == "On Dec 23, 2026, the 10-year nominal yield was 6.11%, the 2-year 5.30% and the 10-year real (UF) yield 2.76%."


def write_credit(root):
    months = pd.date_range("2024-11-01", "2026-11-01", freq="MS")
    grow = pd.Series(range(len(months)), index=months, dtype=float)
    write_series("cpi_index", 100 * 1.004 ** grow, root)
    write_series("loans_total", 200_000 * 1.006 ** grow, root)
    write_series("loans_business", 100_000 * 1.007 ** grow, root)
    write_series("loans_consumer", 25_000 * 1.002 ** grow, root)
    write_series("loans_housing", 90_000 * 1.005 ** grow, root)
    for key, value in (("rate_consumer", 24.94), ("rate_commercial", 9.05), ("rate_housing", 4.14)):
        write_series(key, pd.Series(value, index=months), root)
    days = pd.bdate_range("2026-10-01", "2026-12-17")
    write_series("tpm", pd.Series([4.5 if d < pd.Timestamp("2026-12-16") else 4.75 for d in days], index=days), root)


def test_credit_readings_follow_the_sign_and_name_the_month(tmp_path):
    from chilometro.site.fiscal import credit_section

    root = tmp_path / "series"
    write_credit(root)
    es = credit_section(Data(root), F(ES))
    loans, rates = es.panels[0].reading, es.panels[1].reading
    assert loans.startswith("En nov 2026, las colocaciones totales crecieron ") and "variaron" not in loans
    assert rates == ("En nov 2026, la tasa promedio de los créditos de consumo nuevos fue 24,9% anual, la de los "
                     "comerciales en pesos 9,1% y la de vivienda, en UF, 4,14% real.")
    en = credit_section(Data(root), F(EN))
    assert en.panels[0].reading.startswith("In Nov 2026, total loans grew ")


def test_delinquent_debts_are_given_in_billones(tmp_path):
    from chilometro.site.fiscal import delinquency_panel

    root = tmp_path / "series"
    months = pd.date_range("2025-09-01", "2026-09-01", freq="MS")
    write_series("delinquent_debtors_men", pd.Series(139_251.0, index=months), root)
    write_series("delinquent_debtors_women", pd.Series(105_491.0, index=months), root)
    write_series("delinquent_amount_men", pd.Series(2_780_000.0, index=months), root)  # millions of pesos
    write_series("delinquent_amount_women", pd.Series(1_328_344.0, index=months), root)
    reading = delinquency_panel(Data(root), F(ES)).reading
    assert "245 mil personas" in reading and "por un total de $4,1 billones" in reading


def test_the_policy_reading_on_a_decision_evening(tmp_path):
    from chilometro.site.home import policy_reading

    root = tmp_path / "series"
    # synthetic: the Consejo raised the rate on the 15th, the database already holds the 16th's rate that evening
    write_series("tpm", daily({"2026-12-14": 4.5, "2026-12-15": 4.5, "2026-12-16": 4.75}), root)
    write_series("eof_tpm", daily({"2026-12-10": 4.5}), root)
    facts = {"t12": pd.Timestamp("2026-12-10"), "v12": 4.75, "v24": 4.5, "avg_next_year": 5.09,
             "swap_day": pd.Timestamp("2026-12-15")}
    evening = policy_reading(Data(root), F(ES, today=date(2026, 12, 15)), facts)
    assert evening.startswith("La tasa de política monetaria queda en 4,75% desde el 16 dic 2026, tras un alza de 25 pb.")
    assert "Las tasas swap del 15 dic 2026 incorporan un promedio de 5,09% para los próximos 12 meses." in evening
    later = policy_reading(Data(root), F(EN, today=date(2026, 12, 27)), facts)
    assert later.startswith("The policy rate has been 4.75% since Dec 16, 2026, after a 25 bp increase.")


def test_the_slope_note_names_its_longest_gap():
    from chilometro.site.sections import longest_gap

    months = pd.date_range("2021-01-01", "2022-01-01", freq="MS").append(pd.date_range("2023-07-01", "2024-01-01",
                                                                                         freq="MS"))
    first, last_month = longest_gap(pd.Series(1.0, index=months))  # synthetic: no common days for 17 months
    assert (first, last_month) == (pd.Timestamp("2022-02-01"), pd.Timestamp("2023-06-01"))
    assert longest_gap(pd.Series(1.0, index=pd.date_range("2021-01-01", "2022-01-01", freq="MS"))) is None


def test_the_policy_rate_line_ends_with_the_lending_rates(tmp_path):
    from chilometro.site.fiscal import credit_section

    root = tmp_path / "series"
    write_credit(root)  # lending rates to November, the policy rate into December
    panel = credit_section(Data(root), F(ES)).panels[1]
    tpm = next(s for s in panel.charts[0].spec["series"] if s["name"] == "TPM")
    assert len(tpm["v"]) == 2 and tpm["v"][-1] == 4.5  # October and November, not December's partial 4.6%
