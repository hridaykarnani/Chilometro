"""House trackers of GDP and of labor-market tightness:

- the quarter's GDP carried by the seasonally adjusted IMACEC (the monthly GDP proxy), with the
  months not yet published held at the latest level, against the official GDP of past quarters,
  and its 12-month change from the original IMACEC, the missing months carrying the latest month's
  12-month change (published quarters match official GDP's 12-month change);
- the IMACEC's growth by sector (the Banco Central's own contributions to 12-month growth);
- job ads per unemployed person (INE's IALI over the seasonally adjusted number of unemployed).
"""

from __future__ import annotations

import pandas as pd

from chilometro.site.data import Data
from chilometro.site.fmt import _ok


def quarter_start(when: pd.Timestamp) -> pd.Timestamp:
    return pd.Timestamp(year=when.year, month=3 * ((when.month - 1) // 3) + 1, day=1)


def imacec_quarters(d: Data) -> tuple[pd.Series | None, dict]:
    """Quarterly averages of the seasonally adjusted IMACEC, the last quarter completed by holding
    the latest month flat. Returns the averages (dated by quarter start) and facts about the last one."""
    m = d("imacec_sa")
    if m is None or len(m) < 15:
        return None, {}
    m = m.copy()
    m.index = m.index.to_period("M").to_timestamp()
    last_month = m.index[-1]
    q0 = quarter_start(last_month)
    filled = m.reindex(pd.date_range(m.index[0], q0 + pd.DateOffset(months=2), freq="MS")).ffill()
    quarters = filled.groupby(filled.index.map(quarter_start)).mean()
    counts = m.groupby(m.index.map(quarter_start)).size()
    quarters = quarters[counts.reindex(quarters.index).fillna(0) > 0]
    months_in = int(counts.get(q0, 0))
    return quarters, {"quarter": q0, "months": months_in, "last_month": last_month}


def annualized(level: pd.Series) -> pd.Series:
    return ((level / level.shift(1)) ** 4 - 1) * 100


def imacec_yoy(d: Data) -> pd.Series | None:
    """Each quarter's 12-month change from the original IMACEC's quarterly average, the basis of the Banco Central's
    12-month GDP figures: published quarters match official GDP exactly, since the IMACEC is reconciled with the quarterly
    accounts. In the last quarter, a month not yet published is the same month a year earlier grown at the latest month's
    12-month change, a carry-over of the change as the annualized tracker carries the seasonally adjusted level."""
    m = d("imacec")
    if m is None or len(m.dropna()) < 27:
        return None
    m = m.dropna().copy()
    m.index = m.index.to_period("M").to_timestamp()
    m = m[~m.index.duplicated(keep="last")].sort_index()
    last_month = m.index[-1]
    year_ago = m.get(last_month - pd.DateOffset(years=1))
    if year_ago is None or not year_ago > 0:
        return None
    growth = float(m.iloc[-1]) / float(year_ago)
    q0 = quarter_start(last_month)
    month = last_month + pd.DateOffset(months=1)
    while month < q0 + pd.DateOffset(months=3):
        before = m.get(month - pd.DateOffset(years=1))
        if before is None:
            return None
        m[month] = float(before) * growth
        month += pd.DateOffset(months=1)
    m = m.sort_index()
    groups = m.index.map(quarter_start)
    sizes = m.groupby(groups).size()
    quarters = m.groupby(groups).mean()[sizes == 3].asfreq("QS-JAN")
    return ((quarters / quarters.shift(4) - 1) * 100).dropna()


def gdp_tracker(d: Data) -> dict | None:
    """The tracker for the quarter the latest IMACEC belongs to, and the record for past quarters."""
    quarters, facts = imacec_quarters(d)
    gdp = d("gdp_sa")
    if quarters is None or not facts:
        return None
    q0 = facts["quarter"]
    qoq = annualized(quarters)
    yoy = (quarters / quarters.shift(4) - 1) * 100
    out = dict(facts)
    out["qoq_annualized"] = float(qoq.get(q0, float("nan")))
    out["yoy"] = float(yoy.get(q0, float("nan")))
    original = imacec_yoy(d)
    if original is not None and q0 in original.index:
        out["imacec_yoy"] = original
        out["yoy"] = float(original[q0])  # the 12-month change on the original series, as the Banco Central reports it
    gdp_q = d("gdp_q")
    if gdp_q is not None and len(gdp_q.dropna()) > 4:
        g = gdp_q.dropna().copy()
        g.index = g.index.map(quarter_start)
        g = g[~g.index.duplicated(keep="last")].sort_index().asfreq("QS-JAN")
        out["official_yoy"] = ((g / g.shift(4) - 1) * 100).dropna()
    if gdp is not None:
        g = gdp.copy()
        g.index = g.index.map(quarter_start)
        official = annualized(g).dropna()
        record = pd.DataFrame({"imacec": qoq, "official": official}).dropna()
        out["official"] = official
        out["record"] = record
        out["published"] = q0 in official.index
        out["mean_abs_gap"] = float((record["imacec"] - record["official"]).abs().tail(12).mean()) if len(record) else float("nan")
    out["imacec_qoq"] = qoq
    return out


CONTRIBUTIONS = [  # registry key, Spanish, English
    ("imacec_contrib_mining", "Minería", "Mining"),
    ("imacec_contrib_industry", "Industria manufacturera", "Manufacturing"),
    ("imacec_contrib_other_goods", "Resto de bienes", "Other goods"),
    ("imacec_contrib_commerce", "Comercio", "Commerce"),
    ("imacec_contrib_services", "Servicios", "Services"),
    ("imacec_contrib_taxes", "Impuestos sobre los productos", "Taxes on products"),
]


def imacec_contributions(d: Data) -> tuple[pd.Timestamp | None, list[tuple[str, str, str, float]], float]:
    """(month, [(key, es, en, contribution pp)], total) for the latest month all sectors have."""
    series = {key: d(key) for key, _, _ in CONTRIBUTIONS}
    if any(s is None for s in series.values()):
        return None, [], float("nan")
    frame = pd.DataFrame(series).dropna()
    if frame.empty:
        return None, [], float("nan")
    when = frame.index[-1]
    rows = [(key, es, en, float(frame.loc[when, key])) for key, es, en in CONTRIBUTIONS]
    total = d("imacec_contrib_total")
    value = float(total.get(when, float("nan"))) if total is not None else float("nan")
    if not _ok(value):
        value = sum(r[3] for r in rows)
    return when, rows, value


def beveridge(d: Data) -> pd.DataFrame | None:
    """The Beveridge curve's two axes by month: the seasonally adjusted unemployment rate (x) and job ads (IALI, 3-month
    average) per person in the labor force, 2019 average = 100 (y). Labor force = employed / (1 − u), with INE's
    seasonally adjusted employment and rate, so both axes refer to the same moving quarters."""
    ads, employed, rate = d("iali"), d("employed_sa"), d("unemployment")
    if ads is None or employed is None or rate is None:
        return None
    frame = pd.concat([ads.rolling(3, min_periods=3).mean().rename("ads"), employed.rename("e"), rate.rename("u")],
                      axis=1, sort=True).dropna()
    if frame.empty:
        return None
    per_worker = frame["ads"] / (frame["e"] / (1 - frame["u"] / 100))
    base = per_worker[per_worker.index.year == 2019]
    if base.empty:
        return None
    return pd.DataFrame({"unemployment": frame["u"], "ads": per_worker / base.mean() * 100})


def job_ads_per_unemployed(d: Data) -> pd.Series | None:
    """Job ads (IALI, 3-month average) per seasonally adjusted unemployed person, 2019 average = 100.

    Unemployed = employed × u / (1 − u), with INE's seasonally adjusted employment and rate."""
    ads, employed, rate = d("iali"), d("employed_sa"), d("unemployment")
    if ads is None or employed is None or rate is None:
        return None
    frame = pd.concat([ads.rolling(3, min_periods=3).mean().rename("ads"), employed.rename("e"), rate.rename("u")],
                      axis=1, sort=True).dropna()
    if frame.empty:
        return None
    unemployed = frame["e"] * frame["u"] / (100 - frame["u"])
    ratio = frame["ads"] / unemployed
    base = ratio[ratio.index.year == 2019]
    return (ratio / base.mean() * 100).dropna() if len(base) else None
