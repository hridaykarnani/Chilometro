"""Mercados, Cobre y tipo de cambio: copper's price, the observed dollar and the real exchange rate (TCR) on one chart,
monthly averages since 1990, as an index (each series' 2019 average = 100, as the commodity index on Comercio) and as
12-month changes, with a picker that takes a series off the chart or puts it back (key ``KEY``).

Copper is ``risk.copper_by_month``: the Banco Central's monthly average of the LME's cash price, which reaches back to
1960, then Cochilco's daily prices averaged by month. The observed dollar is averaged by month as the Banco Central
dates it, by the banking day each value applies, which gives the monthly averages the SII publishes ($982,28 in
October and $999,24 in November 2026). The TCR is the Banco Central's monthly index (1986 = 100). When the dollar's or
copper's latest month is not over, its average is to date: the chart draws that month dotted and the tables mark it
"parcial", as the financial conditions index does.

Each series keeps its color whatever the reader removes or adds (``Picker.slots``): the dollar lapis, copper copper and
the TCR teal.
"""

from __future__ import annotations

import pandas as pd

from chilometro.site.charts import Chart, Picker, chart, level_change, pick, year_change
from chilometro.site.data import Data
from chilometro.site.fci import ordinal
from chilometro.site.fmt import F, _ok
from chilometro.site.risk import by_month, copper_by_month, month_to_date
from chilometro.site.trade import BASE_YEAR, rebased

KEY = "cobre-dolar"  # the picker's key: the choice is kept in the browser under it
START = "1990-01-01"  # the chart's first month
SERIES = (  # code, Spanish name, English name, color slot
    ("usd", "Dólar observado", "Observed dollar", 1),
    ("copper", "Cobre", "Copper", 2),
    ("rer", "Tipo de cambio real", "Real exchange rate", 3),
)
STRONG = 0.5  # a correlation at least this large gets words for its direction in the reading


def monthly(d: Data) -> dict[str, pd.Series | None]:
    """Each series' monthly averages, dated by the first day of the month, over its whole history."""
    return {"usd": by_month(d("usd_observed")), "copper": copper_by_month(d), "rer": by_month(d("rer"))}


def partial_month(d: Data) -> pd.Timestamp | None:
    """The first day of the latest month when the dollar's or copper's average for it is to date, else None."""
    months = []
    for daily, series in ((d("usd_observed"), monthly(d)["usd"]), (d.copper(), monthly(d)["copper"])):
        through = month_to_date(daily)
        if through is not None and series is not None and series.index[-1] == through.to_period("M").to_timestamp():
            months.append(series.index[-1])
    return max(months) if months else None


def from_start(s: pd.Series | None) -> pd.Series | None:
    return None if s is None else s[s.index >= pd.Timestamp(START)]


def changes(series: dict[str, pd.Series | None]) -> dict[str, pd.Series | None]:
    return {code: year_change(s, "MONTHLY") for code, s in series.items()}


def correlation(a: pd.Series | None, b: pd.Series | None, since: str = START,
                partial: pd.Timestamp | None = None) -> float:
    """The correlation of two monthly series over the months both have from ``since``, a month to date left out."""
    if a is None or b is None:
        return float("nan")
    both = pd.concat([a, b], axis=1, join="inner").dropna()
    both = both[both.index >= pd.Timestamp(since)]
    if partial is not None:
        both = both[both.index < partial]
    return float(both.iloc[:, 0].corr(both.iloc[:, 1])) if len(both) > 24 else float("nan")


def direction(f: F, value: float) -> int:
    """The sign of a percentage change as printed to one decimal: 0 when it prints as 0,0%."""
    if not _ok(value) or f.num(abs(value), 1).strip("0.,") == "":
        return 0
    return 1 if value > 0 else -1


