"""Actividad, Ingreso nacional: what the country can spend against what it produces.

Real gross national disposable income (the Banco Central's chained series, 2018 reference, key gndi_real) starts from
GDP and adds the effect of the terms of trade, the net income paid to or received from abroad (profits of
foreign-owned firms, interest) and net transfers. When copper is dear, the terms of trade lift income above output:
in Q3 2026 real GDP fell 1.1% on a year earlier and real national income 0.3%, as the Banco Central's national
accounts report says.

Both series are unadjusted, so each quarter is compared with the same quarter a year earlier. The level view uses
sums of four quarters, indexed to 2019 = 100, so the two can be read on one axis.
"""

from __future__ import annotations

import pandas as pd

from chilometro.site.charts import Switch, chart
from chilometro.site.data import Data
from chilometro.site.fmt import F, _ok
from chilometro.site.home import Panel
from chilometro.site.sections import Section

BASE_YEAR = 2019


def yearly(s: pd.Series | None) -> pd.Series | None:
    """Each quarter against the same quarter a year earlier, %."""
    if s is None or len(s.dropna()) < 5:
        return None
    s = s.dropna().sort_index().asfreq("QS")
    return ((s / s.shift(4) - 1) * 100).dropna()


def four_quarter_index(s: pd.Series | None) -> pd.Series | None:
    """Sums of four quarters, indexed to the BASE_YEAR sum = 100."""
    if s is None or len(s.dropna()) < 8:
        return None
    s = s.dropna().sort_index().asfreq("QS")
    total = s.rolling(4).sum()
    base = s[s.index.year == BASE_YEAR]
    if len(base) != 4:
        return None
    return (total / base.sum() * 100).dropna()


def national_income(d: Data) -> pd.DataFrame | None:
    """Columns: income and gdp (12-month changes, %), gap (income minus GDP, pp), terms (terms of trade, 12-month
    change), by quarter."""
    income, gdp = yearly(d("gndi_real")), yearly(d("gdp_q"))
    if income is None or gdp is None:
        return None
    frame = pd.concat({"income": income, "gdp": gdp}, axis=1, sort=True).dropna()
    frame["gap"] = frame["income"] - frame["gdp"]
    terms = yearly(d("terms_of_trade"))
    frame["terms"] = terms.reindex(frame.index) if terms is not None else float("nan")
    return frame


def since_base(d: Data) -> tuple[pd.Timestamp | None, float, float]:
    """(latest quarter, income and GDP growth since BASE_YEAR, in %, both as sums of four quarters)."""
    income, gdp = four_quarter_index(d("gndi_real")), four_quarter_index(d("gdp_q"))
    if income is None or gdp is None:
        return None, float("nan"), float("nan")
    both = pd.concat([income, gdp], axis=1, sort=True).dropna()
    if both.empty:
        return None, float("nan"), float("nan")
    when = both.index[-1]
    return when, float(both.iloc[-1, 0] - 100), float(both.iloc[-1, 1] - 100)


TOGETHER = 2.0  # index points: the two four-quarter sums count as moving together while within this of each other


def divergence(d: Data) -> tuple | None:
    """When national income parted from GDP: the run of whole years ending before the split in which the two four-quarter indices (BASE_YEAR = 100)
    stayed within TOGETHER points, the widest gap in it, the first year after it, the latest gap and how far the terms
    of trade (four-quarter average) stood above their BASE_YEAR average. None when the run is under five years or
    income has not stayed above GDP since."""
    income, gdp = four_quarter_index(d("gndi_real")), four_quarter_index(d("gdp_q"))
    terms = d("terms_of_trade")
    if income is None or gdp is None or terms is None:
        return None
    gap = (income - gdp).dropna()
    widest = gap.abs().groupby(gap.index.year).max()
    full = gap.groupby(gap.index.year).size() == 4
    widest = widest[full.reindex(widest.index, fill_value=False)]
    if widest.empty:
        return None
    close = widest < TOGETHER
    years = list(widest.index)
    last_together = next((y for y in reversed(years) if close[y]), None)
    if last_together is None or last_together == years[-1]:
        return None
    first = last_together
    while first - 1 in close.index and close[first - 1]:
        first -= 1
    apart_from = last_together + 1
    after = gap[gap.index.year >= apart_from]
    if last_together - first < 4 or after.empty or (after <= 0).any():
        return None
    terms = terms.dropna().sort_index().asfreq("QS")
    average = terms.rolling(4).mean()
    base = terms[terms.index.year == BASE_YEAR]
    when = gap.index[-1]
    if len(base) != 4 or when not in average.index or not _ok(average[when]):
        return None
    return (first, last_together, float(widest.loc[first:last_together].max()), apart_from, when, float(gap.iloc[-1]),
            float(average[when] / base.mean() * 100 - 100))


