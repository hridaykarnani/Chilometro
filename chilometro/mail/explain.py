"""The note under each chart the emails can draw: what is plotted, in a sentence or two, in small type.

Every chart says what it is ("mediana de nueve lecturas" means nothing without a definition), in a short note under the
plot that only says what is in it: the lines or bars, their unit and where they come from. What the figures say goes in
the bullets from the site's reading, never here. No "this chart shows", no lessons in economics ("import prices rise
with the dollar"), no figures that change (fixed parameters such as 3% or 2019 = 100 are fine). ``WHAT`` holds the notes
in Spanish and English, written by hand, one per chart in ``chilometro.mail.weekly``'s lists, the evening close's and
the release emails' (``chilometro.mail.release.KINDS``). tests/test_mail.py fails if a chart has none or one the guard
refuses: no semicolons, no forecast of a decision.

``METHODS`` names the Métodos topic that explains a chart computed by the site (the peso's split, the financial
conditions index...): the note then ends with a link to it.
"""

from __future__ import annotations

from chilometro.site.fmt import SITE, F

WHAT: dict[str, tuple[str, str]] = {
    # ------------------------------------------------------------ monetary policy
    "chart-rules-expected": (
        "La TPM frente a dos reglas: la tasa neutral del Banco Central, más 1,5 veces la distancia entre la inflación "
        "esperada a 11 meses y 3%, más la brecha de actividad multiplicada por 0,5 (regla de Taylor) o por 1.",
        "The TPM against two rules: the Banco Central's neutral rate, plus 1.5 times the gap between 11-month expected "
        "inflation and 3%, plus the activity gap times 0.5 (the Taylor rule) or 1."),
    "chart-peer-policy": (
        "Tasas de política monetaria de Chile, Perú, Colombia y México, con cada cambio en el día en que empezó a regir.",
        "Policy rates in Chile, Peru, Colombia and Mexico, each change on the day it took effect."),
    "chart-policy-path": (
        "La TPM y la trayectoria que esperan los operadores financieros (EOF) y los economistas (EEE) en las encuestas "
        "del Banco Central, junto a la que se deduce de los swaps de tasas.",
        "The TPM and the path expected by traders (EOF) and economists (EEE) in the Banco Central's surveys, beside the "
        "one implied by interest-rate swaps."),
    # ------------------------------------------------------------ prices
    "chart-cpi-contributions": (
        "Lo que aporta cada componente a la inflación de 12 meses, en puntos porcentuales: su peso en la canasta por su "
        "variación. Las barras suman la inflación, que es la línea.",
        "What each component adds to 12-month inflation, in percentage points: its weight in the basket times its "
        "change. The bars add up to inflation, the line."),
    "chart-underlying-median": (
        "La mediana de nueve lecturas de inflación: el IPC, el IPC sin alimentos ni energía (SAE) y el IPC sin volátiles, "
        "cada uno en 3 y 6 meses (desestacionalizados y anualizados) y en 12 meses, corregidos por su diferencia promedio "
        "con el IPC en 2010–2019.",
        "The median of nine inflation readings: the CPI, the CPI without food and energy and the CPI without volatile "
        "items, each over 3 and 6 months (seasonally adjusted and annualized) and 12 months, corrected by their average "
        "gap with the CPI in 2010–2019."),
    "chart-inflation-pace": (
        "La variación de los últimos tres meses del IPC sin volátiles y de sus servicios y bienes, desestacionalizada "
        "por Chilómetro y llevada a tasa anual.",
        "The change over the last three months in the CPI without volatile items and in its services and goods, "
        "seasonally adjusted by Chilómetro and at an annual rate."),
    "chart-sticky-flexible": (
        "Inflación de 12 meses de los precios rígidos (productos que pasan en promedio más de 4,3 meses sin cambiar de "
        "precio) y de los flexibles, clasificados con los microdatos del INE con el método de la Fed de Atlanta.",
        "12-month inflation of sticky prices (products that go more than 4.3 months on average without a price change) "
        "and of flexible ones, classified with INE's microdata by the Atlanta Fed's method."),
    "chart-ppi": (
        "Variación en 12 meses del índice de precios de productor del INE (precios de primera venta, sin impuestos): "
        "total de industrias, industria manufacturera y minería.",
        "12-month change in INE's producer price index (first-sale prices, before taxes): all industries, manufacturing "
        "and mining."),
    "chart-ppi-imports": (
        "Variación en 12 meses. Precios de importación de bienes del Banco Central, llevados a pesos con el dólar "
        "promedio de cada trimestre (trimestrales), e IPP de la industria manufacturera del INE (mensual).",
        "12-month change. The Banco Central's goods import prices, turned into pesos with each quarter's average dollar "
        "(quarterly), and INE's manufacturing PPI (monthly)."),
    "chart-price-setting-page": (
        "Porcentaje de los precios del IPC que cambió, subió o bajó cada mes, comparando el mismo producto en el mismo "
        "local (microdatos del INE).",
        "Share of CPI prices that changed, rose or fell each month, comparing the same product in the same store (INE's "
        "microdata)."),
    "chart-breakevens": (
        "Tasa en pesos menos tasa en UF del mismo plazo, en swaps a 2 años y bonos a 10 años. Incluye primas por plazo y "
        "liquidez.",
        "The peso rate minus the UF rate of the same maturity, in 2-year swaps and 10-year bonds. It includes term and "
        "liquidity premiums."),
    "chart-tradables": (
        "Variación en 12 meses del IPC transable (bienes y servicios que se comercian con el exterior) y del no "
        "transable (los que se producen y consumen en Chile, como la mayoría de los servicios). INE.",
        "12-month change in tradable CPI (goods and services traded abroad) and non-tradable CPI (those produced and "
        "consumed in Chile, like most services). INE."),
    # ------------------------------------------------------------ activity
    "chart-imacec-sectors": (
        "Lo que aporta cada sector a la variación del Imacec en 12 meses, en puntos porcentuales, según el Banco "
        "Central. Las barras suman la variación total, que es la línea.",
        "What each sector adds to the IMACEC's 12-month change, in percentage points, from the Banco Central. The bars "
        "add up to the total change, the line."),
    "chart-gdp-tracker-yoy": (
        "Variación del PIB frente al mismo trimestre de un año antes: la oficial, en barras, y la que dan los meses del "
        "Imacec ya publicados, en puntos, con los que faltan creciendo frente a un año antes lo mismo que el último.",
        "GDP's change from the same quarter a year earlier: the official one, as bars, and the one the IMACEC months "
        "already out give, as dots, the missing months growing against a year earlier as much as the latest one."),
    "chart-imacec-levels": (
        "Imacec no minero, total y minero desestacionalizados por el Banco Central, como índice con 2018 = 100.",
        "Non-mining, total and mining IMACEC, seasonally adjusted by the Banco Central, as an index with 2018 = 100."),
    "chart-gdp-contributions": (
        "Lo que aporta cada componente del gasto a la variación del PIB frente a un año antes, en puntos porcentuales, "
        "según el Banco Central. Exportaciones netas: exportaciones menos importaciones.",
        "What each part of spending adds to GDP's change on a year earlier, in percentage points, from the Banco "
        "Central. Net exports: exports minus imports."),
    "chart-national-income-level": (
        "Ingreso nacional bruto disponible y PIB, reales, en sumas de cuatro trimestres, 2019 = 100. El ingreso agrega "
        "al PIB el efecto de los términos de intercambio y las rentas y transferencias netas con el exterior.",
        "Real gross national disposable income and real GDP, four-quarter sums, 2019 = 100. Income adds to GDP the "
        "effect of the terms of trade and net income and transfers from abroad."),
    "chart-recession-gdp": (
        "PIB real desestacionalizado en las recesiones de 1998–1999, 2008–2009 y 2019–2020 y en la caída actual, en "
        "trimestres desde el máximo de cada una (máximo = 100).",
        "Seasonally adjusted real GDP in the recessions of 1998–1999, 2008–2009 and 2019–2020 and in the current fall, "
        "in quarters from each one's peak (peak = 100)."),
    "chart-gdp-expectations": (
        "Crecimiento del PIB que esperan para cada año los economistas de la Encuesta de Expectativas Económicas del "
        "Banco Central (mediana), según el mes de la encuesta.",
        "GDP growth expected for each year by the economists in the Banco Central's Economic Expectations Survey "
        "(median), by survey month."),
    "chart-ine-production": (
        "Variación en 12 meses de los índices del INE de producción minera y manufacturera y de actividad del comercio.",
        "12-month change in INE's indices of mining and manufacturing output and of commercial activity."),
    "chart-permits-dwellings-change": (
        "Viviendas autorizadas en permisos de edificación de obras nuevas, suma de 12 meses frente a la de un año antes. "
        "INE.",
        "Dwellings authorized in building permits for new works, 12-month sum against a year earlier. INE."),
    "chart-productivity": (
        "PIB por hora trabajada y por persona ocupada, promedio de cuatro trimestres, 2019 = 100. El PIB es del Banco "
        "Central y las horas y los ocupados, de la encuesta de empleo del INE.",
        "GDP per hour worked and per person employed, four-quarter average, 2019 = 100. GDP from the Banco Central, "
        "hours and employment from INE's employment survey."),
    # ------------------------------------------------------------ jobs
    "chart-employment-category": (
        "Cambio en 12 meses del número de ocupados, en miles, y lo que aporta cada categoría: asalariados, cuenta "
        "propia, empleadores, servicio doméstico y familiares no remunerados.",
        "12-month change in the number employed, in thousands, and what each category adds: employees, self-employed, "
        "employers, domestic workers and unpaid family workers."),
    "chart-unemployment-age": (
        "Tasa de desocupación de 15 a 24 años y de 25 a 54 años, sin desestacionalizar. Encuesta Nacional de Empleo del "
        "INE.",
        "Unemployment rate at ages 15 to 24 and 25 to 54, not seasonally adjusted. INE's National Employment Survey."),
    "chart-flows-levels": (
        "Personas que pasaron del empleo al desempleo, y del desempleo al empleo, entre dos trimestres separados por tres "
        "meses, en miles. Chilómetro sigue a las mismas personas en la encuesta de empleo del INE.",
        "People who went from a job to unemployment, and from unemployment to a job, between two quarters three months "
        "apart, in thousands. Chilómetro follows the same people in INE's employment survey."),
    "chart-sector-breadth": (
        "Peso en el empleo de los sectores cuyo empleo creció en 12 meses, y cuántos de los veinte sectores crecieron, "
        "en promedio de tres meses. Encuesta Nacional de Empleo del INE.",
        "Share of employment in sectors whose employment grew over 12 months, and how many of the twenty sectors grew, "
        "as three-month averages. INE's National Employment Survey."),
    "chart-unemployment-rise": (
        "Tasa de desocupación desestacionalizada del INE menos su mínimo de los 12 meses anteriores, en puntos "
        "porcentuales, como en la regla de Sahm de Estados Unidos.",
        "INE's seasonally adjusted unemployment rate minus its low of the previous 12 months, in percentage points, as "
        "in the US Sahm rule."),
    "chart-underutilization": (
        "Desocupación y medidas más amplias del INE, sin desestacionalizar: SU2 suma a quienes trabajan a tiempo parcial "
        "y quieren más horas, SU3 a quienes quieren trabajar pero no buscan o no pueden empezar ya, y SU4 a ambos.",
        "Unemployment and INE's broader measures, not seasonally adjusted: SU2 adds part-timers who want more hours, SU3 "
        "those who want to work but are not looking or cannot start yet, and SU4 both."),
    "chart-ulc": (
        "Costo laboral unitario de tendencia: el alza de los salarios en 12 meses (promedio de los índices IR e ICL del "
        "INE) menos la productividad de tendencia, de cerca de 1,5% al año. La línea de 3% marca el ritmo coherente con "
        "la meta de inflación.",
        "Trend unit labor cost: the 12-month rise in wages (the average of INE's IR and ICL indices) minus trend "
        "productivity, about 1.5% a year. The 3% line marks the pace consistent with the inflation target."),
    "chart-taxable-pay": (
        "Variación en 12 meses de la remuneración imponible mediana y promedio de quienes cotizan en el seguro de "
        "cesantía (Superintendencia de Pensiones) y del índice de remuneraciones del INE.",
        "12-month change in the median and average taxable pay of those contributing to unemployment insurance "
        "(Superintendencia de Pensiones) and in INE's wage index."),
    "chart-tightness": (
        "Avisos laborales en internet por persona desocupada, índice 2019 = 100. Los avisos son del Banco Central y los "
        "desocupados, del INE.",
        "Online job ads per unemployed person, index 2019 = 100. Ads from the Banco Central, unemployed from INE."),
    "chart-jobads-yoy": (
        "Variación en 12 meses del índice de avisos laborales en internet (IALI) del Banco Central.",
        "12-month change in the Banco Central's index of online job ads (IALI)."),
    "chart-beveridge": (
        "Cada punto es un mes: la tasa de desocupación desestacionalizada (eje horizontal) y los avisos laborales por "
        "persona en la fuerza de trabajo, 2019 = 100 (eje vertical), en tres períodos.",
        "Each point is a month: the seasonally adjusted unemployment rate (horizontal axis) and job ads per person in "
        "the labor force, 2019 = 100 (vertical axis), in three periods."),
    "chart-labor-slack": (
        "Cuatro indicadores en desviaciones estándar desde su promedio de octubre de 2018 a septiembre de 2019: la tasa de "
        "ocupación de 25 a 54 años, la desocupación y la subutilización (invertidas) y los avisos por desocupado. Sobre "
        "cero, menos holgura que entonces.",
        "Four gauges in standard deviations from their average of October 2018 to September 2019: the employment rate "
        "at ages 25 to 54, unemployment and underutilization (inverted) and job ads per unemployed person. Above zero, "
        "less slack than then."),
    "chart-dismissals": (
        "Variación en 12 meses de los trabajadores incluidos en cartas de aviso de término de contrato, por todas las "
        "causales y por necesidades de la empresa. Dirección del Trabajo.",
        "12-month change in the workers named in contract-termination notices, for all causes and for the firm's needs. "
        "Dirección del Trabajo."),
    # ------------------------------------------------------------ trade and external
    "chart-exports-sector": (
        "Exportaciones de bienes por sector, suma de 12 meses, en miles de millones de dólares: cobre, otra minería, "
        "industriales y agropecuarias, silvícolas y pesqueras.",
        "Goods exports by sector, 12-month sum, US$ billions: copper, other mining, manufacturing and farming, forestry "
        "and fishing."),
    "chart-lithium-exports": (
        "Exportaciones de litio, suma de 12 meses, en millones de dólares: el total y cada compuesto (carbonato, sulfato "
        "e hidróxido).",
        "Lithium exports, 12-month sum, US$ millions: the total and each compound (carbonate, sulfate and hydroxide)."),
    "chart-capital-flows": (
        "Flujos de la cuenta financiera, suma de 12 meses, en miles de millones de dólares: inversión extranjera directa "
        "en Chile, inversión de cartera de no residentes y compras netas de activos externos de los fondos de pensiones.",
        "Financial account flows, 12-month sum, US$ billions: foreign direct investment in Chile, non-residents' "
        "portfolio investment and pension funds' net purchases of foreign assets."),
    "chart-icce-shares": (
        "Parte de las ventas entre empresas, según sus facturas electrónicas, con pago al contado y con plazo de más de "
        "30 días, en 12 meses. Estadística experimental del Banco Central.",
        "Share of sales between firms, from their electronic invoices, paid on the spot and on terms of more than 30 "
        "days, over 12 months. An experimental Banco Central statistic."),
    "chart-commodities": (
        "Precios del cobre, el litio y el petróleo WTI en dólares, índice con promedio de 2019 = 100.",
        "Prices of copper, lithium and WTI oil in dollars, index with the 2019 average = 100."),
    "chart-niip": (
        "Posición de inversión internacional neta (lo que Chile tiene en el exterior menos lo que debe) y deuda externa "
        "bruta, % del PIB. Banco Central.",
        "Net international investment position (what Chile owns abroad minus what it owes) and gross external debt, % "
        "of GDP. Banco Central."),
    # ------------------------------------------------------------ markets, currencies, credit
    "chart-peso-drivers": (
        "Variación del peso frente al dólar en 52 semanas, repartida entre el dólar en el mundo (índice amplio de la "
        "Reserva Federal), el cobre y otros factores. Estimación de Chilómetro con una regresión de los cambios "
        "semanales de los tres años anteriores.",
        "The peso's change against the dollar over 52 weeks, split among the dollar worldwide (the Federal Reserve's "
        "broad index), copper and other factors. Chilómetro's estimate, from a regression on the weekly changes of the "
        "three years before."),
    "chart-10y-parts": (
        "Tasa del bono en pesos a 10 años, promedio mensual, separada en la tasa real del bono en UF y la compensación "
        "inflacionaria, que es la diferencia entre ambas.",
        "The 10-year peso bond yield, monthly average, split into the real yield of the UF bond and inflation "
        "compensation, the gap between the two."),
    "chart-rer": (
        "Tipo de cambio real del Banco Central, 1986 = 100: el peso frente a una canasta de monedas, ajustado por la "
        "inflación de cada país. Un alza es una depreciación real del peso.",
        "The Banco Central's real exchange rate, 1986 = 100: the peso against a basket of currencies, adjusted for each "
        "country's inflation. A rise is a real depreciation of the peso."),
    "chart-embig": (
        "Spread EMBIG de JP Morgan, en puntos básicos: lo que rinden los bonos en dólares de cada gobierno por sobre los "
        "del Tesoro de Estados Unidos. Chile, Perú, Colombia y México.",
        "JP Morgan's EMBIG spread, in basis points: what each government's dollar bonds yield over US Treasuries. Chile, "
        "Peru, Colombia and Mexico."),
    "chart-tpm-fed": (
        "TPM de Chile y límite superior del rango de la tasa de la Reserva Federal, día a día.",
        "Chile's TPM and the upper bound of the Federal Reserve's target range, day by day."),
    "chart-household-debt": (
        "Deuda de los hogares, % de su ingreso disponible de un año: total, hipotecaria bancaria, consumo bancario y no "
        "bancaria. Banco Central.",
        "Household debt, % of a year's disposable income: total, bank mortgages, bank consumer loans and non-bank debt. "
        "Banco Central."),
    "chart-house-wages": (
        "Índice de precios de vivienda del Banco Central, llevado a pesos, dividido por el índice de remuneraciones del "
        "INE, 2019 = 100: cuántos meses de sueldo cuesta una vivienda, frente a lo que costaba en 2019.",
        "The Banco Central's house price index, in pesos, divided by INE's wage index, 2019 = 100: how many months of "
        "pay a home costs, against what it cost in 2019."),
    "chart-ipv": (
        "Variación en 12 meses del índice de precios de vivienda del Banco Central, casas y departamentos. Se calcula en "
        "UF, así que descuenta la inflación.",
        "12-month change in the Banco Central's house price index, houses and apartments. It is computed in UF, so it "
        "is net of inflation."),
    "chart-bank-delinquency": (
        "Créditos bancarios con 90 días o más de atraso, % de cada cartera: total, consumo, vivienda y comerciales. CMF.",
        "Bank loans 90 days or more overdue, % of each portfolio: total, consumer, housing and commercial. CMF."),
    "chart-lending-standards": (
        "Porcentaje neto de bancos que flexibilizó sus estándares para aprobar créditos frente al trimestre anterior, por "
        "cartera (positivo: más flexibles). Encuesta de Crédito Bancario del Banco Central.",
        "Net share of banks that eased their lending standards on the quarter before, by portfolio (positive: easier). "
        "The Banco Central's Bank Lending Survey."),
    # ------------------------------------------------------------ risks
    "chart-fci": (
        "Índice de condiciones financieras de Chilómetro: doce indicadores de política monetaria, crédito bancario, "
        "mercados locales y condiciones externas, en desviaciones estándar frente a su promedio desde 1997 (positivo: "
        "condiciones más estrechas).",
        "Chilómetro's financial conditions index: twelve indicators of monetary policy, bank credit, local markets and "
        "external conditions, in standard deviations from their average since 1997 (positive: tighter conditions)."),
    "chart-risk-average": (
        "Percentil promedio de los indicadores de riesgo de hogares, empresas, bancos, mercados, sector externo y fisco, "
        "cada uno frente a su propia historia. 100 es lo más riesgoso registrado.",
        "Average percentile of the risk indicators for households, firms, banks, markets, the external sector and the "
        "government, each against its own history. 100 is the riskiest on record."),
    # ------------------------------------------------------------ fiscal
    "chart-fiscal-tax-parts": (
        "Variación real de la recaudación tributaria de 12 meses frente a los 12 anteriores, y lo que aporta cada "
        "impuesto, en puntos porcentuales. Las barras suman la variación, que es la línea.",
        "Real change in tax revenue over 12 months against the 12 before, and what each tax adds, in percentage points. "
        "The bars add up to the change, the line."),
    "chart-fiscal-spending-parts": (
        "Variación real del gasto del Gobierno Central de 12 meses frente a los 12 anteriores, y lo que aporta cada "
        "partida, en puntos porcentuales. Las barras suman la variación, que es la línea.",
        "Real change in central government spending over 12 months against the 12 before, and what each item adds, in "
        "percentage points. The bars add up to the change, the line."),
    "chart-debt-anchor": (
        "Deuda bruta y neta del Gobierno Central, % del PIB, frente al ancla de 45% del decreto de política fiscal. La "
        "neta resta los activos financieros del gobierno.",
        "Central government gross and net debt, % of GDP, against the fiscal policy decree's 45% anchor. Net debt "
        "subtracts the government's financial assets."),
    "chart-structural-balance": (
        "Balance estructural y efectivo del Gobierno Central, % del PIB, con la meta de cada decreto y la proyección de "
        "la Dipres. El estructural es el que habría con el PIB en su tendencia y el cobre y el litio a precios de "
        "referencia.",
        "Central government structural and actual balance, % of GDP, with each decree's target and Dipres's "
        "projection. The structural balance is the one there would be with GDP at trend and copper and lithium at "
        "reference prices."),
}

