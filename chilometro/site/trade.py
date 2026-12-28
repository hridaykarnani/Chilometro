"""Comercio internacional: goods exports and imports, the trade balance, weekly flows, copper and
the current account, from the Banco Central's foreign-trade statistics (and Cochilco's copper
figures as the BDE republishes them)."""

from __future__ import annotations

import pandas as pd

from chilometro.site.charts import chart, level_change, year_change
from chilometro.site.data import Data
from chilometro.site.fmt import DASH, F, _ok, last
from chilometro.site.home import Panel, Row, Table
from chilometro.site.sections import Grid, Page, Section

# Verbs that follow the sign of a change (F.moved), for plural subjects ("las importaciones de consumo subieron")
PLURAL = (("subieron", "cayeron", "no variaron"), ("rose", "fell", "were unchanged"))


def monthly(d: Data, key: str) -> pd.Series | None:
    s = d(key)
    if s is None:
        return None
    s = s.copy()
    s.index = s.index.to_period("M").to_timestamp()
    return s[~s.index.duplicated(keep="last")].asfreq("MS")


def rolling12(s: pd.Series | None) -> pd.Series | None:
    """Sum of the last 12 months (only where all 12 are there)."""
    return s.rolling(12, min_periods=12).sum().dropna() if s is not None else None


def yoy3(s: pd.Series | None) -> pd.Series | None:
    """The last three months against the same three months a year earlier, in percent."""
    if s is None:
        return None
    three = s.rolling(3, min_periods=3).sum()
    return ((three / three.shift(12) - 1) * 100).dropna()


def contrib3(part: pd.Series | None, total: pd.Series | None) -> pd.Series | None:
    """A part's contribution to the total's yoy3 change, in percentage points: the change in the part's last three
    months against the same three a year earlier, over the total's three months a year earlier. The parts of a
    total add up to its yoy3."""
    if part is None or total is None:
        return None
    p3, t3 = part.rolling(3, min_periods=3).sum(), total.rolling(3, min_periods=3).sum()
    return ((p3 - p3.shift(12)) / t3.shift(12) * 100).dropna()


def yoy1(s: pd.Series | None, when) -> float:
    if s is None or when is None:
        return float("nan")
    before = s.get(when - pd.DateOffset(months=12), float("nan"))
    return (s.get(when, float("nan")) / before - 1) * 100 if _ok(before) and before else float("nan")


def subtract(a: pd.Series | None, b: pd.Series | None) -> pd.Series | None:
    if a is None or b is None:
        return None
    both = pd.concat([a, b], axis=1, join="inner").dropna()
    return both.iloc[:, 0] - both.iloc[:, 1]


def money(f: F, value: float) -> str:
    """US$ millions with the language's separators."""
    return f.t(f"US$ {f.num(value, 0)} millones", f"US${f.num(value, 0)} million") if _ok(value) else DASH


def month_balance(f: F, exports: pd.Series | None, imports: pd.Series | None, when, lang: str) -> str:
    """". In <month> alone, the balance was a surplus of US$ X million" for the readings."""
    if exports is None or imports is None or when not in exports.index or when not in imports.index:
        return ""
    value = exports[when] - imports[when]
    if not _ok(value):
        return ""
    if lang == "es":
        return (f". Solo en {f.period(when, 'MONTHLY')}, el saldo fue un "
                f"{'superávit' if value >= 0 else 'déficit'} de {money(f, abs(value))}")
    return (f". In {f.period(when, 'MONTHLY')} alone, the balance was a {'surplus' if value >= 0 else 'deficit'} of "
            f"{money(f, abs(value))}")


def billions(s: pd.Series | None) -> pd.Series | None:
    return s / 1000 if s is not None else None


def weekly_change(s: pd.Series | None, weeks: int = 4) -> tuple[pd.Timestamp | None, float, float]:
    """Latest period, the sum of the last ``weeks`` periods, and its change against the same periods a
    year earlier, in percent. The Banco Central's weekly figures split each month into periods that
    end on the 7th, 15th, 23rd and the month's last day (they add up to the monthly figure), so the
    same periods a year earlier end on the same calendar days."""
    if s is None or len(s) < 60:
        return None, float("nan"), float("nan")
    s = s.dropna().sort_index()
    recent = s.iloc[-weeks:]
    before = s.reindex(recent.index - pd.DateOffset(years=1))
    if before.isna().any():
        return recent.index[-1], float(recent.sum()), float("nan")
    return recent.index[-1], float(recent.sum()), (recent.sum() / before.sum() - 1) * 100


SHIPMENTS_SHIFT = 2016  # the first year of the run in which shipments mostly exceeded mine output


