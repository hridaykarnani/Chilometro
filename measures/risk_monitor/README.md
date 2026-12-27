# Risk monitor and recession signals

Page: Riesgos. Site code: `chilometro/site/risk.py`.

Each indicator is placed in its own history by its percentile: the share of its months or quarters with a value as risky
as the latest or less, so 100 is the riskiest on record. A high percentile always means more risk: more household and
firm debt, delinquency, uncertainty, financial stress, sovereign spread, external and public debt, and a flatter yield
curve, tighter lending standards, a lower current account or net international investment position. House prices
against wages are rebuilt too: the Banco Central's house price index (IPV), which it estimates from prices in UF, times
the quarter's average UF, over INE's nominal wage index, 2019 = 100. Until December 27, 2026 the site divided the IPV by
nominal wages as it came, a price in UF over a wage in pesos, and the ratio fell with inflation to the lowest percentile
on record (1, against 72 done right). The site also scores the IPSA's fall from its 12-month high, interest on public
debt and the fiscal balance, which need more steps than a single file and are not rebuilt here.

The signals are rules checked against the falls in GDP since 1996 (two quarters in a row): the inverted curve, unemployment
0.5 points above its 12-month low, the real IPSA 20% below its 12-month high, copper 20% cheaper than a year earlier, the
IMCE below 50, the IPEC 10 points below a year earlier and the EMBIG 100 bp wider than a year earlier. `build.py`
rebuilds the readings of five of them. Copper is the monthly average of the LME's cash price: the Banco Central's
(`copper_lme_monthly`), then Cochilco's for the months after its last, the latest to date (since December 27, 2026: the
signal had stopped at November while the tile showed December). The two agree to the fourth decimal where they overlap.

The record (on the site, not rebuilt here) counts only where GDP is known: a turn on counts as a false alarm only when
the GDP series covers the four quarters either side of it, and the share of time on is measured over the same years.
Until December 27, 2026 copper's turns on from 1966 to 1996 and unemployment's from 1987 counted as false alarms (16 and
15, now 3 and 10).

Sources: Banco Central de Chile (BDE), Cochilco (`data/cochilco/copper.csv`), CMF (`data/cmf/delinquency.csv`), JP
Morgan's EMBIG through Peru's central bank (`data/bcrp/embig.csv`).
