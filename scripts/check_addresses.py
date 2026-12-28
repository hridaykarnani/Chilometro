"""Check that the site's other addresses lead to it, after each deploy (job `addresses` in site.yml).

Usage:  python3 scripts/check_addresses.py [--site https://chilometro.cl/]

The site is SITE in chilometro/site/fmt.py, read from the file's syntax tree, so the job needs no install: the runner's
own python3 and the standard library. Each address is asked for with its redirects followed one at a time (at most
HOPS) and judged by where it lands:

- the site itself answers 200 where it is;
- its http:// address lands on the site, which GitHub Pages does only with Enforce HTTPS ticked (Settings, Pages);
- its www. address lands on the site;
- the project site under github.io, where the site was until December 27, 2026, lands on the same page of the site
  (GitHub Pages redirects it to the custom domain, keeping the path).

Prints one notice when every address lands where it should, else a warning for each one that does not. It always
exits 0: a missing redirect is fixed in the repository's settings, not a reason to mark the deploy as failed.
"""

from __future__ import annotations

import argparse
import ast
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urljoin, urlsplit

ROOT = Path(__file__).resolve().parents[1]
FMT = ROOT / "chilometro" / "site" / "fmt.py"
OLD = "https://hridaykarnani.github.io/Chilometro/"  # the project site's address before its own domain
PAGE = "mercados/"  # asked for at the old address, to see that the redirect keeps the path
HOPS = 5
TIMEOUT = 20
REDIRECTS = {301, 302, 303, 307, 308}
AGENT = "Chilometro/0.1 (address check)"


def site_address(path: Path = FMT) -> str:
    """SITE as chilometro/site/fmt.py assigns it, read from the file's syntax tree (fmt imports pandas)."""
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if (isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "SITE" for t in node.targets)
                and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)):
            return node.value.value
    raise ValueError(f"no SITE = '...' in {path}")


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # report a redirect instead of following it
        return None


def fetch(url: str) -> tuple[int | None, str]:
    """(status, Location) of one HEAD request, redirects not followed, or (None, why) when it fails."""
    request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": AGENT})
    try:
        with urllib.request.build_opener(_Stay).open(request, timeout=TIMEOUT) as answer:
            return answer.status, ""
    except urllib.error.HTTPError as error:
        return error.code, error.headers.get("Location") or ""
    except (urllib.error.URLError, OSError) as error:
        return None, str(getattr(error, "reason", error))


def landing(url: str, get=None, hops: int = HOPS) -> tuple[int | None, list[str], str]:
    """Follow url's redirects one at a time: the last status, every address on the way (url first) and, when a
    request fails or the redirects go on past HOPS, why."""
    get = get or fetch
    chain = [url]
    for _ in range(hops):
        status, location = get(url)
        if status is None:
            return None, chain, location
        if status in REDIRECTS and location:
            url = urljoin(url, location)
            chain.append(url)
            continue
        return status, chain, ""
    return None, chain, f"more than {hops} redirects"


def addresses(site: str, old: str = OLD, page: str = PAGE) -> list[tuple[str, str]]:
    """(address to ask for, where it should land). A site still under github.io has only itself to check."""
    parts = urlsplit(site)
    if parts.netloc.endswith("github.io"):
        return [(site, site)]
    return [(site, site), (f"http://{parts.netloc}{parts.path}", site),
            (f"https://www.{parts.netloc}{parts.path}", site), (old + page, site + page)]


def check(site: str, get=None, old: str = OLD) -> list[tuple[str, str]]:
    """(level, message): one notice when every address lands where it should, else a warning for each that does not."""
    problems = []
    for asked, expected in addresses(site, old):
        status, chain, why = landing(asked, get)
        end = chain[-1]
        if status == 200 and end == expected:
            continue
        if status is None:
            problems.append(f"{asked} did not answer ({why})")
            continue
        text = f"{asked} answers {status}" if end == asked else f"{asked} leads to {end} ({status})"
        text += f", not {expected}" if end != expected else ""
        if end == expected.replace("https://", "http://", 1):
            text += ": tick Enforce HTTPS in the repository's Settings, Pages"
        problems.append(text)
    if problems:
        return [("warning", text) for text in problems]
    asked = [address for address, _ in addresses(site, old)[1:]]
    if not asked:
        return [("notice", f"{site} answers")]
    return [("notice", f"{site} answers, and {', '.join(asked[:-1])} and {asked[-1]} lead to it")]


def escape(text: str) -> str:
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--site", help="the address to check (default: SITE in chilometro/site/fmt.py)")
    args = parser.parse_args(argv)
    for level, text in check(args.site or site_address()):
        print(f"::{level} title=Addresses::{escape(text)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