def shipments_note(f: F, production: pd.Series | None, exports: pd.Series | None) -> str:
    """Why copper exports can exceed mine output: output is what the mines report,
    exports are the shipments customs records, and the two need not match in a month or a year. Over the whole years
    since 2000 they nearly add up, but the gap swings, and from 2016 shipments mostly ran above output, a run of years
    that stocks alone hardly explain. Cochilco's series, checked against its reports, are as published."""
    if production is None or exports is None:
        return ""
    both = pd.DataFrame({"p": production, "e": exports}).dropna()
    counts = both.groupby(both.index.year).size()
    years = both.groupby(both.index.year).sum()[counts == 12]
    if len(years) < 10 or SHIPMENTS_SHIFT not in years.index or years.index[0] >= SHIPMENTS_SHIFT:
        return ""
    gap = (years["e"] / years["p"] - 1) * 100
    whole = (years["e"].sum() / years["p"].sum() - 1) * 100
    before, after = years.loc[:SHIPMENTS_SHIFT - 1], years.loc[SHIPMENTS_SHIFT:]
    early = (before["e"].sum() / before["p"].sum() - 1) * 100
    late = (after["e"].sum() / after["p"].sum() - 1) * 100
    first, end = int(years.index[0]), int(years.index[-1])
    low, high = int(gap.idxmin()), int(gap.idxmax())
    more = int((gap > 0).sum())
    return f.t(
        f" La producción es lo que informan las minas y las exportaciones son los embarques que registra la aduana, así "
        f"que no tienen por qué coincidir en un mes ni en un año. De {first} a {end}, los embarques sumaron "
        f"{f.pct(abs(whole))} {'más' if whole >= 0 else 'menos'} que la producción, pero año a año la diferencia fue de "
        f"{f.pct(gap[low], signed=True)} ({low}) a {f.pct(gap[high], signed=True)} ({high}). Hasta {SHIPMENTS_SHIFT - 1} "
        f"los embarques quedaron en conjunto bajo la producción ({f.pct(early, signed=True)}) y desde {SHIPMENTS_SHIFT} "
        f"sobre ella ({f.pct(late, signed=True)}), un cambio que dura años y que las existencias solas difícilmente "
        f"explican. Superaron a la producción en {more} de los {len(years)} años.",
        f" Output is what the mines report and exports are the shipments customs records, so the two need not match in a "
        f"month or a year. From {first} to {end}, shipments came to {f.pct(abs(whole))} {'more' if whole >= 0 else 'less'} "
        f"than output, but year by "
        f"year the gap went from {f.pct(gap[low], signed=True)} ({low}) to {f.pct(gap[high], signed=True)} ({high}). To "
        f"{SHIPMENTS_SHIFT - 1}, shipments fell short of output overall ({f.pct(early, signed=True)}) and from "
        f"{SHIPMENTS_SHIFT} they ran above it ({f.pct(late, signed=True)}), a shift lasting years that stocks alone hardly "
        f"explain. They exceeded output in {more} of the {len(years)} years.")


def output_reading(f: F, production: pd.Series | None, twelve: pd.Series | None) -> str:
    """Copper output in the latest month against a year earlier, and over 12 months against the 12 before (thousand
    tonnes of fine copper)."""
    when, value = last(production)
    if when is None:
        return ""
    change = yoy1(production, when)

    def more_less(v: float) -> tuple[str, str]:
        size = f.pct(abs(v), 1)
        return f"{size} {'más' if v >= 0 else 'menos'}", f"{size} {'more' if v >= 0 else 'less'}"

    month_es, month_en = more_less(change)
    text_es = (f"Según Cochilco, Chile produjo {f.num(value, 0)} mil toneladas de cobre en {f.period(when, 'MONTHLY')}, "
               f"{month_es} que un año antes.")
    text_en = (f"According to Cochilco, Chile produced {f.num(value, 0)} thousand tonnes of copper in "
               f"{f.period(when, 'MONTHLY')}, {month_en} than a year earlier.")
    if twelve is not None and when in twelve.index:
        before = twelve.get(when - pd.DateOffset(months=12), float("nan"))
        if _ok(before) and before:
            year_es, year_en = more_less((twelve[when] / before - 1) * 100)
            text_es += (f" En los 12 meses a {f.period(when, 'MONTHLY')} produjo {f.num(twelve[when] / 1000, 2)} millones de "
                        f"toneladas, {year_es} que en los 12 meses anteriores.")
            text_en += (f" In the 12 months to {f.period(when, 'MONTHLY')} it produced {f.num(twelve[when] / 1000, 2)} million "
                        f"tonnes, {year_en} than in the previous 12 months.")
    return f.t(text_es, text_en)


