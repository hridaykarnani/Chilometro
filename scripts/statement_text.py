"""A monetary policy meeting's statement as the private archive holds it, for writing the release email's summary
(chilometro/mail/reading.py) without asking the Banco Central's site again.

Usage:  python scripts/statement_text.py YYYY-MM-DD                  the archive folder that holds the statement
        python scripts/statement_text.py YYYY-MM-DD --archive PATH   the statement, from a clone of the archive

The meeting's statement address comes from data/bcch/rpm.csv (the pulls read each statement and archive it raw in
<owner>/chilometro-vintages). The first form prints the folder to fetch from the archive, so a clone can check out that
folder alone. The second reads the latest file in it and prints the decision, the votes, when the minutes come out and
the statement's reasoning, a paragraph a line.
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd

from chilometro.rpm import parse_statement, parse_statement_text, pdf_text, vote_text
from chilometro.web import SOURCE, _decode, archive_key

RPM = ROOT / "data" / "bcch" / "rpm.csv"


def statement_url(day: str, table: Path = RPM) -> str:
    """The statement's address for the meeting on ``day``, "" when the table has no such meeting."""
    if not table.exists():
        return ""
    rows = pd.read_csv(table, dtype=str)
    found = rows[rows["date"] == day]
    return str(found.iloc[-1]["url"]) if not found.empty and isinstance(found.iloc[-1]["url"], str) else ""


def folder(url: str) -> str:
    """The archive folder that holds an address's raw files (chilometro.web.fetch archives them there)."""
    return f"{SOURCE}/{archive_key(url)}"


def text(root: Path, url: str, day: str) -> str:
    """The statement in the archive at ``root``: the decision, the votes, the minutes' date and the reasoning."""
    raws = sorted((root / folder(url)).glob("*.raw.gz"))
    if not raws:
        return ""
    content = gzip.decompress(raws[-1].read_bytes())
    meta = raws[-1].with_name(raws[-1].name.replace(".raw.gz", ".meta.json"))
    if meta.exists() and json.loads(meta.read_text(encoding="utf-8")).get("meta", {}).get("url", url) != url:
        return ""
    if content[:5] == b"%PDF-":
        statement = parse_statement_text(pdf_text(content), url, pd.Timestamp(day))
    else:
        statement = parse_statement(_decode(content), url)
    if statement is None:
        return ""
    lines = [f"Comunicado de la Reunión de Política Monetaria del {day}: {url}",
             f"Decisión: {statement.action} {statement.change_bp:+d} pb, TPM {statement.level}%"]
    if statement.votes:
        lines.append(f"Votos: {vote_text(statement.votes)}")
    elif statement.unanimous:
        lines.append("Votos: unánime")
    if statement.minutes_at is not None:
        lines.append(f"Minuta: {statement.minutes_at:%Y-%m-%d %H:%M}")
    return "\n".join([*lines, "", *statement.paragraphs])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("day", help="the meeting's day, YYYY-MM-DD, as data/bcch/rpm.csv dates it")
    parser.add_argument("--archive", help="a clone of the private archive with the statement's folder checked out")
    args = parser.parse_args(argv)
    url = statement_url(args.day)
    if not url:
        print(f"No statement for {args.day} in data/bcch/rpm.csv.")
        return 1
    if not args.archive:
        print(folder(url))
        return 0
    found = text(Path(args.archive), url, args.day)
    if not found:
        print(f"The statement of {args.day} is not in {args.archive}/{folder(url)}.")
        return 1
    print(found)
    return 0


if __name__ == "__main__":
    sys.exit(main())
