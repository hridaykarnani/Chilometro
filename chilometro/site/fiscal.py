"""Fiscal: the central government's revenue, spending and balance (Dipres figures as the Banco
Central's database republishes them) and its gross debt; and the bank-credit section of Mercados."""

from __future__ import annotations

import pandas as pd

from chilometro.site.charts import chart, level_change, year_change
from chilometro.site.data import Data
from chilometro.site.fmt import DASH, F, _ok, last
from chilometro.site.home import Panel, Row, Table
from chilometro.site.sections import Page, Section
from chilometro.site.fiscal_parts import flow
from chilometro.site.trade import rolling12


def revenue_lede(t):
    """The Ingresos section's lede (the section has two variants)."""
    return t("De dónde vienen los ingresos del Gobierno Central: los impuestos y el cobre.",
             "Where the central government's revenue comes from: taxes and copper.")


def gdp_four_quarters(d: Data) -> pd.Series | None:
    """Nominal GDP over the last four quarters (CLP billions), dated by each quarter's months."""
    q = d("gdp_nominal_q")
    if q is None or len(q) < 4:
        return None
    four = q.rolling(4, min_periods=4).sum().dropna()
    # Spread to months: each month takes the four quarters ending with its own quarter.
    months = pd.date_range(four.index[0], four.index[-1] + pd.offsets.MonthBegin(2), freq="MS")
    return four.reindex(months, method="ffill")


def share_of_gdp(flow12: pd.Series | None, gdp4: pd.Series | None) -> pd.Series | None:
    """A 12-month flow in CLP millions as a percent of four quarters of GDP (CLP billions); months
    after the last published quarter use the latest four quarters."""
    if flow12 is None or gdp4 is None:
        return None
    denominator = gdp4.reindex(flow12.index.union(gdp4.index)).ffill().reindex(flow12.index)
    return (flow12 / (denominator * 1000) * 100).dropna()


def real_change12(flow: pd.Series | None, prices: pd.Series | None) -> pd.Series | None:
    """12-month sums deflated by the average CPI over the same 12 months: change against a year earlier, %."""
    if flow is None or prices is None:
        return None
    p = monthly_index(prices).rolling(12, min_periods=12).mean()
    real = (rolling12(flow) / p).dropna()
    return ((real / real.shift(12) - 1) * 100).dropna()


def monthly_index(s: pd.Series) -> pd.Series:
    s = s.copy()
    s.index = s.index.to_period("M").to_timestamp()
    return s[~s.index.duplicated(keep="last")].asfreq("MS")


def real_yoy(stock: pd.Series | None, prices: pd.Series | None) -> pd.Series | None:
    """12-month change of a stock deflated by the CPI's 12-month change, %."""
    if stock is None or prices is None:
        return None
    s, p = monthly_index(stock), monthly_index(prices)
    both = pd.concat([s.rename("s"), p.rename("p")], axis=1).dropna()
    return (((both["s"] / both["s"].shift(12)) / (both["p"] / both["p"].shift(12)) - 1) * 100).dropna()


def trillions(f: F, value_millions: float) -> str:
    """CLP millions shown as billones (Spanish) / trillion (English)."""
    if not _ok(value_millions):
        return DASH
    return f.t(f"${f.num(value_millions / 1e6, 1)} billones", f"CLP {f.num(value_millions / 1e6, 1)} trillion")


# The F051 flows are monthly from January 2012 (``fiscal_parts.flow``): their first 12-month sums end in December 2012.
FLOWS_SHOWN = "2012-12-01"
PLURAL = (("crecieron", "cayeron", "no variaron"), ("grew", "fell", "were unchanged"))


def real_moves(f: F, revenue: float, spending: float) -> str:
    """'crecieron 7,2% y los gastos, 1,7%' or 'crecieron 7,2% y los gastos cayeron 0,5%': the verbs follow the signs
    of the figures as printed, the second left out when it would repeat the first."""
    first = f.moved(revenue, *PLURAL)
    second = f.moved(spending, *PLURAL)
    same = first.split(" ")[0] == second.split(" ")[0] and f.pct(abs(spending), 1) in second
    if same:
        return f.t(f"{first} y los gastos, {f.pct(abs(spending), 1)}", f"{first} and spending {f.pct(abs(spending), 1)}")
    return f.t(f"{first} y los gastos {second}", f"{first} and spending {second}")


