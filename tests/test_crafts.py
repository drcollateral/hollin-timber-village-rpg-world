"""What a thing is made of decides which skill makes it, and handiness lies under them all."""
import json
from pathlib import Path

import pytest

from conftest import act
from game import actions, alter, callings, craft, crafts, feats, gear, rules, view
from test_bodies import item
from test_craft import shop  # noqa: F401


def rolls(monkeypatch, margin=2, dice=(6, 6)):
    """Every roll comes out the same. The skill each one was thrown on is kept."""
    seen = []
    monkeypatch.setattr(feats, "_list", lambda: [])  # what a feat pays comes on top
    real = actions.Ctx.roll

    def roll(self, stream, skill, *a, **k):
        seen.append((stream, skill))
        return real(self, stream, skill, *a, **k)
    monkeypatch.setattr(actions.Ctx, "roll", roll)
    monkeypatch.setattr(rules, "roll", lambda w, s, bonus, dc: dict(dice=list(dice), bonus=bonus, total=dc + margin, dc=dc, margin=margin, ok=margin >= 0))
    return seen


def stuff(w, name, tag, qty=5, kind="material", mat=""):
    i = actions.make_item(w, name, kind, [tag] if tag else [], "place", w.here, "", mat)
    w.x("UPDATE items SET qty=? WHERE id=?", qty, i)
    return i


def work(w, detail, materials, **k):
    c = actions.Ctx(w)
    actions.perform(w, act("work", detail=detail, materials=materials, tools=k.pop("tools", []), hours=1, minutes=600, difficulty="ordinary", **k), c)
    return c


@pytest.mark.parametrize("name,materials,skill,others", [
    ("dart", {"bone": 1}, "bonework", []), ("stool", {"larch": 2, "ash": 1}, "woodwork", []), ("comb", {"horn": 1}, "bonework", []), ("belt", {"leather": 1}, "leatherwork", []),
    ("shirt", {"linen": 2, "thread": 1}, "needlework", []), ("basket", {"willow": 1}, "needlework", []), ("bowl", {"clay": 1}, "clay and stone", []), ("bowl", {"sycamore": 1}, "woodwork", []),
    ("knife blade", {"iron": 1}, "metalwork", []), ("stew", {"meat": 1, "turnips": 1}, "cooking", []), ("salve", {"fat": 1, "herbs": 1}, "cooking", []), ("drum", {"ash": 2, "skin": 1}, "woodwork", ["leatherwork"]),
    ("shoes", {"leather": 1, "thread": 1}, "leatherwork", []), ("box", {"pear": 1, "nails": 4}, "woodwork", []), ("rope", {"hemp": 3}, "needlework", []), ("flute", {"flamingo upper leg bone": 1}, "bonework", []), ("thing", {}, "woodwork", [])])
def test_the_stuff_decides(name, materials, skill, others):
    assert crafts.of(name, materials) == (skill, others)


def test_each_part_goes_to_its_craft():
    assert crafts.by_part(("hoop", "drumhead", "fitting"), "woodwork", ["leatherwork"]) == {"hoop": "woodwork", "drumhead": "leatherwork", "fitting": "woodwork"}
    assert crafts.by_part(("blade", "handle", "fitting"), "metalwork", ["bonework"]) == {"blade": "metalwork", "handle": "bonework", "fitting": "metalwork"}
    assert crafts.by_part(("seat", "legs", "fitting"), "woodwork", []) == {"seat": "woodwork", "legs": "woodwork", "fitting": "woodwork"}


def test_the_judge_is_asked_only_when_the_stuff_does_not_tell():
    assert crafts.of("charm", {"stardust": 1}, "bonework")[0] == "bonework" and crafts.of("charm", {"ash": 1}, "bonework")[0] == "woodwork" and crafts.of("charm", {"stardust": 1}, "fighting")[0] == "woodwork"


@pytest.mark.parametrize("name,tag,skill", [("bone", "bone", "bonework"), ("piece of leather", "leather", "leatherwork"), ("length of linen", "linen", "needlework"), ("lump of clay", "clay", "clay and stone"), ("ash billet", "ash", "woodwork")])
def test_it_is_rolled_limited_and_practised_in_that_craft(shop, monkeypatch, name, tag, skill):  # noqa: F811
    seen = rolls(monkeypatch, 15)
    me = shop.me
    me["skills"] = {**{k: 0 for k in me["skills"]}, "woodwork": 9 if skill != "woodwork" else 0}
    me["practice"] = {}
    shop.set("player", me)
    stuff(shop, name, tag)
    c = work(shop, "odd thing", [tag])
    assert {s for stream, s in seen if stream in ("craft", "finish")} == {skill}, seen
    assert shop.me["practice"][skill] > 0 and shop.me["practice"][crafts.OVER] == pytest.approx(shop.me["practice"][skill] / 10, abs=.02)
    it = shop.one("SELECT * FROM items WHERE name LIKE '%odd thing%' AND qty>0")
    assert it and craft.quality(shop, it) <= craft.best_of(0) and c  # nine levels of woodwork do not make them a master of it


