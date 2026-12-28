"""Offline tests for the reader API (chilometro/mail/readers.py): an in-memory table and a fake mailer stand in for
DynamoDB and SES. Every address here is made up (example.com, example.org)."""

import base64
import json
import re

import pytest

from chilometro.mail import readers
from chilometro.mail.readers import Config, MemoryStore, handler, links, load_lists, normalize

T0 = 1_798_000_000.0  # a fixed moment (2026-12-23, UTC)
LISTS = {"semana": {"key": "semana", "status": "active", "name_es": "Datos de la semana", "name_en": "This week's data",
                    "when_es": "Los sábados", "when_en": "Saturdays", "about_es": "x", "about_en": "y"},
         "cierre": {"key": "cierre", "status": "active", "name_es": "Cierre del día", "name_en": "The close",
                    "when_es": "x", "when_en": "y", "about_es": "x", "about_en": "y"}}
CONFIG = Config(table="t", sender="Chilómetro <datos@chilometro.example.org>", reply_to="me@example.com", config_set="chilometro",
                site="https://chilometro.cl/", tester="tester@example.com", daily_cap=300)


class FakeMailer:
    def __init__(self):
        self.sent = []

    def send(self, to, subject, text, page):
        self.sent.append({"to": to, "subject": subject, "text": text, "html": page})


def event(path, body=None, method="POST", form=False, query=""):
    headers = {"content-type": "application/x-www-form-urlencoded" if form else "application/json"}
    if form:
        from urllib.parse import urlencode

        raw = urlencode(body or {}, doseq=True)
    else:
        raw = json.dumps(body or {})
    return {"rawPath": path, "rawQueryString": query, "headers": headers, "body": raw, "isBase64Encoded": False,
            "requestContext": {"http": {"method": method}}}


def call(store, mailer, ev, now=T0, config=CONFIG):
    return handler(ev, None, store=store, mailer=mailer, config=config, lists=LISTS, now=now)


def body(response):
    return json.loads(response["body"])


def token_in(text):
    return re.search(r"#t=([A-Za-z0-9_-]{16}\.[A-Za-z0-9_-]{32})", text).group(1)


def subscribed(store, mailer, email="ana@example.com", lang="es", lists=("semana",), now=T0):
    call(store, mailer, event("/subscribe", {"email": email, "lang": lang, "lists": list(lists)}), now=now)
    t = token_in(mailer.sent[-1]["text"])
    assert body(call(store, mailer, event("/confirm", {"t": t}), now=now + 60))["ok"]
    return t


def test_normalize_and_lists():
    assert normalize("  Ana.Perez+lat@Example.COM ") == "ana.perez+lat@example.com"
    for bad in ("", "ana", "ana@", "@example.com", "ana@example", "a b@example.com", "ana@exa mple.com", None, 3):
        assert normalize(bad) is None
    assert readers.names(LISTS, ["semana", "cierre"], "es") == "Datos de la semana y Cierre del día"
    assert readers.names(LISTS, ["cierre", "semana"], "en") == "This week's data and The close"  # the file's order


def test_the_repositorys_lists_and_their_groups():
    lists = load_lists()  # the repository's registry/mail_lists.csv: offered lists, the group row left out
    assert list(lists) == ["semana", "ipc", "imacec", "empleo", "pib", "rpm", "cierre"]
    assert lists["semana"]["status"] == "active" and lists["semana"]["checked"] == "yes"
    assert {lists[k]["status"] for k in ("ipc", "imacec", "empleo", "pib", "rpm", "cierre")} == {"soon"}
    assert lists["ipc"]["group_es"] == "Al publicarse" and "group_es" not in lists["cierre"]
    assert list(readers.load_groups()) == ["publicaciones"]
    for row in readers._list_rows():  # every text in both languages, none with a semicolon
        for field in ("name", "label", "when", "about"):
            assert bool(row[f"{field}_es"]) == bool(row[f"{field}_en"]), (row["key"], field)
            assert ";" not in row[f"{field}_es"] + row[f"{field}_en"]
    assert readers.names(lists, ["ipc", "semana", "imacec"], "es") == "Datos de la semana y Al publicarse (IPC e Imacec)"
    assert readers.names(lists, ["ipc", "semana", "imacec"], "en") == "This week's data and On release (CPI and IMACEC)"
    assert readers.names(lists, ["cierre", "imacec", "ipc"], "es") == "Al publicarse (IPC e Imacec) y Cierre de mercados"
    assert readers.names(lists, ["rpm"], "es") == "Al publicarse (Reunión de Política Monetaria)"
    assert readers.joined(["A", "IPC"], "es") == "A e IPC" and readers.joined(["A", "hielo"], "es") == "A y hielo"


