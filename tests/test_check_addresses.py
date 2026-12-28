"""Tests for scripts/check_addresses.py. The web here is a synthetic table of answers: no request leaves the machine."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_addresses.py"
spec = importlib.util.spec_from_file_location("check_addresses", SCRIPT)
check_addresses = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_addresses)

SITE = "https://chilometro.cl/"
OLD_PAGE = "https://hridaykarnani.github.io/Chilometro/mercados/"

GOOD = {  # synthetic answers: (status, Location)
    SITE: (200, ""),
    "http://chilometro.cl/": (301, "https://chilometro.cl/"),
    "https://www.chilometro.cl/": (301, "https://chilometro.cl/"),
    OLD_PAGE: (301, "https://chilometro.cl/mercados/"),
    "https://chilometro.cl/mercados/": (200, ""),
}


def web(answers):
    """A fake fetch that answers from the table, 404 for any other address."""
    return lambda url: answers.get(url, (404, ""))


def test_the_site_is_read_from_fmt():
    assert check_addresses.site_address() == SITE


def test_every_address_leads_to_the_site():
    assert check_addresses.check(SITE, get=web(GOOD)) == [
        ("notice", "https://chilometro.cl/ answers, and http://chilometro.cl/, https://www.chilometro.cl/ and "
                   f"{OLD_PAGE} lead to it")]


def test_without_enforce_https_the_old_addresses_land_on_http():
    answers = dict(GOOD)
    answers["http://chilometro.cl/"] = (200, "")
    answers[OLD_PAGE] = (301, "http://chilometro.cl/mercados/")
    answers["http://chilometro.cl/mercados/"] = (200, "")
    assert check_addresses.check(SITE, get=web(answers)) == [
        ("warning", "http://chilometro.cl/ answers 200, not https://chilometro.cl/: tick Enforce HTTPS in the "
                    "repository's Settings, Pages"),
        ("warning", f"{OLD_PAGE} leads to http://chilometro.cl/mercados/ (200), not https://chilometro.cl/mercados/: "
                    "tick Enforce HTTPS in the repository's Settings, Pages")]


def test_a_redirect_that_loses_the_path_is_a_warning():
    answers = dict(GOOD)
    answers[OLD_PAGE] = (301, "https://chilometro.cl/")
    assert check_addresses.check(SITE, get=web(answers)) == [
        ("warning", f"{OLD_PAGE} leads to https://chilometro.cl/ (200), not https://chilometro.cl/mercados/")]


def test_a_failed_request_and_a_loop_are_warnings():
    answers = dict(GOOD)
    answers["https://www.chilometro.cl/"] = (None, "timed out")
    answers["http://chilometro.cl/"] = (302, "http://chilometro.cl/")
    assert check_addresses.check(SITE, get=web(answers)) == [
        ("warning", "http://chilometro.cl/ did not answer (more than 5 redirects)"),
        ("warning", "https://www.chilometro.cl/ did not answer (timed out)")]


def test_a_relative_location_is_followed():
    status, chain, why = check_addresses.landing("https://chilometro.cl/x", get=web(
        {"https://chilometro.cl/x": (301, "/mercados/"), "https://chilometro.cl/mercados/": (200, "")}))
    assert (status, chain, why) == (200, ["https://chilometro.cl/x", "https://chilometro.cl/mercados/"], "")


def test_a_site_still_on_github_io_checks_itself_only():
    old = "https://hridaykarnani.github.io/Chilometro/"
    assert check_addresses.addresses(old) == [(old, old)]
    assert check_addresses.check(old, get=web({old: (200, "")})) == [("notice", f"{old} answers")]


def test_main_prints_annotations_and_never_fails(monkeypatch, capsys):
    monkeypatch.setattr(check_addresses, "fetch", web({SITE: (200, "")}))
    assert check_addresses.main(["--site", SITE]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 3 and all(line.startswith("::warning title=Addresses::") for line in lines)
