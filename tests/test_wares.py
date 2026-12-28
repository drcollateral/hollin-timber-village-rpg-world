"""A town's goods can be bought in the town, or in the house of whoever sells them."""
import pytest

from game import actions, manifest, wares
from conftest import act


@pytest.fixture
def town(world):
    """A made-up town with two houses. Peat is priced at the town, and its gatherer works in the peat house."""
    yard = world.one("SELECT * FROM places WHERE id='yard'")
    for pid, name, kind, indoor in (("zz", "Testham", "town", 0), ("zz_in1", "the stacked house", "town", 1), ("zz_in2", "the Orrel house", "town", 1)):
        p = {**yard, "id": pid, "name": name, "kind": kind, "indoor": indoor, "x": 400.0, "y": 400.0, "known": 1, "visited": 1, "tags": "[]"}
        world.x(f"INSERT INTO places({','.join(p)}) VALUES({','.join('?' * len(p))})", *p.values())
    for nid, name, trade, day in (("zza", "Quill Marsh", "peat gatherer", "zz_in1"), ("zzb", "Tam Orrel", "baker", "zz")):
        plan = f"6 zz up and about; 8 {day} at work; 18 zz at supper; 22 zz asleep"
        n = {**world.one("SELECT * FROM npcs WHERE id='odrun'"), "id": nid, "name": name, "trade": trade, "home": "zz", "place": "zz", "is_local": 0, "known_name": 1, "sched": plan, "rest_sched": plan, "variants": "[]", "doing": "about", "held_until": 10 ** 9, "coin": 0}
        world.x(f"INSERT INTO npcs({','.join(n)}) VALUES({','.join('?' * len(n))})", *n.values())
    for gid, name, seller in (("peat", "sack of peat", "zza"), ("cake", "flat cake", "zzb")):
        world.x("INSERT INTO prices(id,name,kind,copper,place,seller,stock,tags,known,material) VALUES(?,?,'material',5,'zz',?,9,'[]',0,'')", gid, name, seller)
    world.set("minute", 1440 + 600)
    world.set("player", {**world.me, "coin": 100})
    return world


def buy(w, what, here, seller=None):
    w.set("place", here)
    if seller:
        w.x("UPDATE npcs SET place=? WHERE id=?", seller, "zza" if "peat" in what else "zzb")
    c = actions.Ctx(w)
    actions.perform(w, act("buy", what), c)
    return " ".join(c.facts)


@pytest.mark.parametrize("here", ["zz", "zz_in1"])
def test_bought_in_the_town_or_in_the_sellers_own_house(town, here):
    assert "You buy sack of peat for 5 copper." in buy(town, "peat", here, here)
    assert town.me["coin"] == 95 and town.npc("zza")["coin"] == 5 and town.val("SELECT stock FROM prices WHERE id='peat'") == 8


def test_the_seller_is_out_and_a_neighbour_is_told_where_to_look(town):
    """'is not sold here... Nothing is for sale here', in a house stacked to the roof with it."""
    t = buy(town, "peat", "zz_in1", "zz")
    assert t == "Quill Marsh is not here to sell it to you. By day they are usually here." and town.me["coin"] == 100
    assert buy(town, "peat", "zz", "zz_in1") == "Quill Marsh is not here to sell it to you. By day they are usually at the stacked house."


def test_a_stranger_is_not_told_where_anybody_is(town):
    town.x("UPDATE npcs SET known_name=0, epithet='a sooty person' WHERE id='zza'")
    assert buy(town, "peat", "zz_in1", "zz") == "A sooty person is not here to sell it to you."


def test_nor_of_a_place_the_player_does_not_know(town):
    town.x("UPDATE places SET known=0 WHERE id='zz_in1'")
    assert buy(town, "peat", "zz", "zz_in1") == "Quill Marsh is not here to sell it to you."


def test_where_somebody_has_gone_off_to_today_is_not_told(town):
    town.x("""UPDATE npcs SET variants='[{"cond":{"mod":1,"days":[0]},"sched":"6 zz_in2 on some errand"}]' WHERE id='zza'""")
    assert buy(town, "peat", "zz", "zz_in2") == "Quill Marsh is not here to sell it to you. By day they are usually at the stacked house."


def test_a_house_known_by_its_name_or_its_people(town):
    assert [r["id"] for r in wares.at(town, "zz_in2")] == ["cake"]  # the Orrel house
    town.x("UPDATE npcs SET home='zz_in2' WHERE id='zza'")
    assert {r["id"] for r in wares.at(town, "zz_in2")} == {"cake", "peat"}


def test_in_somebody_elses_house_it_is_said_who_sells_it(town):
    assert buy(town, "peat", "zz_in2", "zz") == "Sack of peat is not sold in here. Quill Marsh sells it in Testham. By day they are usually at the stacked house."
    assert "is not sold here" in buy(town, "anvil", "zz_in2")


def test_the_house_shows_its_goods_and_the_seller_can_offer_them(town):
    town.set("place", "zz_in1")
    town.x("UPDATE npcs SET place='zz_in1' WHERE id='zza'")
    assert "p:peat = sack of peat" in manifest.referee_view(town) and "p:cake" not in manifest.referee_view(town)
    assert "p:peat" in dict(actions.goods_of(town, town.npc("zza"))) and actions._hand_over(town, town.npc("zza"), "p:peat") == "sack of peat"


def test_hollin_sells_where_it_always_did(world):
    for p in world.all("SELECT id FROM places WHERE kind='village'"):
        assert wares.at(world, p["id"]) == world.all("SELECT * FROM prices WHERE place=? ORDER BY rowid", p["id"]) and not wares.elsewhere(world, p["id"])