def fiscal_page(d: Data, f: F) -> Page:
    t = f.t
    sections: list[Section] = []
    revenue, spending = flow(d, "fiscal_revenue"), flow(d, "fiscal_spending")
    cpi = d("cpi_index")
    gdp4 = gdp_four_quarters(d)
    if revenue is not None and spending is not None:
        # Both flows on one monthly index: a 12-month sum needs the 12 months of both.
        balance12, revenue12 = rolling12(revenue - spending), rolling12(revenue)
        when, value = last(balance12)
        ratio = share_of_gdp(balance12, gdp4)
        r_when, r_value = last(ratio)
        rev_real, spend_real = real_change12(revenue, cpi), real_change12(spending, cpi)
        _, rv = last(rev_real)
        _, sv = last(spend_real)
        reading = t(
            f"En los 12 meses a {f.period(when, 'MONTHLY')}, el Gobierno Central registró un "
            f"{'déficit' if value < 0 else 'superávit'} de {trillions(f, abs(value))}"
            + (f", {f.pct(abs(r_value))} del PIB" if _ok(r_value) else "") +
            f". En términos reales, los ingresos de esos 12 meses {real_moves(f, rv, sv)} frente a los 12 meses "
            f"anteriores.",
            f"In the 12 months to {f.period(when, 'MONTHLY')}, the central government ran a "
            f"{'deficit' if value < 0 else 'surplus'} of {trillions(f, abs(value))}"
            + (f", {f.pct(abs(r_value))} of GDP" if _ok(r_value) else "") +
            f". In real terms, revenue over those 12 months {real_moves(f, rv, sv)} from the previous 12 months.")
        charts = []
        if ratio is not None:
            charts.append(chart(f, "chart-fiscal-balance", t("Balance del Gobierno Central, suma de 12 meses, % del PIB",
                                                             "Central government balance, 12-month sum, % of GDP"),
                                [(t("Balance", "Balance"), ratio, 1)], since=FLOWS_SHOWN,
                                fmt=lambda v: f.pct(v, signed=True),
                ytitle=f.t("% del PIB", "% of GDP")))
        charts.append(chart(f, "chart-fiscal-real", t("Ingresos y gastos, suma de 12 meses, variación real en un año, %",
                                                      "Revenue and spending, 12-month sums, real change over a year, %"),
                            [(t("Ingresos", "Revenue"), rev_real, 1), (t("Gastos", "Spending"), spend_real, 2)],
                            since="2015-01-01", fmt=lambda v: f.pct(v, signed=True),
            ytitle=f.t("Variación real, %", "Real change, %")))
        sections.append(Section("balance", t("Balance", "Balance"), t(
            "Operaciones del Gobierno Central total (presupuestario y extrapresupuestario), base devengada, según la Dirección "
            "de Presupuestos, tal como las publica el Banco Central.",
            "The total central government's operations (budgetary and extra-budgetary), accrual basis, from the budget office "
            "(Dipres) as the Banco Central publishes them."), [Panel(
            t("Ingresos, gastos y balance", "Revenue, spending and balance"), reading, charts,
            t("Balance: ingresos totales menos gastos totales. Las cifras mensuales empiezan en enero de 2012, así que las "
              "sumas de 12 meses parten en diciembre de ese año. Las razones usan el PIB nominal de los cuatro trimestres más "
              "recientes disponibles. La variación real deflacta con el IPC promedio de cada período de 12 meses.",
              "Balance: total revenue minus total spending. The monthly figures start in January 2012, so the 12-month sums "
              "start in December of that year. Ratios use nominal GDP over the latest four quarters available. Real changes "
              "deflate by the average CPI of each 12-month period."),
        )]))

        copper = flow(d, "fiscal_copper_revenue")
        copper_share = (rolling12(copper) / revenue12 * 100).dropna() if copper is not None else None
        c_when, c_share = last(copper_share)
        if c_when is not None:
            c_before = copper_share.get(c_when - pd.DateOffset(years=1))
            before_es = (f", frente a {f.pct(float(c_before), 1)} un año antes" if c_before is not None else "")
            before_en = (f", against {f.pct(float(c_before), 1)} a year earlier" if c_before is not None else "")
            sections.append(Section("ingresos", t("Ingresos", "Revenue"), revenue_lede(t), [Panel(
                t("El cobre de Codelco", "Codelco's copper"),
                t(f"En los 12 meses a {f.period(c_when, 'MONTHLY')}, los aportes de Codelco fueron el {f.pct(c_share, 1)} de los "
                  f"ingresos del Gobierno Central{before_es}.",
                  f"Over the 12 months to {f.period(c_when, 'MONTHLY')}, Codelco's contributions were {f.pct(c_share, 1)} of the "
                  f"central government's revenue{before_en}."),
                [chart(f, "chart-fiscal-copper", t("Aportes de Codelco, % de los ingresos totales, 12 meses",
                                                   "Codelco's contributions, % of total revenue, 12 months"),
                       [(t("Codelco", "Codelco"), copper_share, 2)], since=FLOWS_SHOWN, start=FLOWS_SHOWN, decimals=1,
                    ytitle=f.t("% de los ingresos", "% of revenue"))],
                t("Cobre bruto: lo que Codelco transfiere al fisco. Los impuestos de la minería privada están dentro de los "
                  "ingresos tributarios.",
                  "Gross copper revenue: what Codelco transfers to the treasury. Taxes on private mining are part of tax revenue."),
            )]))

    from chilometro.site.fiscal_parts import (SPENDING_PARTS, TAX_PARTS, contributions_panel, debt_anchor_panel,
                                               funds_panel, rule_panel, transfers_share)

    # Revenue: what drives tax revenue, before the panel on taxes and copper.
    taxes = contributions_panel(d, f, TAX_PARTS, "chart-fiscal-tax-parts", "taxes")
    if taxes is not None:
        for sec in sections:
            if sec.id == "ingresos":
                sec.panels.insert(0, taxes)
                break
        else:
            sections.append(Section("ingresos", t("Ingresos", "Revenue"), revenue_lede(t), [taxes]))
    spending_panel = contributions_panel(d, f, SPENDING_PARTS, "chart-fiscal-spending-parts", "spending")
    if spending_panel is not None:
        when, share = transfers_share(d)
        intro = t(f"Los subsidios y las prestaciones previsionales fueron el {f.pct(share, 0)} del gasto del Gobierno "
                  f"Central en los 12 meses a {f.period(when, 'MONTHLY')}.",
                  f"Subsidies and pension benefits were {f.pct(share, 0)} of the central government's spending over the "
                  f"12 months to {f.period(when, 'MONTHLY')}.") if when is not None else ""
        sections.append(Section("gastos", t("Gastos", "Spending"), intro, [spending_panel]))

    # The fiscal rule opens the page: the structural balance against its target, and gross debt against its anchor.
    rule = [p for p in [rule_panel(d, f), debt_anchor_panel(d, f)] if p is not None]
    if rule:
        sections.insert(0, Section("regla", t("Regla fiscal", "Fiscal rule"), t(
            "Desde 2001 la política fiscal se guía por una meta de balance estructural. Desde 2022 la acompaña un ancla de "
            "deuda bruta, de 45% del PIB, y desde 2024 la ley exige que cada decreto de política fiscal fije ambas (Ley "
            "21.683).",
            "Since 2001 fiscal policy has been guided by a structural balance target. Since 2022 a gross debt anchor of 45% "
            "of GDP has gone with it, and since 2024 the law has required each fiscal policy decree to set both (Law "
            "21,683)."), rule))

    from chilometro.site.debt_simulator import debt_section

    simulator = debt_section(d, f)
    if simulator is not None:
        ids = [sec.id for sec in sections]
        sections.insert(ids.index("regla") + 1 if "regla" in ids else 0, simulator)

    debt_panels = [p for p in [interest_panel(d, f), funds_panel(d, f)] if p is not None]
    if debt_panels:
        sections.append(Section("deuda", t("Deuda y activos", "Debt and assets"), t(
            "Lo que paga el Fisco por su deuda y lo que ahorra en sus fondos soberanos.",
            "What the Treasury pays on its debt and what it saves in its sovereign funds."), debt_panels))

    from chilometro.site.fiscal_parts import funds_row, net_debt_row, structural_rows

    # In the page's order: the rule (the structural balance, then debt), the balance, the funds.
    rows = structural_rows(d, f) + [row for row in (gross_debt_row(d, f), net_debt_row(d, f), balance_row(d, f),
                                                    funds_row(d, f)) if row is not None]
    if rows:
        sections.append(Section("datos", t("Últimos datos", "Latest readings"), tables=[Table(t("Fiscal", "Fiscal"), rows)]))
    return Page("fiscal", t("Fiscal", "Public finances"), t(
        "¿Cómo están las cuentas fiscales? La regla fiscal y la deuda, el balance, los ingresos y los gastos del Gobierno "
        "Central, sus fondos soberanos y un simulador de la deuda.",
        "How are the public finances doing? The fiscal rule and the debt, the central government's balance, revenue and "
        "spending, its sovereign funds and a debt simulator."), sections)


