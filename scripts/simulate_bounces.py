"""Check the reader API's handling of bounces and complaints with the SES mailbox simulator.

Signs up two of the simulator's addresses through the API's /subscribe, as the form on correo/ does: SES rejects the
confirmation email to bounce@simulator.amazonses.com (SMTP 550) and the one to complaint@simulator.amazonses.com draws a
complaint, and reports both through the configuration set's SNS topic. The API (chilometro.mail.readers.on_events) then
takes each address off every list. The script reads the reader table until both carry their status, or gives up after
--wait seconds. Mail to the simulator counts toward no sending quota or bounce and complaint rate, and the simulator's
addresses never enter the account's suppression list. Each run labels the addresses with its own tag
(bounce+<label>@...), so the API's per-address limits never stop a rerun. The test entries keep the time to live of an
unconfirmed sign-up (readers.PENDING_DAYS), so the table forgets them after a week.

Prints the outcome by kind (bounce, complaint), not the addresses, as the sending step does for readers.

Usage:  python scripts/simulate_bounces.py --api <reader API url> [--table chilometro-readers] [--label <tag>]
        [--wait 300]
Needs AWS credentials that may query the reader table (the mail-api workflow assumes the role chilometro-github).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from chilometro.mail.readers import Store  # noqa: E402

SIMULATOR = "simulator.amazonses.com"
EXPECTED = {"bounce": "bounced", "complaint": "complained"}  # the simulator's mailbox -> the status the API sets
POLL = 15  # seconds between two reads of the table


def address(kind: str, label: str) -> str:
    return f"{kind}+{label}@{SIMULATOR}"


def subscribe(api: str, email: str) -> dict:
    """Sign an address up as the form does (JSON body: the API answers {"ok": true, "state": "revisa"})."""
    body = json.dumps({"email": email, "lists": ["semana"], "lang": "es"}).encode()
    request = urllib.request.Request(api.rstrip("/") + "/subscribe", data=body, method="POST",
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as answer:  # noqa: S310 - the API's own https address
        return json.loads(answer.read().decode() or "{}")


def outcome(reader: dict | None) -> tuple[str, int]:
    """The status the table holds for a test address and how many lists it is on."""
    if not reader:
        return "missing", 0
    return str(reader.get("status") or ""), len(reader.get("lists") or [])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--api", required=True)
    parser.add_argument("--table", default="")
    parser.add_argument("--label", default=time.strftime("t%Y%m%d%H%M%S"))
    parser.add_argument("--wait", type=int, default=300)
    args = parser.parse_args(argv)
    table = args.table or json.loads((ROOT / "registry" / "mail.json").read_text(encoding="utf-8"))["table"]
    store = Store(table)
    started = time.time()
    for kind in EXPECTED:
        answer = subscribe(args.api, address(kind, args.label))
        print(f"{kind}: signed up, the API answered {answer.get('state', answer)}")
        if not answer.get("ok"):
            print(f"::error title=Mailbox simulator::the API refused the {kind} test address ({answer})")
            return 1
    pending = dict(EXPECTED)
    seen: dict[str, tuple[str, int, float]] = {}
    while pending and time.time() - started < args.wait:
        time.sleep(POLL)
        for kind in list(pending):
            status, lists = outcome(store.by_email(address(kind, args.label)))
            if status == pending[kind]:
                seen[kind] = (status, lists, time.time() - started)
                del pending[kind]
    failed = False
    for kind, wanted in EXPECTED.items():
        if kind in seen:
            status, lists, after = seen[kind]
            ok = lists == 0
            failed |= not ok
            print(f"{kind}: {status} after {after:.0f} s, on {lists} lists" + ("" if ok else " (should be 0)"))
        else:
            failed = True
            status, lists = outcome(store.by_email(address(kind, args.label)))
            print(f"{kind}: still {status or 'unknown'} after {args.wait} s, expected {wanted}")
    summary = ", ".join(f"{kind} {seen[kind][0]} after {seen[kind][2]:.0f} s, {seen[kind][1]} lists"
                        if kind in seen else f"{kind} no event" for kind in EXPECTED)
    level = "error" if failed else "notice"
    print(f"::{level} title=Mailbox simulator::{summary}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