def reading(d: Data, f: F) -> str:
    """The last month all three series share, with each one's level and 12-month change, the latest month to date of the
    dollar and copper when there is one, and how the 12-month changes of copper and of the exchange rates move together
    since 1990."""
    t = f.t
    series = monthly(d)
    present = {code: s.dropna() for code, s in series.items() if s is not None and not s.dropna().empty}
    if len(present) < 3:
        return ""
    moves = changes(series)
    common = min(s.index[-1] for s in present.values())
    level = {code: float(s.get(common, float("nan"))) for code, s in present.items()}
    change = {code: float(moves[code].get(common, float("nan"))) if moves[code] is not None else float("nan")
              for code in present}
    up_es, up_en = ("subió", "bajó", "no varió"), ("rose", "fell", "was unchanged")
    when = f.period(common, "MONTHLY")
    es = (f"En {when}, el cobre promedió US${f.num(level['copper'], 2)} la libra, el dólar observado "
          f"${f.num(level['usd'], 2)} y el índice de tipo de cambio real {f.num(level['rer'], 1)}. ")
    en = (f"In {when}, copper averaged US${f.num(level['copper'], 2)} a pound, the observed dollar "
          f"{f.num(level['usd'], 2)} pesos and the real exchange rate index {f.num(level['rer'], 1)}. ")
    signs = {direction(f, change[code]) for code in ("copper", "usd", "rer")}
    if len(signs) == 1 and signs != {0}:
        verb_es, verb_en = ("subieron", "rose") if signs == {1} else ("bajaron", "fell")
        es += (f"Frente a un año antes, {verb_es} el cobre ({f.pct(abs(change['copper']))}), el dólar "
               f"({f.pct(abs(change['usd']))}) y el tipo de cambio real ({f.pct(abs(change['rer']))}).")
        en += (f"From a year earlier, copper {verb_en} {f.pct(abs(change['copper']))}, the dollar "
               f"{f.pct(abs(change['usd']))} and the real exchange rate {f.pct(abs(change['rer']))}.")
    else:
        es += (f"Frente a un año antes, el cobre {f.moved(change['copper'], up_es, up_en)}, el dólar "
               f"{f.moved(change['usd'], up_es, up_en)} y el tipo de cambio real {f.moved(change['rer'], up_es, up_en)}.")
        en += (f"From a year earlier, copper {f.moved(change['copper'], up_es, up_en)}, the dollar "
               f"{f.moved(change['usd'], up_es, up_en)} and the real exchange rate {f.moved(change['rer'], up_es, up_en)}.")
    later: dict[pd.Timestamp, list] = {}
    for code, daily, name_es, name_en, money_es, money_en, unit_es, unit_en in (
            ("copper", d.copper(), "el cobre", "copper", "US${}", "US${}", " la libra", " a pound"),
            ("usd", d("usd_observed"), "el dólar", "the dollar", "${}", "{}", "", " pesos")):
        s = present[code]
        if s.index[-1] <= common:
            continue
        latest, through = s.index[-1], month_to_date(daily)
        move = moves[code].get(latest, float("nan")) if moves[code] is not None else float("nan")
        later.setdefault(latest, []).append((name_es, name_en, money_es.format(f.num(float(s.iloc[-1]), 2)) + unit_es,
                                             money_en.format(f.num(float(s.iloc[-1]), 2)) + unit_en, through, move))
    for latest, items in later.items():
        parts_es, parts_en = [], []
        for n, (name_es, name_en, value_es, value_en, through, move) in enumerate(items):
            to_es = f" hasta el {through.day}" if through is not None else ""
            to_en = f" to the {ordinal(through.day)}" if through is not None else ""
            change_es = f" ({f.pct(move, 1, True)}{' en 12 meses' if n == 0 else ''})" if _ok(move) else ""
            change_en = f" ({f.pct(move, 1, True)}{' over 12 months' if n == 0 else ''})" if _ok(move) else ""
            if n == 0:
                parts_es.append(f"{name_es} promedia {value_es}{to_es}{change_es}")
                parts_en.append(f"{name_en} averages {value_en}{to_en}{change_en}")
            else:
                parts_es.append(f"{name_es}, {value_es}{to_es}{change_es}")
                parts_en.append(f"{name_en} {value_en}{to_en}{change_en}")
        es += f" En {f.period(latest, 'MONTHLY')}, " + " y ".join(parts_es) + "."
        en += f" In {f.period(latest, 'MONTHLY')}, " + " and ".join(parts_en) + "."
    partial = partial_month(d)
    with_usd = correlation(moves["copper"], moves["usd"], partial=partial)
    with_rer = correlation(moves["copper"], moves["rer"], partial=partial)
    if _ok(with_usd) and _ok(with_rer):
        lean_es = lean_en = ""
        if abs(with_usd) >= STRONG:
            lean_es = (" el cobre y el dólar tienden a moverse en sentidos opuestos:" if with_usd < 0
                       else " el cobre y el dólar tienden a moverse en el mismo sentido:")
            lean_en = (" copper and the dollar tend to move in opposite directions:" if with_usd < 0
                       else " copper and the dollar tend to move together:")
        es += (f" Desde 1990,{lean_es} la correlación entre sus variaciones en 12 meses es {f.num(with_usd, 2)}, y la del "
               f"cobre con el tipo de cambio real, {f.num(with_rer, 2)}.")
        en += (f" Since 1990,{lean_en} the correlation of their 12-month changes is {f.num(with_usd, 2)}, and copper's with "
               f"the real exchange rate {f.num(with_rer, 2)}.")
    return t(es, en)


