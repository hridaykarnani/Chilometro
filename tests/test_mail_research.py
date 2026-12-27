"""Offline tests for the weekly email's research picks (chilometro.mail.research). The rows in the synthetic files are
made up for the tests. The last test checks the committed picks file, registry/research_picks.csv."""

import csv
from pathlib import Path

import pandas as pd

from chilometro.mail import research
from chilometro.mail.weekly import chart_url
from chilometro.site.fmt import EN, ES, F

ROOT = Path(__file__).resolve().parents[1]


def row(**changes):
    base = {
        "issue": "2027-01-02", "status": "approved", "order": "1",
        "kind_es": "Minuta sintética", "kind_en": "Synthetic note", "source": "Banco Central de Chile",
        "published": "2026-12-16", "title_es": "Un título sin cifras", "title_en": "A title without figures",
        "summary_es": "Los autores estiman un traspaso de 0,8.", "summary_en": "The authors estimate a pass-through of 0.8.",
        "url_es": "https://example.com/minuta.pdf", "url_en": "", "link_es": "Leer la minuta",
        "link_en": "Read the note", "page": "mercados", "chart": "chart-10y-us", "site_es": "Tasas largas",
        "site_en": "Long rates", "figures": "0,8|0.8",
    }
    base.update(changes)
    return base


def write(tmp_path, rows) -> Path:
    path = tmp_path / "picks.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=research.COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return path


def test_only_the_issues_approved_picks_reach_the_email_in_their_order(tmp_path):
    path = write(tmp_path, [row(order="2", title_es="Segunda"), row(order="1", title_es="Primera"),
                            row(status="proposed", title_es="Propuesta"), row(issue="2027-01-09", title_es="Otra")])
    f = F(ES, today=pd.Timestamp("2027-01-02"))
    got = research.for_issue(f, "2027-01-02", chart_url, path)
    assert [p.title for p in got] == ["Primera", "Segunda"]
    assert got[0].kicker == "Minuta sintética, Banco Central de Chile, 16 dic 2026"
    assert got[0].site_label == "Tasas largas en Chilómetro" and got[0].site_url.endswith("mercados/#es-chart-10y-us")
    # The guard takes numbers from the kicker and the declared figures, never from the summary itself.
    assert "0,8" in got[0].strings() and got[0].summary not in got[0].strings()


def test_the_english_email_links_the_english_document_when_there_is_one(tmp_path):
    path = write(tmp_path, [row(url_en="https://example.com/note.pdf"), row(order="2", title_en="Second")])
    f = F(EN, today=pd.Timestamp("2027-01-02"))
    first, second = research.for_issue(f, "2027-01-02", chart_url, path)
    assert first.url == "https://example.com/note.pdf" and second.url == "https://example.com/minuta.pdf"
    assert first.kicker == "Synthetic note, Banco Central de Chile, Dec 16, 2026"
    assert first.site_label == "Long rates on Chilómetro" and "?lang=en#en-chart-10y-us" in first.site_url


def test_the_rules_catch_undeclared_numbers_and_rows_that_cannot_go_out():
    found = research.problems([
        row(summary_es="Subió 3,1% en 2026.", figures="2026"),
        row(issue="2027-01-04"),
        row(summary_en="The note says the Fed will raise rates."),
        row(title_es="Uno; dos"),
        row(published="2027-01-05"),
        row(status="maybe"),
        row(url_es="http://example.com/x.pdf"),
        row(issue="2027-01-09"), row(issue="2027-01-09", order="2"), row(issue="2027-01-09", order="3"),
    ])
    text = "\n".join(found)
    assert "numbers not in its figures: 3,1" in text
    assert "not a Saturday" in text and "forecast verb in summary_en" in text and "semicolon in title_es" in text
    assert "published after its issue" in text and "unknown status 'maybe'" in text
    assert "url_es is not an https address" in text
    assert "2027-01-09: 3 approved picks, an email holds 2" in text
    assert research.problems([row()]) == []


def test_the_committed_picks_follow_the_rules_and_link_charts_the_site_draws():
    rows = research.load()
    assert rows, "registry/research_picks.csv is empty"
    assert research.problems(rows) == []
    sources = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "chilometro" / "site").glob("*.py"))
    for r in rows:
        if r["chart"]:
            assert f'"{r["chart"]}"' in sources, f"{r['chart']} is not a chart id in chilometro/site"