def trade_page(d: Data, f: F) -> Page:
    t = f.t
    sections: list[Section] = []
    x = {k: monthly(d, f"exports_{k}") for k in ("total", "mining", "copper", "agro", "industrial")}
    m = {k: monthly(d, f"imports_{k}") for k in ("total", "consumer", "intermediate", "energy", "capital")}
    months_label = t("suma de 12 meses, US$ miles de millones", "12-month sum, US$ billions")

    if x["total"] is not None:
        when, value = last(x["total"])
        copper_share = x["copper"].get(when, float("nan")) / value * 100 if x["copper"] is not None else float("nan")
        other_mining = subtract(x["mining"], x["copper"])
        lines = [(t("Cobre", "Copper"), billions(rolling12(x["copper"])), 1),
                 (t("Industriales", "Manufactured"), billions(rolling12(x["industrial"])), 2),
                 (t("Agropecuarias, silvícolas y pesqueras", "Farming, forestry and fishing"), billions(rolling12(x["agro"])), 3),
                 (t("Otra minería", "Other mining"), billions(rolling12(other_mining)), 4)]
        growth = [(t("Cobre", "Copper"), contrib3(x["copper"], x["total"]), 1, "stack"),
                  (t("Industriales", "Manufactured"), contrib3(x["industrial"], x["total"]), 2, "stack"),
                  (t("Agropecuarias, silvícolas y pesqueras", "Farming, forestry and fishing"),
                   contrib3(x["agro"], x["total"]), 3, "stack"),
                  (t("Otra minería", "Other mining"), contrib3(other_mining, x["total"]), 4, "stack"),
                  (t("Total", "Total"), yoy3(x["total"]), 0, "total")]
        sections.append(Section("exportaciones", t("Exportaciones", "Exports"), t(
            "Bienes exportados, valor FOB en dólares, según el Banco Central.",
            "Goods exports, FOB value in dollars, from the Banco Central."), [Panel(
            t("Qué vende Chile", "What Chile sells"),
            t(f"En {f.period(when, 'MONTHLY')}, Chile exportó bienes por {money(f, value)}, "
              f"{f.pct(yoy1(x['total'], when), 1, signed=True)} frente al mismo mes de un año antes. El cobre fue el "
              f"{f.pct(copper_share, 0)} del total.",
              f"In {f.period(when, 'MONTHLY')}, Chile exported {money(f, value)} of goods, "
              f"{f.pct(yoy1(x['total'], when), 1, signed=True)} from the same month a year earlier. Copper was "
              f"{f.pct(copper_share, 0)} of the total."),
            [chart(f, "chart-exports-sector", t(f"Exportaciones por sector, {months_label}", f"Exports by sector, {months_label}"),
                   lines, since="2015-01-01", unit="", decimals=1,
                   ytitle=f.t("US$ miles de millones", "US$ billions")),
             chart(f, "chart-exports-growth", t("Variación de los últimos 3 meses frente a un año antes y aporte de cada "
                                                 "sector, puntos porcentuales",
                                                 "Last 3 months against a year earlier and each sector's contribution, "
                                                 "percentage points"),
                   growth, since="2021-01-01", unit=" pp", signed=True, fmt=lambda v: f.pp(v),
                   refs=[{"name": "", "value": 0}],
                 ytitle=f.t("Puntos porcentuales", "Percentage points"))],
            t("Sumas de 12 meses para quitar la estacionalidad. La variación compara tres meses con los mismos tres de un año "
              "antes, y las barras apiladas suman la del total (la línea). Valores en dólares corrientes: mezclan precios "
              "(sobre todo el del cobre) y volúmenes.",
              "12-month sums remove seasonality. The change compares three months with the same three a year earlier, and "
              "the stacked bars add up to the total's (the line). Current dollars: they mix prices (above all copper's) "
              "and volumes."),
        )]))

    if m["total"] is not None:
        when, value = last(m["total"])
        intermediate_ex_fuel = subtract(m["intermediate"], m["energy"])
        lines = [(t("Bienes intermedios sin combustibles", "Intermediate goods excl. fuel"), billions(rolling12(intermediate_ex_fuel)), 1),
                 (t("Bienes de consumo", "Consumer goods"), billions(rolling12(m["consumer"])), 2),
                 (t("Bienes de capital", "Capital goods"), billions(rolling12(m["capital"])), 3),
                 (t("Combustibles", "Fuel"), billions(rolling12(m["energy"])), 4)]
        growth = [(t("Bienes intermedios sin combustibles", "Intermediate goods excl. fuel"),
                   contrib3(intermediate_ex_fuel, m["total"]), 1, "stack"),
                  (t("Bienes de consumo", "Consumer goods"), contrib3(m["consumer"], m["total"]), 2, "stack"),
                  (t("Bienes de capital", "Capital goods"), contrib3(m["capital"], m["total"]), 3, "stack"),
                  (t("Combustibles", "Fuel"), contrib3(m["energy"], m["total"]), 4, "stack"),
                  (t("Total", "Total"), yoy3(m["total"]), 0, "total")]
        sections.append(Section("importaciones", t("Importaciones", "Imports"), t(
            "Bienes importados, valor CIF (incluye fletes y seguros) en dólares, según el Banco Central.",
            "Goods imports, CIF value (freight and insurance included) in dollars, from the Banco Central."), [Panel(
            t("Qué compra Chile", "What Chile buys"),
            t(f"En {f.period(when, 'MONTHLY')}, las importaciones sumaron {money(f, value)}, "
              f"{f.pct(yoy1(m['total'], when), 1, signed=True)} frente al mismo mes de un año antes. Las de bienes de capital, "
              f"que suelen moverse con la inversión, {f.moved(yoy1(m['capital'], when), *PLURAL)}, y las de consumo "
              f"{f.moved(yoy1(m['consumer'], when), *PLURAL)}.",
              f"In {f.period(when, 'MONTHLY')}, imports totaled {money(f, value)}, {f.pct(yoy1(m['total'], when), 1, signed=True)} "
              f"from the same month a year earlier. Capital goods imports, which tend to move with investment, "
              f"{f.moved(yoy1(m['capital'], when), *PLURAL)}, and consumer goods imports "
              f"{f.moved(yoy1(m['consumer'], when), *PLURAL)}."),
            [chart(f, "chart-imports-type", t(f"Importaciones por tipo, {months_label}", f"Imports by type, {months_label}"),
                   lines, since="2015-01-01", unit="", decimals=1,
                ytitle=f.t("US$ miles de millones", "US$ billions")),
             chart(f, "chart-imports-growth", t("Variación de los últimos 3 meses frente a un año antes y aporte de cada "
                                                 "tipo, puntos porcentuales",
                                                 "Last 3 months against a year earlier and each type's contribution, "
                                                 "percentage points"),
                   growth, since="2021-01-01", unit=" pp", signed=True, fmt=lambda v: f.pp(v),
                   refs=[{"name": "", "value": 0}],
                 ytitle=f.t("Puntos porcentuales", "Percentage points"))],
            t("Combustibles incluye petróleo, diésel, gas, otros energéticos y lubricantes, y forma parte de los bienes "
              "intermedios. Las barras apiladas suman la variación del total (la línea).",
              "Fuel includes oil, diesel, gas, other energy products and lubricants, and is part of intermediate goods. The "
              "stacked bars add up to the total's change (the line)."),
        )]))

    fob = monthly(d, "imports_fob")
    balance = subtract(rolling12(x["total"]), rolling12(fob if fob is not None else m["total"]))
    if balance is not None and not balance.empty:
        when, value = last(balance)
        sections.append(Section("balanza", t("Balanza comercial", "Trade balance"), t(
            "Exportaciones menos importaciones de bienes, ambas FOB, como en la cifra oficial.",
            "Goods exports less imports, both FOB, as in the official figure."), [Panel(
            t("Exportaciones menos importaciones", "Exports minus imports"),
            t((f"En los 12 meses a {f.period(when, 'MONTHLY')}, las exportaciones superaron a las importaciones en "
               f"{money(f, value)}" if value >= 0 else
               f"En los 12 meses a {f.period(when, 'MONTHLY')}, las importaciones superaron a las exportaciones en "
               f"{money(f, -value)}") + f"{month_balance(f, x['total'], fob, when, 'es')}.",
              (f"In the 12 months to {f.period(when, 'MONTHLY')}, exports exceeded imports by {money(f, value)}"
               if value >= 0 else
               f"In the 12 months to {f.period(when, 'MONTHLY')}, imports exceeded exports by {money(f, -value)}")
              + f"{month_balance(f, x['total'], fob, when, 'en')}."),
            [chart(f, "chart-trade-balance", t(f"Exportaciones menos importaciones, ambas FOB, {months_label}",
                                               f"Exports minus imports, both FOB, {months_label}"),
                   [(t("Saldo", "Balance"), billions(balance), 1)], since="2010-01-01", unit="", decimals=1,
                ytitle=f.t("US$ miles de millones", "US$ billions"))],
            t("Las importaciones se miden aquí FOB, sin fletes ni seguros, como en la balanza comercial del Banco Central. "
              "En las secciones de arriba van CIF.",
              "Imports are measured FOB here, without freight and insurance, as in the Banco Central's trade balance. The "
              "sections above show them CIF."),
        )]))

    weekly_rows = []
    for key, es, en in (("exports_weekly", "Exportaciones", "Exports"), ("exports_copper_weekly", "Exportaciones de cobre", "Copper exports"),
                        ("imports_weekly", "Importaciones", "Imports")):
        when, total, change = weekly_change(d(key))
        if when is not None:
            weekly_rows.append((key, es, en, when, total, change))
    if weekly_rows:
        _, _, _, when, total, change = weekly_rows[0]
        grid = Grid(t("Últimos cuatro períodos semanales", "Last four weekly periods"),
                    [t("Flujo", "Flow"), t("US$ millones", "US$ million"), t("Frente a un año antes", "Against a year earlier")],
                    [[t(es, en), f.num(tot, 0), f.pct(ch, 1, signed=True)] for _, es, en, _, tot, ch in weekly_rows],
                    t(f"Cuatro períodos semanales hasta el {f.day(when)} (el Banco Central divide cada mes en períodos que "
                      f"terminan los días 7, 15, 23 y el último del mes), frente a los mismos períodos de un año antes.",
                      f"Four weekly periods to {f.day(when)} (the Banco Central splits each month into periods ending on the 7th, "
                      f"15th, 23rd and the last day), against the same periods a year earlier."))
        four = {key: d(key).rolling(4, min_periods=4).sum() for key, *_ in weekly_rows}
        sections.append(Section("semanal", t("Semana a semana", "Week by week"), t(
            "El Banco Central publica cifras semanales de comercio exterior, antes del dato mensual.",
            "The Banco Central publishes weekly trade figures ahead of the monthly data."), [Panel(
            t("Comercio de las últimas semanas", "Trade in recent weeks"),
            t(f"En los cuatro períodos semanales hasta el {f.day(when)}, las exportaciones sumaron {money(f, total)}, "
              f"{f.pct(change, 1, signed=True)} frente a los mismos períodos de un año antes.",
              f"In the four weekly periods to {f.day(when)}, exports totaled {money(f, total)}, {f.pct(change, 1, signed=True)} "
              f"from the same periods a year earlier."),
            [chart(f, "chart-trade-weekly", t("Suma de 4 períodos semanales, US$ millones", "Sum of 4 weekly periods, US$ million"),
                   [(t(es, en), four[key], i + 1) for i, (key, es, en, *_) in enumerate(weekly_rows)],
                   since="2024-01-01", xfmt="day", frequency="DAILY", unit="", decimals=0,
                ytitle=f.t("US$ millones", "US$ million"))],
            t("Las cifras semanales se revisan cuando sale el dato mensual.", "Weekly figures are revised when the monthly data come out."),
        )], [grid]))

    production = d("copper_production")
    if production is not None:
        when, value = last(production)
        p12 = rolling12(monthly(d, "copper_production"))
        e12 = rolling12(monthly(d, "copper_exports_volume"))
        commodity_panels = [p for p in (commodities_panel(d, f),) if p is not None]
        sections.append(Section("cobre", t("Cobre, litio y petróleo", "Copper, lithium and oil"), t(
            "Los precios y volúmenes de lo que más pesa en el comercio de Chile.",
            "Prices and volumes of what weighs most in Chile's trade."), commodity_panels + [Panel(
            t("Producción y exportaciones de cobre", "Copper output and exports"),
            output_reading(f, monthly(d, "copper_production"), p12),
            [level_change(
                f,
                chart(f, "chart-copper-volume", t("Suma de 12 meses, miles de toneladas", "12-month sum, thousand tonnes"),
                      [(t("Producción", "Output"), p12, 1), (t("Exportaciones", "Exports"), e12, 2)], since="2015-01-01",
                      unit="", decimals=0,
                      ytitle=f.t("Miles de toneladas", "Thousand tonnes")),
                chart(f, "chart-copper-volume-change", t("Suma de 12 meses frente a la de un año antes, %",
                                                         "12-month sum against a year earlier, %"),
                      [(t("Producción", "Output"), year_change(p12, "MONTHLY"), 1),
                       (t("Exportaciones", "Exports"), year_change(e12, "MONTHLY"), 2)], since="2015-01-01", signed=True,
                    ytitle=f.t("Frente a un año antes, %", "Against a year earlier, %")))],
            t("Cochilco, republicado por el Banco Central. Producción de las minas y exportaciones, en miles de toneladas "
              "de cobre fino.",
              "Cochilco, republished by the Banco Central. Mine output and exports, in thousand tonnes of fine copper.")
            + shipments_note(f, monthly(d, "copper_production"), monthly(d, "copper_exports_volume")),
        )] + [p for p in (lithium_panel(d, f),) if p is not None]))

    ca_gdp, tot = d("current_account_gdp"), d("terms_of_trade")
    if ca_gdp is not None:
        when, value = last(ca_gdp)
        panels = [Panel(
            t("Cuenta corriente", "Current account"),
            t(f"En los cuatro trimestres hasta el {f.period(when, 'QUARTERLY')}, la cuenta corriente registró un "
              f"{'déficit' if value < 0 else 'superávit'} de {f.pct(abs(value))} del PIB.",
              f"In the four quarters to {f.period(when, 'QUARTERLY')}, the current account showed a "
              f"{'deficit' if value < 0 else 'surplus'} of {f.pct(abs(value))} of GDP."),
            [chart(f, "chart-current-account", t("Cuenta corriente, % del PIB, últimos 12 meses", "Current account, % of GDP, last 12 months"),
                   [(t("Cuenta corriente", "Current account"), ca_gdp, 1)], since="2008-01-01", xfmt="quarter",
                   frequency="QUARTERLY", refs=[{"name": "", "value": 0}], fmt=lambda v: f.pct(v, signed=True),
                ytitle=f.t("% del PIB", "% of GDP"))],
            t("Balanza de pagos del Banco Central. Un déficit significa que el país gasta e invierte más de lo que ahorra y lo "
              "financia con el exterior.",
              "The Banco Central's balance of payments. A deficit means the country spends and invests more than it saves and "
              "finances the gap abroad."),
        )]
        if tot is not None:
            tot_change = year_change(tot, "QUARTERLY")
            tot_when, tot_value = last(tot_change)
            panels.append(Panel(
                t("Términos de intercambio", "Terms of trade"),
                t(f"En el {f.period(tot_when, 'QUARTERLY')}, los términos de intercambio (los precios de lo que Chile exporta "
                  f"en relación con los de lo que importa) {f.moved(tot_value, *PLURAL)} frente al mismo trimestre de un "
                  f"año antes.",
                  f"In {f.period(tot_when, 'QUARTERLY')}, the terms of trade (the prices of what Chile sells relative to what "
                  f"it buys) {f.moved(tot_value, *PLURAL)} from the same quarter a year earlier."),
                [level_change(
                    f,
                    chart(f, "chart-tot-trade", t("Términos de intercambio, índice 2018 = 100", "Terms of trade, index 2018 = 100"),
                          [(t("Términos de intercambio", "Terms of trade"), tot, 2)], since="2008-01-01", xfmt="quarter",
                          frequency="QUARTERLY", unit="", decimals=1,
                        ytitle=f.t("Índice, 2018 = 100", "Index, 2018 = 100")),
                    chart(f, "chart-tot-trade-change", t("Términos de intercambio, variación frente al mismo trimestre del año "
                                                         "anterior, %", "Terms of trade, change from the same quarter a year "
                                                         "earlier, %"),
                          [(t("Términos de intercambio", "Terms of trade"), year_change(tot, "QUARTERLY"), 2)],
                          since="2008-01-01", xfmt="quarter", frequency="QUARTERLY", signed=True,
                        ytitle=f.t("Variación anual, %", "Year-on-year change, %")))],
                t("Cuentas nacionales del Banco Central.", "The Banco Central's national accounts."),
            ))
        sections.append(Section("cuenta-corriente", t("Cuenta corriente", "Current account"), t(
            "El saldo de Chile con el resto del mundo en bienes, servicios, rentas y transferencias, y los términos de "
            "intercambio.", "Chile's balance with the rest of the world in goods, services, income and transfers, and the "
            "terms of trade."), panels))

    from chilometro.site.capital import capital_rows, capital_section  # imports this module's helpers
    from chilometro.site.trade_credit import trade_credit_section

    capital = capital_section(d, f)
    if capital is not None:
        sections.append(capital)
    credit = trade_credit_section(d, f)
    if credit is not None:
        sections.append(credit)

    rows = trade_rows(d, f) + capital_rows(d, f)
    if rows:
        sections.append(Section("datos", t("Últimos datos", "Latest readings"), tables=[Table(t("Comercio internacional", "Trade"), rows)]))
    return Page("comercio", t("Comercio internacional", "Trade"), t(
        "¿Cómo le va a Chile con el resto del mundo? Lo que exporta e importa, el cobre, la cuenta corriente, el comercio "
        "semana a semana, los flujos de capital y el crédito comercial.",
        "How is Chile doing with the rest of the world? What it exports and imports, copper, the current account, trade "
        "week by week, capital flows and trade credit."), sections)



