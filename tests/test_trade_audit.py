"""The Comercio audit of December 27, 2026: verbs that follow the sign, the month's trade deficit, copper output over
12 months, lithium exports as the three compounds the press adds up, and copper's price from Cochilco as on the rest of
the site. Every series here is synthetic."""

from datetime import date

import pandas as pd

from chilometro.site.data import Data
from chilometro.site.fmt import EN, ES, F
from chilometro.tidy import write_series

MONTHS = pd.date_range("2024-12-01", "2026-11-01", freq="MS")  # 24 months


def flat(value: float, months=MONTHS) -> pd.Series:
    return pd.Series(value, index=months, dtype=float)


def test_the_verb_follows_the_sign_of_the_figure_as_printed():
    from chilometro.site.trade import PLURAL

    assert F(ES).moved(-2.6, *PLURAL) == "cayeron 2,6%"
    assert F(ES).moved(20.7, *PLURAL) == "subieron 20,7%"
    assert F(EN).moved(-2.6, *PLURAL) == "fell 2.6%"
    assert F(ES).moved(0.04, *PLURAL) == "no variaron"  # prints as 0,0
    assert F(ES).moved(float("nan"), *PLURAL) == "–"


def test_imports_reading_says_which_way_each_type_moved(tmp_path):
    from chilometro.site.trade import trade_page

    root = tmp_path / "series"
    year_ago = MONTHS < pd.Timestamp("2025-12-01")
    write_series("imports_total", pd.Series([7146.9 if y else 8850.2 for y in year_ago], index=MONTHS), root)
    write_series("imports_capital", pd.Series([1711.1 if y else 1667.2 for y in year_ago], index=MONTHS), root)
    write_series("imports_consumer", pd.Series([1928.8 if y else 2327.6 for y in year_ago], index=MONTHS), root)
    for key in ("imports_intermediate", "imports_energy"):
        write_series(key, flat(1000.0), root)
    page = trade_page(Data(root), F(ES))
    reading = next(s for s in page.sections if s.id == "importaciones").panels[0].reading
    assert reading == ("En nov 2026, las importaciones sumaron US$ 8.850 millones, +23,8% frente al mismo mes de un año "
                       "antes. Las de bienes de capital, que suelen moverse con la inversión, cayeron 2,6%, y las de "
                       "consumo subieron 20,7%.")


def test_a_month_with_a_trade_deficit_says_so():
    from chilometro.site.trade import month_balance

    when = pd.Timestamp("2026-11-01")
    exports, imports = pd.Series({when: 8000.0}), pd.Series({when: 8150.0})
    assert month_balance(F(ES), exports, imports, when, "es") == ". Solo en nov 2026, el saldo fue un déficit de US$ 150 millones"
    assert month_balance(F(EN), imports, exports, when, "en") == ". In Nov 2026 alone, the balance was a surplus of US$150 million"


def test_copper_output_over_the_month_and_over_12_months():
    from chilometro.site.trade import output_reading, rolling12

    months = pd.date_range("2024-11-01", "2026-10-01", freq="MS")
    production = pd.Series([455.8 if m < pd.Timestamp("2025-11-01") else 422.4 for m in months], index=months)
    text = output_reading(F(ES), production, rolling12(production))
    assert text == ("Según Cochilco, Chile produjo 422 mil toneladas de cobre en oct 2026, 7,3% menos que un año antes. "
                    "En los 12 meses a oct 2026 produjo 5,07 millones de toneladas, 7,3% menos que en los 12 meses "
                    "anteriores.")


def two_years(before: float, after: float) -> pd.Series:
    return pd.Series([before if m < pd.Timestamp("2025-12-01") else after for m in MONTHS], index=MONTHS)


def write_lithium(root, with_others: bool = True):
    write_series("exports_total", flat(12_000.0), root)
    write_series("exports_lithium", two_years(200.0, 300.0), root)
    if with_others:
        write_series("exports_lithium_sulfate", two_years(50.0, 100.0), root)
        write_series("exports_lithium_hydroxide", two_years(20.0, 25.0), root)


def test_lithium_exports_add_up_the_three_compounds(tmp_path):
    from chilometro.site.trade import lithium_panel

    root = tmp_path / "series"
    write_lithium(root)
    panel = lithium_panel(Data(root), F(ES))
    assert panel.reading == ("En los 12 meses a nov 2026, Chile exportó US$ 5.100 millones en litio, 3,5% de sus "
                             "exportaciones de bienes y +57,4% frente a los 12 meses anteriores: US$ 3.600 millones en "
                             "carbonato, US$ 1.200 millones en sulfato y US$ 300 millones en hidróxido.")
    names = [s["name"] for s in panel.charts[0].views[0].spec["series"]]
    assert names == ["Total", "Carbonato", "Sulfato", "Hidróxido"]


def test_lithium_carbonate_alone_when_the_others_are_missing(tmp_path):
    from chilometro.site.trade import lithium_panel

    root = tmp_path / "series"
    write_lithium(root, with_others=False)
    panel = lithium_panel(Data(root), F(EN))
    assert panel.reading.startswith("In the 12 months to Nov 2026, Chile exported US$3,600 million of lithium carbonate,")


def test_the_commodity_panel_takes_coppers_price_from_cochilco(tmp_path):
    from chilometro.site.trade import commodities_panel

    root = tmp_path / "series"
    days = pd.bdate_range("2025-12-01", "2026-12-24")
    write_series("copper_lme", pd.Series(5.30, index=days), root)  # the Banco Central's reference price
    write_series("copper_lme_monthly", pd.Series(3.0, index=pd.date_range("2010-01-01", "2012-09-01", freq="MS")), root)
    write_series("oil_wti", pd.Series(80.0, index=days), root)
    cochilco = tmp_path / "cochilco"
    cochilco.mkdir()
    lme = days[days >= pd.Timestamp("2026-01-02")]
    frame = pd.DataFrame({"cash_clb": 541.862, "three_month_clb": 544.311, "cash_usd_t": 11946.0,
                          "three_month_usd_t": 12000.0, "kind": "diaria"}, index=pd.DatetimeIndex(lme, name="date"))
    frame.to_csv(cochilco / "copper.csv")
    panel = commodities_panel(Data(root, today=date(2026, 12, 27)), F(ES))
    assert panel.reading.startswith("El cobre se cotizaba en US$ 5,42 la libra el 24 dic 2026 (+2,2% en 12 meses).")
    assert panel.footnote.startswith("Cobre: desde el 2 ene 2026, el precio contado oficial de la Bolsa de Metales de Londres que publica Cochilco.")
    assert "precio spot del WTI en Cushing" in panel.footnote
