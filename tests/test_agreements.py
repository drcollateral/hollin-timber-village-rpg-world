from pathlib import Path
import sqlite3
import pytest
from game import actions, agreements, jobs, people, rules, wares
from game.db import World
from tools.juna_agreements import create
from conftest import act


@pytest.fixture
def example(tmp_path):
    source = Path(__file__).resolve().parents[1] / "saves/juna/world.db"
    with sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True) as original:
        if int(original.execute("SELECT value FROM meta WHERE key='turn'").fetchone()[0]) != 106:
            pytest.skip("The historical save has advanced")
    dest = tmp_path / "copy.db"
    create(source, dest)
    with pytest.raises(FileExistsError):
        create(source, dest)
    w = World(dest)
    yield w
    w.con.close()


def test_fitting(example):
    w = example
    a = agreements.current(w)["fitting"]
    w.set("place", a["job"]["place"])
    assert jobs.meant(w, act("work","h11")) is None
    w.set("minute", a["start"])
    w.x("UPDATE prices SET stock=5 WHERE id=?", a["water"])
    for who in (a["maker"], a["job"]["npc"]):
        w.x("UPDATE npcs SET place=?,doing='awake',held_until=0 WHERE id=?", w.here, who)
    start = w.npc(a["maker"])["coin"]
    old = w.val("SELECT stock FROM prices WHERE id=?", a["stock"])
    wares.hour(w)
    assert jobs.meant(w, act("work","h11"))
    c = actions.Ctx(w)
    actions.do_work(w, act("work","h11",minutes=60), c)
    jobs.settle(w, c)
    agreements.hired(w, c)
    a = agreements.current(w)["fitting"]
    assert a["state"] == "done" and a["filled"]
    assert w.npc(a["maker"])["coin"] == start + 260
    assert w.val("SELECT stock FROM prices WHERE id=?", a["stock"]) == old - 1
    assert w.val("SELECT slot FROM items WHERE id=?", a["jar"]) == "back"


def test_terms(example):
    w = example
    p = agreements.current(w)["fitting"]["water"]
    w.set("minute", 14400+720)
    for rain, dry, price in [(0,24,3),(0,168,5),(3,0,1),(0,1,1)]:
        w.set("weather",dict(w.get("weather"), rain=rain, dry_hours=dry, offset=5))
        agreements.prices(w)
        assert w.val("SELECT copper FROM prices WHERE id=?", p) == price
    assert len(agreements.current(w)["loans"]) == 2


def test_loan_and_visit(world):
    w = world
    w.x("UPDATE npcs SET place=?,doing='awake',held_until=0 WHERE id='odrun'",w.here)
    n = w.npc("odrun")
    i = actions.make_item(w,"awl","tool",[],"npc","odrun","pack",owner="odrun")
    assert people.take_order(w,n,f"promise lend i{i} 4",0)[0]
    assert w.val("SELECT owner FROM items WHERE id=?", i) == "odrun"
    assert people.take_order(w,n,"promise meet 3",0)[0]
    assert not people.take_order(w,n,"promise meet 3",0)[0]
    w.set("minute", agreements.current(w)["visits"][0]["due"])
    actions.do_give(w,act("give",f"i{i}","odrun"),actions.Ctx(w))
    agreements.hour(w)
    assert not agreements.current(w)["loans"]
    assert w.npc("odrun")["held_until"] > w.minute


def test_daily_limits(example):
    w = example
    book = agreements.current(w)
    r = book["rounds"][0]
    w.set("minute", 14400 + 720)
    w.x("UPDATE npcs SET place=?,doing='awake' WHERE id=?", w.here, r["npc"])
    w.x("UPDATE prices SET stock=3 WHERE id=?", r["price"])
    jar = actions.make_item(w, "water jar", "tool", [], "player", "player", "pack", "clay")
    before = w.npc(r["npc"])["coin"]
    w.set("player", {**w.me, "coin": 0})
    agreements.hour(w)
    assert not w.val("SELECT litres FROM items WHERE id=?", jar)
    w.set("player", {**w.me, "coin": 100})
    agreements.hour(w)
    assert w.val("SELECT litres FROM items WHERE id=?", jar) > 0
    w.x("UPDATE items SET litres=0 WHERE id=?", jar)
    agreements.hour(w)
    assert w.val("SELECT stock FROM prices WHERE id=?", r["price"]) == 2
    assert w.npc(r["npc"])["coin"] - before == 100 - w.me["coin"] > 0


def test_no_supplier_no_fitting(example):
    w = example
    a = agreements.current(w)["fitting"]
    w.x("UPDATE npcs SET place='',doing='gone' WHERE id=?", a["maker"])
    w.set("minute", a["start"])
    agreements.hour(w)
    assert not jobs.meant(w, act("work","h11"))
    w.set("minute", a["end"])
    agreements.hour(w)
    assert agreements.current(w)["fitting"]["state"] == "missed"


def test_from_evening_to_morning(example):
    from game import sim
    w = example
    a = agreements.current(w)["fitting"]
    sim.jump(w, a["start"] - w.minute)
    assert agreements.current(w)["fitting"]["state"] == "open"
    assert all(w.npc(who)["place"] == a["job"]["place"] for who in [a["maker"],a["job"]["npc"]])
    assert w.val("SELECT sum(qty) FROM items WHERE name='pair of flamingo feet' AND owner='k25quiteria'") == 0


def test_visit_requires_a_lit_stove_and_rolls_once(example, monkeypatch):
    w = example
    v = agreements.current(w)["evening"]
    w.set("place", v["place"])
    w.set("minute", 14160)
    w.x("UPDATE npcs SET place=?,doing='awake',held_until=0 WHERE id=?", w.here, v["npc"])
    agreements._evening(w, v)
    assert "tried" not in v
    stove = actions.make_item(w, "test stove", "fixture", ["burning"], "place", w.here, "")
    w.set("fires", {str(stove): w.minute + 120})
    calls = []

    class High:
        def randint(self, low, high):
            calls.append(high)
            return high

    monkeypatch.setattr(rules, "rng", lambda *args: High())
    agreements._evening(w, v)
    agreements._evening(w, v)
    assert calls == [10, 10]
    assert w.npc(v["npc"])["held_until"] == w.minute + 60
