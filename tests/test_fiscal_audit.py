"""Offline tests for the Fiscal page's flows, balance and table (chilometro.site.fiscal). Every series here is
synthetic, shaped like the Banco Central's F051 operations series: quarterly totals dated by each quarter's last month
up to December 2011, then monthly figures."""

import pandas as pd
import pytest

from chilometro.site.data import Data
from chilometro.site.fiscal import FLOWS_SHOWN, balance_row, fiscal_page, interest_burden, real_moves
from chilometro.site.fmt import EN, ES, F
from chilometro.tidy import write_series

QUARTERLY = pd.date_range("2005-03-01", "2011-12-01", freq="QS-DEC") + pd.offsets.MonthBegin(0)
MONTHLY = pd.date_range("2012-01-01", "2026-10-01", freq="MS")


def write_flows(root, revenue=110.0, spending=100.0, interest=2.0):
    """Synthetic: monthly revenue, spending and interest from 2012, quarterly totals (three months' worth) before; nominal
    GDP of 1 (CLP billions) a quarter, so the 12-month balance of 120 (CLP millions) is 3% of four quarters' 4,000."""
    for key, monthly in (("fiscal_revenue", revenue), ("fiscal_spending", spending), ("fiscal_interest", interest)):
        index = QUARTERLY.append(MONTHLY)
        # The quarterly totals carry a big deficit: a 12-month sum that took one as a month would show it.
        quarterly = 3 * monthly if key != "fiscal_spending" else 9 * monthly
        values = [quarterly] * len(QUARTERLY) + [monthly] * len(MONTHLY)
        write_series(key, pd.Series(values, index=index), root)
    quarters = pd.date_range("2004-01-01", "2026-07-01", freq="QS")
    write_series("gdp_nominal_q", pd.Series(1.0, index=quarters), root)
    write_series("cpi_index", pd.Series(100.0, index=pd.date_range("2004-01-01", "2026-11-01", freq="MS")), root)


def test_the_balance_starts_with_the_monthly_figures(tmp_path):
    write_flows(tmp_path / "series")
    d = Data(tmp_path / "series")
    row = balance_row(d, F(ES))
    assert (row.value, row.period, row.change) == ("+3,0%", "oct 2026", "sin cambio en un año")
    page = fiscal_page(d, F(ES))
    balance = [s for s in page.sections if s.id == "balance"][0]
    chart = balance.panels[0].charts[0]
    assert chart.spec["view"] == FLOWS_SHOWN
    # The first 12-month sum is December 2012's, and every one is the 3% the monthly figures give.
    data = chart.spec["series"][0]
    first = pd.Timestamp("1970-01-01") + pd.Timedelta(days=data["t"][0])
    assert first == pd.Timestamp("2012-12-01")
    assert set(data["v"]) == {3.0}
    of_gdp, of_revenue = interest_burden(d)
    assert of_gdp.index[0] == pd.Timestamp("2012-12-01") and of_gdp.round(6).unique().tolist() == [0.6]
    assert of_revenue.round(6).unique().tolist() == [pytest.approx(200 / 110)]


def test_real_moves_follow_the_signs():
    assert real_moves(F(ES), 7.2, 1.7) == "crecieron 7,2% y los gastos, 1,7%"
    assert real_moves(F(ES), 7.2, -0.5) == "crecieron 7,2% y los gastos cayeron 0,5%"
    assert real_moves(F(ES), -1.0, 0.02) == "cayeron 1,0% y los gastos no variaron"
    assert real_moves(F(EN), 7.2, 1.7) == "grew 7.2% and spending 1.7%"
    assert real_moves(F(EN), -2.0, -3.0) == "fell 2.0% and spending 3.0%"


def test_the_table_follows_the_page(tmp_path):
    write_flows(tmp_path / "series")
    quarters = pd.date_range("2024-01-01", "2026-07-01", freq="QS")
    write_series("fiscal_debt_gdp", pd.Series(44.0, index=quarters), tmp_path / "series")
    write_series("fiscal_net_debt_gdp", pd.Series(27.0, index=quarters), tmp_path / "series")
    months = pd.date_range("2024-01-01", "2026-10-01", freq="MS")
    write_series("fiscal_fees_usd", pd.Series(4000.0, index=months), tmp_path / "series")
    write_series("fiscal_frp_usd", pd.Series(10000.0, index=months), tmp_path / "series")
    years = list(range(2001, 2026))
    (tmp_path / "dipres").mkdir()
    pd.DataFrame({"year": years, "structural": -1.0, "actual": -0.5}).to_csv(tmp_path / "dipres" / "structural.csv",
                                                                             index=False)
    page = fiscal_page(Data(tmp_path / "series"), F(ES))
    table = [s for s in page.sections if s.id == "datos"][0].tables[0]
    labels = [r.label.split(",")[0] for r in table.rows]
    assert labels == ["Balance estructural", "Deuda bruta del Gobierno Central", "Deuda neta del Gobierno Central",
                      "Balance del Gobierno Central (12 meses)".split(" (")[0], "Fondos soberanos (FEES y FRP)"]
    assert [r.note for r in table.rows][2] == "Hacienda"
