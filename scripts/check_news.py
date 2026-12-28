"""Check the evening close's news file before it is saved (chilometro/mail/news.py).

Usage:  python scripts/check_news.py emails/cierre/<date>/news.json

Prints what is wrong (three to five items, at least one on world markets, both languages, an https link of a listed
outlet, at most 320 characters, no semicolon, no forecast of a decision, every number declared in the item's
figures) and exits 1, or prints "ok" and exits 0.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from chilometro.mail.news import check_file


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print(__doc__)
        return 2
    found = check_file(args[0])
    if found:
        print("\n".join(found))
        return 1
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