def income_section(d: Data, f: F) -> Section | None:
    t = f.t
    frame = national_income(d)
    if frame is None or frame.empty:
        return None
    when = frame.index[-1]
    row = frame.iloc[-1]
    quarter = f.period(when, "QUARTERLY")
    year_before = f.period(when - pd.DateOffset(years=1), "QUARTERLY")
    grow = ('creció', 'cayó', 'no varió'), ('grew', 'fell', 'was unchanged')
    terms_es = terms_en = ""
    if _ok(row["terms"]):
        rise = ('subieron', 'bajaron', 'no variaron'), ('rose', 'fell', 'were unchanged')
        terms_es = f", mientras los términos de intercambio {f.moved(row['terms'], *rise)}"
        terms_en = f", while the terms of trade {f.moved(row['terms'], *rise)}"
    reading = t(
        f"En el {quarter}, el ingreso nacional bruto disponible real {f.moved(row['income'], *grow)} frente al "
        f"{year_before} y el PIB {f.moved(row['gdp'], *grow)}{terms_es}.",
        f"In {quarter}, real gross national disposable income {f.moved(row['income'], *grow)} from "
        f"{year_before} and GDP {f.moved(row['gdp'], *grow)}{terms_en}.")
    base_when, income_growth, gdp_growth = since_base(d)
    if base_when is not None:
        reading += t(
            f" Sumando cuatro trimestres, desde {BASE_YEAR} el ingreso creció {f.pct(income_growth)} y el PIB "
            f"{f.pct(gdp_growth)}.",
            f" Summing four quarters, since {BASE_YEAR} income has grown {f.pct(income_growth)} and GDP "
            f"{f.pct(gdp_growth)}.")
    parted = divergence(d)
    if parted is not None:
        first, last_together, widest, apart_from, gap_when, gap, terms_up = parted
        reading += t(
            f" De {first} a {last_together}, las dos sumas no se separaron más de {f.num(widest, 1)} puntos, y desde "
            f"{apart_from} el ingreso quedó sobre el PIB: en el {f.period(gap_when, 'QUARTERLY')} la diferencia era de "
            f"{f.num(gap, 1)} puntos, con los términos de intercambio {f.pct(terms_up)} sobre su promedio de {BASE_YEAR}.",
            f" From {first} to {last_together} the two sums stayed within {f.num(widest, 1)} points of each other, and "
            f"since {apart_from} income has been above GDP: in {f.period(gap_when, 'QUARTERLY')} the gap was "
            f"{f.num(gap, 1)} points, with the terms of trade {f.pct(terms_up)} above their {BASE_YEAR} average.")
    level = chart(f, "chart-national-income-level",
                  t(f"Ingreso nacional y PIB reales, sumas de cuatro trimestres, {BASE_YEAR} = 100",
                    f"Real national income and GDP, sums of four quarters, {BASE_YEAR} = 100"),
                  [(t("Ingreso nacional bruto disponible", "Gross national disposable income"),
                    four_quarter_index(d("gndi_real")), 1),
                   (t("PIB", "GDP"), four_quarter_index(d("gdp_q")), 2)],
                  since="2010-01-01", unit="", decimals=1, xfmt="quarter", frequency="QUARTERLY",
                  ytitle=f.t(f"Índice, {BASE_YEAR} = 100", f"Index, {BASE_YEAR} = 100"))
    change = chart(f, "chart-national-income",
                   t("Ingreso nacional y PIB reales, variación frente al mismo trimestre del año anterior, %",
                     "Real national income and GDP, change from the same quarter a year earlier, %"),
                   [(t("Ingreso nacional bruto disponible", "Gross national disposable income"), frame["income"], 1),
                    (t("PIB", "GDP"), frame["gdp"], 2)],
                   since="2010-01-01", xfmt="quarter", frequency="QUARTERLY", signed=True, refs=[{"name": "", "value": 0}],
        ytitle=f.t("Variación anual, %", "Year-on-year change, %"))
    return Section("ingreso", t("Ingreso nacional", "National income"), t(
        "Lo que el país puede gastar frente a lo que produce.", "What the country can spend against what it produces."), [Panel(
        t("Ingreso nacional y PIB", "National income and GDP"), reading,
        [Switch([level, change], [t("Nivel", "Level"), t("Variación en 12 meses", "12-month change")], default=0)],
        t("Cuentas nacionales del Banco Central, series empalmadas, referencia 2018, sin desestacionalizar. El ingreso "
          "nacional parte del PIB y le agrega el efecto de los términos de intercambio, las rentas netas con el exterior "
          "(como las utilidades de empresas de propiedad extranjera) y las transferencias netas.",
          "Banco Central national accounts, spliced series, 2018 reference, not seasonally adjusted. National income "
          "starts from GDP and adds the effect of the terms of trade, net income from abroad (such as the profits of "
          "foreign-owned firms) and net transfers."),
    )])
