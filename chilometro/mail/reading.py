"""The release emails' text written with AI: a reading of a data release's figures, or the summary of a policy meeting's
statement, in Spanish and English.

A Claude session writes it after the release, from the email's own figures (and, for a meeting, the Banco Central's
statement), and saves it as ``emails/<kind>/<date>/reading.json``, which chilometro.mail.release reads:

    {"reading": {"es": ["...", "..."], "en": ["...", "..."]}}

for the data releases (ipc, imacec, empleo, pib), and for a policy meeting (rpm):

    {"statement": {"es": ["...", "..."], "en": ["...", "..."],
                   "figures": {"es": ["4,8%", "3%"], "en": ["4.8%", "3%"]}}}

A reading uses only figures the email already shows: the email's check (chilometro.mail.guard) refuses any other number.
A statement's summary reports what the statement says, in Chilómetro's own words (a short quoted phrase at most), and
``figures`` lists every number its text uses, copied from the statement or the email, since the check refuses any number
that ``figures`` does not declare. Neither predicts a decision or takes sides (CLAUDE.md rule 13), and neither uses a
semicolon (rule 14). ``problems`` checks a file before it is saved, and ``scripts/check_reading.py`` runs it.
"""

from __future__ import annotations

import json
from pathlib import Path

from chilometro.mail import guard

KINDS = ("ipc", "imacec", "empleo", "pib", "rpm")
MIN_PARAGRAPHS, MAX_PARAGRAPHS = 1, 3
MAX_CHARS = 480  # a paragraph: two or three sentences


def part(kind: str) -> str:
    """The text a kind takes: 'statement' for a policy meeting, 'reading' for a data release."""
    return "statement" if kind == "rpm" else "reading"


def problems(raw, kind: str) -> list[str]:
    """What is wrong with a reading file's content for an email of ``kind`` (empty when the email may use it)."""
    if kind not in KINDS:
        return [f"kind {kind!r} is not among {', '.join(KINDS)}"]
    if not isinstance(raw, dict):
        return ["not an object"]
    name = part(kind)
    out = [f"{key}: not for this kind of email" for key in raw if key != name]
    body = raw.get(name)
    if not isinstance(body, dict):
        return out + [f"no {name}"]
    figures = body.get("figures")
    if name == "reading" and figures is not None:
        out.append("reading: no figures (a reading uses only the email's own)")
    if name == "statement" and not isinstance(figures, dict):
        out.append("statement: figures must map each language to the numbers its text uses")
        figures = {}
    for lang in ("es", "en"):
        paragraphs = body.get(lang)
        if not isinstance(paragraphs, list) or not paragraphs or \
                not all(isinstance(p, str) and p.strip() for p in paragraphs):
            out.append(f"{name} ({lang}): a list of paragraphs, none empty")
            continue
        if not MIN_PARAGRAPHS <= len(paragraphs) <= MAX_PARAGRAPHS:
            out.append(f"{name} ({lang}): {len(paragraphs)} paragraphs, expected {MIN_PARAGRAPHS} to {MAX_PARAGRAPHS}")
        declared = None
        if name == "statement":
            declared = [str(x) for x in (figures or {}).get(lang, [])] if isinstance(figures, dict) else []
        for n, text in enumerate(paragraphs, 1):
            if len(text) > MAX_CHARS:
                out.append(f"{name} ({lang}), paragraph {n}: {len(text)} characters, at most {MAX_CHARS}")
            for problem in guard.problems(text, declared):
                out.append(f"{name} ({lang}), paragraph {n}: {problem}")
    return out


def load(path, kind: str, lang: str) -> tuple[list[str], list[str]]:
    """The paragraphs in ``lang`` and the figures they declare, ([], []) without a file or with one that fails
    ``problems`` (the email then goes without the text)."""
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return [], []
    if problems(raw, kind):
        return [], []
    body = raw[part(kind)]
    figures = body.get("figures") or {}
    return [p.strip() for p in body[lang]], [str(x) for x in figures.get(lang, [])] if isinstance(figures, dict) else []


def check_file(path, kind: str) -> list[str]:
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        return [f"cannot read {path}: {type(err).__name__}"]
    return problems(raw, kind)


__all__ = ["KINDS", "MAX_CHARS", "check_file", "load", "part", "problems"]
