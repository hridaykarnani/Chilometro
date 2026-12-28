"""What each chart the weekly email can draw shows, in plain words, for readers with a first course in economics. ``WHAT`` gives one or two sentences per chart, in Spanish and English,
written by hand and kept beside the lists of charts in ``chilometro.mail.weekly`` (tests/test_mail.py fails if a
chart in those lists has no entry here). They describe the measure and how to read it, never the latest figures,
which come from the site's own reading of the panel, so they stay true as the data change.
"""

from __future__ import annotations

from chilometro.site.fmt import F

WHAT: dict[str, tuple[str, str]] = {
    # ------------------------------------------------------------ monetary policy
    "chart-rules-expected": (
        "Una regla de Taylor dice qué tasa de política piden dos brechas: la de la inflación frente a la meta de 3% y la "
        "de la actividad frente a su tendencia. El gráfico compara la TPM con dos versiones de la regla, que parten de la "
        "tasa neutral que estima el Banco Central. Si la TPM está sobre la regla, la política es más restrictiva de lo "
        "que la regla sugiere.",
        "A Taylor rule says what policy rate two gaps call for: inflation against the 3% target and activity against its "
        "trend. The chart compares the TPM with two versions of the rule, both starting from the neutral rate the Banco "
        "Central estimates. A TPM above the rule means policy is tighter than the rule suggests."),
    "chart-peer-policy": (
        "Las tasas de política de los bancos centrales de Chile, Perú, Colombia y México, cada una con sus cambios en el "
        "día en que se decidieron. Sirve para ver si Chile se mueve con sus vecinos o por su cuenta.",
        "The policy rates of the central banks of Chile, Peru, Colombia and Mexico, each changing on the day it was "
        "decided. It shows whether Chile moves with its neighbors or on its own."),
    "chart-policy-path": (
        "La TPM que esperan los operadores financieros y los economistas en las encuestas del Banco Central para las "
        "próximas reuniones y a uno y dos años, junto a la que se deduce de los precios de los swaps de tasas. "
        "Compararla con la TPM de hoy muestra qué camino espera el mercado.",
        "The TPM that traders and economists expect in the Banco Central's surveys for the coming meetings and one and "
        "two years ahead, beside the path implied by interest-rate swap prices. Set against today's TPM, it shows the "
        "path the market expects."),
    # ------------------------------------------------------------ prices
    "chart-cpi-contributions": (
        "Cuánto aporta cada parte de la canasta a la inflación de 12 meses, en puntos porcentuales: el peso de cada grupo "
        "por su variación. Los aportes suman la inflación total, la línea oscura. Separa la inflación de fondo (bienes y "
        "servicios sin volátiles) de lo que sube y baja con los alimentos y la energía.",
        "How much each part of the basket adds to 12-month inflation, in percentage points: each group's weight times its "
        "change. The parts add up to total inflation, the dark line. It separates underlying inflation (goods and "
        "services without volatile items) from what moves with food and energy."),
    "chart-underlying-median": (
        "La inflación de fondo busca quitarle el ruido al IPC. Chilómetro toma tres medidas (el IPC, el IPC sin alimentos "
        "ni energía y el IPC sin volátiles) en tres plazos (3 y 6 meses, desestacionalizados y anualizados, y 12 meses), "
        "nueve lecturas en total. Corrige cada una por su diferencia promedio con el IPC entre 2010 y 2019 y muestra la "
        "mediana, la lectura del medio, que no depende de una sola medida ni de un solo plazo.",
        "Underlying inflation tries to take the noise out of the CPI. Chilómetro takes three measures (the CPI, the CPI "
        "without food and energy and the CPI without volatile items) over three spans (3 and 6 months, seasonally "
        "adjusted and annualized, and 12 months), nine readings in all. It corrects each one by its average gap with "
        "the CPI from 2010 to 2019 and shows the median, the middle reading, which depends on no single measure or span."),
    "chart-inflation-pace": (
        "La variación de 12 meses tarda en mostrar un cambio de tendencia. Este gráfico mira solo los últimos tres meses: "
        "cuánto subió el IPC sin volátiles en ese lapso, sin el efecto de la estación y llevado a ritmo anual, para "
        "compararlo con la meta de 3%. Separa los servicios de los bienes.",
        "The 12-month change is slow to show a turn. This chart looks only at the last three months: how much the CPI "
        "without volatile items rose in that span, without the seasonal pattern and at an annual pace, to set it against "
        "the 3% target. It splits services from goods."),
    "chart-sticky-flexible": (
        "Los precios rígidos son los de productos que cambian de precio pocas veces (en promedio duran más de 4,3 meses "
        "sin cambiar, como muchos servicios) y los flexibles los que cambian seguido (como frutas, verduras y "
        "combustibles). Chilómetro clasifica cada producto con los microdatos de precios del INE, con el método de la "
        "Reserva Federal de Atlanta. Quien cambia poco sus precios mira más lejos al fijarlos, así que la inflación de "
        "los rígidos dice más sobre la inflación de fondo.",
        "Sticky prices are those of products whose price changes rarely (on average they last more than 4.3 months "
        "unchanged, like many services) and flexible prices those that change often (like fruit, vegetables and fuel). "
        "Chilómetro classifies each product with INE's price microdata, using the Atlanta Fed's method. A firm that "
        "rarely changes its price looks further ahead when it sets one, so sticky-price inflation says more about "
        "underlying inflation."),
    "chart-ppi": (
        "El IPP del INE mide los precios que reciben los productores en su primera venta, sin impuestos: minería, "
        "industria manufacturera y electricidad, gas y agua. Los costos de las empresas llegan antes a estos precios que "
        "al IPC.",
        "INE's PPI measures the prices producers receive on first sale, before taxes: mining, manufacturing and "
        "electricity, gas and water. Firms' costs reach these prices before they reach the CPI."),
    "chart-ppi-imports": (
        "Lo que pagan las empresas por los bienes que importan, medido en pesos (sube con los precios externos y con el "
        "dólar), junto a los precios que cobran las fábricas chilenas (el IPP de la industria manufacturera). Cuando los "
        "costos importados suben, los precios de productor suelen seguirlos. Los precios de importación son trimestrales, "
        "por eso se ven como escalones.",
        "What firms pay for the goods they import, measured in pesos (it rises with world prices and with the dollar), "
        "beside the prices Chilean factories charge (the manufacturing PPI). When imported costs rise, producer prices "
        "tend to follow. Import prices are quarterly, so they show as steps."),
    "chart-price-setting-page": (
        "Con los microdatos de precios del IPC (el precio de cada producto en cada tienda, mes a mes), el porcentaje de "
        "precios que cambió cada mes, cuántos subieron y cuántos bajaron. Cuando la inflación se acelera, cambian más "
        "precios y suben más de los que bajan.",
        "From the CPI's price microdata (the price of each product in each store, month by month), the share of prices "
        "that changed each month, how many rose and how many fell. When inflation picks up, more prices change and more "
        "of them rise than fall."),
    "chart-breakevens": (
        "La inflación que descuentan los mercados: la tasa en pesos menos la tasa en UF del mismo plazo. Si los "
        "inversionistas esperan más inflación, piden más a los instrumentos en pesos y la diferencia sube. Incluye una "
        "prima por riesgo, así que no es una expectativa pura.",
        "The inflation markets price in: the peso rate minus the UF rate of the same maturity. If investors expect more "
        "inflation, they ask more of peso instruments and the gap widens. It includes a risk premium, so it is not a "
        "pure expectation."),
    "chart-tradables": (
        "El IPC dividido en lo transable (lo que se comercia con el exterior, cuyos precios siguen al dólar y a los "
        "precios externos) y lo no transable (como arriendos y servicios, que dependen de la demanda interna y los "
        "salarios). Muestra si la inflación viene de afuera o de adentro.",
        "The CPI split into tradables (what is traded abroad, whose prices follow the dollar and world prices) and "
        "non-tradables (such as rents and services, which depend on domestic demand and wages). It shows whether "
        "inflation comes from abroad or from home."),
    # ------------------------------------------------------------ activity
    "chart-imacec-sectors": (
        "Cuánto aporta cada sector a la variación del Imacec en 12 meses, en puntos porcentuales: la minería, la "
        "industria, el comercio, los servicios y el resto. Los aportes suman la variación total, la línea oscura, así que "
        "se ve qué sectores empujan y cuáles frenan.",
        "How much each sector adds to the IMACEC's 12-month change, in percentage points: mining, manufacturing, "
        "commerce, services and the rest. The parts add up to the total, the dark line, so it shows which sectors push "
        "and which hold back."),
    "chart-gdp-tracker": (
        "Una estimación del PIB del trimestre en curso con los meses del Imacec ya publicados, completando los que "
        "faltan con el último dato: la variación del trimestre a ritmo anual, desestacionalizada. Las barras son el PIB "
        "oficial de cada trimestre, para ver cuánto se acercó el cálculo.",
        "An estimate of the current quarter's GDP from the IMACEC months already out, filling the missing ones with the "
        "latest: the quarter's change at an annual pace, seasonally adjusted. The bars are each quarter's official GDP, "
        "to see how close the estimate came."),
    "chart-gdp-contributions": (
        "Cuánto aporta cada componente del gasto (el consumo de los hogares y del gobierno, la inversión, las "
        "existencias y las exportaciones netas) al crecimiento del PIB en 12 meses, según el Banco Central. Los aportes "
        "suman el crecimiento total.",
        "How much each part of spending (household and government consumption, investment, inventories and net "
        "exports) adds to GDP's 12-month growth, as the Banco Central reports it. The parts add up to total growth."),
    "chart-national-income-level": (
        "El PIB mide cuánto produce Chile. El ingreso nacional mide cuánto puede comprar con eso: suma lo que gana cuando "
        "sus exportaciones se encarecen frente a sus importaciones (los términos de intercambio) y resta las utilidades e "
        "intereses que se pagan afuera. Por eso las dos líneas van juntas mientras esos precios están quietos y se "
        "separan cuando sube el cobre, como desde 2021: la misma producción alcanza para comprar más.",
        "GDP measures how much Chile produces. National income measures how much that can buy: it adds the gain when "
        "exports get dearer against imports (the terms of trade) and takes out the profits and interest paid abroad. So "
        "the two lines move together while those prices are still and part when copper rises, as since 2021: the same "
        "output buys more."),
    "chart-recession-gdp": (
        "La caída actual del PIB junto a las recesiones anteriores, contadas desde el trimestre en que el PIB tocó su "
        "máximo: cuánto cayó cada una y cuánto tardó en recuperarse. Una recesión es aquí dos o más trimestres seguidos "
        "de caída del PIB desestacionalizado.",
        "The current fall in GDP beside past recessions, counted from the quarter GDP peaked: how far each fell and how "
        "long it took to recover. A recession here is two or more quarters in a row of falling seasonally adjusted GDP."),
    "chart-gdp-expectations": (
        "Cuánto esperan que crezca el PIB los economistas de la Encuesta de Expectativas Económicas del Banco Central, "
        "para cada año, según la fecha de cada encuesta. Muestra cómo cambian las expectativas a medida que llegan los "
        "datos.",
        "How much the economists in the Banco Central's Economic Expectations Survey expect GDP to grow, for each year, "
        "by survey date. It shows how expectations shift as data come in."),
    "chart-ine-production": (
        "Los índices del INE de producción minera, manufacturera y de electricidad, gas y agua, y el de actividad del "
        "comercio, en 12 meses. Salen unos días antes del Imacec del mismo mes, así que adelantan una parte de él.",
        "INE's indices of mining, manufacturing and utilities output and of commercial activity, over 12 months. They "
        "come out a few days before the IMACEC for the same month, so they give part of it early."),
    "chart-permits-dwellings-change": (
        "Las viviendas autorizadas en los permisos de edificación del INE: la suma de 12 meses frente a la de un año "
        "antes. El permiso llega antes que la obra, así que muestra hacia dónde va la construcción de viviendas.",
        "The dwellings authorized in INE's building permits: the 12-month sum against a year earlier. The permit comes "
        "before the work, so it shows where home building is heading."),
    "chart-productivity": (
        "El PIB por hora trabajada, la medida más directa de la productividad del trabajo: cuánto se produce en "
        "promedio en una hora. Sube con mejor tecnología, más capital por trabajador o trabajadores más calificados. El "
        "salto de 2020 y 2021 vino sobre todo de que se perdieron empleos de baja productividad, no de un avance.",
        "GDP per hour worked, the most direct measure of labor productivity: how much is produced on average in an "
        "hour. It rises with better technology, more capital per worker or more skilled workers. The jump of 2020 and "
        "2021 came mostly from the loss of low-productivity jobs, not from progress."),
    # ------------------------------------------------------------ jobs
    "chart-employment-category": (
        "El cambio en 12 meses del número de ocupados y cuánto aporta cada categoría: asalariados, trabajadores por "
        "cuenta propia y el resto (empleadores, servicio doméstico y familiares no remunerados). Muestra si el empleo "
        "que se crea o se pierde es asalariado o por cuenta propia.",
        "The 12-month change in the number of people employed and how much each category adds: employees, the "
        "self-employed and the rest (employers, domestic workers and unpaid family workers). It shows whether the jobs "
        "gained or lost are salaried or self-employed."),
    "chart-unemployment-age": (
        "La tasa de desocupación por tramo de edad. Los jóvenes tienen tasas mucho más altas y suelen ser los primeros "
        "en perder el empleo cuando la economía se enfría, así que sus tasas se mueven antes y más.",
        "The unemployment rate by age group. The young have much higher rates and tend to be the first to lose their "
        "jobs when the economy cools, so their rates move earlier and further."),
    "chart-flows-levels": (
        "La encuesta de empleo del INE entrevista a las mismas personas varios trimestres seguidos, así que se puede "
        "ver quién cambió de situación. El gráfico cuenta, en miles, a quienes pasaron del empleo al desempleo en tres "
        "meses y a quienes pasaron del desempleo al empleo. Cuando la primera línea supera a la segunda, ese intercambio "
        "hace subir la desocupación.",
        "INE's employment survey interviews the same people for several quarters in a row, so one can see who changed "
        "status. The chart counts, in thousands, those who went from a job to unemployment in three months and those "
        "who went from unemployment to a job. When the first line is above the second, that exchange pushes "
        "unemployment up."),
    "chart-sector-breadth": (
        "Qué tan repartido está el crecimiento del empleo: la parte del empleo que está en sectores donde el empleo "
        "creció en 12 meses, en promedio de tres meses. Bajo 50%, la mayoría trabaja en sectores que se achican.",
        "How widely job growth is spread: the share of employment in sectors where employment grew over 12 months, as a "
        "three-month average. Below 50%, most people work in shrinking sectors."),
    "chart-unemployment-rise": (
        "Cuánto ha subido la tasa de desocupación desestacionalizada desde su mínimo de los 12 meses anteriores, como en "
        "la regla de Sahm de Estados Unidos: en el pasado, alzas de medio punto o más acompañaron a las recesiones.",
        "How far the seasonally adjusted unemployment rate has risen from its low of the previous 12 months, as in the "
        "US Sahm rule: in the past, rises of half a point or more came with recessions."),
    "chart-underutilization": (
        "La tasa de desocupación deja fuera a quienes trabajan menos horas de las que quieren y a quienes quieren "
        "trabajar pero no buscan. Las medidas SU2 a SU4 del INE los van sumando, y SU4 es la subutilización total de la "
        "fuerza de trabajo.",
        "The unemployment rate leaves out those who work fewer hours than they want and those who want to work but are "
        "not looking. INE's SU2 to SU4 add them in turn, and SU4 is total labor underutilization."),
    "chart-ulc": (
        "El costo laboral unitario es lo que cuesta en salarios producir una unidad: sube cuando los salarios crecen más "
        "que la productividad. Aquí es el alza de los salarios en 12 meses (el promedio de los dos índices del INE) menos "
        "la productividad de tendencia, cerca de 1,5% al año. Cerca de 3%, los costos laborales calzan con la meta de "
        "inflación.",
        "Unit labor cost is what it costs in wages to produce one unit: it rises when wages grow faster than "
        "productivity. Here it is the 12-month rise in wages (the average of INE's two indices) less trend productivity, "
        "about 1.5% a year. Near 3%, labor costs fit the inflation target."),
    "chart-taxable-pay": (
        "La remuneración imponible mediana y promedio de los cotizantes del seguro de cesantía, de la Superintendencia de "
        "Pensiones, frente al índice de remuneraciones del INE. La mediana es el sueldo del trabajador del medio, que el "
        "promedio no refleja cuando suben los sueldos más altos.",
        "The median and average taxable pay of those contributing to unemployment insurance, from the Superintendencia "
        "de Pensiones, against INE's wage index. The median is the middle worker's pay, which the average misses when "
        "top pay rises."),
    "chart-tightness": (
        "Cuántos avisos de trabajo en internet hay por cada persona desocupada, como índice. Cuando sube, a las empresas "
        "les cuesta más encontrar trabajadores y a los desocupados menos encontrar empleo.",
        "How many online job ads there are per unemployed person, as an index. When it rises, firms find it harder to "
        "hire and the unemployed find it easier to get a job."),
    "chart-jobads-yoy": (
        "El índice de avisos laborales en internet del Banco Central, en 12 meses. Las empresas publican avisos antes "
        "de contratar, así que es una medida temprana de la demanda de trabajo.",
        "The Banco Central's index of online job ads, over 12 months. Firms post ads before they hire, so it is an early "
        "gauge of labor demand."),
    "chart-beveridge": (
        "Cada punto es un mes: los avisos de trabajo por persona en la fuerza de trabajo, en el eje vertical, frente a "
        "la tasa de desocupación. Normalmente, con más avisos hay menos desempleo. Si la curva se corre hacia afuera, "
        "hace falta más desempleo para el mismo número de avisos: el calce entre trabajadores y empleos empeoró.",
        "Each point is a month: job ads per person in the labor force, on the vertical axis, against the unemployment "
        "rate. Normally, more ads come with less unemployment. If the curve shifts out, the same number of ads comes with "
        "more unemployment: matching workers to jobs got worse."),
    "chart-labor-slack": (
        "Cuatro medidas de holgura del mercado laboral en una escala: la tasa de ocupación de 25 a 54 años, la "
        "desocupación, la subutilización total y los avisos por desocupado, cada una en desviaciones estándar frente a "
        "su promedio de los 12 meses a septiembre de 2019, con la desocupación y la subutilización invertidas. Bajo "
        "cero, el mercado laboral está más holgado que antes de la pandemia.",
        "Four gauges of labor market slack on one scale: the employment rate of people aged 25 to 54, unemployment, "
        "total underutilization and job ads per unemployed person, each in standard deviations from its average of the "
        "12 months to September 2019, with unemployment and underutilization turned upside down. Below zero, the labor "
        "market is slacker than before the pandemic."),
    "chart-dismissals": (
        "Las cartas de aviso de término de contrato que las empresas envían a la Dirección del Trabajo, en especial las "
        "por necesidades de la empresa, que son despidos por razones económicas. Es una de las señales más tempranas de "
        "despidos.",
        "The contract-termination notices firms file with the Dirección del Trabajo, above all those for the firm's "
        "needs, which are layoffs for economic reasons. It is one of the earliest signs of layoffs."),
    # ------------------------------------------------------------ trade and external
    "chart-exports-sector": (
        "Las exportaciones de bienes separadas en cobre, otra minería (como el litio), agro y pesca, e industria, con lo "
        "que aporta cada una al cambio del total. Muestra cuánto depende Chile del cobre y qué sectores empujan.",
        "Goods exports split into copper, other mining (such as lithium), farming and fishing, and manufacturing, with "
        "what each adds to the change in the total. It shows how much Chile depends on copper and which sectors push."),
    "chart-lithium-exports": (
        "Las exportaciones de litio en 12 meses, por compuesto: carbonato, hidróxido y sulfato. El Banco Central cuenta "
        "el carbonato en la minería y los otros dos en la industria, así que la suma es lo que la prensa llama litio.",
        "Lithium exports over 12 months, by compound: carbonate, hydroxide and sulfate. The Banco Central counts "
        "carbonate in mining and the other two in manufacturing, so the sum is what the press calls lithium."),
    "chart-capital-flows": (
        "Los flujos de capital de 12 meses de la balanza de pagos: la inversión extranjera directa y de cartera que entra "
        "a Chile y lo que invierten afuera los chilenos, como los fondos de pensiones.",
        "The balance of payments' capital flows over 12 months: foreign direct and portfolio investment coming into "
        "Chile and what Chileans, such as pension funds, invest abroad."),
    "chart-icce-shares": (
        "Con las facturas electrónicas, el Banco Central mide qué parte de las ventas entre empresas se paga al contado "
        "y qué parte a más de 30 días, en 12 meses. Es una estadística experimental del crédito que las empresas se dan "
        "entre ellas.",
        "From electronic invoices, the Banco Central measures what share of sales between firms is paid on the spot and "
        "what share at more than 30 days, over 12 months. It is an experimental statistic of the credit firms give each "
        "other."),
    "chart-commodities": (
        "Los precios del cobre, el litio y el petróleo como índice (promedio de 2019 = 100). El cobre y el litio son lo "
        "que Chile más vende y el petróleo lo que más compra, así que juntos dicen mucho de sus términos de intercambio.",
        "The prices of copper, lithium and oil as an index (2019 average = 100). Copper and lithium are what Chile sells "
        "most and oil what it buys most, so together they say a lot about its terms of trade."),
    "chart-niip": (
        "Lo que Chile tiene en el exterior menos lo que debe al exterior, como porcentaje del PIB, junto a la deuda "
        "externa bruta. Una posición negativa significa que el resto del mundo tiene más activos en Chile que Chile "
        "afuera.",
        "What Chile owns abroad less what it owes abroad, as a share of GDP, beside gross external debt. A negative "
        "position means the rest of the world holds more assets in Chile than Chile holds abroad."),
    # ------------------------------------------------------------ markets, currencies, credit
    "chart-peso-drivers": (
        "Cuánto del cambio del peso en el último año viene del dólar en el mundo y cuánto del cobre, según una "
        "regresión semanal de los tres años anteriores. Lo que queda es lo propio de Chile, o lo que el modelo no capta.",
        "How much of the peso's change over the last year comes from the dollar worldwide and how much from copper, "
        "from a weekly regression over the three years before. What is left is Chile's own, or what the model misses."),
    "chart-10y-parts": (
        "La tasa de los bonos en pesos a 10 años separada en dos partes: la tasa real (la de los bonos en UF, que pagan "
        "por sobre la inflación) y la compensación inflacionaria (la diferencia, que refleja la inflación que espera el "
        "mercado y una prima por riesgo). Muestra si las tasas largas se mueven por la inflación o por la tasa real.",
        "The 10-year peso bond yield split in two: the real rate (that of UF bonds, which pay above inflation) and "
        "inflation compensation (the gap, which reflects the inflation the market expects and a risk premium). It shows "
        "whether long rates move on inflation or on the real rate."),
    "chart-rer": (
        "El tipo de cambio real compara los precios de Chile con los de sus socios comerciales en una misma moneda "
        "(1986 = 100). Si sube, los bienes chilenos se abaratan frente a los extranjeros: el peso se depreció en "
        "términos reales.",
        "The real exchange rate compares Chile's prices with its trading partners' in one currency (1986 = 100). When it "
        "rises, Chilean goods get cheaper against foreign ones: the peso has depreciated in real terms."),
    "chart-embig": (
        "Cuánto más que Estados Unidos paga Chile por endeudarse en dólares (el spread EMBIG de JP Morgan), junto a sus "
        "vecinos. Un spread más alto indica que los inversionistas ven más riesgo.",
        "How much more than the United States Chile pays to borrow in dollars (JP Morgan's EMBIG spread), beside its "
        "neighbors. A wider spread means investors see more risk."),
    "chart-tpm-fed": (
        "La TPM de Chile junto a la tasa de la Reserva Federal (el techo de su rango). La diferencia entre ambas pesa en "
        "el peso: si la tasa de Estados Unidos sube frente a la chilena, invertir en dólares se vuelve más atractivo.",
        "Chile's TPM beside the Federal Reserve's rate (the top of its range). The gap between them weighs on the peso: "
        "when the US rate rises against Chile's, investing in dollars becomes more attractive."),
    "chart-household-debt": (
        "La deuda de los hogares como porcentaje de su ingreso disponible de un año, según el Banco Central: cuánto "
        "deben las familias frente a lo que reciben. La mayor parte es hipotecaria.",
        "Household debt as a share of a year's disposable income, from the Banco Central: what families owe against what "
        "they receive. Most of it is mortgage debt."),
    "chart-house-wages": (
        "Un índice de cuántos meses de sueldo cuesta una vivienda (2019 = 100): el índice de precios de vivienda del "
        "Banco Central, llevado a pesos, dividido por el índice de remuneraciones del INE. Si sube, comprar exige más "
        "meses de sueldo que antes. Es un índice, no el número de meses.",
        "An index of how many months of pay a home costs (2019 = 100): the Banco Central's house price index, in pesos, "
        "divided by INE's wage index. When it rises, buying takes more months of pay than before. It is an index, not "
        "the number of months."),
    "chart-ipv": (
        "El índice de precios de vivienda del Banco Central, en 12 meses, para casas y departamentos. Se calcula en UF, "
        "así que su variación ya descuenta la inflación.",
        "The Banco Central's house price index, over 12 months, for houses and apartments. It is computed in UF, so its "
        "change is already net of inflation."),
    "chart-bank-delinquency": (
        "El porcentaje de los créditos bancarios con 90 días o más de atraso, según la CMF: el total y los de consumo, "
        "vivienda y empresas. Sube cuando a hogares y empresas les cuesta pagar.",
        "The share of bank loans 90 days or more overdue, from the CMF: the total and consumer, housing and business "
        "loans. It rises when households and firms struggle to pay."),
    "chart-lending-standards": (
        "La encuesta del Banco Central a los bancos: el porcentaje neto de bancos que hizo más flexibles (positivo) o "
        "más estrictas (negativo) sus condiciones para prestar, para consumo, vivienda, grandes empresas y pymes. Las "
        "condiciones suelen cambiar antes que el crédito.",
        "The Banco Central's survey of banks: the net share of banks that eased (positive) or tightened (negative) their "
        "lending terms, for consumer, housing, large-firm and small-firm loans. Terms tend to change before credit does."),
    # ------------------------------------------------------------ risks
    "chart-fci": (
        "El índice de condiciones financieras resume en un número qué tan fácil o difícil es financiarse en Chile, frente "
        "a su promedio desde 1997 (sobre cero, más estrechas). Junta doce indicadores de política monetaria, crédito "
        "bancario, mercados locales y condiciones externas, con el mismo peso para cada canal.",
        "The financial conditions index sums up in one number how easy or hard it is to get financing in Chile, against "
        "its average since 1997 (above zero, tighter). It brings together twelve indicators of monetary policy, bank "
        "credit, local markets and external conditions, with the same weight for each channel."),
    "chart-risk-average": (
        "El monitor de riesgos ubica 18 indicadores (de hogares, empresas, bancos, mercados, sector externo y fisco) en "
        "su propia historia, como percentil: 100 es el nivel más riesgoso registrado. La línea es el promedio, así que "
        "muestra si los riesgos en conjunto están altos o bajos frente al pasado.",
        "The risk monitor places 18 indicators (households, firms, banks, markets, the external sector and the "
        "government) in their own history, as a percentile: 100 is the riskiest level on record. The line is the "
        "average, so it shows whether risks overall are high or low against the past."),
    # ------------------------------------------------------------ fiscal
    "chart-fiscal-tax-parts": (
        "La variación real de la recaudación tributaria en 12 meses y cuánto aporta cada impuesto (renta, IVA, "
        "específicos y el resto), en puntos porcentuales. Los aportes suman el total.",
        "The real change in tax revenue over 12 months and how much each tax adds (income, VAT, specific taxes and the "
        "rest), in percentage points. The parts add up to the total."),
    "chart-fiscal-spending-parts": (
        "La variación real del gasto del Gobierno Central en 12 meses y cuánto aporta cada partida (personal, pensiones, "
        "subsidios, inversión y el resto), en puntos porcentuales. Los aportes suman el total.",
        "The real change in central government spending over 12 months and how much each item adds (staff, pensions, "
        "subsidies, investment and the rest), in percentage points. The parts add up to the total."),
    "chart-debt-anchor": (
        "La deuda bruta y la neta del Gobierno Central como porcentaje del PIB, frente al ancla de 45% que fija el decreto "
        "de política fiscal como nivel prudente. La neta resta los activos financieros del gobierno.",
        "Central government gross and net debt as a share of GDP, against the 45% anchor the fiscal policy decree sets as "
        "a prudent level. Net debt takes out the government's financial assets."),
    "chart-structural-balance": (
        "El balance estructural es el déficit o superávit del gobierno sin el efecto del ciclo: corrige los ingresos "
        "por el precio del cobre y el PIB de tendencia. Es lo que fija la regla fiscal, y el gráfico lo compara con las "
        "metas de cada decreto.",
        "The structural balance is the government's deficit or surplus without the effect of the cycle: it corrects "
        "revenue for the copper price and trend GDP. It is what the fiscal rule targets, and the chart sets it against "
        "each decree's goals."),
}


def what(f: F, cid: str) -> str:
    """The chart's plain-words description in ``f``'s language, or an empty string."""
    entry = WHAT.get(cid)
    return f.t(*entry) if entry else ""