def interest_burden(d: Data) -> tuple[pd.Series | None, pd.Series | None]:
    """The central government's interest payments over the last 12 months as % of GDP and as % of its revenue."""
    interest, revenue = flow(d, "fiscal_interest"), flow(d, "fiscal_revenue")
    if interest is None:
        return None, None
    interest12 = rolling12(interest)
    of_gdp = share_of_gdp(interest12, gdp_four_quarters(d))
    of_revenue = (interest12 / rolling12(revenue) * 100).dropna() if revenue is not None else None
    return of_gdp, of_revenue


def interest_panel(d: Data, f: F) -> Panel | None:
    """Interest on the public debt: what servicing it costs, as a share of GDP and of revenue."""
    t = f.t
    of_gdp, of_revenue = interest_burden(d)
    if of_gdp is None or len(of_gdp) < 13:
        return None
    when, value = last(of_gdp)
    before = of_gdp.get(when - pd.DateOffset(years=1))
    revenue_es = revenue_en = ""
    if of_revenue is not None and when in of_revenue.index:
        revenue_es = f" y {f.pct(float(of_revenue[when]), 1)} de sus ingresos"
        revenue_en = f" and {f.pct(float(of_revenue[when]), 1)} of its revenue"
    before_es = f", frente a {f.pct(float(before), 2)} del PIB un año antes" if before is not None else ""
    before_en = f", against {f.pct(float(before), 2)} of GDP a year earlier" if before is not None else ""
    lines = [(t("% del PIB", "% of GDP"), of_gdp, 1)]
    return Panel(
        t("Intereses de la deuda", "Interest on the debt"),
        t(f"En los 12 meses a {f.period(when, 'MONTHLY')}, los intereses que pagó el Gobierno Central equivalieron a "
          f"{f.pct(value, 2)} del PIB{revenue_es}{before_es}.",
          f"In the 12 months to {f.period(when, 'MONTHLY')}, the central government's interest payments came to "
          f"{f.pct(value, 2)} of GDP{revenue_en}{before_en}."),
        [chart(f, "chart-fiscal-interest", t("Intereses pagados en 12 meses, % del PIB", "Interest paid over 12 months, % of GDP"),
               lines, since=FLOWS_SHOWN, decimals=2, fmt=lambda x: f.pct(x, 2),
            ytitle=f.t("% del PIB", "% of GDP"))],
        t("Dirección de Presupuestos, publicada por el Banco Central: intereses del Gobierno Central total en los últimos 12 "
          "meses sobre el PIB nominal de los últimos cuatro trimestres.",
          "Budget office (Dipres), as published by the Banco Central: the total central government's interest over the last "
          "12 months over nominal GDP in the last four quarters."),
    )