def test_a_list_offered_before_its_first_email_can_be_chosen_but_not_a_group():
    store, mailer, lists = MemoryStore(), FakeMailer(), load_lists()
    ask = lambda chosen: handler(event("/subscribe", {"email": "ana@example.com", "lang": "es", "lists": chosen}),
                                 None, store=store, mailer=mailer, config=CONFIG, lists=lists, now=T0)
    assert body(ask(["publicaciones"])) == {"ok": False, "state": "elige"}  # a heading, not a list
    assert body(ask(["ipc", "cierre", "semana"]))["ok"]
    reader = store.by_email("ana@example.com")
    assert reader["lists"] == ["ipc", "cierre", "semana"] and len(mailer.sent) == 1
    assert "Datos de la semana, Al publicarse (IPC) y Cierre de mercados" in mailer.sent[0]["text"]


def test_sign_up_by_form_sends_a_confirmation_and_redirects_back():
    store, mailer = MemoryStore(), FakeMailer()
    r = call(store, mailer, event("/subscribe", {"email": "Ana@Example.com", "lang": "es", "lists": ["semana"],
                                                 "sitio": ""}, form=True))
    assert r["statusCode"] == 303
    assert r["headers"]["location"] == "https://chilometro.cl/correo/?estado=revisa"
    (reader,) = store.items.values()
    assert reader["email"] == "ana@example.com" and reader["status"] == "pending" and reader["lists"] == ["semana"]
    assert reader["consent"] == readers.CONSENT and reader["expires"] == int(T0) + 7 * 86400
    (mail,) = mailer.sent
    assert mail["to"] == "ana@example.com" and mail["subject"] == "Confirma tu suscripción a Chilómetro"
    assert "Datos de la semana" in mail["text"] and ";" not in mail["text"]
    assert f"https://chilometro.cl/correo/confirmar/#t={reader['id']}.{reader['token']}" in mail["text"]
    assert "Confirmar la suscripción" in mail["html"]
    # In English, the confirmation and the redirect are in English too.
    r = call(store, mailer, event("/subscribe", {"email": "bo@example.com", "lang": "en", "lists": "semana"}, form=True))
    assert r["headers"]["location"].endswith("/correo/?lang=en&estado=revisa")
    assert mailer.sent[-1]["subject"] == "Confirm your Chilómetro subscription"
    assert "/correo/confirmar/?lang=en#t=" in mailer.sent[-1]["text"]


def test_sign_up_refuses_bad_input_and_ignores_bots():
    store, mailer = MemoryStore(), FakeMailer()
    assert body(call(store, mailer, event("/subscribe", {"email": "not an address", "lists": ["semana"]}))) == \
        {"ok": False, "state": "invalido"}
    assert body(call(store, mailer, event("/subscribe", {"email": "ana@example.com", "lists": ["nope"]}))) == \
        {"ok": False, "state": "elige"}
    r = call(store, mailer, event("/subscribe", {"email": "ana@example.com", "lists": ["semana"], "sitio": "x"}, form=True))
    assert r["headers"]["location"].endswith("estado=revisa")  # the same answer, nothing stored or sent
    assert not store.items and not mailer.sent


