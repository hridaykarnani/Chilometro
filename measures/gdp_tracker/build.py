"""GDP tracker: the quarter's GDP carried by the IMACEC, the Banco Central's monthly GDP proxy.

Annualized: for the quarter of the latest IMACEC month, the seasonally adjusted IMACEC (imacec_sa) with the months not
yet published held at the latest level; the quarter's average against the previous quarter's, ((ratio)^4 - 1).
12-month change (since December 27, 2026): the original IMACEC (imacec), the months not yet published equal to the same
month a year earlier times the latest month's ratio to its year-earlier value; the quarter's average against the same
quarter a year earlier, the basis of the Banco Central's 12-month GDP figures.
Benchmarks: for the latest quarter with official seasonally adjusted GDP (gdp_sa), the IMACEC's quarterly growth at an
annual rate against GDP's, within 2 points, and for the latest quarter with official GDP (gdp_q), the original IMACEC's
12-month change against GDP's, within 0.05 points (the Banco Central reconciles the IMACEC with the quarterly accounts).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

from _common import benchmark, entry, series  # noqa: E402


def quarterly(root: Path):
    m = series(root, "imacec_sa")
    if len(m) < 15:
        return None, None, None
    m.index = m.index.to_period("M")
    last = m.index[-1]
    q_last = last.asfreq("Q")
    months = pd.period_range(m.index[0], q_last.asfreq("M", how="end"), freq="M")
    filled = m.reindex(months).ffill()
    quarters = filled.groupby(filled.index.asfreq("Q")).mean()
    return quarters, q_last, m


def original_quarters(root: Path):
    """Quarterly averages of the original IMACEC, the latest quarter completed by carrying the latest month's 12-month
    change into the months not yet published."""
    m = series(root, "imacec")
    if len(m) < 27:
        return None
    m.index = m.index.to_period("M")
    m = m[~m.index.duplicated(keep="last")]
    last = m.index[-1]
    ratio = m[last] / m[last - 12]
    end = last.asfreq("Q").asfreq("M", how="end")
    month = last + 1
    while month <= end:
        m[month] = m[month - 12] * ratio
        month += 1
    m = m.sort_index()
    sizes = m.groupby(m.index.asfreq("Q")).size()
    quarters = m.groupby(m.index.asfreq("Q")).mean()
    return quarters[sizes == 3]


def build(root: Path) -> dict:
    quarters, q_last, _ = quarterly(root)
    if quarters is None:
        return {}
    when = q_last.asfreq("M", how="start").to_timestamp()
    out = {"gdp_tracker_qoq": entry(when, ((quarters[q_last] / quarters[q_last - 1]) ** 4 - 1) * 100)}
    original = original_quarters(root)
    if original is not None and q_last in original.index and q_last - 4 in original.index:
        out["gdp_tracker_yoy"] = entry(when, (original[q_last] / original[q_last - 4] - 1) * 100)
    return out


def benchmarks(root: Path) -> list:
    quarters, _, m = quarterly(root)
    gdp = series(root, "gdp_sa")
    if quarters is None or gdp.empty:
        return []
    gdp.index = gdp.index.to_period("Q")
    full = m.groupby(m.index.asfreq("Q")).size()
    common = [q for q in gdp.index if q in quarters.index and q - 1 in gdp.index and full.get(q, 0) == 3]
    if not common:
        return []
    q = common[-1]
    when = q.asfreq("M", how="start").to_timestamp()
    ours = ((quarters[q] / quarters[q - 1]) ** 4 - 1) * 100
    official = ((gdp[q] / gdp[q - 1]) ** 4 - 1) * 100
    out = [benchmark("Seguimiento con el Imacec frente al PIB desestacionalizado oficial, último trimestre publicado",
                     "IMACEC tracker against official seasonally adjusted GDP, latest published quarter",
                     entry(when, ours), entry(when, official), 2.0)]
    original, gdp_q = original_quarters(root), series(root, "gdp_q")
    if original is not None and not gdp_q.empty:
        gdp_q.index = gdp_q.index.to_period("Q")
        shared = [q for q in gdp_q.index if q in original.index and q - 4 in original.index and q - 4 in gdp_q.index]
        if shared:
            q = shared[-1]
            when = q.asfreq("M", how="start").to_timestamp()
            out.append(benchmark("Imacec original en 12 meses frente al PIB oficial, último trimestre publicado",
                                 "Original IMACEC over 12 months against official GDP, latest published quarter",
                                 entry(when, (original[q] / original[q - 4] - 1) * 100),
                                 entry(when, (gdp_q[q] / gdp_q[q - 4] - 1) * 100), 0.05))
    return out


if __name__ == "__main__":
    import json

    root = Path(__file__).resolve().parents[2] / "data"
    print(json.dumps({"build": build(root), "benchmarks": benchmarks(root)}, indent=1, ensure_ascii=False))
