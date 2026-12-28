"""Making things: quality, knowing how, getting better, and finding somebody who wants it."""
import json

import pytest

from conftest import act
from game import actions, craft, prompts, rules, sim, view


@pytest.fixture
def shop(world):
    world.set("place", "shop")
    world.set("minute", 9 * 60 + 3 * 1440)
    return world


def person(w, **skills):
    me = w.me
    me["skills"].update(skills)
    me.update(fatigue=5, hunger=5, cold=0)
    w.set("player", me)


def fixed(monkeypatch, a, b):
    real = rules.roll

    def roll(w, stream, bonus, dc):
        r = real(w, stream, bonus, dc)
        t = a + b + bonus
        return dict(r, dice=[a, b], total=t, margin=t - dc, ok=t >= dc)
    monkeypatch.setattr(rules, "roll", roll)


def make(w, what, careful=False, times=1, before=None):
    for _ in range(times):
        for tag in ("sycamore", "ash", "larch", "hazel"):
            actions.make_item(w, f"{tag} piece", "material", [tag], "place", "shop", "", tag)
            w.x("UPDATE items SET qty=20 WHERE id=(SELECT MAX(id) FROM items)")
        w.set("minute", 9 * 60 + 3 * 1440)
        person(w)
        if before:
            before()
        c = actions.Ctx(w)
        n, target = w.val("SELECT COUNT(*) FROM items WHERE kind='made'"), what
        for _ in range(60):
            actions.perform(w, act("work", target, minutes=240, careful=careful), c)
            j = w.one("SELECT id FROM projects WHERE status='open'")
            if not j:
                break
            target = f"j{j['id']}"
            w.set("minute", 9 * 60 + 3 * 1440)
            person(w)
            if before:
                before()
    return w.one("SELECT * FROM items WHERE kind='made' ORDER BY id DESC"), c


def test_a_beginner_gets_the_spoon_but_not_a_good_one(shop, monkeypatch):
    fixed(monkeypatch, 2, 2)
    it, c = make(shop, "r:spoon")
    assert it["name"] in ("crude wooden spoon", "poor wooden spoon") and "spoon is finished" in " ".join(c.facts)


def test_perfect_needs_a_master_a_natural_twenty_and_everything_right(shop, monkeypatch):
    fixed(monkeypatch, 10, 10)
    sharp = lambda: shop.set("edge", 100)
    assert make(shop, "r:spoon")[0]["name"] == "fine wooden spoon"  # a beginner's luck stops short of masterwork
    person(shop, woodwork=8)
    assert make(shop, "r:spoon", careful=True)[0]["name"] == "masterwork wooden spoon"  # blunt tools, not yet practised
    shop.set("made", {"wooden spoon": 5})
    assert make(shop, "r:spoon", before=sharp)[0]["name"] == "masterwork wooden spoon"  # hurried
    it, c = make(shop, "r:spoon", careful=True, before=sharp)
    assert it["name"] == "perfect wooden spoon"
    line = next(r for r in c.rolls if "finish" in r)
    assert "natural 20" in line and all(v in line for v in craft.RIGHT.values())


def test_tiers_by_the_numbers():
    assert [craft.tier(3, 11, m, False) for m in (-9, -7, -6, -1, 0, 6, 11, 25)] == [0, 0, 1, 1, 2, 3, 4, 4]
    assert [craft.tier(8, 17, m, False) for m in (11, 13, 14, 16, 17)] == [4, 4, 5, 5, 6]
    assert [craft.tier(s, 17, 30, True) for s in (4, 5, 6, 7, 8)] == [4, 5, 5, 6, 6]  # skill sets how high you can go
    assert [craft.tier(s, 20, 5, False) for s in (4, 5, 7, 8)] == [4, 5, 6, 7]
    assert craft.tier(8, 17, 25, True) == 6 and craft.tier(8, 18, 25, True) == 7 and craft.tier(10, 16, 25, True) == 7 and craft.tier(8, 19, 8, True) == 3
    assert craft.tier(8, 20, 5, True) == 8 and craft.tier(7, 20, 40, True) == 6 and craft.tier(8, 2, 30, True) == 1


