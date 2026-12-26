"""Altering a thing: one in, one out, whatever it is and however it goes."""
import json
import shutil

import pytest

from conftest import act
from game import actions, alter, craft, gear, looks, manifest, owners, parts, rules
from game.db import World


@pytest.fixture
def shop(world):
    world.set("place", "shop")
    world.set("minute", 9 * 60 + 3 * 1440)
    me = world.me
    me.update(fatigue=5, hunger=5, cold=0)
    world.set("player", me)
    return world


def fixed(monkeypatch, a, b):
    real = rules.roll

    def roll(w, stream, bonus, dc):
        t = a + b + bonus
        return dict(real(w, stream, bonus, dc), dice=[a, b], total=t, margin=t - dc, ok=t >= dc)
    monkeypatch.setattr(rules, "roll", roll)


def do(w, verb, target="", c=None, **k):
    c = c or actions.Ctx(w)
    actions.perform(w, act(verb, target, **k), c)
    return c


def row(w, i):
    return w.one("SELECT * FROM items WHERE id=?", i)


def count(w):
    return w.val("SELECT SUM(qty) FROM items WHERE qty>0"), w.val("SELECT COUNT(*) FROM items WHERE qty>0")


def make(w, name, kind, slot="pack", tags=(), material="", owner="player", tier=2, qty=1):
    i = actions.make_item(w, craft.named(tier, name), kind, list(tags), "player", "player", slot, material, owner, f"{craft.TIERS[tier]} work, by Somebody")
    w.x("UPDATE items SET qty=? WHERE id=?", qty, i)
    parts.record(w, i, tier=tier, kind=name, plain=40, parts={}, maker="Somebody")
    gear.forge(w, i, name, tier, material)
    return i


THINGS = [("wool shirt", "clothing", "worn", "low-necked wool shirt"), ("leather boots", "clothing", "worn", "cut-down leather boots"), ("small box", "container", "right hand", "carved small box"), ("canvas bag", "container", "left hand", "patterned canvas bag"),
          ("belt knife", "tool", "belt", "notched belt knife"), ("ash spear", "made", "right hand", "short ash spear"), ("bowl", "made", "pack", "carved bowl"), ("sword guard", "part", "pack", "filed sword guard"), ("chair", "made", "right hand", "low chair")]


@pytest.mark.parametrize("dice", [(10, 9), (6, 6), (1, 1)])
@pytest.mark.parametrize("name,kind,slot,new", THINGS)
def test_one_in_and_one_out_for_anything(shop, monkeypatch, name, kind, slot, new, dice):
    fixed(monkeypatch, *dice)
    i = make(shop, name, kind, slot, material="ash" if "ash" in name else "")
    n, was = count(shop), row(shop, i)
    c = do(shop, "alter", f"i{i}", detail=new, hours=1)
    it = row(shop, i)
    assert count(shop) == n and not shop.val("SELECT 1 FROM projects"), c.facts
    assert alter.plain(it["name"]) == (name if dice == (1, 1) else new)
    for k in ("kind", "slot", "holder_type", "holder_id", "owner", "tags", "material", "qty", "inside"):
        assert it[k] == was[k]
    assert parts.maker_of(shop, it) == "Somebody" and c.minutes >= 60


def test_what_is_worn_stays_on_and_is_seen(shop, monkeypatch):
    fixed(monkeypatch, 7, 7)
    i = make(shop, "wool shirt", "clothing", "worn", ["warm"], "wool")
    do(shop, "alter", f"i{i}", detail="a shirt with a low neck", hours=1, materials=["wool"], tools=["cut"])
    assert row(shop, i)["slot"] == "worn" and "low neck shirt" in str(looks.today(shop))


@pytest.mark.parametrize("old", range(9))
def test_altering_never_makes_a_thing_better_made(shop, monkeypatch, old):
    me = shop.me
    me["skills"]["woodwork"] = 9
    shop.set("player", me)
    i = make(shop, "bowl", "made", tier=old)
    fixed(monkeypatch, 10, 10)
    do(shop, "alter", f"i{i}", detail="carved bowl", hours=1, careful=True)
    assert craft.quality(shop, row(shop, i)) <= old
    fixed(monkeypatch, 1, 2)
    do(shop, "alter", f"i{i}", detail="footed bowl", hours=1, difficulty="extreme")
    assert craft.quality(shop, row(shop, i)) <= min(old, 3)


