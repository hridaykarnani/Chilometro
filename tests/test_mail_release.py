"""Offline tests for the release emails, "Al publicarse" (chilometro.mail.release). Every series, calendar row and
statement in the synthetic setups is made up for the tests. The last test builds each email from the committed data."""

from pathlib import Path

import pandas as pd
import pytest

from chilometro.mail import guard, release
from chilometro.mail.render import render, visible_text
from chilometro.site.data import Data
from chilometro.site.fmt import EN, ES, F
from chilometro.tidy import write_meta, write_series

ROOT = Path(__file__).resolve().parents[1]
MONTHS = pd.date_range("2024-01-01", "2026-11-01", freq="MS")


def _data(tmp_path, series: dict, calendar: list[dict], today="2026-12-28") -> Data:
    root = tmp_path / "series"
    for key, (values, freq) in series.items():
        write_series(key, values, root)
    meta = pd.DataFrame({"key": list(series), "frequency": [freq for _, freq in series.values()]}).assign(
        **{c: "" for c in ["code", "title_es", "title_en", "first_date", "last_date", "n_obs", "raw_sha256"]})
    meta["changed_at"] = "2026-12-24T22:00:00+00:00"
    write_meta(meta.set_index("key"), root)
    cal = tmp_path / "calendar.csv"
    pd.DataFrame([{"category": "", "url": "", **r} for r in calendar],
                 columns=["date", "time", "source", "category", "release", "url"]).to_csv(cal, index=False)
    return Data(root, cal, today=pd.Timestamp(today).date())


def cpi_setup(tmp_path) -> Data:
    """November's CPI out on Monday, December 7, 2026: +0.6% in the month against an EOF median of +0.4%."""
    monthly = pd.Series([0.3] * (len(MONTHS) - 2) + [0.5, 0.6], index=MONTHS)
    yoy = pd.Series([4.0] * (len(MONTHS) - 2) + [4.5, 4.8], index=MONTHS)
    core = pd.Series([3.0] * (len(MONTHS) - 2) + [3.3, 3.4], index=MONTHS)
    eof = pd.Series([0.3, 0.4], index=pd.to_datetime(["2026-10-12", "2026-11-11"]))
    cal = [{"date": "2026-11-09", "time": "08:00", "source": "INE",
            "release": "Índice de Precios al Consumidor (IPC), período octubre 2026"},
           {"date": "2026-12-07", "time": "08:00", "source": "INE",
            "release": "Índice de Precios al Consumidor (IPC), período noviembre 2026"}]
    return _data(tmp_path, {"cpi_var": (monthly, "MONTHLY"), "cpi_yoy": (yoy, "MONTHLY"),
                            "cpi_core_sv_yoy": (core, "MONTHLY"), "eof_cpi": (eof, "DAILY")}, cal)


def test_the_cpi_email_gives_the_figure_against_the_survey(tmp_path):
    d = cpi_setup(tmp_path)
    assert release.release_of(d, "ipc") == (pd.Timestamp("2026-11-01"), pd.Timestamp("2026-12-07"))
    assert release.release_of(d, "ipc", "2026-11-09") == (pd.Timestamp("2026-10-01"), pd.Timestamp("2026-11-09"))
    assert release.release_of(d, "ipc", "2026-12-08") is None  # no CPI came out that day
    es = release.build_release(d, "es", "ipc")
    assert es.subject == "IPC de noviembre: +0,6% en el mes, sobre el +0,4% esperado"
    assert es.lede[0].startswith("Los precios subieron 0,6% en noviembre, 0,2 puntos más que la mediana de la Encuesta "
                                 "de Operadores Financieros del 11 de noviembre.")
    assert "La inflación en 12 meses subió a 4,8%, desde 4,5% en octubre." in es.lede[0]
    assert es.chips == ["0,2 pp sobre lo esperado", "Publicado por el INE a las 8:00"]
    assert es.columns == ["", "Noviembre", "Esperado", "Octubre"]
    assert es.rows[0].cells == ["+0,6%", "+0,4%", "+0,5%"]
    assert es.kicker == "Al publicarse: IPC" and es.issue == "2026-12-07"
    assert es.web_url == "https://chilometro.cl/correo/ipc/2026-12-07/"
    assert [p.cid for p in es.picks] == [fg.chart for fg in release.KINDS["ipc"].figures]
    en = release.build_release(d, "en", "ipc")
    assert en.subject == "November CPI: +0.6% in the month, above the expected +0.4%"
    assert en.chips == ["0.2 pp above expectations", "Released by INE at 8:00 a.m."]
    assert en.web_url.endswith("/correo/ipc/2026-12-07/en/")
    for w in (es, en):
        page = render(w)
        assert guard.problems(visible_text(page.html), w.strings()) == []
        assert guard.problems(page.text, w.strings()) == []
        assert "{{unsubscribe_list_url}}" in page.html  # the sending step fills each reader's links