def balance_row(d: Data, f: F) -> Row | None:
    """The central government's balance over the last 12 months, % of GDP, against a year earlier."""
    t = f.t
    revenue, spending = flow(d, "fiscal_revenue"), flow(d, "fiscal_spending")
    if revenue is None or spending is None:
        return None
    ratio = share_of_gdp(rolling12(revenue - spending), gdp_four_quarters(d))
    when, value = last(ratio)
    if when is None:
        return None
    prev = ratio.get(when - pd.DateOffset(months=12), float("nan"))
    return Row(t("Balance del Gobierno Central, % del PIB (12 meses)", "Central government balance, % of GDP (12 months)"),
               f.pct(value, 1, signed=True), f.period(when, "MONTHLY"),
               f"{f.pp(value - prev)} {t('en un año', 'in a year')}" if _ok(prev) else "",
               "Dipres", d.released(f, "fiscal_revenue", when))


def gross_debt_row(d: Data, f: F) -> Row | None:
    """The central government's gross debt, % of GDP, at the latest quarter against a year earlier."""
    t = f.t
    debt = d("fiscal_debt_gdp")
    when, value = last(debt)
    if when is None:
        return None
    prev = debt.get(when - pd.DateOffset(years=1), float("nan"))
    return Row(t("Deuda bruta del Gobierno Central, % del PIB", "Central government gross debt, % of GDP"), f.pct(value),
               f.period(when, "QUARTERLY"), f"{f.pp(value - prev)} {t('en un año', 'in a year')}" if _ok(prev) else "",
               "Dipres", d.released(f, "fiscal_debt_gdp", when))