def test_not_knowing_how_caps_the_work_and_is_learned_slowly(shop, monkeypatch):
    fixed(monkeypatch, 9, 9)
    person(shop, woodwork=6)
    shop.x("UPDATE npcs SET place='yard' WHERE id='odrun'")
    known = lambda: shop.val("SELECT known FROM recipes WHERE id='stool'")
    assert not known()
    it, _ = make(shop, "r:stool")
    assert it["name"] == "stool" and not known()  # never better than plain
    n = 1
    while not known():
        make(shop, "r:stool")
        n += 1
        assert n < 20
    assert n >= 3
    assert make(shop, "r:stool")[0]["name"].split()[0] == "excellent"  # a skilled hand, a very good roll, and now they know how


def test_a_teacher_must_agree_be_there_and_think_you_ready(shop):
    from game.schemas import Reaction
    r = Reaction(thought="", stance="speak", urge=5, addressing="player", manner="", deed="teach", deed_ref="r:stool", deed_to="player", deed_copper=0, regard=0)
    odrun = shop.npc("odrun")
    assert "not ready" in actions.deed(shop, odrun, r)[1] and not shop.get("lessons")
    assert "r:stool" not in prompts.react_ask(shop, odrun, [])
    person(shop, woodwork=3)
    assert "r:stool" in prompts.react_ask(shop, odrun, [])
    assert "willing to show you" in actions.deed(shop, odrun, r)[0]
    rec = shop.one("SELECT * FROM recipes WHERE id='stool'")
    assert not rec["known"]
    shop.x("UPDATE npcs SET place='shop', doing='at the bench' WHERE id='odrun'")
    assert craft.teacher(shop, rec)["id"] == "odrun"
    shop.x("UPDATE npcs SET place='yard' WHERE id='odrun'")
    assert craft.teacher(shop, rec) is None


def test_inventing_something_nobody_taught(shop, monkeypatch):
    fixed(monkeypatch, 6, 6)
    c = actions.Ctx(shop)
    actions.make_item(shop, "ash piece", "material", ["ash"], "place", "shop", "", "ash")
    actions.perform(shop, act("work", detail="a hay rake", hours=3, materials=["ash"], tools=["shape"], minutes=60), c)
    rec = shop.one("SELECT * FROM recipes WHERE name='hay rake'")
    assert rec and not rec["known"] and rec["dc_unknown"] == rec["dc"] + 4
    assert "guessing" in " ".join(c.facts)
    # calling a stool by another name is no way round not knowing how
    assert craft.method(shop, "", "a small wooden stool", act("work"))["id"] == "stool"
    assert craft.method(shop, "", "a hoe handle", act("work", hours=2)).get("new")


def test_no_rule_says_who_wants_a_perfect_spoon(shop):
    """Everyone is told the same plain facts, and nothing but their own purse limits what they may choose to pay."""
    from game.schemas import Reaction
    it = shop.one("SELECT * FROM items WHERE id=?", actions.make_item(shop, "perfect wooden spoon", "made", [], "player", "player", "pack"))
    shop.set("worth", {str(it["id"]): dict(tier=8, kind="wooden spoon", plain=10)})
    berta = shop.npc("berta")
    shop.set("for_sale", dict(npc="berta", item=it["id"], copper=0, turn=shop.turn))
    ask = prompts.react_ask(shop, berta, ["berta"])
    assert "goes for about 10 copper" in ask and "perfect" in ask and "your own affair" in ask
    r = Reaction(thought="", stance="speak", urge=5, addressing="player", manner="", deed="buy_item", deed_ref=f"i{it['id']}", deed_to="player", deed_copper=berta["coin"] + 1, regard=0)
    assert actions.deed(shop, berta, r)[0] == ""
    r.deed_copper = 90
    assert "pays you 90 copper" in actions.deed(shop, berta, r)[0]


def someone(**k):
    from game.schemas import Someone
    return Someone(**{**dict(name="Orla Finch", pronouns="she/her", age=50, trade="an innkeeper", about="You are fitting out an inn and want turned wood.", place="Teasel Weir", days=9, purse=90, can_teach=""), **k})


