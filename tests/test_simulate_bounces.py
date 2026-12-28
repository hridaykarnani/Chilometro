"""The mailbox simulator check (scripts/simulate_bounces.py), offline: the API and the table are stand-ins, and the
SNS events are made up in the shape SES sends them (synthetic)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from chilometro.mail import readers
from chilometro.mail.readers import MemoryStore

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("simulate_bounces", ROOT / "scripts" / "simulate_bounces.py")
simulate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(simulate)


def event(kind: str, email: str) -> dict:
    if kind == "bounce":
        message = {"eventType": "Bounce", "bounce": {"bounceType": "Permanent",
                                                     "bouncedRecipients": [{"emailAddress": email}]}}
    else:
        message = {"eventType": "Complaint", "complaint": {"complainedRecipients": [{"emailAddress": email}]}}
    return {"Records": [{"Sns": {"Message": json.dumps(message)}}]}


def test_both_test_addresses_end_on_no_list(monkeypatch, capsys):
    store = MemoryStore()
    monkeypatch.setattr(simulate, "Store", lambda table: store)
    monkeypatch.setattr(simulate, "POLL", 0)

    def fake_subscribe(api, email):  # the API keeps a pending reader, then SES reports what the simulator did
        store.put(readers.new_reader(email, "es", ["semana"], 0.0))
        readers.on_events(event(email.split("+")[0], email), store, 1.0)
        return {"ok": True, "state": "revisa"}

    monkeypatch.setattr(simulate, "subscribe", fake_subscribe)
    assert simulate.main(["--api", "https://api.example.org/", "--table", "t", "--label", "x", "--wait", "5"]) == 0
    out = capsys.readouterr().out
    assert "bounce: bounced" in out and "complaint: complained" in out
    assert "::notice title=Mailbox simulator::" in out and "@" not in out  # outcomes by kind, no addresses


def test_a_missing_event_fails_the_check(monkeypatch, capsys):
    store = MemoryStore()
    monkeypatch.setattr(simulate, "Store", lambda table: store)
    monkeypatch.setattr(simulate, "POLL", 0)

    def no_events(api, email):
        store.put(readers.new_reader(email, "es", ["semana"], 0.0))
        return {"ok": True, "state": "revisa"}

    monkeypatch.setattr(simulate, "subscribe", no_events)
    assert simulate.main(["--api", "https://api.example.org/", "--table", "t", "--label", "x", "--wait", "0"]) == 1
    assert "::error title=Mailbox simulator::" in capsys.readouterr().out