def fiscal_rows(d: Data, f: F) -> list[Row]:
    """The balance and gross debt rows: the front page's table takes the first."""
    return [row for row in (balance_row(d, f), gross_debt_row(d, f)) if row is not None]


def credit_section(d: Data, f: F) -> Section | None:
    """Bank loans (real growth by type) and the rates on new loans, for the Mercados page."""
    t = f.t
    cpi = d("cpi_index")
    loans = {k: d(f"loans_{k}") for k in ("total", "business", "consumer", "housing")}
    if loans["total"] is None:
        return None
    growth = {k: real_yoy(v, cpi) for k, v in loans.items()}
    when, total = last(growth["total"])
    _, business = last(growth["business"])
    _, consumer = last(growth["consumer"])
    _, housing = last(growth["housing"])
    rate_when, consumer_rate = last(d("rate_consumer"))
    # The policy rate's monthly average up to the lending rates' month: a month under way would end the line on a
    # partial average (4.6% in December 2026, half at 4.50% and half at 4.75%).
    tpm_monthly = d("tpm").resample("MS").mean() if d("tpm") is not None else None
    if tpm_monthly is not None and rate_when is not None:
        tpm_monthly = tpm_monthly[tpm_monthly.index <= rate_when]
    rates = [(t("Consumo", "Consumer"), d("rate_consumer"), 1),
             (t("Comerciales en pesos", "Commercial, pesos"), d("rate_commercial"), 2),
             (t("Vivienda en UF (real)", "Housing in UF (real)"), d("rate_housing"), 3), ("TPM", tpm_monthly, 4)]
    _, housing_rate = last(d("rate_housing"))
    _, commercial_rate = last(d("rate_commercial"))
    extra = [p for p in (lending_survey_panel(d, f), bank_delinquency_panel(d, f), delinquency_panel(d, f)) if p is not None]
    shown_total = round(total, 1)  # the verb follows the sign of the figure as printed
    moved_es = "crecieron" if shown_total > 0 else "cayeron" if shown_total < 0 else "no cambiaron"
    moved_en = "grew" if shown_total > 0 else "fell" if shown_total < 0 else "were unchanged"
    size = f" {f.pct(abs(total), 1)}" if shown_total else ""
    return Section("credito", t("Crédito bancario", "Bank credit"), t(
        "Colocaciones de los bancos y tasas de los créditos nuevos, según el Banco Central.",
        "Bank loans and the rates on new loans, from the Banco Central."), [
        Panel(t("Cuánto prestan los bancos", "How much banks lend"),
              t(f"En {f.period(when, 'MONTHLY')}, las colocaciones totales {moved_es}{size} en 12 meses, descontada la "
                f"inflación: comerciales {f.pct(business, 1, signed=True)}, consumo {f.pct(consumer, 1, signed=True)} y "
                f"vivienda {f.pct(housing, 1, signed=True)}.",
                f"In {f.period(when, 'MONTHLY')}, total loans {moved_en}{size} over 12 months after inflation: commercial "
                f"{f.pct(business, 1, signed=True)}, consumer {f.pct(consumer, 1, signed=True)} and housing "
                f"{f.pct(housing, 1, signed=True)}."),
              [chart(f, "chart-loans", t("Colocaciones, variación real en 12 meses, %", "Loans, real 12-month change, %"),
                     [(t("Total", "Total"), growth["total"], 1), (t("Comerciales", "Commercial"), growth["business"], 2),
                      (t("Consumo", "Consumer"), growth["consumer"], 3), (t("Vivienda", "Housing"), growth["housing"], 4)],
                     since="2015-01-01", fmt=lambda v: f.pct(v, signed=True),
                  ytitle=f.t("Variación real en 12 meses, %", "Real 12-month change, %"))],
              t("Saldos de colocaciones de los bancos (balances individuales) deflactados por el IPC.",
                "Banks' loan stocks (individual balance sheets) deflated by the CPI.")),
        Panel(t("Tasas de los créditos nuevos", "Rates on new loans"),
              t(f"En {f.period(rate_when, 'MONTHLY')}, la tasa promedio de los créditos de consumo nuevos fue "
                f"{f.pct(consumer_rate)} anual, la de los comerciales en pesos {f.pct(commercial_rate)} y la de vivienda, en "
                f"UF, {f.pct(housing_rate, 2)} real.",
                f"In {f.period(rate_when, 'MONTHLY')}, the average rate on new consumer loans was {f.pct(consumer_rate)} a "
                f"year, on commercial loans in pesos {f.pct(commercial_rate)}, and on housing loans, in UF, "
                f"{f.pct(housing_rate, 2)} real."),
              [chart(f, "chart-loan-rates", t("Tasas de colocación promedio, %", "Average lending rates, %"),
                     [r for r in rates if r[1] is not None], since="2018-01-01", decimals=1,
                  ytitle=f.t("Tasa anual, %", "Annual rate, %"))],
              t("Promedios ponderados de las operaciones del mes, nivel nacional. La tasa de vivienda es real (UF). Las demás, "
                "nominales en pesos.",
                "Weighted averages of the month's operations, nationwide. The housing rate is real (UF). The others are nominal "
                "in pesos.")),
    ] + extra)