# The Métodos topic (its id on chilometro.cl/metodos/) that explains a chart the site computes itself.
METHODS: dict[str, str] = {
    "chart-rules-expected": "reglas-politica",
    "chart-cpi-contributions": "aportes",
    "chart-underlying-median": "ritmo",
    "chart-inflation-pace": "ritmo",
    "chart-sticky-flexible": "precios",
    "chart-price-setting-page": "precios",
    "chart-ppi-imports": "comercio-metodo",
    "chart-gdp-tracker-yoy": "seguimiento",
    "chart-flows-levels": "trabajo-metodo",
    "chart-sector-breadth": "trabajo-metodo",
    "chart-unemployment-rise": "trabajo-metodo",
    "chart-ulc": "costos",
    "chart-beveridge": "trabajo-metodo",
    "chart-labor-slack": "trabajo-metodo",
    "chart-house-wages": "trabajo-metodo",
    "chart-peso-drivers": "peso",
    "chart-fci": "condiciones-financieras",
    "chart-risk-average": "medidas",
    "chart-fiscal-tax-parts": "fiscal-metodo",
    "chart-fiscal-spending-parts": "fiscal-metodo",
}


def what(f: F, cid: str) -> str:
    """The chart's note in ``f``'s language, or an empty string."""
    entry = WHAT.get(cid)
    return f.t(*entry) if entry else ""


def methods_url(f: F, cid: str) -> str:
    """The Métodos topic that explains the chart, in the email's language (English ids start with "en-"), or an empty
    string."""
    topic = METHODS.get(cid)
    if not topic:
        return ""
    return SITE + "metodos/" + (f"#{topic}" if f.es else f"?lang=en#en-{topic}")
