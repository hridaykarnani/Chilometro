"""The evening close's news: what the day's news reports say moved the markets, in Chilómetro's own words.

The news step (a Claude session, run each business day before the close is built) reads the day's market stories from
the outlets in ``OUTLETS``, writes three to five short items in Spanish and English, and saves them as
``emails/cierre/<date>/news.json`` (chilometro.mail.close reads it):

    {"items": [{"scope": "chile" | "mundo",
                "es": "...", "en": "...",
                "outlet": "Diario Financiero", "url": "https://www.df.cl/...",
                "figures": {"es": ["0,2%", "10.539,80"], "en": ["0.2%", "10,539.80"]}}],
     "closes": {"ipsa": {"value": 10539.8, "change": 0.2, "outlet": "Diario Financiero", "url": "https://www.df.cl/..."},
                "sp500": {"value": 6932.05, "change": 0.7, "outlet": "CNBC", "url": "https://www.cnbc.com/..."},
                "vix": {"value": 16.8, "points": 1.2, "outlet": "Reuters", "url": "https://www.reuters.com/..."},
                "wti": {"value": 80.93, "points": 0.45, "outlet": "AP", "url": "https://apnews.com/..."}}}

Each item reports what the story says, as facts, in its own words (a quoted phrase at most, nothing from behind a
paywall), with a link to the story. ``figures`` lists every number its text uses, copied from the story, because the
email's check refuses any number that no figure declares. ``closes``, optional, gives the day's close of the IPSA, the
S&P 500, the VIX and WTI (the NYMEX settlement, in dollars) as a story reported it, for the rows whose official figure
comes out after the close is built (chilometro.mail.press): the level, and the day's change as the story gives it, in
percent (``change``) or in the market's own units (``points``: index points, VIX points, dollars), plain numbers.
``problems`` checks a file before it is saved, and ``scripts/check_news.py`` runs it.
"""

from __future__ import annotations

import json
import math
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
CLOSES = ("ipsa", "sp500", "vix", "wti")  # the markets whose day's close may come from a story (press.PRESS_KEYS)
MAX_DAY_CHANGE = 15.0  # percent: a larger daily change in a close is a typo (the VIX's, in points, is checked apart)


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
    out += _closes_problems(raw.get("closes"))
    return out


def _number(value) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if math.isfinite(value) else None


def _closes_problems(closes) -> list[str]:
    """What is wrong with the optional ``closes``: markets in CLOSES, each with a positive level, the day's change in
    percent (``change``) or in the market's units (``points``) when the story gives it, plain numbers within reason,
    an outlet of OUTLETS and an https link on its host."""
    if closes is None:
        return []
    if not isinstance(closes, dict):
        return ["closes: not an object"]
    out = []
    for key, item in closes.items():
        if key not in CLOSES:
            out.append(f"closes: {key!r} is not among {', '.join(CLOSES)}")
            continue
        if not isinstance(item, dict):
            out.append(f"closes, {key}: not an object")
            continue
        value = _number(item.get("value"))
        if value is None or value <= 0:
            out.append(f"closes, {key}: value must be a positive number (the close as the story gives it)")
        if "change" in item:
            change = _number(item.get("change"))
            if change is None or abs(change) > (100.0 if key == "vix" else MAX_DAY_CHANGE):
                out.append(f"closes, {key}: change must be the day's change in percent, a plain number within "
                           f"±{100 if key == 'vix' else MAX_DAY_CHANGE:g}")
        if "points" in item:
            points = _number(item.get("points"))
            if points is None or (value is not None and abs(points) >= value):
                out.append(f"closes, {key}: points must be the day's change in the market's units, a plain number "
                           f"smaller than the close")
        outlet, url = str(item.get("outlet") or ""), str(item.get("url") or "")
        if outlet not in OUTLETS:
            out.append(f"closes, {key}: outlet {outlet!r} is not among {', '.join(OUTLETS)}")
        elif not url.startswith("https://") or not _host_ok(url, OUTLETS[outlet]):
            out.append(f"closes, {key}: the link is not an https address of {outlet}")
    return out


def check_file(path) -> list[str]:
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        return [f"cannot read {path}: {type(err).__name__}"]
    return problems(raw)


__all__ = ["MAX_ITEMS", "OUTLETS", "check_file", "problems"]
