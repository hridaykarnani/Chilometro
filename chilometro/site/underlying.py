"""Inflación, IPC y subyacente: the median of nine readings of underlying inflation. Three measures (INE's CPI and CPI
excluding food and energy, SAE, and the Banco Central's CPI excluding volatile items) at three horizons (the last 3 and
6 months, seasonally adjusted and annualized, and the last 12 months). Each measure is first shifted by its average gap
to the CPI's 12-month change in 2010-2019, so that each reads as an estimate of headline inflation's trend; the reading
is the median of the nine numbers."""

from __future__ import annotations

import pandas as pd

from chilometro.seasonal import START, adjust, annualized
from chilometro.site.data import Data
from chilometro.site.fmt import F

MEASURES = [  # registry key, Spanish, English
    ("cpi_index", "IPC (INE)", "CPI (INE)"),
    ("cpi_sae", "IPC sin alimentos ni energía, SAE (INE)", "CPI excluding food and energy, SAE (INE)"),
    ("cpi_core_sv", "IPC sin volátiles (Banco Central)", "CPI excluding volatile items (Banco Central)"),
]
HORIZONS = (3, 6, 12)
GAP_YEARS = ("2010", "2019")
MIN_READINGS = 7  # of the nine


def _monthly(s: pd.Series) -> pd.Series:
    s = s.dropna().sort_index().copy()
    s.index = s.index.to_period("M").to_timestamp()
    return s[~s.index.duplicated(keep="last")]


def readings(d: Data) -> tuple[pd.DataFrame | None, dict[str, float]]:
    """The nine readings by month, columns (key, horizon), each shifted by its measure's 2010-2019 gap to the CPI; and
    the gaps."""
    raw = {}
    for key, *_ in MEASURES:
        s = d(key)
        if s is None or s.dropna().empty:
            return None, {}
        index = _monthly(s)
        adjusted = adjust(index, start=max(index.index.min(), START))
        if adjusted is None:
            return None, {}
        for h in HORIZONS:
            if h == 12:
                raw[(key, h)] = ((index / index.shift(12, freq="MS").reindex(index.index) - 1) * 100).dropna()
            else:
                raw[(key, h)] = annualized(adjusted, h)
    frame = pd.DataFrame(raw).sort_index()
    headline = frame[(MEASURES[0][0], 12)]
    gaps = {}
    for key, *_ in MEASURES:
        gap = (frame[(key, 12)] - headline).loc[GAP_YEARS[0]:GAP_YEARS[1]].mean()
        gaps[key] = 0.0 if key == MEASURES[0][0] else float(gap)
    shifted = frame.copy()
    for key, h in frame.columns:
        shifted[(key, h)] = frame[(key, h)] - gaps[key]
    return shifted, gaps


def underlying_median(d: Data) -> tuple[pd.Series | None, pd.DataFrame | None, dict[str, float]]:
    shifted, gaps = readings(d)
    if shifted is None:
        return None, None, gaps
    enough = shifted.notna().sum(axis=1) >= MIN_READINGS
    median = shifted.median(axis=1)[enough].dropna()
    return median, shifted, gaps


def underlying_panel(d: Data, f: F):
    from chilometro.site.charts import chart
    from chilometro.site.home import Panel

    t = f.t
    median, shifted, gaps = underlying_median(d)
    if median is None or median.empty:
        return None
    when, value = median.index[-1], float(median.iloc[-1])
    year_ago = median.get(when - pd.DateOffset(months=12), float("nan"))
    row = shifted.loc[when].dropna()
    low, high = float(row.min()), float(row.max())
    month = f.period(when, "MONTHLY")
    cpi = shifted[(MEASURES[0][0], 12)]
    reading = t(
        f"La mediana de nueve lecturas de la inflación de fondo fue {f.pct(value)} en {month} "
        f"({f.pct(year_ago)} un año antes). Las lecturas van de {f.pct(low)} a {f.pct(high)}. Son el IPC, el IPC sin "
        f"alimentos ni energía y el IPC sin volátiles, cada uno en los últimos 3, 6 y 12 meses.",
        f"The median of nine readings of underlying inflation was {f.pct(value)} in {month} "
        f"({f.pct(year_ago)} a year earlier). The readings range from {f.pct(low)} to {f.pct(high)}. They are the CPI, "
        f"the CPI excluding food and energy and the CPI excluding volatile items, each over the last 3, 6 and 12 months.")
    sae_gap, sv_gap = gaps.get("cpi_sae", float("nan")), gaps.get("cpi_core_sv", float("nan"))
    note = t(
        f"Las lecturas de 3 y 6 meses están desestacionalizadas (ajuste propio, STL) y anualizadas. Cada medida se corrige "
        f"por su diferencia promedio con el IPC en 2010–2019, para que todas estimen la tendencia del IPC: el SAE subió "
        f"en promedio {f.num(abs(sae_gap), 2)} pp {'menos' if sae_gap < 0 else 'más'} que el IPC, así que a sus lecturas "
        f"se les {'suman' if sae_gap < 0 else 'restan'} {f.num(abs(sae_gap), 2)} pp, y al IPC sin volátiles se le "
        f"{'suman' if sv_gap < 0 else 'restan'} {f.num(abs(sv_gap), 2)} pp. IPC y SAE: series empalmadas del INE. IPC "
        f"sin volátiles: empalme de la canasta 2023 del Banco Central.",
        f"The 3- and 6-month readings are seasonally adjusted (a house STL adjustment) and annualized. Each measure is "
        f"corrected by its average gap to the CPI in 2010-2019, so that all estimate the CPI's trend: the SAE rose "
        f"{f.num(abs(sae_gap), 2)} pp a year {'less' if sae_gap < 0 else 'more'} than the CPI on average, so its readings "
        f"get {f.num(abs(sae_gap), 2)} pp {'added' if sae_gap < 0 else 'taken off'}, and the CPI excluding volatile items "
        f"gets {f.num(abs(sv_gap), 2)} pp {'added' if sv_gap < 0 else 'taken off'}. CPI and SAE: INE's spliced series. "
        f"Excluding volatile items: the Banco Central's 2023-basket splice.")
    return Panel(
        t("Inflación de fondo: mediana de nueve lecturas", "Underlying inflation: the median of nine readings"), reading,
        [chart(f, "chart-underlying-median", t("Variación anual o anualizada, %", "Annual or annualized change, %"),
               [(t("Mediana de las nueve lecturas", "Median of the nine readings"), median, 1),
                (t("IPC, 12 meses", "CPI, 12 months"), cpi[cpi.index >= median.index[0]], 2)],
               since="2016-01-01", start="2011-01-01", refs=[{"name": t("Meta", "Target"), "value": 3}],
               ytitle=f.t("Variación anual o anualizada, %", "Annual or annualized change, %"))],
        note,
    )