SURVEY_GROUPS = [("consumer", "consumo", "consumer loans"), ("mortgage", "vivienda", "mortgages"),
                 ("sme", "pymes", "small and medium firms"), ("large", "grandes empresas", "large firms")]


def lending_survey_panel(d: Data, f: F) -> Panel | None:
    """The Banco Central's bank lending survey: approval standards and demand, net percentages of banks."""
    t = f.t
    standards = {g: d(f"bls_standards_{g}") for g, _, _ in SURVEY_GROUPS}
    demand = {g: d(f"bls_demand_{g}") for g, _, _ in SURVEY_GROUPS}
    if any(s is None for s in standards.values()):
        return None
    when = max(s.index[-1] for s in standards.values())

    def word(value, kind, lang):
        if not _ok(value) or abs(value) < 0.5:
            return "sin cambios" if lang == "es" else "unchanged"
        if kind == "standards":
            return ("más flexibles" if value > 0 else "más restrictivos") if lang == "es" else ("easier" if value > 0 else "tighter")
        return ("más fuerte" if value > 0 else "más débil") if lang == "es" else ("stronger" if value > 0 else "weaker")

    def joined(items, lang):
        conj = " y " if lang == "es" else " and "
        return items[0] if len(items) == 1 else ", ".join(items[:-1]) + conj + items[-1]

    def standards_text(lang):
        """'más restrictivos en consumo (−9) y más flexibles en vivienda (+30) y en grandes empresas (+8)', the
        segments grouped by direction in the survey's order, and the unchanged ones apart."""
        by_word: dict[str, list[str]] = {}
        still = []
        for g, es, en in SURVEY_GROUPS:
            s = standards[g].get(when, float("nan"))
            name = es if lang == "es" else en
            w = word(s, "standards", lang)
            if w in ("sin cambios", "unchanged"):
                still.append(name)
            else:
                by_word.setdefault(w, []).append(f"{'en' if lang == 'es' else 'for'} {name} ({f.num(s, 0, signed=True)})")
        moved_text = joined([f"{w} {joined(names, lang)}" for w, names in by_word.items()], lang) if by_word else ""
        return moved_text, still

    moved_es, still_es = standards_text("es")
    moved_en, still_en = standards_text("en")
    quarter = f.period(when, "QUARTERLY")
    if moved_es:
        std_es = f"En la encuesta del {quarter}, los estándares de aprobación de créditos fueron {moved_es}."
        std_en = f"In the {quarter} survey, approval standards were {moved_en}."
        if still_es:
            std_es += f" En {joined(still_es, 'es')} no cambiaron (0)."
            std_en += f" For {joined(still_en, 'en')} they were unchanged (0)."
    else:
        std_es = f"En la encuesta del {quarter}, los estándares de aprobación de créditos no cambiaron en ningún segmento."
        std_en = f"In the {quarter} survey, approval standards were unchanged in every segment."
    dem = demand.get("consumer")
    d_v = dem.get(when, float("nan")) if dem is not None else float("nan")
    m = demand.get("mortgage")
    m_v = m.get(when, float("nan")) if m is not None else float("nan")
    c_es, c_en = word(d_v, "demand", "es"), word(d_v, "demand", "en")
    h_es, h_en = word(m_v, "demand", "es"), word(m_v, "demand", "en")
    cv, hv = f.num(d_v, 0, signed=True), f.num(m_v, 0, signed=True)
    if c_es == h_es:
        dem_es = f" Los bancos percibieron una demanda {c_es} de créditos de consumo ({cv}) y de vivienda ({hv})."
        dem_en = f" Banks saw {c_en} demand for consumer loans ({cv}) and for mortgages ({hv})."
    else:
        dem_es = (f" Los bancos percibieron una demanda {c_es} de créditos de consumo ({cv}) y {h_es} de créditos de "
                  f"vivienda ({hv}).")
        dem_en = f" Banks saw {c_en} demand for consumer loans ({cv}) and {h_en} demand for mortgages ({hv})."
    return Panel(
        t("Encuesta de crédito bancario", "Bank lending survey"),
        t(std_es + dem_es, std_en + dem_en),
        [chart(f, "chart-lending-standards", t("Estándares de aprobación, % neto de bancos (positivo: más flexibles)",
                                               "Approval standards, net % of banks (positive: easier)"),
               [(t(es.capitalize(), en.capitalize()), standards[g], i + 1) for i, (g, es, en) in enumerate(SURVEY_GROUPS)],
               since="2015-01-01", xfmt="quarter", frequency="QUARTERLY", unit="", decimals=0, rows=12, signed=True,
               refs=[{"name": "", "value": 0}],
               ytitle=f.t("% neto de bancos", "Net % of banks"))],
        t("Encuesta de Crédito Bancario del Banco Central, trimestral: el porcentaje de bancos que reporta estándares más "
          "flexibles menos el que los reporta más restrictivos frente al trimestre anterior (en la demanda, más fuerte menos "
          "más débil).",
          "The Banco Central's quarterly bank lending survey: the share of banks reporting easier standards minus the share "
          "reporting tighter ones than in the previous quarter (for demand, stronger minus weaker)."),
    )