COMMODITIES = [
    # key, Spanish, English, unit (es, en), decimals. "copper" is Data.copper(): the LME's official cash price from
    # Cochilco, and before its first day the Banco Central's daily reference price, as on the rest of the site.
    ("copper", "Cobre", "Copper", ("la libra", "a pound"), 2),
    ("lithium_price", "Litio", "Lithium", ("el kilo", "a kilo"), 1),
    ("oil_wti", "Petróleo WTI", "WTI oil", ("el barril", "a barrel"), 1),
]


def commodity(d: Data, key: str) -> pd.Series | None:
    return d.copper() if key == "copper" else d(key)


BASE_YEAR = 2019  # the commodity index's base: the first full year with all three prices, before the pandemic


def rebased(s: pd.Series | None, base: int = BASE_YEAR) -> pd.Series | None:
    """A price as an index, its average in the base year = 100, over its whole history."""
    if s is None:
        return None
    window = s[s.index.year == base]
    if window.empty or not window.mean():
        return None
    return (s / window.mean() * 100).dropna()


def spliced(daily: pd.Series | None, monthly: pd.Series | None) -> pd.Series | None:
    """A daily price with its monthly averages before the daily series starts (copper: daily since October 2012)."""
    if daily is None or monthly is None or daily.empty:
        return daily
    earlier = monthly[monthly.index < daily.index[0].to_period("M").to_timestamp()]
    return pd.concat([earlier, daily]).sort_index()


