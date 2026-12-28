"""Beside every village and town there is open country, a quarter of an hour out."""
import json

import pytest

from game import lives, manifest, table, wild


def put(w, pid, kind, tags, x=400.0, name="Testham"):
    p = {**w.one("SELECT * FROM places WHERE id='yard'"), "id": pid, "name": name, "kind": kind, "x": x, "y": 400.0, "visited": 1, "known": 1, "indoor": 0, "tags": json.dumps(tags)}
    w.x(f"INSERT INTO places({','.join(p)}) VALUES({','.join('?' * len(p))})", *p.values())


def way(w, a, b, minutes):
    w.x("INSERT INTO links(a,b,minutes,kind,known,hidden_dc,label_ab,label_ba) VALUES(?,?,?,'path',1,0,'a path','a path')", a, b, minutes)


@pytest.fixture
def town(world):
    put(world, "zz", "town", ["open", "road", "low"])
    put(world, "yy", "hamlet", ["open", "road"], 409.0, "Farham")
    way(world, "zz", "yy", 180)
    world.x("INSERT INTO beasts(id,name,size,tags,wary,fierce,meat,hide,hours,known,area) VALUES('b1','test wader',1,'[\"low\"]',2,0,2,'','[0,24]',0,'zz')")
    world.x("DELETE FROM beasts WHERE id<>'b1'")
    world.set("place", "zz")
    world.set("minute", 3 * 1440 + 600)
    me = world.me
    me["skills"]["fieldcraft"] = 10
    world.set("player", me)
    return world


def places(w):
    return w.val("SELECT COUNT(*) FROM places"), w.val("SELECT COUNT(*) FROM links")


def test_out_to_the_flats_to_look_for_birds(town, play, monkeypatch):
    """The player typed, in a town: Head out to the flats and look for flamingos"""
    from game import life
    monkeypatch.setattr(life, "_list", lambda: {})
    town.x("DELETE FROM beasts WHERE id<>'b1'")
    town.set("wet", 60); town.set("regions", {}); town.set("feeds", {})
    assert play("wait")[0]  # an older save gets the ground with its next turn
    out = next(e for e in manifest.exits(town) if e["to"] == "zz_out")
    assert out["minutes"] == 15 and "Testham" in out["name"] and out["id"] in manifest.referee_view(town)
    before = town.minute
    town.set("wet", 60)  # after rain: these birds come for standing water
    assert play(f"go {out['id']}; hunt test wader")[0]
    assert town.here == "zz_out" and town.minute >= before + 35
    for _ in range(3):  # looking adds up until the bird itself is found
        if not town.get("quarry"):
            assert (town.get("sign") or {}).get("id") == "b1" and play("hunt test wader")[0]
    assert ((town.get("quarry") or {}).get("name") == "test wader")
    assert play("go zz")[0] and town.here == "zz"


def test_it_has_the_lands_own_tags_and_is_made_once(town):
    before = places(town)
    wild.outskirts(town)
    assert places(town) == (before[0] + 1, before[1] + 1)
    p = town.place("zz_out")
    assert set(p["tags"]) == {"open", "low"} and p["kind"] == "country" and not p["indoor"] and not town.all("SELECT 1 FROM items WHERE holder_id='zz_out'")
    after = places(town)
    wild.outskirts(town)
    assert places(town) == after


@pytest.mark.parametrize("tags,kind,has", [(["forest", "road"], "woods", {"forest"}), (["water", "road"], "country", {"water", "open"}), (["road"], "country", {"open"}), (["bog", "open"], "country", {"bog", "open"})])
def test_each_land(town, tags, kind, has):
    town.x("UPDATE places SET tags=? WHERE id='zz'", json.dumps(tags))
    wild.outskirts(town)
    p = town.place("zz_out")
    assert p["kind"] == kind and set(p["tags"]) == has


def test_nothing_is_added_where_there_is_open_ground_already(town):
    """One save had its flat put in by hand, a quarter of an hour out."""
    put(town, "flat", "country", ["open", "low"], 400.5, "the salt flat")
    way(town, "zz", "flat", 15)
    before = places(town)
    wild.outskirts(town)
    assert places(town) == before


@pytest.mark.parametrize("where", ["yard", "yy", "inside"])
def test_not_in_hollin_nor_a_hamlet_nor_indoors(town, where):
    put(town, "inside", "town", ["home"], 400.0, "the inn")
    town.x("UPDATE places SET indoor=1 WHERE id='inside'")
    town.set("place", where)
    before = places(town)
    wild.outskirts(town)
    assert places(town) == before


def test_it_is_there_on_arriving_and_on_beginning(town, play):
    town.set("place", "yy")
    assert play("go zz")[0] and town.place("zz_out")
    put(town, "ww", "village", ["high", "road"], 600.0, "Overham")
    town.set("lives", [dict(n=1, name="Clev", died="", how="", place="zz", turn=1, account="", stats=[], origin="hollin")])
    town.set("dead", "Dead.")
    lives.begin(town, "Maren", "she/her", "hunter", "ww")
    assert set(town.place("ww_out")["tags"]) == {"high"}


def test_hunting_among_the_houses_says_where_the_game_is(town, play):
    ok, _ = play("hunt")
    assert not town.get("quarry") and town.here == "zz"


def test_the_round_table_may_write_its_beasts_and_plants(town, box):
    wild.outskirts(town)
    town.x("UPDATE places SET known=1 WHERE id NOT IN ('zz_out')")
    assert table.pick(town, box) == ("zz_out", "nature")