def bank_delinquency(d: Data) -> pd.DataFrame | None:
    """The banking system's loans 90 days or more overdue, % of each portfolio (data/cmf/delinquency.csv, from the CMF's
    monthly workbooks: chilometro.banks)."""
    path = d.root.parent / "cmf" / "delinquency.csv"
    if not path.exists():
        return None
    frame = pd.read_csv(path, parse_dates=["month"]).set_index("month").sort_index()
    return frame if len(frame) else None


def bank_delinquency_panel(d: Data, f: F) -> Panel | None:
    t = f.t
    frame = bank_delinquency(d)
    if frame is None:
        return None
    frame = frame.reindex(pd.date_range(frame.index.min(), frame.index.max(), freq="MS"))
    when = frame["total"].dropna().index[-1]
    row = frame.loc[when]
    year_ago = frame["total"].get(when - pd.DateOffset(months=12), float("nan"))
    reading = t(
        f"En {f.period(when, 'MONTHLY')}, el {f.pct(row['total'], 2)} de las colocaciones de la banca tenía cuotas impagas "
        f"por 90 días o más"
        + (f", frente a {f.pct(year_ago, 2)} un año antes" if _ok(year_ago) else "")
        + f". En consumo, {f.pct(row['consumer'], 2)}. En vivienda, {f.pct(row['housing'], 2)}. En los créditos "
        f"comerciales, {f.pct(row['commercial'], 2)}.",
        f"In {f.period(when, 'MONTHLY')}, {f.pct(row['total'], 2)} of banks' loans were 90 days or more overdue"
        + (f", against {f.pct(year_ago, 2)} a year earlier" if _ok(year_ago) else "")
        + f". Consumer loans: {f.pct(row['consumer'], 2)}. Housing: {f.pct(row['housing'], 2)}. Commercial: "
        f"{f.pct(row['commercial'], 2)}.")
    return Panel(
        t("Morosidad de la banca", "Bank loans overdue"), reading,
        [chart(f, "chart-bank-delinquency", t("Colocaciones con morosidad de 90 días o más, % de cada cartera",
                                              "Loans 90 days or more overdue, % of each portfolio"),
               [(t("Total", "Total"), frame["total"], 1), (t("Consumo", "Consumer"), frame["consumer"], 2),
                (t("Vivienda", "Housing"), frame["housing"], 3), (t("Comerciales", "Commercial"), frame["commercial"], 4)],
               since=f"{frame.index[0].year}-01-01", decimals=2,
               ytitle=f.t("% de las colocaciones", "% of loans"))],
        t("Comisión para el Mercado Financiero, indicador de morosidad de 90 días o más del sistema bancario (balances "
          "individuales, operaciones en Chile): el monto total de los créditos con alguna cuota impaga por 90 días o más, "
          "como porcentaje de cada cartera. El informe mensual de desempeño de la CMF destaca una cifra algo menor, "
          "calculada sobre otra base.",
          "Comisión para el Mercado Financiero, the banking system's 90-day delinquency indicator (individual balance "
          "sheets, operations in Chile): the whole amount of loans with an installment 90 days or more overdue, as a "
          "share of each portfolio. The CMF's monthly performance report headlines a somewhat lower figure, computed on "
          "another basis."),
    )


