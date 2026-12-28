"""Who begins in a trade that belongs to the place has lived there for years: they know everybody, and everybody knows them."""
import json

import pytest

from game import almanac, callings, lives, names, prompts
from game.db import World
from test_callings import begin, dead  # noqa: F401


def told(w, nid):
    """Everything this person is given to read before they think."""
    system, msgs = prompts.npc_messages(w, w.npc(nid), "")
    return "\n".join(b["text"] for b in system + msgs[0]["content"])


def people(w, home="zz"):
    return w.all("SELECT * FROM npcs WHERE home=? ORDER BY id", home)


@pytest.mark.parametrize("trade", ["eel catcher", "bell founder", "ferry keeper"])
def test_a_trade_of_the_place_is_known_there_and_knows_everybody(dead, trade):  # noqa: F811
    begin(dead, trade)
    assert all(n["known_name"] and n["knows_player"] for n in people(dead))
    t = told(dead, "zz1")
    assert f"Maren (she/her), a{'n' if trade[0] == 'e' else ''} {trade}, who has lived here for years, a neighbour." in t and "Do not invent shared history" in t
    assert "the stranger" not in t.lower() and "off the road" not in t
    first = dead.val("SELECT text FROM lines WHERE kind='narration' ORDER BY id DESC LIMIT 1")
    assert "has lived here for years and knows everybody by name. It is" in first and "Testham" in first and "off the road" not in first
    book = almanac.read(dead)
    assert "You have lived here for years." in book and "off the road" not in book and "long enough" not in book


@pytest.mark.parametrize("trade", ["pedlar", "hunter", "cobbler"])
def test_a_trade_nobody_there_follows_comes_along_the_road(dead, trade):  # noqa: F811
    begin(dead, trade)
    assert not any(n["known_name"] or n["knows_player"] for n in people(dead)) and dead.get("neighbours") == []
    assert "has come in off the road. It is" in dead.val("SELECT text FROM lines WHERE kind='narration' ORDER BY id DESC LIMIT 1")
    assert "You came in off the road" in almanac.read(dead) and "neighbour" not in told(dead, "zz1").split("[SCENE MANIFEST")[0].split("[HOW YOU SEE PEOPLE]")[1]


def test_a_trade_that_travels_is_a_stranger_even_where_one_lives(dead):  # noqa: F811
    dead.x("UPDATE npcs SET trade='wool merchant' WHERE id='zz1'")
    assert "wool merchant" in callings.here(dead, "zz") and not callings.belongs(dead, "wool merchant", "zz")


def test_the_trades_found_only_in_a_place_belong_to_it(dead):  # noqa: F811
    name, jobs = next((k, v) for k, v in callings.book()["local"].items() if v)
    dead.x("UPDATE places SET name=? WHERE id='zz'", name)
    assert all(callings.belongs(dead, j["name"], "zz") for j in jobs) and not callings.belongs(dead, "hunter", "zz")


def test_folk_elsewhere_do_not_know_them(dead):  # noqa: F811
    begin(dead, "eel catcher")
    assert not dead.npc("odrun")["knows_player"] and not dead.npc("odrun")["known_name"] and not names.neighbour(dead, dead.npc("odrun"))
    t = told(dead, "odrun")
    assert "somebody who does not live here" in t and "Maren" not in t and "off the road not long ago" not in t


def test_a_trade_of_hollin_is_known_in_hollin(dead):  # noqa: F811
    trade = callings.own(dead, "hollin")
    trade = next(t for t in trade if callings.belongs(dead, t, "hollin"))
    begin(dead, trade, "hollin")
    assert dead.val("SELECT MIN(known_name+knows_player) FROM npcs WHERE is_local=1") == 2 and not dead.npc("zz1")["known_name"]
    assert "who has lived here for years, a neighbour" in told(dead, "odrun") and "loft over the woodshop: nine years" not in told(dead, "odrun")


def test_the_next_life_begins_unknown_and_the_last_is_remembered(dead):  # noqa: F811
    begin(dead, "eel catcher")
    dead.set("lives", [*dead.get("lives"), dict(n=2, name="Maren", died="", how="", place="zz", turn=1, account="", stats=[], origin="settled", neighbours=dead.get("neighbours"))])
    dead.set("dead", "Dead.")
    lives.begin(dead, "Tolly", "he/him", "hunter", "zz")
    assert not any(n["knows_player"] for n in people(dead)) and "Maren: a neighbour of yours for years, and now dead or gone." in told(dead, "zz1")


def older(w, tmp_path, known):
    """The same world as it was saved before any of this, opened again."""
    begin(w, "eel catcher")
    w.set("origin", "road")
    w.x("DELETE FROM meta WHERE key='neighbours'")
    w.x("UPDATE npcs SET known_name=?, knows_player=? WHERE home='zz'", known, known)
    path = tmp_path / "older.db"
    w.con.execute("VACUUM INTO ?", (str(path),))
    return World(path)


def test_a_save_put_right_by_hand_is_recognised(dead, tmp_path):  # noqa: F811
    w = older(dead, tmp_path, 1)
    assert w.get("origin") == "settled" and w.get("neighbours") == [n["id"] for n in people(w)] and "who has lived here for years" in told(w, "zz1")
    before = json.dumps(w.all("SELECT * FROM meta ORDER BY key"))
    w.con.close()
    assert json.dumps(World(tmp_path / "older.db").all("SELECT * FROM meta ORDER BY key")) == before


def test_a_save_where_they_are_a_stranger_stays_so(dead, tmp_path):  # noqa: F811
    w = older(dead, tmp_path, 0)
    assert w.get("origin") == "road" and w.get("neighbours") == [] and not w.npc("zz1")["knows_player"]
