"""Where each release email (chilometro/mail/release.py) stands on a day, for the scheduled task that writes their
texts with AI.

Usage:  python scripts/release_status.py [YYYY-MM-DD]

One line per kind (ipc, imacec, empleo, pib, rpm): the calendar's time for a release of that kind on the day ("-"
when the calendar lists none), the day of its latest release the data have from the last four days
(release.RECENT_DAYS), and whether that release's issue and its text are kept in emails/<kind>/<date>/. Then a line
"todo: <kind> <release day>" for each release whose issue is not kept, or "todo: none". The day defaults to today in
Santiago.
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
        line = f"{s.kind}: calendar {s.calendar or '-'}, "
        if s.released is None:
            line += f"no release in the data from the last {release.RECENT_DAYS} days"
        else:
            line += (f"released {s.released:%Y-%m-%d}, kept {'yes' if s.kept else 'no'}, "
                     f"text {'yes' if s.reading else 'no'}")
        print(line)
    todo = [f"{s.kind} {s.released:%Y-%m-%d}" for s in rows if s.todo]
    print("\n".join(f"todo: {x}" for x in todo) if todo else "todo: none")
    return 0


if __name__ == "__main__":
    sys.exit(main())
