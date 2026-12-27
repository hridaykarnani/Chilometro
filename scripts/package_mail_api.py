"""Package the reader API (chilometro/mail/readers.py) for its Lambda function, aws/chilometro-mail.yaml.

Usage:  python scripts/package_mail_api.py --out readers.zip
        python scripts/package_mail_api.py --settings     (for the workflow: ready, role, region, function, api and the site's origin)

The zip holds readers.py, registry/mail_lists.csv as mail_lists.csv, site.txt (the site's address, SITE in
chilometro/site/fmt.py, read without importing that module, so the workflow needs no dependencies) and an index.py that
hands the function's events to readers.handler (the template's placeholder code is index.handler too). The emails'
links follow the site's address, so when the site moves to a domain of its own, changing SITE and pushing redeploys
the API with it. The files get a fixed date, so the same code makes the same zip. The mail-api workflow uploads it
with the GitHub role and checks the API answers.
"""

from __future__ import annotations

import argparse
import ast
import sys
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from chilometro.mail.send import load_settings

INDEX = '"""Lambda entry point: chilometro/mail/readers.py, packaged as readers.py."""\n\nfrom readers import handler  # noqa: F401\n'
STAMP = (2026, 12, 26, 0, 0, 0)
FMT = ROOT / "chilometro" / "site" / "fmt.py"


def site_address(path: Path = FMT) -> str:
    """SITE as chilometro/site/fmt.py assigns it, read from the file's syntax tree (fmt imports pandas)."""
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if (isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "SITE" for t in node.targets)
                and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)):
            site = node.value.value
            if site.startswith("https://") and site.endswith("/"):
                return site
            raise ValueError(f"SITE in {path.name} should be an https address ending in /: {site!r}")
    raise ValueError(f"no SITE = '...' in {path}")


def build(out: Path) -> list[str]:
    files = {
        "index.py": INDEX.encode("utf-8"),
        "readers.py": (ROOT / "chilometro" / "mail" / "readers.py").read_bytes(),
        "mail_lists.csv": (ROOT / "registry" / "mail_lists.csv").read_bytes(),
        "site.txt": (site_address() + "\n").encode("utf-8"),
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in files.items():
            info = zipfile.ZipInfo(name, date_time=STAMP)
            info.external_attr = 0o644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, data)
    return list(files)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", default="readers.zip")
    parser.add_argument("--settings", action="store_true", help="print the settings the workflow needs and stop")
    args = parser.parse_args(argv)
    if args.settings:
        s = load_settings()
        print(f"ready={'true' if s.ready else 'false'}")
        print(f"role={s.role}")
        print(f"region={s.region}")
        print(f"function={s.function}")
        print(f"api={s.api}")
        site = urlsplit(site_address())
        print(f"origin={site.scheme}://{site.netloc}")
        return 0
    names = build(Path(args.out))
    print(f"Wrote {args.out}: {', '.join(names)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
