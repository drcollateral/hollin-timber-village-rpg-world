"""The almanac tells of the place where the present character began, and names nobody they have not met."""
import re

import pytest

from game import almanac, lives, view

HOLLIN = "Hollin, as anybody here knows it"


def begin(w, where, trade="hunter"):
    w.set("lives", [dict(n=1, name="Clev", died="", how="", place=w.here, turn=1, account="", stats=[], origin="hollin")])
    w.set("dead", "Dead.")
    lives.begin(w, "Maren", "she/her", trade, where)


@pytest.fixture
def town(world):
    p = {**world.one("SELECT * FROM places WHERE id='yard'"), "id": "zz", "name": "Testham", "kind": "town", "x": 400.0, "y": 400.0, "visited": 1, "description": "Salt pans and a long wall."}
    world.x(f"INSERT INTO places({','.join(p)}) VALUES({','.join('?' * len(p))})", *p.values())
    for i, (name, looks) in enumerate([("Quillon Marsh", "a stooped man in a red cap"), ("Brisa Vane", "a woman with inked fingers")]):
        n = {**world.one("SELECT * FROM npcs WHERE id='odrun'"), "id": f"zz{i}", "name": name, "epithet": looks, "home": "zz", "place": "zz", "is_local": 0}
        world.x(f"INSERT INTO npcs({','.join(n)}) VALUES({','.join('?' * len(n))})", *n.values())
    for t in ("Quillon Marsh runs the place, and Brisa keeps the money.", "Salt is counted by the pan.", "The Marshes have always had the wall.", "The way to Testham floods in Mud."):
        world.x("INSERT INTO area_lore(place_id,text) VALUES('zz',?)", t)
    world.x("INSERT INTO area_lore(place_id,text) VALUES('yard','Something only another place says.')")
    return world


def test_the_first_character_keeps_the_old_almanac(world):
    assert view.almanac(world) == world.get("almanac") and HOLLIN in view.almanac(world)


def test_somebody_who_began_elsewhere_reads_of_that_place(town):
    begin(town, "zz")
    t = view.almanac(town)
    assert t.startswith("# Testham, as anybody here knows it") and "You are Maren, a hunter." in t and "Salt pans and a long wall." in t
    assert "- Salt is counted by the pan." in t and "A hundred copper make a silver" in t and "The months are Thaw" in t and "The way to Testham floods" in t
    assert "nine years" not in t and "loft" not in t and "Hollin" not in t and "another place says" not in t
    town.set("place", "yard")  # and still when they have walked on
    assert view.almanac(town) == t


def test_nobody_unmet_is_named_until_they_are_met(town):
    begin(town, "zz")
    t = view.almanac(town)
    assert "- A stooped man in a red cap runs the place, and a woman with inked fingers keeps the money." in t
    assert not re.search("Quillon|Marsh|Brisa|Vane", t)
    town.x("UPDATE npcs SET known_name=1 WHERE id='zz0'")
    t = view.almanac(town)
    assert "- Quillon Marsh runs the place, and a woman with inked fingers keeps the money." in t and "The Marshes have always had the wall." in t


def test_a_stranger_in_hollin_is_no_neighbour_of_nine_years(town):
    begin(town, "hollin", "herb gatherer")
    t = view.almanac(town)
    assert t.startswith("# " + HOLLIN) and "nine years" not in t and "loft" not in t.lower() and "4 silver" not in t and "## Timber" in t
    places = "|".join(re.escape(r["name"]) for r in town.all("SELECT name FROM places ORDER BY length(name) DESC"))
    rest = re.sub(places, "", t, flags=re.I)
    for n in town.all("SELECT name FROM npcs WHERE known_name=0"):
        assert not re.search(rf"\b({'|'.join(n['name'].split())})(s|es)?\b", rest)


@pytest.mark.parametrize("where", ["zz", "hollin"])
def test_no_hidden_text_is_in_it(town, where):
    from test_isolation import assert_clean, hidden_text
    begin(town, where)
    assert_clean(town, view.almanac(town), {k: v for k, v in hidden_text(town).items() if not k.startswith("undiscovered")}, allowed=town.get("almanac"))


def test_a_place_nothing_is_written_of_yet(town):
    town.x("DELETE FROM area_lore")
    begin(town, "zz")
    assert "You have not been here long enough to hear." in view.almanac(town)


def test_the_open_page_gets_the_new_one(town):
    from conftest import FakeClaude
    from fastapi.testclient import TestClient
    from game.server import create_app
    begin(town, "zz")
    with TestClient(create_app(town, FakeClaude(), saves=False)) as c, c.websocket_connect("/ws", headers={"origin": "http://localhost"}) as ws:
        assert ws.receive_json()["almanac"].startswith("# Testham")
        ws.send_json(dict(type="act", text="look"))
        while (m := ws.receive_json())["type"] != "state" or "almanac" not in m:  # one comes in the middle of a turn, and one when it is kept
            pass
        assert m["almanac"].startswith("# Testham")