def test_a_long_alteration_goes_on_from_where_it_was(shop, monkeypatch):
    fixed(monkeypatch, 7, 7)
    i = make(shop, "small box", "container", "right hand")
    n = count(shop)
    c = do(shop, "alter", f"i{i}", detail="leaf-carved small box", hours=5, minutes=120)
    assert "not done yet" in " ".join(c.facts) and row(shop, i)["name"] == "small box" and count(shop) == n
    assert "half altered into: leaf-carved small box" in manifest.referee_view(shop)
    do(shop, "alter", f"i{i}", detail="", minutes=120)
    do(shop, "alter", f"i{i}", detail="leaf-carved small box", hours=5, minutes=120)
    assert row(shop, i)["name"] == "leaf-carved small box" and count(shop) == n and "half altered" not in manifest.referee_view(shop)


def test_a_few_from_a_stack_leave_the_rest_alone(shop, monkeypatch):
    fixed(monkeypatch, 7, 7)
    i = make(shop, "peg", "made", qty=6)
    total = shop.val("SELECT SUM(qty) FROM items")
    c = actions.Ctx(shop)
    do(shop, "alter", f"i{i}", c, detail="notched peg", hours=.5, quantity=2)
    new = shop.one("SELECT * FROM items WHERE name='notched peg'")
    assert row(shop, i)["qty"] == 4 and row(shop, i)["name"] == "peg" and new["qty"] == 2 and shop.val("SELECT SUM(qty) FROM items") == total
    do(shop, "put_down", f"i{i}", c, quantity=2)
    assert row(shop, new["id"])["holder_type"] == "place"  # 'it' is now the altered one


def test_what_is_added_is_used_up_and_must_be_there(shop, monkeypatch):
    fixed(monkeypatch, 7, 7)
    i = make(shop, "wool coat", "clothing", "worn", material="wool")
    c = do(shop, "alter", f"i{i}", detail="leather-elbowed wool coat", hours=1, materials=["leather"])
    assert "You need 1 leather" in " ".join(c.facts) and row(shop, i)["name"] == "wool coat" and c.minutes == 0
    scrap = actions.make_item(shop, "leather scrap", "material", ["leather"], "player", "player", "pack", "leather")
    do(shop, "alter", f"i{i}", detail="leather-elbowed wool coat", hours=1, materials=["leather"])
    assert row(shop, i)["name"] == "leather-elbowed wool coat" and row(shop, scrap)["qty"] == 0


def test_mending_makes_it_sound_and_not_two(shop, monkeypatch):
    fixed(monkeypatch, 7, 7)
    i = make(shop, "wool coat", "clothing", "worn")
    assert "wants mending" in " ".join(do(shop, "alter", f"i{i}", detail="mended wool coat", hours=1).facts)
    shop.x("UPDATE items SET cond=40 WHERE id=?", i)
    n = count(shop)
    do(shop, "alter", f"i{i}", detail="mended wool coat", hours=1)
    assert row(shop, i)["cond"] > 40 and row(shop, i)["name"] == "wool coat" and count(shop) == n


# ------------------------------------------------------------ and work never makes something from nothing
def test_nothing_is_made_out_of_nothing(shop):
    make(shop, "wool shirt", "clothing", "worn")
    n = count(shop)
    c = do(shop, "work", detail="low v-necked shirt", hours=1, tools=["cut"])
    assert "out of something" in " ".join(c.facts) and "the wool shirt you have" in " ".join(c.facts).replace("To change ", "") and count(shop) == n
    assert not shop.val("SELECT 1 FROM projects") and c.minutes == 0
    shop.x("INSERT INTO recipes(id,name,hours,dc,dc_unknown,materials,tools,output,known,teachers,sell,note) VALUES('own77','low v-necked shirt',1,11,15,'{}','[]','low v-necked shirt',0,'[]',10,'')")  # as an older save has it
    shop.set("learning", {"own77": .2})
    for k in dict(target="r:own77"), dict(detail="low v-necked shirt"):
        do(shop, "work", **k, hours=1)
    assert count(shop) == n and not shop.val("SELECT 1 FROM projects") and "own77" not in manifest.referee_view(shop)