def test_somebody_spoken_of_is_really_there_until_they_leave(shop):
    from game import people
    lorne = shop.npc("lorne")
    n = shop.val("SELECT COUNT(*) FROM npcs")
    assert "is real" in people.told_of(shop, lorne, someone())
    p = shop.one("SELECT * FROM npcs WHERE name='Orla Finch'")
    assert p["place"] == "weir" and p["coin"] == 90 and not p["is_local"]
    assert "fitting out an inn" in prompts.persona_block(shop, p)
    assert "cannot place" in people.told_of(shop, lorne, someone(name="X Y", place="the moon"))
    assert "already know of" in people.told_of(shop, lorne, someone(name="berta stroud"))
    assert shop.val("SELECT COUNT(*) FROM npcs") == n + 1
    sim.jump(shop, 1440)
    assert shop.npc(p["id"])["place"] == "weir"
    sim.jump(shop, 9 * 1440)
    assert shop.npc(p["id"])["place"] != "weir"


def test_somebody_spoken_of_can_teach_what_nobody_in_hollin_can(shop, monkeypatch):
    from game import people
    from game.schemas import Reaction
    fixed(monkeypatch, 8, 8)
    person(shop, woodwork=5)
    people.told_of(shop, shop.npc("lorne"), someone(name="Ned Tarr", trade="a wheelwright", days=0, can_teach="cart wheel"))
    ned = shop.one("SELECT * FROM npcs WHERE name='Ned Tarr'")
    assert "cart wheel" in prompts.react_ask(shop, ned, [ned["id"]])
    r = Reaction(thought="", stance="speak", urge=5, addressing="player", manner="", deed="teach", deed_ref="cart wheel", deed_to="player", deed_copper=0, regard=0)
    assert "willing to show you" in actions.deed(shop, ned, r)[0]
    assert actions.deed(shop, shop.npc("berta"), r)[1] == "That is not something you can teach."
    shop.x("UPDATE npcs SET place='shop', doing='waiting', held_until=99999999 WHERE id=?", ned["id"])
    actions.make_item(shop, "ash piece", "material", ["ash"], "place", "shop", "", "ash")
    c = actions.Ctx(shop)
    actions.perform(shop, act("work", detail="cart wheel", hours=20, materials=["ash"], tools=["shape"], minutes=120, difficulty="hard"), c)
    assert "shows you as you go" in " ".join(c.facts) and "guessing" not in " ".join(c.facts)


WENT_WELL = dict(margin=2, ok=True)


def test_practice_makes_a_master_slowly(shop):
    c = actions.Ctx(shop)
    days = 0
    while shop.me["skills"]["woodwork"] < craft.MASTER:
        craft.bench_hours(shop, 7, 10, c, WENT_WELL, "woodwork")
        days += 1
    assert 50 < days < 120, days
    assert any("Woodwork is now 8: you are a master" in r for r in c.rolls)


def test_other_skills_come_a_few_tries_a_day(shop):
    c = actions.Ctx(shop)
    for _ in range(50):
        craft.tried(shop, "footing", 14, c, WENT_WELL)
    assert shop.me["skills"]["footing"] == 1 and len(shop.get("tried")["footing"]) == craft.DAILY
    craft.tried(shop, "labour", 6, c, WENT_WELL)
    assert "labour" not in shop.get("tried")


def test_the_village_earns_and_restocks(world):
    world.x("UPDATE npcs SET coin=0 WHERE id='berta'")
    world.x("UPDATE prices SET stock=0 WHERE id='flour'")
    world.x("UPDATE items SET qty=0 WHERE kind='material' AND owner='odrun' AND holder_id='shop'")
    sim.jump(world, 8 * 1440)
    assert world.npc("berta")["coin"] >= 80 and world.val("SELECT stock FROM prices WHERE id='flour'") > 0
    assert world.val("SELECT MIN(qty) FROM items WHERE kind='material' AND owner='odrun' AND holder_id='shop'") > 0


