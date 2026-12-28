"""Where each release email (chilometro/mail/release.py) stands on a day, for the scheduled task that writes their
texts with AI.

Usage:  python scripts/release_status.py [YYYY-MM-DD]

One line per kind (ipc, imacec, empleo, pib, rpm): the calendar's time for its release that day ("-" when the
calendar lists none), whether the data have the release ("data yes"), and whether its issue and its text are kept in
emails/<kind>/<date>/. The last line, "todo: ...", names the kinds whose release the data have and whose issue is not
kept, or "none". The day defaults to today in Santiago.
"""

from __future__ import annotations

import sys
from datetime import UTC, date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from chilometro.mail import archive, release
from chilometro.site.data import Data
from chilometro.site.pages import santiago


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) > 1 or (args and args[0].startswith("-")):
        print(__doc__)
        return 2
    day = date.fromisoformat(args[0]) if args else santiago(datetime.now(UTC)).date()
    d = Data(ROOT / "data" / "series", ROOT / "registry" / "calendar.csv", today=day)
    rows = release.status(d, day, archive.EMAILS)
    for s in rows:
        print(f"{s.kind}: calendar {s.calendar or '-'}, data {'yes' if s.data else 'no'}, "
              f"kept {'yes' if s.kept else 'no'}, text {'yes' if s.reading else 'no'}")
    todo = [s.kind for s in rows if s.todo]
    print("todo: " + (" ".join(todo) if todo else "none"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
