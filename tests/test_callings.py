"""Somebody new may have had any trade that is followed where they begin."""
import re

import pytest

from game import callings, carry, config, lives, parts, view
from game.llm import TurnError


@pytest.fixture
def dead(world):
    """The last life is over, and there is a town where three people live, all made up here."""
    world.set("begun", True)
    world.set("lives", [dict(n=1, name="Clev", died="", how="", place=world.here, turn=1, account="", stats=[], origin="hollin")])
    world.set("dead", "Dead.")
    world.x("UPDATE places SET visited=1 WHERE id='yard'")
    cols = [c for c in world.one("SELECT * FROM places WHERE id='yard'")]
    town = {**world.one("SELECT * FROM places WHERE id='yard'"), "id": "zz", "name": "Testham", "kind": "town", "x": 400.0, "y": 400.0, "visited": 1, "known": 1, "tags": '["water"]', "indoor": 0}
    world.x(f"INSERT INTO places({','.join(cols)}) VALUES({','.join('?' * len(cols))})", *[town[c] for c in cols])
    for i, (name, age, trade) in enumerate([("Quillon Marsh", 40, "a ferry keeper who drowned his brother"), ("Brisa Marsh", 33, "bell founder"), ("Osk Marsh", 9, "goose boy"), ("Dorrit Marsh", 30, "Quillon's wife"),
                                          ("Hale Marsh", 60, "eel catcher")]):
        n = {**world.one("SELECT * FROM npcs WHERE id='odrun'"), "id": f"zz{i}", "name": name, "age": age, "trade": trade, "home": "zz", "place": "zz", "is_local": 0}
        world.x(f"INSERT INTO npcs({','.join(n)}) VALUES({','.join('?' * len(n))})", *n.values())
    return world


def begin(w, trade, where="zz"):
    w.set("dead", "Dead.")
    lives.begin(w, "Maren", "she/her", trade, where)


def test_the_list_has_the_trades_of_the_place_and_names_nobody(dead):
    got = callings.here(dead, "zz")
    assert got[:9] == [*callings.TRADES, "bell founder", "eel catcher", "ferry keeper"] and len(got) == len(set(got))
    assert "cobbler" in got and "fisher" in got and "deckhand" not in got and "ice cutter" not in got  # a river, no sea and no ice
    anywhere = callings.here(dead, "new")
    assert "cobbler" in anywhere and "fisher" not in anywhere and "bell founder" not in anywhere
    names = callings.names(dead)[0]
    for s in view.state(dead)["dead"]["starts"]:
        said = " ".join(s["trades"]).lower()
        assert not names & set(re.split(r"[ -]", said)) and "quillon" not in said and "drown" not in said
    assert "bell founder" not in lives.how_to(dead) and "bell founder" in lives.how_to(dead, "testham") and "Quillon" not in lives.how_to(dead, "testham")


@pytest.mark.parametrize("wrote,trade", [("the drover's widow", ""), ("a retired soldier", "soldier"), ("smith and farrier", "smith"), ("herb woman at Oak End", "herb woman"), ("miller of Oak End", "miller"), ("Salt Boiler", "salt boiler"), ("Quillon miller", ""), ("Oak End miller", ""), ("miller Marsh", ""), ("widow", ""), ("", ""), (None, ""), ("runaway, was a cook", "runaway"),
                                         ("rope maker with a bad debt", "rope maker"), ("an old charcoal burner", "charcoal burner")])
def test_only_the_bare_trade_is_kept(wrote, trade):
    assert callings.plain(wrote, ({"quillon", "oak end"}, {"marsh"})) == trade


def test_every_trade_has_six_points_and_nobody_is_weighed_down(dead):
    trades = {t for r in dead.all("SELECT trade FROM npcs") if (t := callings.plain(r["trade"]))} | set(callings.TRADES) | {"bell founder", "sawyer", "eel catcher", "town guard", "weaver", "clerk", "quarryman"}
    for t in sorted(trades):
        skills, kit = callings.bring(t)
        assert sum(skills.values()) == 6 and set(skills) <= set(lives.SKILLS), t
    for t in callings.here(dead, "zz")[:9:3]:
        dead.x("DELETE FROM items WHERE holder_type='player'")
        begin(dead, t)
        assert dead.get("trade") == t and carry.burden(dead) == 0, t


def test_everything_in_the_list_can_be_begun_with(dead):
    from game import actions
    for name, j in callings.listed().items():
        skills, kit = callings.bring(name)
        assert sum(skills.values()) == 6 and set(skills) <= set(lives.SKILLS) and kit and j["knows"] in ("", "plants", "beasts"), name
        dead.x("DELETE FROM items WHERE holder_type='player'")
        for n, kind, tags, _, qty in [(*k, 1)[:5] for k in kit]:
            dead.x("UPDATE items SET qty=? WHERE id=?", qty, actions.make_item(dead, n, kind, tags, "player", "player", "pack"))
        for it in (("canvas bag", "container", "pack"), ("wool coat", "clothing", "worn")):
            actions.make_item(dead, it[0], it[1], [], "player", "player", it[2])
        carry.arrange(dead)
        assert carry.burden(dead) == 0, name


