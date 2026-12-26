"""Worlds and packets from before copper, silver and gold."""
import copy
import json

from game import coins, craft, gear, table
from game.actions import move_item
from game.db import World
from test_table import PLACE, P


def test_old_sums_are_told_in_the_new_money():
    assert coins.text("It costs 3 pence.") == "It costs 30 copper."
    assert coins.text("Two shillings and sixpence") != "" and "shilling" not in coins.text("He owes two shillings.")
    done = "It costs 30 copper, or 1 silver 20 copper."
    assert coins.text(done) == done


def test_an_old_packet_is_read_in_the_new_money_and_a_new_one_left_alone():
    new = P(PLACE)
    assert coins.packet(copy.deepcopy(new)) == new
    old = copy.deepcopy(new)
    old["goods"] = [{**{k: v for k, v in g.items() if k != "copper"}, "pence": g["copper"] / 10} for g in old["goods"]]
    old["people"] = [{**x, "purse": x["purse"] / 10} for x in old["people"]]
    assert coins.packet(old) == new


def test_the_packets_that_come_with_the_game_are_in_the_new_money_and_go_in(world, tmp_path):
    b = table.Box(tmp_path / "packets.db")
    for p in b.ready():
        said = json.dumps(p["body"]).lower()
        assert p["kind"] == "nature" or not any(x in said for x in ("shilling", "pence", "penny", "pennies"))  # a plant may be called a penny something
        assert all(g["copper"] >= 5 for g in p["body"].get("goods", []))
    ready = sum(1 for _ in b.ready())
    assert ready and table.apply_ready(world, b) == ready and not table.apply_ready(world, b)
    b.close()


def old_world(path):
    """This world, put back into the old money."""
    w = World(path)
    w.x("ALTER TABLE prices RENAME COLUMN copper TO pence")
    w.x("ALTER TABLE offers RENAME COLUMN copper TO pence")
    w.x("UPDATE prices SET pence=pence/10.0")
    w.x("UPDATE npcs SET coin=coin/10.0")
    w.set("player", {**w.me, "coin": 40})
    w.set("worth", {"1": dict(tier=6, kind="spoon", plain=2)})
    w.set("makers", None)
    w.con.close()


def test_an_old_world_is_converted_once_and_only_once(seed_db, tmp_path):
    import shutil
    p = tmp_path / "old.db"
    shutil.copy(seed_db, p)
    first = World(p)
    price, coin = first.all("SELECT id,copper FROM prices ORDER BY id"), first.all("SELECT id,coin FROM npcs ORDER BY id")
    first.con.close()
    old_world(p)
    for _ in range(3):
        w = World(p)
        assert w.all("SELECT id,copper FROM prices ORDER BY id") == price and w.all("SELECT id,coin FROM npcs ORDER BY id") == coin
        assert w.me["coin"] == 400 and w.get("worth")["1"]["tier"] == craft.PERFECT and w.get("worth")["1"]["plain"] == 20 and w.get("makers")
        w.con.close()


def test_what_a_thing_is_made_of_decides_how_it_handles(world):
    assert len(gear.TIER_LEVEL) == len(craft.TIERS)
    from game.actions import make_item
    i = make_item(world, "ash spear", "made", [], "player", "player", "right hand", "ash")
    good = gear.forge(world, i, "ash spear", 4, "ash", parts=dict(head=7, shaft=0, fitting=4))["a"]
    assert good["force"] > good["tough"]


def test_a_thing_nobody_has_looked_at_keeps_its_quality_when_split_or_sold(world):
    for it in world.all("SELECT * FROM items WHERE kind='tool' AND owner NOT IN ('','player') LIMIT 12"):
        want = craft.quality(world, it)
        world.set("graded", {})
        move_item(world, it, "player", "", "pack", 1)
        world.x("UPDATE items SET owner='player' WHERE id=?", it["id"])
        assert craft.quality(world, world.one("SELECT * FROM items WHERE id=?", it["id"])) == want
