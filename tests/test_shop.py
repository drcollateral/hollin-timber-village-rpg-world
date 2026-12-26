"""Odrun's shop is poor: no lathe and no long auger. Older worlds had them, and there they go back to whoever lent them."""
import json

from game import people, shop
from game.db import World

LENT = ("pole lathe", "long shell auger")
has = lambda w, name: w.val("SELECT COUNT(*) FROM items WHERE name=?", name)
said = lambda w, n: " ".join(json.loads(w.npc(n)["private"]))


def written(w):
    return "\n".join(str(v) for t in ("npcs", "places", "recipes", "items") for r in w.all(f"SELECT * FROM {t}") for v in r.values()) + w.get("almanac")


def older(world, tmp_path):
    """The same world as it was before, with both things in the shop."""
    for name, kind, tag in ((LENT[0], "fixture", "lathe"), (LENT[1], "tool", "longbore")):
        world.x("INSERT INTO items(name,kind,tags,holder_type,holder_id,slot,owner,material,qty,notes,hidden) VALUES(?,?,?,'place','shop','','odrun','iron',1,'',0)", name, kind, json.dumps([tag]))
    world.x("UPDATE items SET name='turning gouge' WHERE name='bowl gouge'")
    world.x("UPDATE places SET description=description||' A pole lathe stands at the back, a shaving horse by the stove, and' WHERE id='shop'")
    world.x("DELETE FROM meta WHERE key='lent'")
    path = world.con.execute("PRAGMA database_list").fetchone()[2]
    world.con.close()
    return World(path)


def test_a_new_shop_has_neither(world):
    assert not has(world, LENT[0]) and not has(world, LENT[1]) and has(world, "bowl gouge") == 1
    assert "pole lathe" not in written(world) and "turning gouge" not in written(world)
    assert world.get("lent") is False and shop.NOW not in said(world, "odrun")
    bowl = world.one("SELECT * FROM recipes WHERE id='bowl'")
    assert bowl["name"] == "carved bowl" and "lathe" not in bowl["tools"]


def test_in_an_older_world_they_are_lent_and_go_while_the_player_is_out(world, tmp_path):
    w = older(world, tmp_path)
    assert w.get("lent") is True and shop.NOW in said(w, "odrun") and shop.NOW in said(w, "tam")
    for here in ("shop", "loft", "yard"):
        w.set("place", here); shop.fetch(w)
        assert has(w, LENT[0]) == has(w, LENT[1]) == 1
    before = w.val("SELECT COUNT(*) FROM items")
    w.set("place", "alehouse"); shop.fetch(w)
    assert not has(w, LENT[0]) and not has(w, LENT[1]) and w.val("SELECT COUNT(*) FROM items") == before - 2
    assert shop.GONE in said(w, "odrun") and shop.NOW not in said(w, "odrun") and "pole lathe" not in w.place("shop")["description"]
    assert w.val("SELECT COUNT(*) FROM facts WHERE text=?", shop.FACT) == 1
    shop.fetch(w)
    assert w.val("SELECT COUNT(*) FROM facts WHERE text=?", shop.FACT) == 1
    w.con.close()


def test_somebody_who_works_iron_can_make_a_long_auger(world):
    smith = next(n for n in world.all("SELECT * FROM npcs") if "smith" in json.loads(n["roles"]))
    assert people.can_make(world, smith, "long shell auger") is not None and people.can_make(world, world.npc("odrun"), "long shell auger") is None
    line, _ = people.take_order(world, smith, "long shell auger", 300)
    assert "will make you" in line
    world.set("minute", world.minute + 7 * 1440)
    people.finish_orders(world)
    made = world.one("SELECT * FROM items WHERE name LIKE '%shell auger%'")
    assert json.loads(made["tags"]) == ["longbore"]


def test_the_carrier_waits_if_the_player_has_walked_off_with_the_auger(world, tmp_path):
    w = older(world, tmp_path)
    w.x("INSERT INTO projects(name,recipe,hours,dc,tools,output,material,place,owner) VALUES('bowl','bowl',4,10,?,'bowl','','shop','player')", json.dumps(["gouge", "lathe"]))
    w.set("place", "alehouse")
    w.x("UPDATE items SET holder_type='player', holder_id='player', slot='right hand' WHERE name=?", LENT[1])
    shop.fetch(w)
    assert has(w, LENT[0]) == has(w, LENT[1]) == 1 and shop.GONE not in said(w, "odrun")
    w.x("UPDATE items SET holder_type='place', holder_id='shop', slot='' WHERE name=?", LENT[1])
    shop.fetch(w)
    assert not has(w, LENT[0]) and not has(w, LENT[1]) and shop.GONE in said(w, "odrun")
    assert "lathe" not in w.val("SELECT tools FROM projects WHERE recipe='bowl'")  # a bowl already begun can still be finished
    w.con.close()