def test_a_cpi_as_expected_says_so(tmp_path):
    d = cpi_setup(tmp_path)
    eof = pd.Series([0.3, 0.6], index=pd.to_datetime(["2026-10-12", "2026-11-11"]))
    write_series("eof_cpi", eof, tmp_path / "series")
    d = Data(d.root, tmp_path / "calendar.csv", today=pd.Timestamp("2026-12-28").date())
    es = release.build_release(d, "es", "ipc")
    assert es.subject == "IPC de noviembre: +0,6% en el mes, como se esperaba"
    assert "lo mismo que esperaba la mediana" in es.lede[0] and es.chips[0] == "Como se esperaba"


def jobs_setup(tmp_path) -> Data:
    """The ENE's August-October 2026 quarter out on November 27: INE's published rates differ by 1.6 points (10.0
    against 8.4) where the unrounded ones differ by 1.53 (CLAUDE.md rule 17)."""
    months = MONTHS[MONTHS <= "2026-10-01"]
    rate = pd.Series([8.448] * (len(months) - 1) + [9.977], index=months)
    employed = pd.Series([9386.0] * (len(months) - 1) + [9351.0], index=months)
    cal = [{"date": "2026-11-27", "time": "09:00", "source": "INE",
            "release": "Empleo Nacional, período agosto – octubre 2026"},
           {"date": "2026-12-30", "time": "09:00", "source": "INE",
            "release": "Empleo Nacional, período septiembre – noviembre 2026"}]
    return _data(tmp_path, {"unemployment_nsa": (rate, "MONTHLY"), "employed_nsa": (employed, "MONTHLY")}, cal)


def test_the_jobs_email_compares_with_a_year_earlier_as_ine_does(tmp_path):
    d = jobs_setup(tmp_path)
    es = release.build_release(d, "es", "empleo")
    assert es.subject == "Empleo, ago–oct 2026: desocupación de 10,0%, +1,6 pp en un año"
    assert es.lede[0].startswith("La tasa de desocupación fue 10,0% en el trimestre de agosto a octubre, 1,6 puntos más "
                                 "que un año antes. Los ocupados cayeron 0,4% en 12 meses, 35 mil personas menos.")
    assert es.columns == ["", "ago–oct 2026", "ago–oct 2025", "Cambio"]
    assert es.rows[0].cells == ["10,0%", "8,4%", "+1,6 pp"]
    assert es.next_release == "Próxima publicación: miércoles 30 de diciembre de 2026, 9:00, hora de Santiago."
    en = release.build_release(d, "en", "empleo")
    assert en.next_release == "Next release: Wednesday, December 30, 2026, 9:00 a.m. Santiago time."


