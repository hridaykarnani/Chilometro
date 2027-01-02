"""Update the EMBIG sovereign spreads (Chile and its peers) from Peru's central bank into data/bcrp/embig.csv.

Usage:  python scripts/pull_bcrp.py
Runs with the morning pull and task bcrp. Reads the codes in use since 2016 up to today and the older codes for
1998-2015, archives each raw answer under data/vintages/web/ before reading it, joins them (chilometro/bcrp.py)
and writes the file only when it changes. Prints the latest spreads and how the old and new codes agree where both
exist. A new history that differs wholesale from the file's on the days both hold (chilometro.bcrp.changed_history)
is not written: the run warns and the file stays as it was. If the BCRP truly revised the history, delete
data/bcrp/embig.csv in a commit and the next run writes it again.
"""

from __future__ import annotations

import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from chilometro.bcrp import EMBIG, api_url, changed_history, parse, splice  # noqa: E402
from chilometro.vintage import VintageStore  # noqa: E402
from chilometro.web import fetch  # noqa: E402

OUT = ROOT / "data" / "bcrp" / "embig.csv"
SOURCE = ROOT / "data" / "bcrp" / "source.json"


def main() -> int:
    store = VintageStore(ROOT / "data" / "vintages")
    new_codes = [row[3] for row in EMBIG]
    old_codes = [row[4] for row in EMBIG]
    today = date.today().isoformat()
    new_url, old_url = api_url(new_codes, "2016-01-01", today), api_url(old_codes, "1998-01-01", "2016-01-15")
    new = fetch(new_url, store)
    old = fetch(old_url, store)
    if new.status != 200 or old.status != 200:
        print(f"BCRP answered HTTP {new.status} and {old.status}; the file was left as it was.")
        return 1
    fresh, before = parse(new.content, new_codes), parse(old.content, old_codes)
    both = fresh.index.intersection(before.index)
    for key, es, _, code_new, code_old in EMBIG:
        if code_new in fresh and code_old in before and len(both):
            gap = (fresh.loc[both, code_new] - before.loc[both, code_old]).abs().max()
            print(f"{es}: old and new codes differ by at most {gap:.2f} bp on {len(both)} common days")
    frame = splice(fresh, before)
    if frame.empty or "chile" not in frame or frame["chile"].dropna().empty:
        print("No Chile spread in the answer; the file was left as it was.")
        return 1
    if OUT.exists():
        kept = pd.read_csv(OUT, parse_dates=["date"]).set_index("date")
        moved = changed_history(kept, frame.round(4))
        if moved:
            print(f"The answer changes the history of {', '.join(moved)} on many days the file already holds, so it "
                  f"was probably read wrong: the file was left as it was. If the BCRP truly revised it, delete "
                  f"{OUT.relative_to(ROOT)} in a commit and the next run writes it again.")
            return 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    text = frame.round(4).to_csv(date_format="%Y-%m-%d", lineterminator="\n")
    changed = not OUT.exists() or OUT.read_text() != text
    if changed:
        OUT.write_text(text)
        SOURCE.write_text(json.dumps({"updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                      "urls": [new_url, old_url], "rows": len(frame),
                                      "first": frame.index[0].date().isoformat(),
                                      "last": frame.index[-1].date().isoformat()}, indent=1) + "\n")
    last = frame.dropna(subset=["chile"]).iloc[-1]
    when = frame.dropna(subset=["chile"]).index[-1].date()
    print(f"{'Updated' if changed else 'Unchanged'}: {len(frame):,} days, {frame.index[0].date()} to {frame.index[-1].date()}.")
    print(f"Latest ({when}): " + ", ".join(f"{es} {last[key]:.0f} bp" for key, es, *_ in EMBIG if key in last and pd.notna(last[key])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