def test_making_another_thing_out_of_a_finished_one_uses_it_up(shop):
    i = make(shop, "wool shirt", "clothing", "worn", material="wool")
    do(shop, "work", f"i{i}", detail="sack", hours=1, minutes=600)
    assert row(shop, i)["qty"] == 0 and shop.val("SELECT name FROM projects") == "sack"
    for _ in range(12):
        j = shop.val("SELECT id FROM projects WHERE status='open'")
        if not j:
            break
        do(shop, "work", f"j{j}", minutes=120)
    assert shop.val("SELECT SUM(qty) FROM items WHERE name LIKE '%sack' AND kind='made'") == 1
    do(shop, "work", detail="sack", hours=1)
    assert not shop.val("SELECT 1 FROM projects WHERE status='open'")


def test_raw_wood_is_still_counted_out_when_it_is_named(shop):
    b = shop.one("SELECT * FROM items WHERE name='ash billet' AND qty>=2")
    do(shop, "work", f"i{b['id']}", detail="ash stool", hours=6, materials=["ash"], minutes=60)
    assert row(shop, b["id"])["qty"] == b["qty"] - 1
    do(shop, "alter", f"i{b['id']}", detail="ash paddle", hours=3, minutes=60)  # stock is not altered: something is made of it
    assert row(shop, b["id"])["name"] == "ash billet" and shop.val("SELECT 1 FROM projects WHERE name='ash paddle'")


def test_a_thing_does_not_become_a_weapon_by_altering(shop):
    i = make(shop, "chair", "made", "right hand", material="ash")
    do(shop, "alter", f"i{i}", detail="ash club", hours=1, minutes=60)
    assert row(shop, i)["qty"] == 0 and shop.val("SELECT name FROM projects") == "ash club"


# ------------------------------------------------------------ what goes on being true of it
def test_a_weapon_handles_as_it_did_unless_it_is_spoiled(shop, monkeypatch):
    i = make(shop, "ash spear", "made", "right hand", tier=5, material="ash")
    a = gear.of(shop, row(shop, i))["a"]
    fixed(monkeypatch, 10, 8)
    do(shop, "alter", f"i{i}", detail="carved ash spear", hours=1)
    assert gear.of(shop, row(shop, i))["a"] == a and row(shop, i)["name"] == "excellent carved ash spear"
    fixed(monkeypatch, 1, 1)
    do(shop, "alter", f"i{i}", detail="shorter carved ash spear", hours=1)
    worse = gear.of(shop, row(shop, i))["a"]
    assert all(worse[k] < a[k] for k in a) and craft.quality(shop, row(shop, i)) == 1


def test_taking_it_apart_does_not_undo_the_harm(shop, monkeypatch):
    fixed(monkeypatch, 7, 7)
    for n, m in (("spear head", ""), ("spear shaft", "ash")):
        parts.turn_out(shop, n, 6, {}, "Gifted", ("player", "player"), "player", 50, "pack", m)
    do(shop, "fit", detail="spear")
    i = shop.val("SELECT MAX(id) FROM items")
    fixed(monkeypatch, 1, 1)
    do(shop, "alter", f"i{i}", detail="slim spear", hours=1)
    do(shop, "take_apart", f"i{i}")
    got = {parts.goes(x, "spear"): craft.quality(shop, x) for x in parts.reach(shop) if parts.goes(x, "spear") and "Gifted" in x["notes"]}
    assert got["head"] <= 1 and got["shaft"] <= 3