def rpm_setup(tmp_path) -> Data:
    """A meeting on Tuesday, December 15, 2026 that raised the rate 25 bp to 4.75% (in force from the 16th), not
    unanimously, with the minority asking for 50 bp, where both surveys expected a hold. The rate last rose in October
    2022."""
    days = pd.bdate_range("2022-09-01", "2026-12-28")
    tpm = pd.Series(10.75, index=days)
    tpm[days >= "2022-10-13"] = 11.25
    tpm[days >= "2023-07-29"] = 10.25
    tpm[days >= "2024-12-18"] = 4.5
    tpm[days >= "2026-12-16"] = 4.75
    eof = pd.Series([4.5, 4.5], index=pd.to_datetime(["2026-11-25", "2026-12-10"]))
    eee = pd.Series([4.5, 4.5], index=pd.to_datetime(["2026-11-01", "2026-12-01"]))
    cal = [{"date": "2026-12-10", "time": "08:30", "source": "BCCh",
            "release": "Encuesta de Expectativas Económicas (EEE)"},
           {"date": "2027-01-26", "time": "18:00", "source": "BCCh",
            "release": "Reunión de Política Monetaria (RPM) - enero 2027"}]
    d = _data(tmp_path, {"tpm": (tpm, "DAILY"), "eof_tpm": (eof, "DAILY"), "eee_tpm_next": (eee, "MONTHLY")}, cal)
    (tmp_path / "bcch").mkdir()
    pd.DataFrame([{"date": "2026-12-15", "action": "hike", "change_bp": 25, "level": 4.75, "unanimous": "no",
                   "dissent_bp": 50}]).to_csv(tmp_path / "bcch" / "rpm.csv", index=False)
    return d


def test_the_meeting_email_gives_the_decision_the_surveys_and_the_vote(tmp_path):
    d = rpm_setup(tmp_path)
    assert release.release_of(d, "rpm") == (pd.Timestamp("2026-12-15"), pd.Timestamp("2026-12-15"))
    es = release.build_release(d, "es", "rpm")
    assert es.subject == "RPM de diciembre: la TPM sube 25 pb, a 4,75%"
    assert es.lede[0] == (
        "El Consejo del Banco Central subió la tasa de política monetaria en 25 puntos base, a 4,75%, su primera alza "
        "desde octubre de 2022. Las medianas de la Encuesta de Expectativas Económicas de diciembre y la Encuesta de "
        "Operadores Financieros del 10 de diciembre esperaban que se mantuviera en 4,50%. La decisión no fue unánime: "
        "la minoría votó por subirla 50 puntos base.")
    assert es.chips == ["+25 pb frente a las encuestas", "Comunicado de las 18:00"]
    assert es.rows[0].label == "TPM decidida, desde el 16 dic" and es.rows[0].cells == ["4,75%"]
    # The next decision closes the dates after the meeting, in place of the next-release line.
    assert es.next_release == "" and [(r.label, r.cells[0]) for r in es.dates] == [
        ("Martes 26 de enero de 2027, 18:00", "Decisión de la próxima reunión")]
    en = release.build_release(d, "en", "rpm")
    assert en.lede[0].endswith("The decision was not unanimous: the minority voted to raise it by 50 basis points.")
    assert en.chips[-1] == "Statement at 6:00 p.m."
    for w in (es, en):
        assert guard.problems(visible_text(render(w).html), w.strings()) == []


