"""The site's name, subtitle and mark, in one place: the masthead, the footer, page titles, the tab icon.

Where the name has to be plain ASCII it is written Chilometro: the repository (hridaykarnani/Chilometro), the site's
address (https://chilometro.cl/), the Python package (chilometro), file names, browser storage keys,
the calendar's PRODID and the User-Agent of the readers. Everywhere a reader sees it, it is Chilómetro, with the accent.

The mark is a ruler, the country drawn with one: a thin bar graduated like a scale (long ticks at the ends, medium at
the quarters) with the flag's lone star at the middle tick, today's reading. It also reads as a chart's axis with one
data point. Drawn inline in the wordmark's color (white), sized in em so it follows the type. The tab icon puts it on a
burnished-copper square. Colors: burnished copper, chosen among six palettes (December 26, 2026) after a lapis blue
and a calmer flag red. The palettes tried are in research/brand/palettes.md.
"""

from __future__ import annotations

from urllib.parse import quote

from markupsafe import Markup

NAME = "Chilómetro"
SUBTITLE = ("Métricas de la economía chilena", "Metrics of the Chilean economy")
BAND = "#7b3f22"  # the masthead: burnished copper (white text on it: contrast 8.2)
STAR = "#ffffff"

MARK = Markup(
    '<svg class="brand-mark" viewBox="0 0 21 32" aria-hidden="true" focusable="false">'
    '<rect x="2" y="1" width="2.6" height="30" rx="0.4" fill="currentColor"/>'
    '<path d="M4.6 2.20h7M4.6 5.65h3M4.6 9.10h5M4.6 12.55h3M4.6 16h6M4.6 19.45h3M4.6 22.90h5M4.6 26.35h3M4.6 29.80h7" '
    'stroke="currentColor" stroke-width="1.5"/>'
    '<path class="mark-star" d="M16.20 11.40L17.29 14.50L20.57 14.58L17.96 16.57L18.90 19.72L16.20 17.85L13.50 19.72L14.44 16.57L11.83 14.58L15.11 14.50Z" fill="currentColor"/>'
    "</svg>"
)

_ICON = (
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'>"
    f"<rect width='32' height='32' rx='6' fill='{BAND}'/>"
    "<rect x='8' y='4' width='3.6' height='24.8' rx='0.5' fill='white'/>"
    "<path d='M11.6 7h4.6M11.6 11.7h2.6M11.6 16.4h3.4M11.6 21.1h2.6M11.6 25.8h4.6' stroke='white' stroke-width='1.9'/>"
    f"<path d='M21.70 11.40L22.88 14.78L26.46 14.85L23.60 17.02L24.64 20.45L21.70 18.40L18.76 20.45L19.80 17.02L16.94 14.85L20.52 14.78Z' fill='{STAR}'/>"
    "</svg>"
)
FAVICON = "data:image/svg+xml," + quote(_ICON, safe="/:=' ")


def context() -> dict:
    """What the templates use: the name, the mark (inline SVG) and the tab icon."""
    return {"name": NAME, "mark": MARK, "favicon": FAVICON}