def test_a_place_of_the_encyclopedia_has_its_own_trades(dead):
    name, jobs = next(iter(callings.book()["local"].items()))
    dead.x("UPDATE places SET name=? WHERE id='zz'", "the " + name.lower())
    got = callings.here(dead, "zz")
    assert {j["name"] for j in jobs} <= set(got) and callings.land(dead, "zz") == set(callings.book()["land"][name])


def test_quillamar_has_the_jobs_the_player_asked_for(dead):
    dead.x("UPDATE places SET name='Quillamar' WHERE id='zz'")
    assert {"log caravan hand", "far logger", "ox driver", "caravan scout"} <= set(callings.here(dead, "zz"))
    begin(dead, "ox driver")
    assert dead.get("trade") == "ox driver" and carry.burden(dead) == 0


def test_words_that_end_in_a_listed_trade_are_that_trade():
    assert callings.bring("river eel catcher") == callings.bring("eel catcher") and callings.bring("knitter of nonsense")[0] == callings.PLAIN[0]


def test_a_trade_of_the_place_can_be_typed_and_one_from_elsewhere_cannot(dead, play):
    who = lives.parse(dead, "Maren, she/her, eel catcher, Testham")
    assert who == dict(name="Maren", pronouns="she/her", trade="eel catcher", where="zz")
    for bad in ("Maren, she/her, wizard, Testham", "Maren, she/her, bell founder, Hollin", "Maren, she/her, bell founder, somewhere new"):
        with pytest.raises(TurnError):
            play(bad)
    assert dead.get("dead") and play("Maren, she/her, eel catcher, Testham")[0]
    assert dead.get("trade") == "eel catcher" and dead.me["skills"] == {**{k: 0 for k in lives.SKILLS}, **callings.listed()["eel catcher"]["skills"]}


def test_pick_for_me_is_one_that_fits_the_place(dead):
    seen = set()
    for t in range(40):
        dead.set("turn", t)
        seen.add(callings.pick(dead, "zz"))
    assert seen <= set(callings.here(dead, "zz")) and len(seen) > 5
    assert lives.parse(dead, "Maren, she/her, pick for me, Testham")["trade"] == "any"
    begin(dead, "any")
    assert dead.get("trade") in callings.here(dead, "zz")


def test_who_lives_by_plants_or_beasts_knows_the_common_ones_there(dead):
    dead.x("INSERT INTO plants VALUES('p1','testwort','a leaf','[\"river\"]','[]',9,'heal',1,0,'zz'),('p2','rarewort','a root','[\"river\"]','[]',16,'heal',1,0,'zz'),('p3','farwort','a bud','[\"river\"]','[]',9,'heal',1,0,'yard')")
    dead.x("INSERT INTO beasts(id,name,size,tags,wary,fierce,meat,hide,hours,known,area) VALUES('b1','testdeer',3,'[\"river\"]',12,0,9,'','[0,24]',0,'zz')")
    known = lambda t: {r["id"] for r in dead.all(f"SELECT id FROM {t} WHERE known=1 AND area<>'' AND id NOT LIKE '%@%'")}  # what anybody living there knows by name is another matter
    begin(dead, "herb gatherer")
    assert known("plants") == {"p1"} and not known("beasts")
    begin(dead, "hunter")
    assert known("beasts") == {"b1"} and not known("plants")
    begin(dead, "bell founder")
    assert not known("beasts") and not known("plants")


def test_a_wheelwright_knows_what_a_woodworker_knows(dead):
    begin(dead, "woodworker")
    recipes = dead.val("SELECT COUNT(*) FROM recipes WHERE known=1")
    dead.x("UPDATE npcs SET trade='wheelwright' WHERE id='zz1'")
    begin(dead, "wheelwright")
    assert dead.val("SELECT COUNT(*) FROM recipes WHERE known=1") == recipes 
    assert callings.like("wheelwright") == "woodworker" and set(parts.KNOWN["woodworker"])


def test_a_trade_that_does_not_fit_makes_no_new_place(dead, play, monkeypatch):
    from game import table

    async def never(*a):
        raise AssertionError("a place was made ready for nothing")
    monkeypatch.setattr(table, "make_ready", never)
    import asyncio
    from game.director import Director
    with pytest.raises(TurnError):
        asyncio.run(Director(dead, None).new_life("Maren", "she/her", "bell founder", "new", None))


def test_the_page_offers_the_trades_of_the_chosen_place():
    page = (config.ROOT / "web" / "app.js").read_text(encoding="utf-8")
    assert "pick for me" in page and 'where2").onchange' in page
