"""The email's charts as PNG files, drawn by the site's own export (site/static/charts.js, ``chilometroChartImage``): the
chart as the page shows it, with its caption, legend and the site's name and address, at twice the size. The panel's title
is left out of the image, since the email prints it as text right above.

The built site (scripts/build_site.py) is served from a local address and opened in headless Chrome or Chromium through
Playwright, which the mail workflow installs. GitHub's runners come with Google Chrome, so no browser is downloaded.
"""

from __future__ import annotations

import base64
import functools
import http.server
import json
import re
import threading
from contextlib import contextmanager
from pathlib import Path

from chilometro.site.fmt import SITE

WIDTH = 720  # the browser's width: the site's one-column layout, so a chart is about as wide as the email
# A decomposition (stacked bars by part, the total a line) shows its last three years in every email, so its bars stay
# legible in a narrow image. Other charts keep their own opening view unless a figure sets its years.
STACK_YEARS = 3
SPEC = re.compile(r'<script type="application/json" class="chart-spec">(.*?)</script>', re.S)


def spec_of(site_dir: str | Path, slug: str, target: str) -> dict | None:
    """The spec of the chart whose body has the id ``target`` ("es-chart-cpi-contributions") on the built page, as
    the page carries it beside the body, or None."""
    path = Path(site_dir) / slug / "index.html" if slug else Path(site_dir) / "index.html"
    try:
        page = path.read_text(encoding="utf-8")
    except OSError:
        return None
    at = page.find(f'id="{target}"')
    found = SPEC.search(page, at) if at >= 0 else None
    if found is None:
        return None
    try:
        return json.loads(found.group(1))
    except ValueError:
        return None


def window_years(spec: dict | None, years: int = 0) -> int:
    """How many of its last years a chart's image shows: ``years`` when the figure sets them, STACK_YEARS for a
    decomposition, else 0 (the chart's own opening view). The page's script only narrows a chart's view."""
    if years:
        return years
    kinds = {s.get("kind") for s in (spec or {}).get("series", []) if isinstance(s, dict)}
    return STACK_YEARS if "stack" in kinds else 0


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):  # no request log in the build output
        pass


@contextmanager
def serve(root: Path):
    """The built site at a local address, for the browser."""
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quiet, directory=str(root)))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/"
    finally:
        server.shutdown()


QUIET = ["--disable-background-networking", "--disable-component-update", "--disable-sync", "--no-first-run",
         "--disable-default-apps"]  # the browser only reads the local site


def _launch(playwright):
    try:
        return playwright.chromium.launch(channel="chrome", args=QUIET)
    except Exception:  # noqa: BLE001 - no Chrome installed: Playwright's own Chromium, if it was downloaded
        return playwright.chromium.launch(args=QUIET)


def draw(site_dir: str | Path, charts: list[tuple], out_dir: str | Path, timeout_ms: int = 20000
         ) -> dict[tuple[str, str], Path]:
    """Draw each (language, page, chart id) of ``charts`` from the built site in ``site_dir`` into ``out_dir`` as
    <chart id>-<language>.png. A fourth element, a number of years, draws only the chart's last years, and a
    decomposition draws its last STACK_YEARS without one (``window_years``). Returns {(language, chart id): path} for
    the charts drawn; a chart the page lacks is left out."""
    from playwright.sync_api import sync_playwright

    site_dir, out_dir = Path(site_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    drawn: dict[tuple[str, str], Path] = {}
    with serve(site_dir) as base, sync_playwright() as p:
        browser = _launch(p)
        page = browser.new_page(viewport={"width": WIDTH, "height": 1000}, device_scale_factor=1)
        for item in charts:
            lang, slug, cid = item[:3]
            years = item[3] if len(item) > 3 else 0
            url = base + (f"{slug}/" if slug else "") + ("?lang=en" if lang == "en" else "")
            page.goto(url, wait_until="load")
            page.wait_for_function("typeof window.chilometroChartImage === 'function'", timeout=timeout_ms)
            target = f"{lang}-{cid}"
            if not page.locator(f"#{target}").count():
                continue  # the chart is not on the page (its data are missing): no image
            # The address's hash shows the chart's view, as a reader's link to it does (charts.js, goToHash): a chart
            # that is not a switch's first view is drawn only once shown.
            page.evaluate("id => { location.hash = id; }", target)
            page.wait_for_selector(f"#{target} svg", state="attached", timeout=timeout_ms)
            page.evaluate("id => document.getElementById(id).scrollIntoView()", target)
            years = window_years(spec_of(site_dir, slug, target), years)
            if years:
                page.evaluate("([id, n]) => window.ChilometroCharts.view(document.getElementById(id)"
                              ".closest('figure.chart'), n)", [target, years])
            address = (SITE + (f"{slug}/" if slug else "")).split("://", 1)[1]
            # No panel title in the image: the email prints it right above.
            data = page.evaluate("([id, where]) => window.chilometroChartImage(id, where, {title: false})",
                                 [target, address])
            if not data or "," not in data:
                continue
            path = out_dir / f"{cid}-{lang}.png"
            path.write_bytes(base64.b64decode(data.split(",", 1)[1]))
            drawn[(lang, cid)] = path
        browser.close()
    return drawn
