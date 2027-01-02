"""Build an email from the site's data: the weekly, "Datos de la semana", the evening close, "Cierre de mercados", or
one of the release emails, "Al publicarse".

Usage:  python scripts/build_email.py [--kind semana|cierre|ipc|imacec|empleo|pib|rpm] [--date YYYY-MM-DD]
                                      [--out emails] [--site _site] [--no-images] [--force]

--kind is the email: "semana" (default), the weekly, "cierre", the evening close, or a release email (ipc, imacec,
empleo, pib, rpm: chilometro.mail.release). --date is the Saturday the weekly goes out (default: the Saturday on or
before today in Santiago), the business day the close is about (default: the business day on or before today in
Santiago; a weekend or a Chilean holiday writes nothing) or the day of the release (default: the latest release of
that kind the data have; a day with no such release writes nothing). The issue is written to
<out>/<kind>/<date>/ (chilometro.mail.archive): the web copies, the emails with each reader's links as placeholders,
the charts as PNG and meta.json. A close reads the day's news from news.json in that folder when the news step wrote
one (chilometro.mail.close), and a release email its text written with AI from reading.json there
(chilometro.mail.reading): the reading of a data release or the summary of a meeting's statement. The charts are drawn from the built site in --site (scripts/build_site.py) by headless
Chrome or Chromium through Playwright; with --no-images, or without a browser, the email goes without them and links
to them. Every email is checked first (chilometro.mail.guard): a semicolon, a forecast of a policy decision or a
number missing from the email's figures stops the build (exit 1) unless --force. Nothing is sent: sending is a
separate step.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import UTC, date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from chilometro.mail import archive, close, guard, release, weekly
from chilometro.mail.render import render, visible_text
from chilometro.site.data import Data
from chilometro.site.pages import santiago


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--kind", choices=["semana", "cierre", *release.KINDS], default="semana",
                        help="semana (the weekly), cierre (the evening close) or a release email")
    parser.add_argument("--date", help="the weekly's Saturday, the close's business day or the release's day, YYYY-MM-DD")
    parser.add_argument("--out", default=str(archive.EMAILS))
    parser.add_argument("--series-dir", default=str(ROOT / "data" / "series"))
    parser.add_argument("--calendar", default=str(ROOT / "registry" / "calendar.csv"))
    parser.add_argument("--site", default=str(ROOT / "_site"), help="the built site, to draw the charts from")
    parser.add_argument("--no-images", action="store_true")
    parser.add_argument("--force", action="store_true", help="write the issue even when a check fails")
    args = parser.parse_args(argv)

    now = datetime.now(UTC)
    today = santiago(now).date()
    kind = args.kind
    if kind == "cierre":
        issue = date.fromisoformat(args.date) if args.date else close.latest_close(today).date()
        if not close.business_day(issue):
            print(f"{issue} is not a business day in Chile: no close.")
            return 0
        web = close.WEB
    elif kind in release.KINDS:
        issue = date.fromisoformat(args.date) if args.date else None  # the latest release: found from the data below
        web = release.web(kind)
    else:
        issue = date.fromisoformat(args.date) if args.date else weekly.latest_issue(today).date()
        web = weekly.WEB
    d = Data(args.series_dir, args.calendar, today=today)
    if kind in release.KINDS:
        found = release.release_of(d, kind, issue)
        if found is None:
            print(f"No {kind} release {'on ' + str(issue) if issue else 'in the data'}: no email.")
            return 0
        issue = found[1].date()
    site = Path(args.site)
    # The built site gives each chart its panel's title and reading, and the issues kept so far say when each chart
    # last went out, so the charts take turns (chilometro.mail.weekly.picks, chilometro.mail.close.chart_of_the_day).
    built = site if (site / "index.html").exists() else None
    if kind == "cierre":
        letters = {lang: close.build_close(d, lang, issue, site=built, emails_dir=Path(args.out)) for lang in ("es", "en")}
    elif kind in release.KINDS:
        letters = {lang: release.build_release(d, lang, kind, issue, site=built, emails_dir=Path(args.out))
                   for lang in ("es", "en")}
    else:
        letters = {lang: weekly.build_weekly(d, lang, issue, site=built, emails_dir=Path(args.out))
                   for lang in ("es", "en")}
    stamp = issue.strftime("%Y-%m-%d")
    folder = archive.issue_dir(Path(args.out), kind, stamp)

    drawn = {}
    wanted = [(lang, p.page, p.cid, p.years) for lang, w in letters.items() for p in w.picks]
    if wanted and not args.no_images:
        if not (site / "index.html").exists():
            print(f"No built site in {site}: the charts are left out (run scripts/build_site.py first).")
        else:
            try:
                from chilometro.mail.images import draw

                drawn = draw(site, wanted, folder / "img")
            except Exception as err:  # noqa: BLE001 - no browser here: the email goes without its charts
                print(f"Charts not drawn ({type(err).__name__}: {err}).")
    for lang, w in letters.items():
        for p in w.picks:
            path = drawn.get((lang, p.cid))
            if path is not None:
                p.image = f"{web}{stamp}/img/{path.name}"

    emails = {lang: render(w) for lang, w in letters.items()}
    webs = {lang: render(w, web_copy=True) for lang, w in letters.items()}
    checks = {}
    for lang, w in letters.items():
        allowed = w.strings()
        found = guard.problems(visible_text(emails[lang].html), allowed) + \
            guard.problems(emails[lang].text, allowed) + \
            guard.problems(visible_text(webs[lang].html), allowed, reader_copy=True)
        checks[lang] = sorted(set(found))
    meta = {
        "kind": kind, "issue": stamp, "built": now.isoformat(timespec="seconds"),
        "data_as_of": d.current_as_of(),
        "subject": {lang: w.subject for lang, w in letters.items()},
        "preheader": {lang: w.preheader for lang, w in letters.items()},
        "web": {lang: w.web_url for lang, w in letters.items()},
        "charts": {lang: [p.cid for p in w.picks if p.image] for lang, w in letters.items()},
        "releases": {lang: [r.title for r in w.releases] for lang, w in letters.items()},
        "news": {lang: len(getattr(w, "news", [])) for lang, w in letters.items()},
        "press": getattr(letters["es"], "press", {}),
        "checks": checks,
        "sent": False,
    }
    failed = {lang: found for lang, found in checks.items() if found}
    if failed and not args.force:
        print(json.dumps({"checks": failed}, ensure_ascii=False, indent=2))
        print("A check failed: nothing written.")
        return 1
    written = archive.write_issue(folder, emails, webs, meta)
    print(f"Wrote {len(written)} files to {folder}")
    if os.environ.get("GITHUB_OUTPUT"):  # the mail workflow's send job reads which issue to send
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as fh:
            fh.write(f"issue={stamp}\n")
    print(f"Subject (es): {meta['subject']['es']}")
    print(f"Subject (en): {meta['subject']['en']}")
    if kind in release.KINDS:
        print(f"Release: {letters['es'].title} ({stamp}), charts: {len(meta['charts']['es'])}")
    else:
        print(f"Releases: {len(letters['es'].releases)}, charts: {len(meta['charts']['es'])}, "
              f"coming: {len(letters['es'].coming)}" + (f", news: {meta['news']['es']}" if kind == "cierre" else ""))
    if kind in ("cierre", "semana"):
        letter = letters["es"]
        rows = [r for g in letter.chile + letter.world for r in g.rows]
        press = [f"{r.label} {r.dated}" for r in rows if r.dated.startswith("(según")]
        shut = [f"{r.label} {r.dated}" for r in rows if r.dated and not r.dated.startswith("(según")]
        print("Rows from a news report: " + (", ".join(press) if press else "none"))
        print("Rows of a market shut on the day: " + (", ".join(shut) if shut else "none"))
        print("Rows left out, no value for the day: " + (", ".join(letter.left_out) if letter.left_out else "none"))
        for note in letter.warnings:
            print(f"::warning title=Press close::{note}")
        if letter.left_out:
            print(f"::warning title=Rows left out::{', '.join(letter.left_out)}: no value for the day")
    return 0


if __name__ == "__main__":
    sys.exit(main())
