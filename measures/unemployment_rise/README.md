# Alza de la desocupación desde su mínimo / Rise in unemployment from its low

For the Empleo page: INE's seasonally adjusted unemployment rate (`unemployment`, F049.DES.TAS.INE.10.M) as INE
publishes it, to one decimal, minus its lowest value in the previous 12 months, in percentage points. The published
figures, as the Sahm rule uses the US Bureau of Labor Statistics': Aug–Oct 2026, 9.9% against a low of 8.3% is a rise
of 1.6 points, though the BDE's unrounded rates (9.858 and 8.344) differ by 1.51.

- In the spirit of Claudia Sahm's rule for the United States, which compares the three-month average of the monthly
  unemployment rate with its low of the previous 12 months and links rises of 0.5 points or more with the start of
  recessions.
- The ENE's rates are moving quarters, already averages of three months, so the published rate is used without a
  further average. The 0.5-point threshold was calibrated on US data; the page says how often Chile's indicator has
  reached it.

`build.py` rebuilds the latest value with plain pandas and the check compares it with the site's value.