def test_confirm_activates_marks_the_tester_and_refuses_bad_tokens():
    store, mailer = MemoryStore(), FakeMailer()
    t = subscribed(store, mailer, email="tester@example.com")
    (reader,) = store.items.values()
    assert reader["status"] == "active" and reader["tester"] is True and "expires" not in reader
    assert body(call(store, mailer, event("/confirm", {"t": t})))["ok"]  # twice is fine
    rid, secret = t.split(".")
    for bad in (f"{rid}.{'A' * 32}", "short.token", "", None, f"{'B' * 16}.{secret}"):
        assert body(call(store, mailer, event("/confirm", {"t": bad}))) == {"ok": False, "error": "invalid"}


def test_an_active_address_gets_its_preferences_link_and_the_same_answer():
    store, mailer = MemoryStore(), FakeMailer()
    t = subscribed(store, mailer)
    answer = call(store, mailer, event("/subscribe", {"email": "ana@example.com", "lists": ["semana"]}), now=T0 + 3600)
    assert body(answer) == {"ok": True, "state": "revisa"}
    assert mailer.sent[-1]["subject"] == "Tu suscripción a Chilómetro"
    assert f"/correo/preferencias/#t={t}" in mailer.sent[-1]["text"]
    assert next(iter(store.items.values()))["status"] == "active"


def test_the_form_cannot_flood_an_address_or_the_day():
    store, mailer = MemoryStore(), FakeMailer()
    ask = lambda email, now: call(store, mailer, event("/subscribe", {"email": email, "lists": ["semana"]}), now=now)
    ask("ana@example.com", T0)
    ask("ana@example.com", T0 + 60)  # within ten minutes: no second email
    assert len(mailer.sent) == 1
    ask("ana@example.com", T0 + 11 * 60)
    ask("ana@example.com", T0 + 22 * 60)
    ask("ana@example.com", T0 + 33 * 60)  # a fourth the same day: refused
    assert len(mailer.sent) == 3
    small = Config(**{**CONFIG.__dict__, "daily_cap": 1})
    store, mailer = MemoryStore(), FakeMailer()
    call(store, mailer, event("/subscribe", {"email": "a@example.com", "lists": ["semana"]}), config=small)
    call(store, mailer, event("/subscribe", {"email": "b@example.com", "lists": ["semana"]}), config=small)
    assert len(mailer.sent) == 1


def test_preferences_save_leave_and_come_back():
    store, mailer = MemoryStore(), FakeMailer()
    t = subscribed(store, mailer, lists=("semana", "cierre"))
    got = body(call(store, mailer, event("/prefs", {"t": t})))
    assert got == {"ok": True, "email": "ana@example.com", "lang": "es", "status": "active", "lists": ["semana", "cierre"]}
    assert body(call(store, mailer, event("/save", {"t": t, "lists": ["cierre"], "lang": "en"}))) == \
        {"ok": True, "status": "active", "lang": "en", "lists": ["cierre"]}
    assert body(call(store, mailer, event("/save", {"t": t, "lists": []})))["status"] == "unsubscribed"
    assert body(call(store, mailer, event("/prefs", {"t": t})))["lists"] == []
    assert body(call(store, mailer, event("/save", {"t": t, "lists": ["semana"]})))["status"] == "active"


def test_unsubscribe_from_one_list_or_all_and_old_confirmations_expire():
    store, mailer = MemoryStore(), FakeMailer()
    t = subscribed(store, mailer, lists=("semana", "cierre"))
    assert body(call(store, mailer, event("/unsubscribe", {"t": t, "list": "semana"}))) == \
        {"ok": True, "status": "active", "lists": ["cierre"]}
    assert body(call(store, mailer, event("/unsubscribe", {"t": t, "all": True}))) == \
        {"ok": True, "status": "unsubscribed", "lists": []}
    assert body(call(store, mailer, event("/confirm", {"t": t}))) == {"ok": False, "error": "expired"}


def test_one_click_unsubscribe_and_the_browser_redirect():
    store, mailer = MemoryStore(), FakeMailer()
    t = subscribed(store, mailer)
    r = call(store, mailer, event(f"/u/{t}", method="GET", query="list=semana"))
    assert r["statusCode"] == 303 and r["headers"]["location"].endswith(f"/correo/baja/#t={t}&l=semana")
    assert next(iter(store.items.values()))["status"] == "active"  # a GET changes nothing
    ev = event(f"/u/{t}", query="list=semana", form=True, body={"List-Unsubscribe": "One-Click"})
    assert body(call(store, mailer, ev)) == {"ok": True, "status": "unsubscribed", "lists": []}
    assert call(store, mailer, event("/u/nonsense", query="list=semana"))["statusCode"] == 400


