from types import SimpleNamespace

from game import actions, craft, manifest, people, promises, wares
from game.db import World
from conftest import act


def setup_maker(w):
    w.x("UPDATE npcs SET place=?, doing='at work' WHERE id='odrun'", w.here)
    return w.npc("odrun")


def item(w, name="wooden cup", kind="tool", tags=()):
    return actions.make_item(w, name, kind, list(tags), "npc", "odrun", "pack", owner="odrun")


def promise(w, ref, price=0, hours=2):
    r = SimpleNamespace(deed="take_order", deed_ref=f"promise {ref} {hours}", deed_copper=price, deed_to="player")
    return actions.deed(w, w.npc("odrun"), r)[0]


def test_promised_pickup(world, tmp_path):
    w = world
    n = setup_maker(w)
    ref = f"i{item(w)}"
    assert ref in manifest.scene(w, n["id"])
    assert "promise REF" not in manifest.scene(w)
    assert promise(w, ref, 5)
    assert not promise(w, ref)
    assert "Pending pickup" in manifest.referee_view(w)
    people.finish_orders(w)
    due = w.get("orders")[0]["ready"]
    w.set("minute", due - 1)
    promises.hour(w)
    assert not w.one("SELECT * FROM offers WHERE ref=?", ref)
    w.con.commit()
    saved = World(tmp_path / "world.db")
    try:
        saved.set("minute", due)
        wares.hour(saved)
        promises.hour(saved)
        assert not saved.get("orders")
        offer, = saved.all("SELECT * FROM offers WHERE ref=?", ref)
        buy = act("buy", f"o{offer['id']}")
        saved.set("player", {**saved.me, "coin": 0})
        actions.do_buy(saved, buy, actions.Ctx(saved))
        saved.set("player", {**saved.me, "coin": 10})
        saved.x("UPDATE npcs SET place='' WHERE id='odrun'")
        actions.do_buy(saved, buy, actions.Ctx(saved))
        assert saved.me["coin"] == 10 and saved.val("SELECT open FROM offers WHERE id=?", offer["id"])
        before = setup_maker(saved)["coin"]
        for _ in range(2):
            actions.do_buy(saved, buy, actions.Ctx(saved))
        assert saved.me["coin"] == 5 and saved.npc("odrun")["coin"] == before + 5
        assert saved.val("SELECT owner FROM items WHERE id=?", int(ref[1:])) == "player"
    finally:
        saved.con.close()


def test_missing_goods_and_departure(world):
    w = world
    setup_maker(w)
    i = item(w)
    assert not promise(w, f"i{i}", -1)
    assert not promise(w, f"i{i}", hours=0)
    assert not promise(w, "i99999999")
    assert promise(w, f"i{i}")
    w.x("UPDATE items SET owner='player' WHERE id=?", i)
    w.set("minute", w.minute + 180)
    promises.hour(w)
    assert not w.one("SELECT * FROM offers WHERE ref=?", f"i{i}")
    assert not w.get("orders")
    assert promise(w, f"i{item(w)}")
    w.x("UPDATE npcs SET doing='dead' WHERE id='odrun'")
    promises.hour(w)
    assert not w.get("orders")


def test_recipe_work_and_free_collection(world):
    w = world
    setup_maker(w)
    w.x("""INSERT INTO recipes(id,name,output,hours,dc,known,teachers,materials,tools)
           VALUES('cup','cup','cup',2,15,0,'["odrun"]','{"testwood":2}','["testknife"]')""")
    wood = item(w, "wood", "material", ["testwood"])
    assert not promise(w, "r:cup")
    knife = item(w, "knife", "tool", ["testknife"])
    assert not promise(w, "r:cup")
    w.x("UPDATE items SET qty=2 WHERE id=?", wood)
    assert not promise(w, "r:cup", hours=1)
    assert promise(w, "r:cup")
    assert not promise(w, "r:cup")
    due = w.get("orders")[0]["ready"]
    w.set("minute", due - 60)
    promises.hour(w)
    promises.hour(w)
    assert w.get("orders")[0]["work"] == 1
    w.set("minute", due)
    w.x("UPDATE npcs SET doing='asleep' WHERE id='odrun'")
    promises.hour(w)
    assert w.get("orders")[0]["work"] == 1
    setup_maker(w)
    w.x("UPDATE items SET cond=0 WHERE id=?", knife)
    w.set("minute", due + 60)
    promises.hour(w)
    assert w.val("SELECT qty FROM items WHERE id=?", wood) == 2
    w.x("UPDATE items SET cond=100 WHERE id=?", knife)
    w.set("minute", due + 120)
    promises.hour(w)
    assert w.val("SELECT qty FROM items WHERE id=?", wood) == 0
    offer, = w.all("SELECT * FROM offers WHERE npc_id='odrun' AND open=1")
    it = w.one("SELECT * FROM items WHERE id=?", int(offer["ref"][1:]))
    assert craft.quality(w, it) is not None
    before = w.me["coin"]
    actions.do_buy(w, act("buy", f"o{offer['id']}"), actions.Ctx(w))
    assert w.me["coin"] == before and w.val("SELECT owner FROM items WHERE id=?", it["id"]) == "player"