def test_the_meeting_email_shows_the_swaps_of_the_meetings_day_or_none(tmp_path):
    """The swaps of the meeting's own day, or no swap rows and a sentence in the note, never an earlier day's rate."""
    d = rpm_setup(tmp_path)
    write_series("spc_90d", pd.Series([4.61, 4.70], index=pd.to_datetime(["2026-12-14", "2026-12-15"])),
                 tmp_path / "series")
    write_series("spc_360d", pd.Series([4.55], index=pd.to_datetime(["2026-12-14"])), tmp_path / "series")
    d = Data(tmp_path / "series", tmp_path / "calendar.csv", today=pd.Timestamp("2026-12-28").date())
    es = release.build_release(d, "es", "rpm")
    swaps = [(r.label, r.cells[0]) for r in es.rows if r.label.startswith("Swap")]
    assert swaps == [("Swap promedio cámara a 90 días, 15 dic", "4,70%")]
    assert es.table_note.endswith("Los swaps de ese día no estaban publicados cuando se armó este correo.")
    write_series("spc_360d", pd.Series([4.55, 4.66], index=pd.to_datetime(["2026-12-14", "2026-12-15"])),
                 tmp_path / "series")
    d = Data(tmp_path / "series", tmp_path / "calendar.csv", today=pd.Timestamp("2026-12-28").date())
    en = release.build_release(d, "en", "rpm")
    assert [r.cells[0] for r in en.rows if r.label.startswith("360-day")] == ["4.66%"]
    assert en.table_note.endswith("which the market sets before the 6:00 p.m. statement.")


def test_the_meeting_email_names_the_votes_and_what_follows(tmp_path):
    """A split decision's vote by name, as the statement gives it (chilometro.rpm.parse_votes, made-up surnames), the
    minutes' day and hour the statement gives, and the calendar's report and next meeting, in order."""
    d = rpm_setup(tmp_path)
    pd.DataFrame([{"date": "2026-12-15", "action": "hike", "change_bp": 25, "level": 4.75, "unanimous": "no",
                   "dissent_bp": 50, "url": "https://www.bcentral.cl/contenido/-/detalle/comunicado-rpm-diciembre-2026",
                   "votes": "Presidenta Rojas +25, Vicepresidente Fuentes +50, Consejero Pérez +25, Consejera Vidal +25",
                   "minutes_at": "2026-12-23 08:30"}]).to_csv(tmp_path / "bcch" / "rpm.csv", index=False)
    with open(tmp_path / "calendar.csv", "a", encoding="utf-8") as fh:
        fh.write("2026-12-16,09:00,BCCh,Política Monetaria,Informe de Política Monetaria (IPoM) - diciembre 2026,\n")
        fh.write("2027-03-31,09:00,BCCh,Política Monetaria,Informe de Política Monetaria (IPoM) - marzo 2027,\n")
    d = Data(d.root, tmp_path / "calendar.csv", today=pd.Timestamp("2026-12-28").date())
    es = release.build_release(d, "es", "rpm")
    assert [(r.label, r.cells[0], r.strong) for r in es.votes] == [
        ("Presidenta Rojas", "Subir 25 pb", False), ("Vicepresidente Fuentes", "Subir 50 pb", True),
        ("Consejero Pérez", "Subir 25 pb", False), ("Consejera Vidal", "Subir 25 pb", False)]
    assert [(r.label, r.cells[0]) for r in es.dates] == [
        ("Miércoles 16 de diciembre, 9:00", "Informe de Política Monetaria"),
        ("Miércoles 23 de diciembre, 8:30", "Minuta de esta reunión"),
        ("Martes 26 de enero de 2027, 18:00", "Decisión de la próxima reunión")]  # the March report comes after it
    assert es.next_release == ""  # the dates end with the next decision
    assert es.lede[0].endswith("La decisión no fue unánime: el Vicepresidente Fuentes votó por subirla 50 puntos base.")
    en = release.build_release(d, "en", "rpm")
    assert en.votes[1].label == "Vice Governor Fuentes" and en.votes[1].cells == ["Raise 50 bp"]
    assert en.lede[0].endswith("The decision was not unanimous: Vice Governor Fuentes voted to raise it by 50 basis "
                               "points.")
    assert en.dates[1].label == "Wednesday, December 23, 8:30 a.m."
    for w in (es, en):
        page = render(w)
        assert guard.problems(visible_text(page.html), w.strings()) == []
        assert "Fuentes" in page.text and w.labels["dates"] in page.text
    # A unanimous decision names no one: no table, the opening says it was unanimous.
    pd.DataFrame([{"date": "2026-12-15", "action": "hike", "change_bp": 25, "level": 4.75, "unanimous": "yes",
                   "votes": ""}]).to_csv(tmp_path / "bcch" / "rpm.csv", index=False)
    assert release.build_release(d, "es", "rpm").votes == []