def test_delete_erases_the_reader():
    store, mailer = MemoryStore(), FakeMailer()
    t = subscribed(store, mailer)
    assert body(call(store, mailer, event("/delete", {"t": t}))) == {"ok": True, "status": "deleted"}
    assert not store.items


def test_bounces_and_complaints_take_addresses_off_the_lists():
    store, mailer = MemoryStore(), FakeMailer()
    subscribed(store, mailer, email="ana@example.com")
    subscribed(store, mailer, email="bo@example.com", now=T0 + 7200)
    subscribed(store, mailer, email="cy@example.com", now=T0 + 9000)

    def sns(message):
        return {"Records": [{"EventSource": "aws:sns", "Sns": {"Message": json.dumps(message)}}]}

    bounce = {"eventType": "Bounce", "bounce": {"bounceType": "Permanent",
                                                "bouncedRecipients": [{"emailAddress": "Ana@Example.com"}]}}
    soft = {"eventType": "Bounce", "bounce": {"bounceType": "Transient",
                                              "bouncedRecipients": [{"emailAddress": "cy@example.com"}]}}
    complaint = {"notificationType": "Complaint",
                 "complaint": {"complainedRecipients": [{"emailAddress": "Bo <bo@example.com>"}]}}
    assert handler(sns(bounce), None, store=store, config=CONFIG, now=T0)["changed"] == 1
    assert handler(sns(soft), None, store=store, config=CONFIG, now=T0)["changed"] == 0
    assert handler(sns(complaint), None, store=store, config=CONFIG, now=T0)["changed"] == 1
    status = {r["email"]: (r["status"], r["lists"]) for r in store.items.values()}
    assert status == {"ana@example.com": ("bounced", []), "bo@example.com": ("complained", []),
                      "cy@example.com": ("active", ["semana"])}


def test_links_put_the_token_after_the_hash():
    reader = {"id": "A" * 16, "token": "b" * 32, "lang": "en"}
    got = links("https://chilometro.cl/", "https://abc.lambda-url.us-east-1.on.aws/", reader, "semana")
    t = f"{'A' * 16}.{'b' * 32}"
    assert got == {
        "unsubscribe_list_url": f"https://chilometro.cl/correo/baja/?lang=en#t={t}&l=semana",
        "unsubscribe_all_url": f"https://chilometro.cl/correo/baja/?lang=en#t={t}&todo=1",
        "manage_url": f"https://chilometro.cl/correo/preferencias/?lang=en#t={t}",
        "one_click": f"https://abc.lambda-url.us-east-1.on.aws/u/{t}?list=semana",
    }


def test_errors_answer_plainly_and_log_no_address(capsys):
    class Broken(MemoryStore):
        def by_email(self, email):
            raise RuntimeError(f"cannot reach the table for {email}")

    r = call(Broken(), FakeMailer(), event("/subscribe", {"email": "ana@example.com", "lists": ["semana"]}, form=True))
    assert r["statusCode"] == 303 and r["headers"]["location"].endswith("estado=error")
    out = capsys.readouterr().out
    assert "RuntimeError" in out and "example.com" not in out


def test_requests_read_base64_bodies_and_answer_health():
    raw = base64.b64encode(json.dumps({"t": "x"}).encode()).decode()
    ev = {"rawPath": "/prefs", "headers": {"Content-Type": "application/json"}, "body": raw, "isBase64Encoded": True,
          "requestContext": {"http": {"method": "POST"}}}
    assert body(call(MemoryStore(), FakeMailer(), ev)) == {"ok": False, "error": "invalid"}
    health = {"rawPath": "/health", "requestContext": {"http": {"method": "GET"}}}
    assert body(call(MemoryStore(), FakeMailer(), health)) == {"ok": True}
    assert call(MemoryStore(), FakeMailer(), event("/prefs", method="GET"))["statusCode"] == 405