def year_change_daily(s: pd.Series) -> float:
    """Latest value against the last one at least 365 days earlier, in percent."""
    when = s.index[-1]
    before = s[s.index <= when - pd.Timedelta(days=365)]
    return (s.iloc[-1] / before.iloc[-1] - 1) * 100 if len(before) and before.iloc[-1] else float("nan")


def commodities_panel(d: Data, f: F) -> Panel | None:
    t = f.t
    present = [(key, es, en, unit, dec, commodity(d, key)) for key, es, en, unit, dec in COMMODITIES
               if commodity(d, key) is not None]
    if len(present) < 2:
        return None
    es_parts, en_parts = [], []
    for i, (key, es, en, unit, dec, s) in enumerate(present):
        price, day, change = f.num(s.iloc[-1], dec), f.day(s.index[-1]), f.pct(year_change_daily(s), 1, signed=True)
        name_es, name_en = f"el {es[0].lower()}{es[1:]}", (en if en.startswith("WTI") else en.lower())
        if i == 0:
            es_parts.append(f"{name_es[0].upper()}{name_es[1:]} se cotizaba en US$ {price} {unit[0]} el {day} ({change} en 12 meses)")
            en_parts.append(f"{name_en[0].upper()}{name_en[1:]} traded at US${price} {unit[1]} on {day} ({change} over 12 months)")
        else:
            es_parts.append(f"{name_es} estaba en US$ {price} {unit[0]} el {day} ({change})")
            en_parts.append(f"{name_en} was at US${price} {unit[1]} on {day} ({change})")
    rest_es = ", ".join(es_parts[1:-1]) + (", y " if len(es_parts) > 2 else "") + es_parts[-1] if len(es_parts) > 1 else ""
    reading_es = es_parts[0] + (". " + rest_es[0].upper() + rest_es[1:] if rest_es else "") + "."
    rest_en = ", ".join(en_parts[1:-1]) + (", and " if len(en_parts) > 2 else "") + en_parts[-1] if len(en_parts) > 1 else ""
    reading_en = en_parts[0] + (". " + rest_en[0].upper() + rest_en[1:] if rest_en else "") + "."
    # The chart's history: copper's monthly averages before its daily series, so the lines reach back decades.
    history = {key: (spliced(s, d("copper_lme_monthly")) if key == "copper" else s) for key, *_, s in present}
    lme_from = d.copper_from_cochilco()
    lines = [(t(es, en), rebased(history[key]), i + 1) for i, (key, es, en, unit, dec, s) in enumerate(present)]
    return Panel(
        t("Precios de materias primas", "Commodity prices"),
        t(reading_es, reading_en),
        [level_change(
            f,
            chart(f, "chart-commodities", t(f"Índice, promedio de {BASE_YEAR} = 100", f"Index, {BASE_YEAR} average = 100"),
                  [line for line in lines if line[1] is not None], since="2016-01-01", xfmt="day", frequency="DAILY", unit="",
                  decimals=0, refs=[{"name": "", "value": 100}],
                ytitle=f.t(f"Índice, {BASE_YEAR} = 100", f"Index, {BASE_YEAR} = 100")),
            chart(f, "chart-commodities-change", t("Precio, variación frente al mismo día de un año antes, %",
                                                   "Price, change from the same day a year earlier, %"),
                  [(t(es, en), year_change(history[key], "DAILY"), i + 1)
                   for i, (key, es, en, unit, dec, s) in enumerate(present)],
                  since="2016-01-01", xfmt="day", frequency="DAILY", decimals=0, signed=True,
                ytitle=f.t("Variación en 12 meses, %", "12-month change, %")))],
        t((f"Cobre: desde el {f.day(lme_from)}, el precio contado oficial de la Bolsa de Metales de Londres que publica "
           "Cochilco. Antes, el precio de referencia diario del Banco Central y, hasta septiembre de 2012, sus promedios "
           "mensuales. " if lme_from is not None else
           "Cobre: Bolsa de Metales de Londres, promedios mensuales del Banco Central hasta septiembre de 2012 y su precio "
           "de referencia diario desde entonces. ")
          + "Litio (desde 2018): valor referencial de fuentes internacionales que publica el Banco Central. Petróleo: "
          "precio spot del WTI en Cushing, Oklahoma, de la Administración de Información Energética de Estados Unidos, que "
          "publica el Banco Central. Precios en dólares, sin ajustar por inflación.",
          (f"Copper: since {f.day(lme_from)}, the London Metal Exchange's official cash price that Cochilco publishes. "
           "Before, the Banco Central's daily reference price and, to September 2012, its monthly averages. "
           if lme_from is not None else
           "Copper: London Metal Exchange, the Banco Central's monthly averages to September 2012 and its daily reference "
           "price since. ")
          + "Lithium (since 2018): a reference value from international sources published by the Banco Central. Oil: the "
          "WTI spot price at Cushing, Oklahoma, from the US Energy Information Administration, published by the Banco "
          "Central. Prices in dollars, not adjusted for inflation."),
    )