def test_things_in_the_world_already_keep_their_quality(shop, monkeypatch):
    fixed(monkeypatch, 10, 9)
    i = actions.make_item(shop, "drawknife", "tool", ["shape"], "player", "player", "pack", "steel and ash")
    q, a = craft.quality(shop, row(shop, i)), gear.of(shop, row(shop, i))["a"]
    do(shop, "alter", f"i{i}", detail="carved drawknife", hours=1)
    assert craft.quality(shop, row(shop, i)) == q and gear.of(shop, row(shop, i))["a"] == a and craft.seen_as(shop, row(shop, i))


def test_a_stolen_thing_is_known_again_when_it_is_altered(world, monkeypatch):
    fixed(monkeypatch, 7, 7)
    i = actions.make_item(world, "wool shawl", "clothing", [], "place", "yard", "", "wool", "berta")
    world.set("place", "yard")
    world.set("minute", 10 * 60 + 3 * 1440)
    world.x("UPDATE npcs SET place='edge', held_until=99999999 WHERE place='yard'")
    assert "not yours to alter" in " ".join(do(world, "alter", f"i{i}", detail="short wool shawl", hours=1).facts)
    do(world, "take", f"i{i}")
    do(world, "alter", f"i{i}", detail="short wool shawl", hours=1)
    assert row(world, i)["owner"] == "berta" and row(world, i)["name"] == "short wool shawl"
    world.x("UPDATE items SET slot='worn' WHERE id=?", i)
    world.x("UPDATE npcs SET place='yard', doing='about' WHERE id='berta'")
    owners.recognise(world)
    assert world.get("missing")[0]["told"]


def test_a_grade_nobody_has_told_stays_out_of_the_name(shop, monkeypatch):
    fixed(monkeypatch, 7, 7)
    for _ in range(12):
        i = actions.make_item(shop, "wool shirt", "clothing", [], "player", "player", "pack", "wool")
        for name in ("low-necked wool shirt", "short low-necked wool shirt"):
            do(shop, "alter", f"i{i}", detail=name, hours=.2)
            assert row(shop, i)["name"] == name


def test_what_it_is_called_afterwards():
    for was, said, now in (("leather boots", "leather shoes", "leather shoes"), ("wool shirt", "a shirt with a deep neck", "deep neck shirt"), ("fine wool shirt", "deep v neck", "deep v neck shirt"), ("belt knife", "knife with a longer grip", "longer grip knife"),
                           ("wool coat", "patched coat", "wool coat"), ("fine sword", "engraved fine sword", "engraved sword"), ("sword guard", "filed guard", "filed guard"), ("wool coat", "", "wool coat"), ("stool", "carved seat", "carved seat stool")):
        assert alter.called(dict(name=was), said) == now


def test_cloth_is_not_called_wood(shop):
    i = make(shop, "wool coat", "clothing", "worn", material="wool")
    c = do(shop, "work", f"i{i}", detail="sack", hours=1, minutes=60)
    assert "wood" not in " ".join(c.facts + c.rolls).replace("woodwork", ""), c.rolls


def test_food_and_broken_things_are_not_altered(shop):
    a, b = actions.make_item(shop, "loaf", "food", ["food"], "player", "player", "pack"), actions.make_item(shop, "broken ash spear", "material", [], "player", "player", "pack")
    for i in (a, b):
        n = count(shop)
        c = do(shop, "alter", f"i{i}", detail="carved thing", hours=1)
        assert count(shop) == n and c.minutes == 0 and not shop.val("SELECT 1 FROM projects")


def test_an_older_save_can_alter_at_once(seed_db, tmp_path):
    p = tmp_path / "old.db"
    shutil.copy(seed_db, p)
    w = World(p)
    w.x("DELETE FROM meta WHERE key='altering'")
    i = w.val("SELECT id FROM items WHERE holder_type='player' AND slot='worn' AND kind='clothing'")
    n = count(w)
    w.set("minute", 10 * 60 + 1440)
    do(w, "alter", f"i{i}", detail="", hours=1)
    do(w, "alter", f"i{i}", detail="cut-down thing", hours=1)
    assert count(w) == n and json.loads(row(w, i)["tags"]) is not None
    w.con.close()