def _write_reading(folder: Path, body: dict) -> None:
    import json

    folder.mkdir(parents=True, exist_ok=True)
    (folder / "reading.json").write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")


def test_the_text_written_with_ai_shows_and_its_numbers_are_checked(tmp_path):
    """reading.json in the issue's folder (chilometro.mail.reading): the reading shows after the charts, marked as
    written with AI, and the email's check refuses a number the email does not show."""
    d = cpi_setup(tmp_path)
    emails = tmp_path / "emails"
    folder = emails / "ipc" / "2026-12-07"
    _write_reading(folder, {"reading": {
        "es": ["La inflación en 12 meses subió a 4,8%, desde 4,5%.", "El mes subió 0,6%, más de lo esperado."],
        "en": ["Inflation over 12 months rose to 4.8%, from 4.5%.", "Prices rose 0.6% in the month, above expectations."]}})
    es = release.build_release(d, "es", "ipc", emails_dir=emails)
    assert es.reading == ["La inflación en 12 meses subió a 4,8%, desde 4,5%.", "El mes subió 0,6%, más de lo esperado."]
    assert es.footer[1].startswith("Las cifras, la tabla y los gráficos los escribe el código de Chilómetro")
    assert release.build_release(d, "es", "ipc").reading == []  # without the emails' folder, no text
    for w in (es, release.build_release(d, "en", "ipc", emails_dir=emails)):
        page = render(w)
        assert w.labels["reading_tag"] in visible_text(page.html) and w.reading[0] in page.text
        assert guard.problems(visible_text(page.html), w.strings()) == []
    # A number the email does not show is caught by the email's check, since the AI's text is not among its figures.
    _write_reading(folder, {"reading": {"es": ["La inflación llegaría a 7,3%."], "en": ["Inflation reaches 7.3%."]}})
    es = release.build_release(d, "es", "ipc", emails_dir=emails)
    assert any("7,3" in p for p in guard.problems(visible_text(render(es).html), es.strings()))
    # A file that fails its own check is left out.
    _write_reading(folder, {"reading": {"es": ["Subió; mucho."], "en": ["It rose."]}})
    assert release.build_release(d, "es", "ipc", emails_dir=emails).reading == []


def test_reading_files_are_checked():
    from chilometro.mail.reading import problems

    good = {"reading": {"es": ["Subió 0,6%."], "en": ["It rose 0.6%."]}}
    assert problems(good, "ipc") == []
    assert problems(good, "rpm") == ["reading: not for this kind of email", "no statement"]
    assert problems({"reading": {"es": ["Subió 0,6%."]}}, "ipc") == ["reading (en): a list of paragraphs, none empty"]
    assert problems({"reading": {**good["reading"], "figures": {"es": ["0,6%"]}}}, "ipc") == [
        "reading: no figures (a reading uses only the email's own)"]
    found = problems({"reading": {"es": ["Uno.", "Dos.", "Tres.", "Cuatro."], "en": ["El Banco Central subirá la tasa; "
                                                                                    "x" * 480]}}, "imacec")
    assert "reading (es): 4 paragraphs, expected 1 to 3" in found
    assert any("characters, at most 480" in p for p in found) and any("semicolon" in p for p in found)
    assert any("forecast" in p for p in found)
    statement = {"statement": {"es": ["El comunicado dice que la inflación subió a 4,8%."],
                               "en": ["The statement says inflation rose to 4.8%."],
                               "figures": {"es": ["4,8%"], "en": ["4.8%"]}}}
    assert problems(statement, "rpm") == []
    statement["statement"]["figures"] = {"es": [], "en": ["4.8%"]}
    assert problems(statement, "rpm") == ["statement (es), paragraph 1: numbers not in the week's figures: 4,8"]
    assert problems(statement, "otra") == ["kind 'otra' is not among ipc, imacec, empleo, pib, rpm"]