def test_choosing_wood_is_for_who_knows_timber_and_the_rest_for_the_craft(shop, monkeypatch):  # noqa: F811
    seen = rolls(monkeypatch)
    stuff(shop, "piece of leather", "leather"); stuff(shop, "ash billet", "ash")
    work(shop, "odd strap", ["leather"]); work(shop, "odd peg", ["ash"])
    assert [s for stream, s in seen if stream == "wood"] == ["leatherwork", "timber"]


def test_each_craft_makes_its_own_part_of_a_thing(shop, monkeypatch):  # noqa: F811
    seen = rolls(monkeypatch)
    stuff(shop, "ash billet", "ash"); stuff(shop, "goat skin", "skin")
    monkeypatch.setattr(crafts, "beside", lambda w, skill: False)
    was = {k: shop.me.get("practice", {}).get(k, 0) for k in crafts.ALL}
    c = work(shop, "small tabor", ["ash", "skin"])
    assert ("finish", "woodwork") in seen and ("finish leatherwork", "leatherwork") in seen
    got = {k: round(shop.me["practice"].get(k, 0) - was[k], 2) for k in ("woodwork", "leatherwork")}
    assert got["leatherwork"] > 0 and got["woodwork"] == pytest.approx(3 * got["leatherwork"], abs=.05)
    it = shop.one("SELECT * FROM items WHERE name LIKE '%small tabor%' AND qty>0")
    assert set(craft.parts_of(shop, it)) == {"wood", "leather"} and any("The leather of the small tabor: leatherwork" in x for x in c.rolls)


def test_changing_a_thing_goes_by_what_it_is_made_of(shop, monkeypatch):  # noqa: F811
    seen = rolls(monkeypatch)
    i = actions.make_item(shop, "wool shirt", "clothing", [], "player", "player", "pack", "wool")
    alter.alter(shop, shop.one("SELECT * FROM items WHERE id=?", i), act("alter", f"i{i}", detail="low-necked wool shirt", hours=1, difficulty="ordinary"), actions.Ctx(shop))
    assert ("alter", "needlework") in seen


# ------------------------------------------------------------ handiness
@pytest.mark.parametrize("level,plus", [(0, 0), (1, 0), (2, 1), (5, 2), (10, 5)])
def test_it_helps_at_any_making_and_nothing_else(shop, level, plus):  # noqa: F811
    me = shop.me
    me["skills"][crafts.OVER] = level
    shop.set("player", me)
    assert all(crafts.helps(shop, s) == plus for s in crafts.ALL) and not crafts.helps(shop, "footing") and not crafts.helps(shop, "timber")
    c = actions.Ctx(shop)
    at = {s: c.roll("x", s, 10, "x")["bonus"] - shop.me["skills"][s] for s in ("cooking", "footing")}
    assert at["cooking"] - at["footing"] == plus


def test_mastering_one_craft_brings_it_to_about_four(shop):  # noqa: F811
    me = shop.me
    me["skills"], me["practice"] = {k: 0 for k in me["skills"]}, {}
    shop.set("player", me)
    c = actions.Ctx(shop)
    for _ in range(sum(craft.NEED)):
        craft.practise(shop, "bonework", 1, c)
    assert shop.me["skills"]["bonework"] == craft.TOP and shop.me["skills"][crafts.OVER] == 4
    craft.practise(shop, "bonework", 420, c)  # nothing left to learn at it, and still the hands get used to things
    assert shop.me["skills"][crafts.OVER] == 4 + 1


def test_only_making_feeds_it(shop):  # noqa: F811
    was = shop.me.get("practice", {}).get(crafts.OVER, 0)
    craft.practise(shop, "footing", 5, actions.Ctx(shop))
    assert shop.me.get("practice", {}).get(crafts.OVER, 0) == was


# ------------------------------------------------------------ places, cooking, trades
def test_metal_is_worked_at_a_forge_and_nowhere_else(shop, monkeypatch):  # noqa: F811
    seen = rolls(monkeypatch)
    stuff(shop, "iron bar", "", mat="iron")
    c = work(shop, "iron hook", ["iron"])
    assert "forge" in " ".join(c.facts) and not seen
    actions.make_item(shop, "anvil", "fixture", [], "place", shop.here, "")
    work(shop, "iron hook", ["iron"])
    assert ("finish", "metalwork") in seen


