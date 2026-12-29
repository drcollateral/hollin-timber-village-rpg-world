"""Use only agreements and characters already public in HOW-IT-IS-PLAYED."""
from pathlib import Path
import shutil

import pytest

from game import actions, people, promises, workshops
from game.db import World


@pytest.fixture
def juna(tmp_path):
    save = Path(__file__).resolve().parents[1] / "saves" / "juna" / "world.db"
    shutil.copyfile(save, tmp_path / "world.db")
    w = World(tmp_path / "world.db")
    if w.turn != 106:
        w.con.close()
        pytest.skip("The published example has moved on from turn 106")
    yield w
    w.con.close()


def advance(w, hours):
    for _ in range(hours):
        w.set("minute", w.minute + 60)
        promises.hour(w)


def test_glue_from_three_pairs(juna):
    w = juna
    who = "k25quiteria"
    feet = lambda: w.val("SELECT sum(qty) FROM items WHERE name='pair of flamingo feet' AND owner=?", who)
    assert feet() == 3
    assert "m:glue" in str(promises.lines(w, w.npc(who)))
    assert people.take_order(w, w.npc(who), "promise m:glue 24", 0)[0]
    advance(w, 2)  # starts at the next full hour
    assert feet() == 3
    advance(w, 1)
    assert feet() == 0
    order = w.get("orders")[0]
    assert order["pickup"].startswith("i")
    assert not w.val("SELECT count(*) FROM offers WHERE ref=?", order["pickup"])
    advance(w, 22)
    assert w.val("SELECT count(*) FROM offers WHERE ref=? AND copper=0", order["pickup"]) == 1


def test_shelf_and_traveller(juna):
    w = juna
    n = w.npc("k25quiteria")
    p = next(p for p in workshops.shelf(w, n).values() if p["name"] == "slotted goggles")
    assert not people.take_order(w, n, "promise p:missing 1", 90)[0]
    assert people.take_order(w, n, f"promise p:{p['id']} 1", 90)[0]
    order = w.get("orders")[0]
    w.x("UPDATE npcs SET place='',doing='gone' WHERE id=?", n["id"])
    advance(w, 30)
    people.finish_orders(w)
    assert order in w.get("orders")
    w.x("UPDATE npcs SET place=?,doing='working' WHERE id=?", w.here, n["id"])
    advance(w, 2)
    assert w.val("SELECT count(*) FROM offers WHERE ref=?", order["pickup"]) == 1
    assert w.val("SELECT stock FROM prices WHERE id=?", p["id"]) == p["stock"] - 1


def test_rafts_wait_for_real_supplies(juna):
    w = juna
    n = w.npc("k25ilario")
    w.x("UPDATE npcs SET place=?,doing='working' WHERE id=?", w.here, n["id"])
    n = w.npc(n["id"])
    assert people.take_order(w, n, "promise m:rafts 4", 260)[0]
    advance(w, 5)
    assert w.get("orders")[0]["work"] == 4
    for name, qty in [("rope", 1), ("wood", 4), ("knife", 1)]:
        iid = actions.make_item(w, name, "tool" if name == "knife" else "material",
                                [name], "npc", n["id"], "pack", owner=n["id"])
        w.x("UPDATE items SET qty=? WHERE id=?", qty, iid)
    advance(w, 4)
    assert not w.get("orders")
    assert w.val("SELECT count(*) FROM offers WHERE npc_id=? AND copper=260", n["id"]) == 1