LITHIUM = [  # key, Spanish, English, colour slot: the Banco Central's lithium exports by compound
    ("exports_lithium", "carbonato", "carbonate", 2),  # counted among mining exports
    ("exports_lithium_sulfate", "sulfato", "sulfate", 3),  # these two among manufactured exports (chemicals)
    ("exports_lithium_hydroxide", "hidróxido", "hydroxide", 4),
]


def lithium_exports(d: Data) -> pd.DataFrame | None:
    """Monthly lithium exports by compound, US$ millions (FOB), months with every compound the data have. The press's
    "litio" (SUBREI's monthly report) adds up the three: January to November 2026, US$5,987 million, +176.2%."""
    parts = {key: monthly(d, key) for key, *_ in LITHIUM}
    if parts["exports_lithium"] is None:
        return None
    frame = pd.DataFrame({key: s for key, s in parts.items() if s is not None}).dropna()
    return frame if not frame.empty else None


def lithium_panel(d: Data, f: F) -> Panel | None:
    t = f.t
    frame = lithium_exports(d)
    if frame is None:
        return None
    sums = frame.rolling(12, min_periods=12).sum().dropna()
    year = sums.sum(axis=1)
    when, value = last(year)
    if when is None:
        return None
    total = monthly(d, "exports_total")
    share = value / rolling12(total).get(when, float("nan")) * 100 if total is not None else float("nan")
    before = year.get(when - pd.DateOffset(months=12), float("nan"))
    change = (value / before - 1) * 100 if _ok(before) and before else float("nan")
    compounds = [(key, es, en, slot) for key, es, en, slot in LITHIUM if key in frame]
    month = f.period(when, "MONTHLY")
    if len(compounds) > 1:
        names_es = ", ".join(f"{money(f, sums.loc[when, key])} en {es}" for key, es, *_ in compounds[:-1])
        names_en = ", ".join(f"{money(f, sums.loc[when, key])} of {en}" for key, _, en, _ in compounds[:-1])
        key, es, en, _ = compounds[-1]
        reading = t(f"En los 12 meses a {month}, Chile exportó {money(f, value)} en litio, {f.pct(share)} de sus "
                    f"exportaciones de bienes y {f.pct(change, 1, signed=True)} frente a los 12 meses anteriores: "
                    f"{names_es} y {money(f, sums.loc[when, key])} en {es}.",
                    f"In the 12 months to {month}, Chile exported {money(f, value)} of lithium, {f.pct(share)} of its goods "
                    f"exports and {f.pct(change, 1, signed=True)} against the previous 12 months: {names_en} and "
                    f"{money(f, sums.loc[when, key])} of {en}.")
        lines = [(t("Total", "Total"), year, 1)] + [(t(es.capitalize(), en.capitalize()), sums[key], slot)
                                                     for key, es, en, slot in compounds]
        changes = [(t("Total", "Total"), year_change(year, "MONTHLY"), 1),
                   (t("Carbonato", "Carbonate"), year_change(sums["exports_lithium"], "MONTHLY"), 2)]
        note = t("Exportaciones FOB del Banco Central. El carbonato de litio cuenta entre las exportaciones mineras, y el "
                 "sulfato y el hidróxido de litio entre las industriales (productos químicos).",
                 "The Banco Central's FOB exports. Lithium carbonate counts among mining exports, and lithium sulfate and "
                 "hydroxide among manufactured exports (chemicals).")
    else:
        reading = t(f"En los 12 meses a {month}, Chile exportó {money(f, value)} en carbonato de litio, {f.pct(share)} de "
                    f"sus exportaciones de bienes y {f.pct(change, 1, signed=True)} frente a los 12 meses anteriores.",
                    f"In the 12 months to {month}, Chile exported {money(f, value)} of lithium carbonate, {f.pct(share)} of "
                    f"its goods exports and {f.pct(change, 1, signed=True)} against the previous 12 months.")
        lines = [(t("Carbonato de litio", "Lithium carbonate"), year, 2)]
        changes = [(t("Carbonato de litio", "Lithium carbonate"), year_change(year, "MONTHLY"), 2)]
        note = t("Exportaciones FOB del Banco Central.", "The Banco Central's FOB exports.")
    return Panel(
        t("Exportaciones de litio", "Lithium exports"),
        reading,
        [level_change(
            f,
            chart(f, "chart-lithium-exports", t("Suma de 12 meses, US$ millones", "12-month sum, US$ million"),
                  lines, since="2018-01-01", unit="", decimals=0,
                  ytitle=f.t("US$ millones", "US$ million")),
            chart(f, "chart-lithium-exports-change", t("Suma de 12 meses frente a la de un año antes, %",
                                                       "12-month sum against a year earlier, %"),
                  changes, since="2018-01-01", decimals=0, signed=True,
                ytitle=f.t("Frente a un año antes, %", "Against a year earlier, %")))],
        note,
    )


