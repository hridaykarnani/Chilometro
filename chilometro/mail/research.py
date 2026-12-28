"""Research on Chile for the weekly email ("Investigación sobre Chile"): one or two studies an issue.

The picks live in registry/research_picks.csv, one row per pick: the Saturday it goes out (``issue``), its status, the
document (its kind, institution, in English too where its name differs, publication date and address in Spanish and,
where there is one, in English), a
headline and a short summary in both languages, chosen and written with AI from the document itself, and the site's
chart it relates to. Only "approved" rows reach an email: "proposed" rows wait for the owner's go-ahead, "dropped" ones
stay in the file as a record.

A summary says what the authors found, in their terms, and never forecasts a policy decision (the guard refuses the
verbs). Every number in a headline or a summary must be among the row's ``figures``, copied from the document: the
email's number check (chilometro.mail.guard) accepts no other, and ``problems`` says which row breaks a rule.
"""

from __future__ import annotations

import csv
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from chilometro.mail import guard
from chilometro.site.fmt import F

ROOT = Path(__file__).resolve().parents[2]
PICKS = ROOT / "registry" / "research_picks.csv"
COLUMNS = ["issue", "status", "order", "kind_es", "kind_en", "source", "source_en", "published", "title_es", "title_en",
           "summary_es", "summary_en", "url_es", "url_en", "link_es", "link_en", "page", "chart", "site_es", "site_en",
           "figures"]
OPTIONAL = {"source_en"}  # the institution's English name, where it differs from its name in Spanish
STATUSES = ("approved", "proposed", "dropped")
MAX_PER_ISSUE = 2


@dataclass
class Research:
    kicker: str  # "Minuta del IPoM de diciembre, Banco Central de Chile, 16 dic"
    title: str
    summary: str
    url: str  # the document, in the email's language when there is a copy in it
    link: str  # "Leer la minuta"
    site_label: str = ""  # "Tasas largas en Chilómetro"
    site_url: str = ""
    figures: list[str] = field(default_factory=list)

    def strings(self) -> list[str]:
        """The texts the guard may take numbers from: the kicker (a date the code writes) and the declared figures.
        The headline and the summary are not among them: their numbers must be declared."""
        return [self.kicker, self.link, self.site_label, *self.figures]


def load(path: str | Path = PICKS) -> list[dict[str, str]]:
    path = Path(path)
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as fh:
        return [{k: (v or "").strip() for k, v in row.items()} for row in csv.DictReader(fh)]


def figures(row: dict[str, str]) -> list[str]:
    return [x.strip() for x in row.get("figures", "").split("|") if x.strip()]


def for_issue(f: F, issue, chart_url: Callable[[F, str, str], str], path: str | Path = PICKS,
              status: str = "approved") -> list[Research]:
    """The picks for the Saturday ``issue`` in ``f``'s language, in their order, at most ``MAX_PER_ISSUE``."""
    day = pd.Timestamp(issue).strftime("%Y-%m-%d")
    rows = [r for r in load(path) if r.get("issue") == day and r.get("status") == status]
    rows.sort(key=lambda r: int(r.get("order") or 0))
    out = []
    for r in rows[:MAX_PER_ISSUE]:
        lang = "es" if f.es else "en"
        when = pd.Timestamp(r["published"]) if r.get("published") else None
        source = (r.get("source_en") or r["source"]) if lang == "en" else r["source"]
        kicker = ", ".join(x for x in (r[f"kind_{lang}"], source, f.short_day(when) if when is not None else "") if x)
        site_url = chart_url(f, r["page"], r["chart"]) if r.get("page") else ""
        site_label = f.t(f"{r['site_es']} en Chilómetro", f"{r['site_en']} on Chilómetro") if site_url else ""
        out.append(Research(kicker=kicker, title=r[f"title_{lang}"], summary=r[f"summary_{lang}"],
                            url=r.get(f"url_{lang}") or r["url_es"], link=r[f"link_{lang}"], site_label=site_label,
                            site_url=site_url, figures=figures(r)))
    return out


def problems(rows: list[dict[str, str]]) -> list[str]:
    """What breaks the rules in the picks file: a missing column or field, an unknown status, an issue that is not a
    Saturday, more approved picks for an issue than an email holds, a document published after its issue, a
    semicolon, a forecast verb, or a number in a headline or summary that the row's figures do not declare."""
    out = []
    if rows and set(COLUMNS) - OPTIONAL - set(rows[0]):
        out.append(f"missing columns: {', '.join(sorted(set(COLUMNS) - OPTIONAL - set(rows[0])))}")
        return out
    approved: dict[str, int] = {}
    for n, r in enumerate(rows, start=2):  # line numbers as in the file, after the header
        where = f"line {n} ({r.get('issue')}, {r.get('title_es', '')[:40]})"
        for key in ("issue", "status", "kind_es", "kind_en", "source", "published", "title_es", "title_en",
                    "summary_es", "summary_en", "url_es", "link_es", "link_en"):
            if not r.get(key):
                out.append(f"{where}: {key} is empty")
        if r.get("status") not in STATUSES:
            out.append(f"{where}: unknown status {r.get('status')!r}")
        try:
            issue, published = pd.Timestamp(r["issue"]), pd.Timestamp(r["published"])
        except (KeyError, ValueError):
            out.append(f"{where}: a date does not read")
            continue
        if issue.weekday() != 5:
            out.append(f"{where}: the issue is not a Saturday")
        if published > issue:
            out.append(f"{where}: published after its issue")
        if r.get("status") == "approved":
            approved[r["issue"]] = approved.get(r["issue"], 0) + 1
        for key in ("url_es", "url_en"):
            if r.get(key) and not r[key].startswith("https://"):
                out.append(f"{where}: {key} is not an https address")
        if r.get("page") and not r.get("chart", "").startswith("chart-"):
            out.append(f"{where}: a page without a chart id")
        allowed = figures(r)
        for key in ("title_es", "title_en", "summary_es", "summary_en", "kind_es", "kind_en", "link_es", "link_en",
                    "site_es", "site_en"):
            text = r.get(key, "")
            if ";" in text:
                out.append(f"{where}: semicolon in {key}")
            if guard.FORECASTS.search(text):
                out.append(f"{where}: forecast verb in {key}")
            extra = guard.unknown_numbers(text, allowed)
            if extra:
                out.append(f"{where}: {key} has numbers not in its figures: {', '.join(sorted(extra))}")
    for issue, count in approved.items():
        if count > MAX_PER_ISSUE:
            out.append(f"{issue}: {count} approved picks, an email holds {MAX_PER_ISSUE}")
    return out


__all__ = ["MAX_PER_ISSUE", "PICKS", "Research", "for_issue", "load", "problems"]