@pytest.mark.parametrize("kind,lang", [("confirm", "es"), ("confirm", "en"), ("manage", "es"), ("manage", "en")])
def test_the_forms_emails_have_no_semicolons(kind, lang):
    from chilometro.mail.render import visible_text

    subject, text, page = readers.form_email(kind, lang, "https://x.example.org/#t=1", "Datos de la semana",
                                             "https://chilometro.cl/")
    assert ";" not in subject + text + visible_text(page)


def test_the_sender_name_reaches_ses_encoded():
    """SES takes a sender name outside ASCII only as an RFC 2047 encoded word: Chilómetro carries an accent."""

    class FakeSes:
        def __init__(self):
            self.calls = []

        def send_email(self, **kwargs):
            self.calls.append(kwargs)

    ses = FakeSes()
    readers.Mailer(CONFIG, client=ses).send("ana@example.com", "Asunto", "texto", "<p>página</p>")
    sender = ses.calls[0]["FromEmailAddress"]
    assert sender.isascii() and sender.endswith(" <datos@chilometro.example.org>")
    from email.header import decode_header, make_header

    assert str(make_header(decode_header(sender.split(" <")[0]))) == "Chilómetro"
    assert readers.mime_sender("datos@example.org") == "datos@example.org"
    assert ses.calls[0]["ConfigurationSetName"] == "chilometro"


def test_a_confirmation_tells_the_site_who_signed_up(capsys):
    """A first confirmation sends one note to the site's own address, so the owner knows who signs up."""
    import dataclasses

    config = dataclasses.replace(CONFIG, notify="datos@chilometro.example.org")
    store, mailer = MemoryStore(), FakeMailer()
    call(store, mailer, event("/subscribe", {"email": "ana@example.com", "lang": "en", "lists": ["semana", "cierre"]}),
         config=config)
    t = token_in(mailer.sent[-1]["text"])
    assert body(call(store, mailer, event("/confirm", {"t": t}), now=T0 + 60, config=config))["ok"]
    note = mailer.sent[-1]
    assert note["to"] == "datos@chilometro.example.org" and note["subject"] == "Nueva suscripción: ana@example.com"
    assert "ana@example.com confirmó su suscripción" in note["text"] and "dic 2026" in note["text"]
    assert "Correos: Datos de la semana y Cierre del día." in note["text"] and "Idioma: inglés." in note["text"]
    assert ";" not in note["text"] and "ana@example.com" in note["html"]
    sent = len(mailer.sent)
    call(store, mailer, event("/confirm", {"t": t}), now=T0 + 120, config=config)  # a second click is not news
    assert len(mailer.sent) == sent

    class Failing(FakeMailer):
        def send(self, to, subject, text, page):
            if to == config.notify:
                raise RuntimeError(f"cannot send to {to}")
            super().send(to, subject, text, page)

    store, failing = MemoryStore(), Failing()
    call(store, failing, event("/subscribe", {"email": "bea@example.com", "lists": ["semana"]}), config=config)
    t = token_in(failing.sent[-1]["text"])
    assert body(call(store, failing, event("/confirm", {"t": t}), now=T0 + 60, config=config))["ok"]
    out = capsys.readouterr().out
    assert "notify: RuntimeError" in out and "example" not in out
    assert body(call(MemoryStore(), FakeMailer(), event("/confirm", {"t": "x"})))["error"] == "invalid"


def test_the_note_goes_to_the_senders_own_address_unless_set(monkeypatch):
    monkeypatch.setenv("FROM_ADDRESS", "Chilómetro <datos@chilometro.example.org>")
    monkeypatch.delenv("NOTIFY_ADDRESS", raising=False)
    assert Config.from_env().notify == "datos@chilometro.example.org"
    monkeypatch.setenv("NOTIFY_ADDRESS", "Someone@Example.org")
    assert Config.from_env().notify == "someone@example.org"
    assert readers.santiago_time(T0).endswith("(hora de Santiago)") or readers.santiago_time(T0).endswith("(UTC)")