def delinquency_panel(d: Data, f: F) -> Panel | None:
    """People with debts 90 days or more overdue (CMF, via the BDE), men and women added."""
    t = f.t
    men, women = d("delinquent_debtors_men"), d("delinquent_debtors_women")
    if men is None or women is None:
        return None
    people = (men + women).dropna()
    amount = (d("delinquent_amount_men") + d("delinquent_amount_women")).dropna() if d("delinquent_amount_men") is not None else None
    if len(people) < 13:
        return None
    when, value = people.index[-1], float(people.iloc[-1])
    before = people.get(when - pd.DateOffset(months=12), float("nan"))
    a_now = float(amount.get(when, float("nan"))) if amount is not None else float("nan")
    a_before = float(amount.get(when - pd.DateOffset(months=12), float("nan"))) if amount is not None else float("nan")
    change = (value / before - 1) * 100 if _ok(before) else float("nan")
    a_change = (a_now / a_before - 1) * 100 if _ok(a_before) else float("nan")
    return Panel(
        t("Deudas impagas", "Unpaid debts"),
        t(f"En {f.period(when, 'MONTHLY')}, {f.num(value / 1000, 0)} mil personas tenían créditos impagos por 90 días o más "
          f"({f.pct(change, 1, signed=True)} en 12 meses), por un total de {trillions(f, a_now)} "
          f"({f.pct(a_change, 1, signed=True)} nominal).",
          f"In {f.period(when, 'MONTHLY')}, {f.num(value / 1000, 0)} thousand people had loans 90 days or more overdue "
          f"({f.pct(change, 1, signed=True)} over 12 months), for a total of {trillions(f, a_now)} "
          f"({f.pct(a_change, 1, signed=True)} nominal)."),
        [level_change(
            f,
            chart(f, "chart-delinquent-people", t("Personas con créditos impagos por 90 días o más, miles",
                                                  "People with loans 90 days or more overdue, thousands"),
                  [(t("Personas", "People"), people / 1000, 1)], since="2016-01-01", unit="", decimals=0,
                ytitle=f.t("Miles de personas", "Thousands of people")),
            chart(f, "chart-delinquent-people-change", t("Personas con créditos impagos por 90 días o más, variación en 12 "
                                                         "meses, %", "People with loans 90 days or more overdue, 12-month "
                                                         "change, %"),
                  [(t("Personas", "People"), year_change(people, "MONTHLY"), 1)], since="2016-01-01", signed=True,
                ytitle=f.t("Variación en 12 meses, %", "12-month change, %")))],
        t("Comisión para el Mercado Financiero, en la base de datos del Banco Central. Personas naturales, hombres y mujeres "
          "sumados.",
          "Comisión para el Mercado Financiero, in the Banco Central's database. Individuals, men and women added."),
    )
