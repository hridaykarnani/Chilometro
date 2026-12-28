"""Check a release email's text written with AI before it is saved (chilometro/mail/reading.py).

Usage:  python scripts/check_reading.py KIND emails/<kind>/<date>/reading.json

KIND is the release email: ipc, imacec, empleo or pib (a reading of the figures) or rpm (a summary of the statement).
Prints what is wrong (both languages, one to three paragraphs of at most 480 characters, no semicolon, no forecast of a
decision, and, in a statement's summary, every number declared in its figures) and exits 1, or prints "ok" and exits 0.
A reading's numbers are checked against the email's own figures when the email is built (scripts/build_email.py).
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from chilometro.mail.reading import check_file


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2:
        print(__doc__)
        return 2
    found = check_file(args[1], args[0])
    if found:
        print("\n".join(found))
        return 1
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
