"""The repository's indexes stay complete: every house measure is listed in measures/README.md and every script in
scripts/README.md, and each measure folder has its three files. Public files carry no notes on who asked for what."""

import json
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_every_measure_is_indexed_and_complete():
    index = (ROOT / "measures" / "README.md").read_text(encoding="utf-8")
    folders = sorted(p for p in (ROOT / "measures").iterdir() if p.is_dir() and not p.name.startswith(("_", ".")))
    assert folders
    for folder in folders:
        assert f"[`{folder.name}`]({folder.name}/)" in index, folder.name
        for name in ("build.py", "check.json", "README.md"):
            assert (folder / name).exists(), f"{folder.name}/{name}"
        config = json.loads((folder / "check.json").read_text(encoding="utf-8"))
        assert config["measures"] and config["page"] and config["title_es"] and config["title_en"]
    assert f"{len(folders)} folders" in index


def test_every_script_is_indexed():
    index = (ROOT / "scripts" / "README.md").read_text(encoding="utf-8")
    for script in sorted((ROOT / "scripts").glob("*.py")):
        assert f"`{script.name}`" in index, script.name


def _tracked_texts():
    """(path, text) for every tracked text file outside data/, which holds data rather than notes."""
    listed = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=False)
    if listed.returncode != 0:
        pytest.skip("not a git checkout")
    for name in filter(None, listed.stdout.decode("utf-8").split("\0")):
        if name.startswith("data/") or name == "tests/test_layout.py":
            continue
        try:
            yield name, (ROOT / name).read_text(encoding="utf-8")
        except (UnicodeDecodeError, FileNotFoundError, IsADirectoryError):
            continue


def test_no_notes_on_who_asked_for_what():
    """CLAUDE.md rule 18: the repository is public, so its files say what the code does and the rules it follows, not
    who asked for a change or what anyone thought of it, and they call the repository's owner the owner. The dated log
    of requests is kept outside the repository."""
    verbs = ("asked|asks|wants|wanted|found|finds|did|does|doubted|decided|disliked|liked|chose|picked|dropped|saw|was|"
             "parked|said|suggested|approved|preferred|prefers|own|wording|pick|choice|choices|request|requests|list|"
             "suggestion|suggestions")
    first = "Hri" + "day"
    notes = re.compile(rf"\bthe user(?:'s)? (?:{verbs})\b|\(the user\b|\bthe user[,:]|\b{first}\b(?! Karnani)",
                       re.IGNORECASE)
    found = {}
    for name, text in _tracked_texts():
        hits = [text[max(0, m.start() - 40):m.end() + 40].replace("\n", " ") for m in notes.finditer(text)]
        if hits:
            found[name] = hits[:3]
    assert not found, found
