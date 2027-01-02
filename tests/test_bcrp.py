"""Offline tests for the EMBIG reader (chilometro/bcrp.py). The BCRPData answers here are synthetic."""

import json

import pandas as pd
import pytest

from chilometro.bcrp import api_url, changed_history, parse, period_date, splice


def answer(names, periods):
    prefix = "Tasas de interés: EMBIG (variación en pbs) - Spread - EMBIG "
    return json.dumps({"config": {"title": "EMBIG", "series": [{"name": f"{prefix}{n} (pbs)"} for n in names]},
                       "periods": [{"name": name, "values": values} for name, values in periods]})


def test_period_names():
    assert period_date("18.Dic.26") == pd.Timestamp("2026-12-18")
    assert period_date("01.Set.15") == pd.Timestamp("2015-09-01")  # the BCRP writes September "Set"
    assert period_date("28.May.99") == pd.Timestamp("1999-05-28")
    assert period_date("Dic26") is None


def test_parse_matches_each_series_by_its_name_not_its_place():
    """BCRPData listed the series in ascending code order until December 2026 and in descending order since
    December 30, 2026 (Chile first, then the emerging economies, Colombia...). Each is matched by the economy its name
    gives, so both orders give the same columns."""
    codes = ["PD43671XD", "PD43663XD", "PD43662XD", "PD43670XD"]  # Chile, Peru, Latin America, emerging economies
    periods = [("17.Dic.26", ["119.2", "213.5", "136.2", "230.1"]), ("21.Dic.26", ["n.d."] * 4)]
    descending = parse(answer(["Chile", "Economías emergentes", "Perú", "America Latina"], periods), codes)
    assert descending.loc["2026-12-17", "PD43671XD"] == 119.2  # Chile
    assert descending.loc["2026-12-17", "PD43663XD"] == 136.2  # Perú
    assert descending.loc["2026-12-17", "PD43662XD"] == 230.1  # America Latina
    assert descending.loc["2026-12-17", "PD43670XD"] == 213.5  # Economías emergentes
    assert len(descending) == 1  # days without any value are dropped
    ascending = parse(answer(["America Latina", "Perú", "Economías emergentes", "Chile"],
                             [("17.Dic.26", ["230.1", "136.2", "213.5", "119.2"])]), codes)
    assert ascending.loc["2026-12-17"].to_dict() == descending.loc["2026-12-17"].to_dict()
    with pytest.raises(ValueError):  # one series short
        parse(answer(["Chile"], [("17.Dic.26", ["119.2"])]), codes)
    with pytest.raises(ValueError):  # an economy not asked for
        parse(answer(["Chile", "Argentina"], [("17.Dic.26", ["119.2", "600"])]), ["PD43671XD", "PD43663XD"])
    with pytest.raises(ValueError):  # the same economy twice
        parse(answer(["Chile", "Chile"], [("17.Dic.26", ["119.2", "119.2"])]), ["PD43671XD", "PD43663XD"])


def test_splice_takes_old_codes_before_2016():
    new = pd.DataFrame({"PD43671XD": [257.67, 119.2]}, index=pd.to_datetime(["2016-01-04", "2026-12-18"]))
    old = pd.DataFrame({"PD38581XD": [250.0, 257.0]}, index=pd.to_datetime(["2015-12-30", "2016-01-04"]))
    frame = splice(new, old)
    assert list(frame["chile"]) == [250.0, 257.67, 119.2]


def test_api_url():
    assert api_url(["A", "B"], "2016-01-01", "2026-12-23").endswith("/A-B/json/2016-01-01/2026-12-23")


def test_a_history_read_in_the_wrong_order_is_refused():
    """Two economies' columns swapped on every day is a misread answer, a few revised days are not."""
    days = pd.bdate_range("2026-01-01", periods=200)
    old = pd.DataFrame({"chile": 117.0, "latam": 230.0, "peru": 134.0}, index=days)
    swapped = old.rename(columns={"chile": "latam", "latam": "chile"})
    assert changed_history(old, swapped) == ["chile", "latam"]
    revised = old.copy()
    revised.iloc[:2, 0] = [120.0, 121.0]  # two days revised by a few basis points
    extended = pd.concat([revised, pd.DataFrame({"chile": [118.0], "latam": [231.0], "peru": [135.0]},
                                                index=[days[-1] + pd.Timedelta(days=3)])])
    assert changed_history(old, extended) == []  # new days are not compared