def test_a_meeting_the_statements_table_lacks_comes_from_the_rate(tmp_path):
    """The policy rate reflects a meeting before its statement is read (Data.rpm): the email takes the decision from the
    rate's step the next day and says nothing of the vote."""
    d = rpm_setup(tmp_path)
    (tmp_path / "bcch" / "rpm.csv").unlink()
    with open(tmp_path / "calendar.csv", "a", encoding="utf-8") as fh:
        fh.write("2026-12-15,18:00,BCCh,Política Monetaria,Reunión de Política Monetaria (RPM) - diciembre 2026,\n")
    d = Data(d.root, tmp_path / "calendar.csv", today=pd.Timestamp("2026-12-28").date())
    es = release.build_release(d, "es", "rpm", "2026-12-15")
    assert es.subject == "RPM de diciembre: la TPM sube 25 pb, a 4,75%"
    assert "unánime" not in es.lede[0]


def test_a_decomposition_shows_its_last_three_years_in_every_email(tmp_path):
    """The email's images read each chart's spec from the built page: stacked bars (a decomposition) show their last
    STACK_YEARS, other charts their own opening view, unless a figure sets its years (synthetic page)."""
    import json

    from chilometro.mail.images import STACK_YEARS, spec_of, window_years

    page = tmp_path / "inflacion" / "index.html"
    page.parent.mkdir(parents=True)
    stack = {"series": [{"name": "Energía", "kind": "stack"}, {"name": "IPC", "kind": "total"}], "view": "2021-01-01"}
    line = {"series": [{"name": "IPC", "kind": "line"}]}
    page.write_text(
        '<figure class="chart"><div class="chart-body" id="es-chart-parts"></div><script type="application/json" '
        f'class="chart-spec">{json.dumps(stack)}</script></figure><figure class="chart"><div class="chart-body" '
        f'id="es-chart-line"></div><script type="application/json" class="chart-spec">{json.dumps(line)}</script>'
        "</figure>", encoding="utf-8")
    assert spec_of(tmp_path, "inflacion", "es-chart-parts") == stack
    assert window_years(spec_of(tmp_path, "inflacion", "es-chart-parts")) == STACK_YEARS == 3
    assert window_years(spec_of(tmp_path, "inflacion", "es-chart-line")) == 0
    assert window_years(spec_of(tmp_path, "inflacion", "es-chart-line"), 5) == 5  # a figure's own years win
    assert spec_of(tmp_path, "inflacion", "es-chart-missing") is None and spec_of(tmp_path, "otra", "x") is None


def test_the_day_status_names_the_emails_to_write(tmp_path):
    """scripts/release_status.py: the calendar's time, the latest release the data have from the last few days, and
    whether its issue is kept, so the scheduled task writes each email's text once, also when its day's runs missed
    it."""
    d = cpi_setup(tmp_path)
    emails = tmp_path / "emails"
    rows = {s.kind: s for s in release.status(d, "2026-12-07", emails)}
    ipc = rows["ipc"]
    assert (ipc.calendar, ipc.released, ipc.kept, ipc.todo) == ("8:00", pd.Timestamp("2026-12-07"), False, True)
    assert rows["imacec"].released is None and not rows["imacec"].todo and rows["imacec"].calendar == ""
    later = {s.kind: s for s in release.status(d, "2026-12-11", emails)}["ipc"]
    assert (later.calendar, later.released, later.todo) == ("", pd.Timestamp("2026-12-07"), True)
    assert {s.kind: s for s in release.status(d, "2026-12-12", emails)}["ipc"].released is None
    (emails / "ipc" / "2026-12-07").mkdir(parents=True)
    (emails / "ipc" / "2026-12-07" / "meta.json").write_text("{}", encoding="utf-8")
    rows = {s.kind: s for s in release.status(d, "2026-12-09", emails)}
    assert rows["ipc"].kept and not rows["ipc"].todo and not rows["ipc"].reading


