"""The evening close's news: what the day's news reports say moved the markets, in Chilómetro's own words.

The news step (a Claude session, run each business day before the close is built) reads the day's market stories from
the outlets in ``OUTLETS``, writes three to five short items in Spanish and English, and saves them as
``emails/cierre/<date>/news.json`` (chilometro.mail.close reads it):

    {"items": [{"scope": "chile" | "mundo",
                "es": "...", "en": "...",
                "outlet": "Diario Financiero", "url": "https://www.df.cl/...",
                "figures": {"es": ["0,2%", "10.539,80"], "en": ["0.2%", "10,539.80"]}}]}

Each item reports what the story says, as facts, in its own words (a quoted phrase at most, nothing from behind a
paywall), with a link to the story. ``figures`` lists every number its text uses, copied from the story, because the
email's check refuses any number that no figure declares. ``problems`` checks a file before it is saved, and
``scripts/check_news.py`` runs it.
"""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlparse

from chilometro.mail import guard

# The outlets an item may cite, with the hosts its link may point to: the outlet's own site, or a US site that carries
# an agency's story under the agency's name.
OUTLETS: dict[str, tuple[str, ...]] = {
    "Diario Financiero": ("df.cl",),
    "La Tercera": ("latercera.com",),
    "Emol": ("emol.com",),
    "AP": ("apnews.com", "yahoo.com", "usnews.com", "washingtonpost.com"),
    "Reuters": ("reuters.com", "yahoo.com", "usnews.com"),
    "CNBC": ("cnbc.com",),
    "Bloomberg": ("bloomberg.com",),
}
SCOPES = ("chile", "mundo")
MIN_ITEMS, MAX_ITEMS = 3, 5
MAX_CHARS = 320


def _host_ok(url: str, hosts: tuple[str, ...]) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return any(host == h or host.endswith("." + h) for h in hosts)


def problems(raw) -> list[str]:
    """What is wrong with a news file's content (empty when the close may use it)."""
    out: list[str] = []
    items = raw.get("items") if isinstance(raw, dict) else None
    if not isinstance(items, list):
        return ["no list of items"]
    if not MIN_ITEMS <= len(items) <= MAX_ITEMS:
        out.append(f"{len(items)} items, expected {MIN_ITEMS} to {MAX_ITEMS}")
    if items and not any(isinstance(i, dict) and i.get("scope") == "mundo" for i in items):
        out.append("no item on world markets (scope mundo)")
    for n, item in enumerate(items, 1):
        if not isinstance(item, dict):
            out.append(f"item {n}: not an object")
            continue
        if item.get("scope") not in SCOPES:
            out.append(f"item {n}: scope must be one of {', '.join(SCOPES)}")
        outlet, url = str(item.get("outlet") or ""), str(item.get("url") or "")
        if outlet not in OUTLETS:
            out.append(f"item {n}: outlet {outlet!r} is not among {', '.join(OUTLETS)}")
        elif not url.startswith("https://") or not _host_ok(url, OUTLETS[outlet]):
            out.append(f"item {n}: the link is not an https address of {outlet}")
        figures = item.get("figures") or {}
        for lang in ("es", "en"):
            text = str(item.get(lang) or "").strip()
            if not text:
                out.append(f"item {n}: no text in {lang}")
                continue
            if len(text) > MAX_CHARS:
                out.append(f"item {n} ({lang}): {len(text)} characters, at most {MAX_CHARS}")
            declared = figures.get(lang, []) if isinstance(figures, dict) else []
            for problem in guard.problems(text, [outlet, *map(str, declared)]):
                out.append(f"item {n} ({lang}): {problem}")
    return out


def check_file(path) -> list[str]:
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        return [f"cannot read {path}: {type(err).__name__}"]
    return problems(raw)


__all__ = ["MAX_ITEMS", "OUTLETS", "check_file", "problems"]
