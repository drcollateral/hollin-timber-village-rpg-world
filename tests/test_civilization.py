"""Authoring checks only. No player state is needed."""
import json
import shutil

import pytest

from atlas.book import civilization as civ


def test_progress_and_all_briefs():
    plan = civ.read(civ.BOOK / "plan.json")
    civ.tracker(civ.BOOK, plan)
    for name, slug in plan["order"]:
        assert f"entries/{slug}.json" in civ.brief(civ.BOOK, name, slug)


def test_progress_rejects_missing_row(tmp_path):
    (tmp_path / "CIVILIZATION_PROGRESS.md").write_text("")
    with pytest.raises(ValueError, match="progress names"):
        civ.tracker(tmp_path, {"order": [["Town", "town"]]})


@pytest.fixture()
def draft(tmp_path):
    book = tmp_path / "atlas/book"
    for path in ("plan.json", "site/index.html", "site/places.json",
                 "site/encyclopedia.md", "../board/maps.json", "../globe/wonders.js",
                 "professions/professions.json", "../../game/trades.json"):
        (book / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(civ.BOOK / path, book / path)
    (book / "entries").mkdir()
    (book / "ecology").mkdir()
    (book / "ecology/skyfloor.md").write_text("# A visit")
    plan = civ.read(book / "plan.json")
    entry = {field: f"A short observation about {field}." for field in plan["fields"]}
    (book / "entries/skyfloor.json").write_text(json.dumps(entry))
    places = civ.read(book / "site/places.json")
    chapter = next(p for p in places if p["slug"] == "skyfloor")
    md = book / "site/encyclopedia.md"
    text = md.read_text(encoding="utf8")
    for old, new in zip(chapter["f"], entry.values(), strict=True):
        text = text.replace(old, new)
    md.write_text(text, encoding="utf8")
    chapter["f"] = list(entry.values())
    (book / "site/places.json").write_text(json.dumps(places))
    return book, plan, "Quillamar", "skyfloor"


def test_good_chapter_and_word_limit(draft):
    civ.check(*draft)
    path = draft[0] / "entries/skyfloor.json"
    entry = civ.read(path)
    entry["plant"] = "word " * 56
    path.write_text(json.dumps(entry))
    with pytest.raises(ValueError, match="plant"):
        civ.check(*draft)


@pytest.mark.parametrize("path,content,message", [
    ("entries/skyfloor.json", '{"land":"one","land":"two"}', "duplicate"),
    ("entries/skyfloor.json", '{}', "keys"),
    ("site/places.json", "[]", "places.json"),
    ("site/encyclopedia.md", "", "encyclopedia.md"),
    ("ecology/skyfloor.md", " ", "journal"),
    ("../../game/trades.json", "{}", "trades.json"),
])
def test_bad_draft(draft, path, content, message):
    (draft[0] / path).write_text(content)
    with pytest.raises(ValueError, match=message):
        civ.check(*draft)
