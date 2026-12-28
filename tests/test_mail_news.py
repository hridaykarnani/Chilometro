"""Offline tests for the evening close's news file (chilometro.mail.news, scripts/check_news.py). Every item here is
made up for the tests."""

import json

from chilometro.mail.news import OUTLETS, check_file, problems


def item(**over):
    base = {"scope": "mundo", "es": "El S&P 500 subió 0,7%.", "en": "The S&P 500 rose 0.7%.", "outlet": "AP",
            "url": "https://apnews.com/article/prueba", "figures": {"es": ["500", "0,7%"], "en": ["500", "0.7%"]}}
    return {**base, **over}


def news(*items):
    return {"items": list(items)}


def test_a_good_file_passes():
    good = news(item(), item(scope="chile", outlet="La Tercera", url="https://www.latercera.com/pulso/prueba/"),
                item(outlet="Reuters", url="https://es-us.noticias.yahoo.com/prueba.html"))
    assert problems(good) == []


def test_each_rule_is_checked():
    assert any("items" in p for p in problems(news(item(), item())))  # two items, at least three
    assert any("world" in p for p in problems(news(*[item(scope="chile")] * 3)))
    assert any("outlet" in p for p in problems(news(item(outlet="Blog"), item(), item())))
    assert any("link" in p for p in problems(news(item(url="https://example.com/"), item(), item())))
    assert any("link" in p for p in problems(news(item(url="http://apnews.com/x"), item(), item())))
    assert any("no text in en" in p for p in problems(news(item(en=""), item(), item())))
    assert any("semicolon" in p for p in problems(news(item(es="Subió; luego bajó."), item(), item())))
    assert any("forecast" in p for p in problems(news(item(es="El Banco Central subirá la tasa."), item(), item())))
    undeclared = item(figures={"es": ["500"], "en": ["500", "0.7%"]})
    assert any("0,7" in p for p in problems(news(undeclared, item(), item())))
    assert any("characters" in p for p in problems(news(item(es="x" * 400), item(), item())))


def test_every_outlet_has_its_own_site():
    assert all(hosts and all("." in h for h in hosts) for hosts in OUTLETS.values())


def test_the_file_is_read_and_checked(tmp_path):
    path = tmp_path / "news.json"
    path.write_text(json.dumps(news(item(), item(), item())), encoding="utf-8")
    assert check_file(path) == []
    assert check_file(tmp_path / "missing.json")