def trade_rows(d: Data, f: F) -> list[Row]:
    t = f.t
    rows = []
    for key, es, en in (("exports_total", "Exportaciones de bienes (FOB)", "Goods exports (FOB)"),
                        ("exports_copper", "Exportaciones de cobre", "Copper exports"),
                        ("exports_lithium", "Exportaciones de carbonato de litio", "Lithium carbonate exports"),
                        ("imports_total", "Importaciones de bienes (CIF)", "Goods imports (CIF)"),
                        ("imports_capital", "Importaciones de bienes de capital", "Capital goods imports")):
        s = monthly(d, key)
        when, value = last(s)
        if when is None:
            continue
        rows.append(Row(t(es, en), money(f, value), f.period(when, "MONTHLY"),
                        f"{f.pct(yoy1(s, when), 1, signed=True)} {t('en 12 meses', 'over 12 months')}",
                        t("Banco Central", "Banco Central"), d.released(f, key, when)))
    ca = d("current_account_gdp")
    when, value = last(ca)
    if when is not None:
        prev = ca.iloc[-2] if len(ca) > 1 else float("nan")
        rows.append(Row(t("Cuenta corriente, % del PIB (12 meses)", "Current account, % of GDP (12 months)"),
                        f.pct(value, 1, signed=True), f.period(when, "QUARTERLY"),
                        f"{f.pp(value - prev)} {f.since(f.short_period(ca.index[-2], 'QUARTERLY'))}" if len(ca) > 1 else "",
                        t("balanza de pagos", "balance of payments"), d.released(f, "current_account_gdp", when)))
    production = monthly(d, "copper_production")
    when, value = last(production)
    if when is not None:
        rows.append(Row(t("Producción de cobre (Cochilco)", "Copper output (Cochilco)"),
                        f.t(f"{f.num(value, 0)} mil t", f"{f.num(value, 0)} thousand t"), f.period(when, "MONTHLY"),
                        f"{f.pct(yoy1(production, when), 1, signed=True)} {t('en 12 meses', 'over 12 months')}",
                        "Cochilco", d.released(f, "copper_production", when)))
    return rows