def test_cooking_is_a_skill_and_shows_in_the_food(shop, monkeypatch):  # noqa: F811
    for margin, dice, tier, meals in ((2, (6, 6), 2, 3), (-9, (1, 2), 0, 2), (12, (8, 9), 4, 3)):
        seen = rolls(monkeypatch, margin, dice)
        shop.x("UPDATE items SET qty=0 WHERE kind='food'")
        i = stuff(shop, "raw mutton", "raw", 3, "food")
        shop.x("INSERT INTO items(name,kind,tags,holder_type,holder_id,slot,owner,material,notes) VALUES('fire','fixture','[\"fire\"]','place',?,'','','','')", shop.here)
        actions.perform(shop, act("cook", f"i{i}"), actions.Ctx(shop))
        it = item(shop, "cooked mutton")
        assert ("cook", "cooking") in seen and craft.quality(shop, it) == tier and it["qty"] == meals
        monkeypatch.undo()


def test_food_that_is_made_can_be_eaten(shop, monkeypatch):  # noqa: F811
    rolls(monkeypatch)
    stuff(shop, "bag of flour", "flour", mat="flour")
    work(shop, "bannock", ["flour"])
    it = shop.one("SELECT * FROM items WHERE name LIKE '%bannock%' AND qty>0")
    assert it["kind"] == "food" and "food" in json.loads(it["tags"])


@pytest.mark.parametrize("trade,skill", [("potter", "clay and stone"), ("tanner", "leatherwork"), ("cook", "cooking"), ("tailor", "needlework"), ("smith", "metalwork"), ("comb and button maker", "bonework"), ("carpenter", "woodwork"), ("horn carver", "bonework")])
def test_a_trade_begins_with_the_skill_it_uses(trade, skill):
    skills = callings.bring(trade)[0]
    assert max(skills, key=skills.get) == skill and sum(skills.values()) == 6


def test_every_trade_in_the_list_has_six_points_in_skills_there_are():
    assert all(sum(j["skills"].values()) == 6 and set(j["skills"]) <= set(rules.SKILLS) for j in callings.listed().values())
    here = Path(__file__).parent.parent
    assert (here / "game/trades.json").read_bytes() == (here / "atlas/book/professions/professions.json").read_bytes()


# ------------------------------------------------------------ bone
def test_bone_handles_as_bone(world):
    def a(material, form):
        r = [gear._make(world, i, form, 4, material, None, False, None, {})["a"] for i in range(60)]
        return {k: sum(x[k] for x in r) / 60 for k in r[0]}
    bone, plain, antler = a("bone", "dart"), a("", "dart"), a("antler", "dart")
    assert bone["force"] > plain["force"] and bone["tough"] < plain["tough"] < antler["tough"]


# ------------------------------------------------------------ saves from before, and what is shown
def test_an_older_save_keeps_its_woodwork_and_starts_the_rest_at_nothing(world):
    me = world.me
    me["skills"] = {k: v for k, v in me["skills"].items() if k not in crafts.ALL[1:] + (crafts.OVER,)}
    me["skills"]["woodwork"], me["practice"] = 5, {"woodwork": 37.5, "notice": 4}
    world.set("player", me); world.set("trade", "flamingo catcher")
    assert crafts.old(world)
    crafts.upgrade(world)
    now = world.me
    assert now["skills"]["woodwork"] == 5 and now["practice"]["woodwork"] == 37.5 and now["practice"]["notice"] == 4 and not any(now["skills"][s] for s in crafts.ALL[1:])
    assert (now["skills"][crafts.OVER], now["practice"][crafts.OVER]) == (1, 8.75)  # 150 hours in all by then, and 37.5 since
    assert not crafts.old(world)


def test_one_who_has_always_been_a_tanner_knows_leather(world):
    me = world.me
    me["skills"] = {k: v for k, v in me["skills"].items() if k not in crafts.ALL[1:] + (crafts.OVER,)}
    world.set("player", me); world.set("trade", "tanner")
    crafts.upgrade(world)
    assert world.me["skills"]["leatherwork"] == 3 and world.me["skills"]["bonework"] == 0


def test_what_has_been_used_is_shown_first_and_the_crafts_under_handiness(world):
    me = world.me
    me["skills"] = {**{k: 0 for k in me["skills"]}, "bonework": 1, "notice": 2}
    me["practice"] = {"needlework": 3}
    world.set("player", me)
    L = view.state(world)["skills"]
    assert [x["name"] for x in L if x["used"]] == ["handiness", "bonework", "needlework", "notice"] and [x["name"] for x in L if x["under"] and x["used"]] == ["bonework", "needlework"]
    assert all(not x["used"] for x in L[4:]) and len(L) == len(me["skills"])