def picker(f: F, target: str) -> Picker:
    t = f.t
    names = [(code, t(es, en)) for code, es, en, _ in SERIES]
    return Picker(KEY, t("Series", "Series"), t("Quite una para comparar las otras dos", "Remove one to compare the other two"),
                  t("Agregar una serie", "Add a series"), t("Las tres están en el gráfico", "All three are on the chart"),
                  t("Quitar", "Remove"), [(t("Series", "Series"), names)],
                  [(code, t(es, en), slot) for code, es, en, slot in SERIES], target, max=len(SERIES),
                  slots={code: slot for code, _, _, slot in SERIES})


def mark_partial(c: Chart, f: F, partial: pd.Timestamp | None) -> Chart:
    """Draw a month to date dotted and name it in the tables, as the financial conditions index does."""
    if partial is None:
        return c
    word = f.t("parcial", "partial")
    c.spec["dashFrom"] = partial.strftime("%Y-%m-%d")
    c.spec["projected"] = word
    label = f.period(partial, "MONTHLY")
    c.table_rows = [[f"{row[0]} ({word})" if row[0] == label else row[0], *row[1:]] for row in c.table_rows]
    return c


def copper_fx_charts(d: Data, f: F):
    """The picker and the switch of its two views, or None without the three series."""
    t = f.t
    series = monthly(d)
    if any(s is None or s.dropna().empty for s in series.values()):
        return None
    names = {code: t(es, en) for code, es, en, _ in SERIES}
    index = {code: rebased(s, BASE_YEAR) for code, s in series.items()}
    moves = changes(series)
    partial = partial_month(d)
    common = {"since": START, "start": START, "frequency": "MONTHLY", "rows": 24}
    level = chart(f, "chart-copper-fx", t(f"Índice, promedio de {BASE_YEAR} = 100", f"Index, {BASE_YEAR} average = 100"),
                  [(names[code], index[code], slot) for code, _, _, slot in SERIES], unit="", decimals=1,
                  refs=[{"name": "", "value": 100}],
                  ytitle=t(f"Índice, promedio de {BASE_YEAR} = 100", f"Index, {BASE_YEAR} average = 100"), **common)
    change = chart(f, "chart-copper-fx-change", t("Variación en 12 meses, %", "12-month change, %"),
                   [(names[code], moves[code], slot) for code, _, _, slot in SERIES], signed=True,
                   refs=[{"name": "", "value": 0}], ytitle=t("Variación en 12 meses, %", "12-month change, %"), **common)
    # The pool the picker draws from starts where the chart does: copper reaches back to 1960, which would stretch the
    # range bar past the chart's own history once the reader removes or adds a series.
    level = mark_partial(pick(level, KEY, {code: (names[code], from_start(index[code])) for code, *_ in SERIES}), f, partial)
    change = mark_partial(pick(change, KEY, {code: (names[code], from_start(moves[code])) for code, *_ in SERIES}), f,
                          partial)
    switch = level_change(f, level, change)
    return picker(f, switch.key), switch


def note(d: Data, f: F) -> str:
    t = f.t
    official = d("copper_lme_monthly")
    last_official = f.period(official.dropna().index[-1], "MONTHLY") if official is not None and len(official.dropna()) else ""
    until_es = f" hasta {last_official}" if last_official else ""
    until_en = f" through {last_official}" if last_official else ""
    return t(
        "Promedios mensuales desde 1990. Cobre: precio contado de la Bolsa de Metales de Londres, el promedio mensual del "
        f"Banco Central{until_es} y luego el promedio de los precios diarios que publica Cochilco. Dólar: promedio mensual "
        "del dólar observado, el mismo que publican el Banco Central y el SII. Tipo de cambio real: índice del Banco "
        "Central (1986 = 100), el peso frente a una canasta de monedas de los socios comerciales, descontadas las "
        "inflaciones. Un alza del dólar o del tipo de cambio real es una depreciación del peso. El índice divide cada "
        f"serie por su promedio de {BASE_YEAR}. Un mes que no ha terminado es un promedio a la fecha y se dibuja punteado. "
        "Quite una serie con su × y vuelva a agregarla desde la lista: la elección queda guardada en este navegador.",
        "Monthly averages since 1990. Copper: the London Metal Exchange's cash price, the Banco Central's monthly average"
        f"{until_en}, then the average of the daily prices Cochilco publishes. Dollar: the monthly average of the observed "
        "dollar, the one the Banco Central and the SII publish. Real exchange rate: the Banco Central's index (1986 = 100), "
        "the peso against a basket of trading partners' currencies, net of inflation. A rise in the dollar or in the real "
        f"exchange rate is a weaker peso. The index divides each series by its {BASE_YEAR} average. A month not yet over is "
        "an average to date, drawn dotted. Remove a series with its × and add it back from the list: the choice stays "
        "saved in this browser.")