def test_the_craft_page_never_names_what_you_have_not_begun(shop):
    names = {e["title"].lower() for t in view.journal(shop) if t["id"] == "craft" for e in t["entries"]}
    assert "wooden spoon" in names
    for r in shop.all("SELECT name FROM recipes WHERE known=0"):
        assert r["name"].lower() not in names and r["name"] not in json.dumps(view.state(shop)["journal"][3])


def test_time_at_the_bench_is_honest(shop, monkeypatch):
    fixed(monkeypatch, 5, 5)
    c = actions.Ctx(shop)
    for _ in range(6):
        actions.perform(shop, act("sharpen"), c)
    assert c.minutes == 20
    actions.make_item(shop, "sycamore piece", "material", ["sycamore"], "place", "shop", "", "sycamore")
    actions.perform(shop, act("work", "r:spoon"), c)
    assert 90 <= c.minutes - 20 <= 100 and "finished" in " ".join(c.facts)


def _held(world, name):
    return world.one("SELECT * FROM items WHERE name=?", name)


def test_looking_at_a_thing_tells_its_quality(world, play):
    knife = _held(world, "work knife")
    ok, out = play(f"look i{knife['id']}")
    said = [k["text"] for kind, k in out if kind == "roll"]
    assert ok and len(said) == 1 and said[0].startswith("Work knife: ") and " quality, sound, dull edge" in said[0]
    play(f"look i{knife['id']}")
    assert craft.TIERS[craft.quality(world, knife)] in said[0]


def test_quality_stays_with_the_thing(world):
    from game.actions import move_item
    stubs = _held(world, "candle stub")
    t = craft.quality(world, stubs)
    new = move_item(world, stubs, "player", "", "pack", 1)
    assert new != stubs["id"] and craft.quality(world, world.one("SELECT * FROM items WHERE id=?", new)) == t
    saw = _held(world, "hand saw")
    t = craft.quality(world, saw)
    assert t >= 2 and craft.quality(world, {**saw, "owner": "player"}) == t


def test_every_made_thing_has_a_quality_and_stock_has_none(world):
    for it in world.all("SELECT * FROM items"):
        t = craft.quality(world, it)
        assert (t is None) if it["kind"] in ("food", "material") else 0 <= t <= (8 if str(it["id"]) in world.get("worth", {}) else 4)
    assert craft.seen_as(world, _held(world, "work knife")) and not craft.seen_as(world, _held(world, "heel of bread"))


def test_a_thing_is_perfect_only_if_every_part_and_the_fitting_are(shop, monkeypatch):
    P, M = craft.PERFECT, craft.MASTERWORK
    assert craft.whole([P, P, P]) == P and craft.whole([P, P, M]) == M and craft.whole([P, 4, P]) == 6 and craft.whole([3, P, P]) == 3 and craft.whole([6, 1, 6]) == 3
    assert craft.parts_for(shop, "", "sword") == ("blade", "guard", "grip", "pommel", "fitting") and craft.parts_for(shop, "", "wooden spoon") == ()
    person(shop, woodwork=8)
    shop.x("UPDATE recipes SET known=1 WHERE id='stool'")
    fixed(monkeypatch, 9, 9)
    it, c = make(shop, "r:stool")
    parts = shop.get("worth")[str(it["id"])]["parts"]
    assert list(parts) == ["seat", "legs", "fitting"] and craft.parts_of(shop, it) == parts
    assert any(r.startswith("Fitting it all together") for r in c.rolls) and any("as a whole" in r for r in c.rolls)


def test_other_makers_follow_the_same_rules(world):
    made = [i for i in world.all("SELECT * FROM items") if str(i["id"]) in world.get("worth", {})]
    owners = [i["owner"] for i in made]
    assert len(owners) == len(set(owners)) and all(craft.quality(world, i) >= 5 for i in made)
    levels = world.get("makers")
    assert all(craft.quality(world, i) < craft.MASTERWORK or levels[i["owner"]] >= craft.MASTER for i in made)
    shelf = str(view.state(world))
    assert not any(i["notes"] in shelf for i in made)  # nobody shows you their best before you ask


def test_money():
    assert [rules.money(x) for x in (0, 5, 100, 120, 10203)] == ["0 copper", "5 copper", "1 silver", "1 silver 20 copper", "1 gold 2 silver 3 copper"]