def test_a_statement_is_read_from_the_archive(tmp_path):
    """scripts/statement_text.py: the archive folder for a meeting's statement, then the statement from it (a synthetic
    page in the archive's layout, tests/fixtures/rpm)."""
    import gzip
    import importlib.util
    import json

    spec = importlib.util.spec_from_file_location("statement_text", ROOT / "scripts" / "statement_text.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    url = "https://www.bcentral.cl/contenido/-/detalle/comunicado-rpm-marzo-2031"
    table = tmp_path / "rpm.csv"
    pd.DataFrame([{"date": "2031-03-26", "url": url}]).to_csv(table, index=False)
    assert script.statement_url("2031-03-26", table) == url and script.statement_url("2031-03-27", table) == ""
    folder = script.folder(url)
    assert folder == "web/www.bcentral.cl_contenido_-_detalle_comunicado-rpm-marzo-2031"
    raw = tmp_path / "archive" / folder / "20310326T220000000000Z.raw.gz"
    raw.parent.mkdir(parents=True)
    raw.write_bytes(gzip.compress((ROOT / "tests" / "fixtures" / "rpm" / "statement_cut_synthetic.html").read_bytes()))
    raw.with_name("20310326T220000000000Z.meta.json").write_text(json.dumps({"meta": {"url": url}}), encoding="utf-8")
    out = script.text(tmp_path / "archive", url, "2031-03-26")
    assert out.splitlines()[1] == "Decisión: cut -50 pb, TPM 3.25%"
    assert "Minuta: 2031-04-10 08:30" in out and "Las holguras de capacidad son mayores que lo previsto." in out
    assert script.text(tmp_path / "empty", url, "2031-03-26") == ""


def test_hours_read_as_people_say_them():
    es, en = F(ES), F(EN)
    assert release.hour(es, "08:00") == "8:00" and release.hour(es, "18:00") == "18:00"
    assert release.hour(en, "08:30") == "8:30 a.m." and release.hour(en, "18:00") == "6:00 p.m."
    assert release.hour(en, "12:00") == "12:00 p.m." and release.hour(en, "00:15") == "12:15 a.m."


def test_every_release_email_has_a_list_and_notes_for_its_charts():
    from chilometro.mail.explain import WHAT

    names = release.names()
    assert set(names) == set(release.KINDS)
    assert names["ipc"] == ("Al publicarse: IPC", "On release: CPI")
    for kind in release.KINDS.values():
        assert 2 <= len(kind.figures) <= 3
        for fig in kind.figures:
            assert fig.chart in WHAT, fig.chart


@pytest.mark.skipif(not (ROOT / "data" / "series" / "cpi_var.csv").exists(), reason="no committed data")
def test_each_release_email_builds_from_the_committed_data():
    d = Data(ROOT / "data" / "series", ROOT / "registry" / "calendar.csv", today=pd.Timestamp.today().date())
    for key in release.KINDS:
        for lang in ("es", "en"):
            w = release.build_release(d, lang, key)
            assert w is not None and w.subject and w.rows, key
            page = render(w)
            assert guard.problems(visible_text(page.html), w.strings()) == [], (key, lang)
            assert guard.problems(page.text, w.strings()) == [], (key, lang)
    # The GDP tracker comes in its 12-month changes, read as such.
    w = release.build_release(d, "es", "imacec")
    tracker = next(p for p in w.picks if p.cid == "chart-gdp-tracker-yoy")
    assert tracker.points and "un año antes" in tracker.points[0] and "anualizad" not in " ".join(tracker.points)
