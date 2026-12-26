"""Parts as things: made, bought, ordered, fitted, taken apart, stolen. And the lives that make masters."""
import json
import shutil

import pytest

from conftest import act
from game import actions, build, craft, gear, manifest, mastery, owners, parts, people, prompts, rules, sim, social
from game.db import World


@pytest.fixture
def shop(world):
    world.set("place", "shop")
    world.set("minute", 9 * 60 + 3 * 1440)
    me = world.me
    me.update(fatigue=5, hunger=5, cold=0)
    world.set("player", me)
    return world


def part(w, name, t=2, by="Somebody", slot="pack", owner="player"):
    i = parts.turn_out(w, name, t, {}, by, ("player", "player"), owner, 50, slot, "ash" if not parts.metal(name) else "")
    return w.one("SELECT * FROM items WHERE id=?", i)


def sword(w, *tiers):
    return [part(w, n, t, f"Maker {k}") for k, (n, t) in enumerate(zip(("sword blade", "sword guard", "sword grip", "sword pommel"), tiers))]


def fixed(monkeypatch, a, b):
    real = rules.roll

    def roll(w, stream, bonus, dc):
        t = a + b + bonus
        return dict(real(w, stream, bonus, dc), dice=[a, b], total=t, margin=t - dc, ok=t >= dc)
    monkeypatch.setattr(rules, "roll", roll)


def do(w, verb, target="", **k):
    c = actions.Ctx(w)
    actions.perform(w, act(verb, target, **k), c)
    return c


def item(w, i):
    return w.one("SELECT * FROM items WHERE id=?", i if isinstance(i, int) else i["id"])


def newest(w, like):
    return w.one("SELECT * FROM items WHERE name LIKE ? AND qty>0 ORDER BY id DESC", like)


# ------------------------------------------------------------ names
def test_what_is_a_part_and_whose_work_it_is():
    assert parts.split("fine sword blade") == ("sword", "blade") and parts.split("axe handle") == ("axe", "haft") and parts.split("spearhead") == ("spear", "head")
    assert parts.split("pommel") == ("", "pommel") and parts.split("old spear shaft") == ("spear", "shaft")
    for whole in ("sword", "ash spear", "hunting bow", "bowl of soup", "chisel", "work knife", "hank of string", "iron"):
        assert parts.split(whole) is None
    assert parts.metal("sword guard") and parts.metal("sword") and parts.metal("axe head") and not parts.metal("sword grip") and not parts.metal("mallet head") and not parts.metal("stool")


def test_smiths_make_metal_and_woodworkers_make_wood(world):
    smith, wood = next(n for n in world.all("SELECT * FROM npcs") if parts.smith(n)), world.npc("odrun")
    for thing in ("sword blade", "sword guard", "pommel", "axe head", "sword"):
        assert people.can_make(world, smith, thing) is not None and people.can_make(world, wood, thing) is None
    for thing in ("sword grip", "axe haft", "spear shaft", "stool"):
        assert people.can_make(world, wood, thing) is not None and people.can_make(world, smith, thing) is None


# ------------------------------------------------------------ making and ordering
def test_an_ordered_part_is_a_part_and_keeps_its_maker(world):
    smith = next(n for n in world.all("SELECT * FROM npcs") if parts.smith(n))
    for thing in ("sword guard", "sword blade"):
        assert "will make you" in people.take_order(world, smith, thing, 80)[0]
    world.set("minute", world.minute + 8 * 1440)
    people.finish_orders(world)
    for thing in ("guard", "blade"):
        it = newest(world, f"%sword {thing}")
        assert it["kind"] == "part" and parts.goes(it, "sword") == thing and craft.quality(world, it) is not None and parts.maker_of(world, it)


def test_the_best_in_them_takes_the_place_of_a_plain_order(world):
    smith = next(n for n in world.all("SELECT * FROM npcs") if parts.smith(n))
    people.take_order(world, smith, "sword blade", 80)
    people.take_order(world, smith, "sword blade", 9000, True)
    o, = world.get("orders")
    assert o["best"] and o["days"] >= 14
    world.set("minute", o["ready"])
    people.finish_orders(world)
    assert not world.get("orders") and world.get("working")[smith["id"]]["extra"] and newest(world, "%sword blade")


def test_the_player_can_make_a_grip_but_not_forge_a_blade(shop):
    actions.make_item(shop, "ash piece", "material", ["ash", "steel"], "place", "shop", "", "ash")
    c = do(shop, "work", detail="sword blade", hours=6, materials=["steel"], tools=[])
    assert "smith's work" in " ".join(c.facts) and not shop.val("SELECT 1 FROM projects")
    for _ in range(12):
        j = shop.val("SELECT id FROM projects WHERE status='open'")
        if newest(shop, "%sword grip"):
            break
        do(shop, "work", f"j{j}" if j else "", detail="sword grip", hours=1, materials=["ash"], tools=[], minutes=120)
    it = newest(shop, "%sword grip")
    assert it["kind"] == "part" and parts.goes(it, "sword") == "grip"


def test_a_smith_has_loose_parts_to_sell(world, play):
    p = next(p for p in world.all("SELECT * FROM prices WHERE kind='part'"))
    world.set("place", p["place"])
    world.x("UPDATE npcs SET place=?, held_until=?, doing='at work' WHERE id=?", p["place"], world.minute + 500, p["seller"])
    c = do(world, "buy", p["id"])
    it = newest(world, f"%{p['name']}")
    assert it and it["kind"] == "part" and parts.maker_of(world, it) == world.npc(p["seller"])["name"], c.facts


# ------------------------------------------------------------ fitting
def test_fitting_keeps_every_part_as_good_as_it_was(shop, monkeypatch):
    fixed(monkeypatch, 6, 6)
    a = sword(shop, 6, 2, 4, 3)
    c = do(shop, "fit", f"i{a[0]['id']}", detail="sword", parts=[f"i{x['id']}" for x in a[1:]])
    it = newest(shop, "%sword")
    w = shop.get("worth")[str(it["id"])]
    assert {k: v for k, v in w["parts"].items() if k != "fitting"} == dict(blade=6, guard=2, grip=4, pommel=3)
    assert it["holder_type"] == "player" and w["tier"] == craft.whole(list(w["parts"].values())) and "blade by Maker 0" in it["notes"]
    assert not any(item(shop, x)["qty"] for x in a) and gear.of(shop, it)["form"] == "sword"
    assert w["parts"]["fitting"] <= 2 and "guessing" in " ".join(c.facts)  # nobody has shown them how


def test_every_part_must_be_there_and_a_choice_must_be_made(shop):
    a = sword(shop, 2, 2, 2, 2)
    shop.x("UPDATE items SET qty=0 WHERE id=?", a[3]["id"])
    start = shop.minute
    assert "still want pommel" in " ".join(do(shop, "fit", detail="sword").facts)
    part(shop, "sword pommel", 2), part(shop, "sword pommel", 4)
    assert "more than one pommel" in " ".join(do(shop, "fit", detail="sword").facts)
    assert shop.minute == start and not newest(shop, "%sword")


def test_a_bad_fitting_costs_only_the_time(shop, monkeypatch):
    fixed(monkeypatch, 1, 1)
    a = sword(shop, 6, 5, 5, 5)
    do(shop, "fit", detail="sword")
    bad = newest(shop, "%sword")
    assert craft.quality(shop, bad) <= 3
    start = shop.minute
    do(shop, "take_apart", f"i{bad['id']}")
    back = {parts.goes(i, "sword"): i for i in parts.reach(shop) if parts.goes(i, "sword")}
    assert {p: craft.quality(shop, i) for p, i in back.items()} == dict(blade=6, guard=5, grip=5, pommel=5)
    assert parts.maker_of(shop, back["blade"]) == "Maker 0" and shop.minute > start and not item(shop, bad)["qty"]
    assert gear.of(shop, back["blade"])["a"] == gear.of(shop, a[0])["a"]
    shop.x("UPDATE recipes SET known=1 WHERE id='fit-sword'")
    me = shop.me
    me["skills"]["woodwork"] = 8
    shop.set("player", me)
    fixed(monkeypatch, 10, 9)
    do(shop, "fit", detail="sword")
    assert craft.quality(shop, newest(shop, "%sword")) >= 5


def test_a_perfect_sword_needs_every_part_and_the_fitting_perfect(shop, monkeypatch):
    fixed(monkeypatch, 10, 10)
    shop.x("UPDATE recipes SET known=1 WHERE id='fit-sword'")
    me = shop.me
    me["skills"]["woodwork"] = 8
    shop.set("player", me)
    shop.set("edge", 100)
    shop.set("made", {"sword fitting": 5})
    sword(shop, 8, 8, 8, 8)
    do(shop, "fit", detail="sword", careful=True)
    it = newest(shop, "%sword")
    assert it["name"] == "perfect sword"
    shop.x("UPDATE items SET qty=0 WHERE id=?", it["id"])
    shop.set("minute", 9 * 60 + 4 * 1440)
    shop.set("edge", 100)
    sword(shop, 8, 8, 7, 8)
    do(shop, "fit", detail="sword", careful=True)
    assert newest(shop, "%sword")["name"] == "masterwork sword"


def test_somebody_who_knows_can_fit_it_for_them(shop):
    from game.schemas import Reaction
    smith = next(n for n in shop.all("SELECT * FROM npcs") if parts.smith(n))
    shop.x("UPDATE npcs SET place='shop', held_until=?, doing='waiting' WHERE id=?", shop.minute + 900, smith["id"])
    smith = shop.npc(smith["id"])
    assert "fit:" not in str(actions.goods_of(shop, smith))
    sword(shop, 4, 4, 4, 4)
    assert "fit:sword" in dict(actions.goods_of(shop, smith)) and "fit:sword" not in dict(actions.goods_of(shop, shop.npc("berta")))
    r = Reaction(thought="", stance="speak", urge=5, addressing="player", manner="", deed="offer_for_sale", deed_ref="fit:sword", deed_to="player", deed_copper=30, regard=0)
    actions.deed(shop, smith, r)
    assert "will fit the parts you have into a sword for 30 copper" in actions.deed(shop, smith, r)[0]
    o = shop.one("SELECT * FROM offers WHERE open=1 ORDER BY id DESC")
    coin = shop.me["coin"]
    do(shop, "buy", f"o{o['id']}")
    assert newest(shop, "%sword") and shop.me["coin"] == coin - 30


def test_only_those_who_make_such_a_thing_can_teach_the_fitting_and_only_when_it_is_in_hand(shop):
    smith = next(n for n in shop.all("SELECT * FROM npcs") if parts.smith(n))
    rec = parts.recipe(shop, "sword")
    assert craft.can_teach(shop, smith, rec) and not craft.can_teach(shop, shop.npc("berta"), rec)
    me = shop.me
    me["skills"]["woodwork"] = 4
    shop.set("player", me)
    assert "sword fitting" not in prompts.react_ask(shop, smith, [smith["id"]])
    part(shop, "sword blade", 4)
    assert "sword fitting" in prompts.react_ask(shop, smith, [smith["id"]])


def test_a_broken_thing_still_has_a_good_head_in_it(shop):
    a, b = part(shop, "spear head", 5), part(shop, "spear shaft", 2)
    do(shop, "fit", detail="spear")
    it = newest(shop, "%spear")
    shop.x("UPDATE items SET cond=0, name=?, tags='[]', kind='material' WHERE id=?", "broken " + it["name"], it["id"])
    do(shop, "take_apart", f"i{it['id']}")
    left = [i for i in parts.reach(shop) if parts.goes(i, "spear")]
    assert [parts.goes(i, "spear") for i in left] == ["head"] and craft.quality(shop, left[0]) == 5


# ------------------------------------------------------------ taking what is somebody's
def owned(w, place="yard"):
    n = w.npc("berta")
    i = parts.turn_out(w, "knife blade", 4, {}, "Somebody", ("place", place), "berta", 60, "")
    w.set("place", place)
    w.x("UPDATE npcs SET place='edge', held_until=? WHERE place=?", w.minute + 5000, place)
    return n, item(w, i)


def test_nobody_knows_until_the_owner_misses_it(world):
    n, it = owned(world)
    do(world, "take", f"i{it['id']}")
    assert item(world, it)["owner"] == "berta" and len(world.get("missing")) == 1
    before = world.val("SELECT trust FROM relations WHERE a='berta' AND b='player'")
    world.x("UPDATE npcs SET place='yard', doing='about', held_until=99999999 WHERE id='berta'")
    world.set("place", "loft")
    for h in range(40):
        world.set("minute", 10 * 60 + 4 * 1440 + h)
        world.set("missing", [dict(m, item=m["item"]) for m in world.get("missing")])
        owners.hour(world)
        world.set("minute", world.minute + 60)
        owners.hour(world)
        if world.get("missing")[0]["noticed"]:
            break
        world.set("minute", world.minute + 1440)
    m = world.get("missing")[0]
    assert m["noticed"] and not m["told"]
    assert "gone missing" in prompts.react_ask(world, world.npc("berta"), []) and "you know it" not in prompts.react_ask(world, world.npc("berta"), [])
    assert (world.val("SELECT trust FROM relations WHERE a='berta' AND b='player'") or 0) >= (before or 0) - .5


def test_the_owner_knows_it_when_they_see_it_even_made_into_something(world):
    n, it = owned(world)
    do(world, "take", f"i{it['id']}")
    parts.turn_out(world, "knife handle", 2, {}, "", ("player", "player"), "player", 5, "pack", "ash")
    do(world, "fit", detail="knife")
    knife = newest(world, "%knife")
    assert world.get("missing")[0]["item"] == world.val("SELECT MAX(id) FROM items")
    world.x("UPDATE npcs SET place=?, doing='about' WHERE id='berta'", world.here)
    world.x("UPDATE items SET slot='pack' WHERE holder_type='player'")
    owners.recognise(world)
    assert not world.get("missing")[0]["told"]  # it is put away
    world.x("UPDATE items SET slot='right hand' WHERE id=?", world.get("missing")[0]["item"])
    before = world.val("SELECT trust FROM relations WHERE a='berta' AND b='player'") or 0
    owners.recognise(world)
    owners.recognise(world)
    assert world.get("missing")[0]["told"] and world.val("SELECT trust FROM relations WHERE a='berta' AND b='player'") == max(-5, before - 3)
    assert "you know it" in prompts.react_ask(world, world.npc("berta"), []) and knife


def test_those_who_see_it_talk_and_a_thing_given_back_is_forgotten(world):
    n, it = owned(world)
    world.x("UPDATE npcs SET place='yard', doing='about' WHERE id='edda'")
    do(world, "take", f"i{it['id']}")
    m = world.get("missing")[0]
    assert m["fact"] and world.val("SELECT 1 FROM fact_holders WHERE fact_id=? AND npc_id='edda'", m["fact"])
    world.x("INSERT INTO fact_holders VALUES(?,'berta','edda',0)", m["fact"])
    owners.hour(world)
    assert world.get("missing")[0]["told"]
    world.x("UPDATE npcs SET place='yard', doing='about' WHERE id='berta'")
    do(world, "give", f"i{it['id']}", to="berta")
    owners.hour(world)
    assert not world.get("missing")


@pytest.mark.parametrize("good", [True, False])
def test_taking_it_on_the_sly(world, monkeypatch, good):
    n, it = owned(world)
    world.x("UPDATE npcs SET place='yard', doing='about' WHERE id='edda'")
    fixed(monkeypatch, *((10, 10) if good else (1, 1)))
    c = do(world, "take", f"i{it['id']}", quiet=True, outward="Clev pockets the blade.")
    assert bool(world.get("missing")[0]["fact"]) is (not good) and c.unseen is good
    assert bool(world.val("SELECT 1 FROM lines WHERE text='Clev pockets the blade.'")) is (not good)


def test_lifting_something_off_a_person(world, monkeypatch):
    n = world.npc("berta")
    world.x("UPDATE npcs SET place='edge' WHERE place=?", world.here)
    world.x("UPDATE npcs SET place=?, doing='about', held_until=99999999 WHERE id='berta'", world.here)
    i = actions.make_item(world, "small knife", "tool", ["cut"], "npc", "berta", "belt", "steel", "berta")
    fixed(monkeypatch, 1, 1)
    do(world, "take", "small knife", to="berta", quiet=True)
    assert item(world, i)["holder_type"] == "npc" and world.val("SELECT 1 FROM facts WHERE text LIKE '%was caught trying to take%'")
    fixed(monkeypatch, 10, 10)
    c = do(world, "take", "small knife", to="berta", quiet=True)
    assert item(world, i)["holder_type"] == "player", c.facts
    assert world.get("missing")[-1]["owner"] == "berta"


def test_the_shops_things_are_lent_to_whoever_works_there(shop):
    saw = shop.one("SELECT * FROM items WHERE owner='odrun' AND holder_type='place' AND kind='tool'")
    shop.x("UPDATE npcs SET place='edge' WHERE id='odrun'")
    do(shop, "take", f"i{saw['id']}")
    assert not shop.get("missing")


# ------------------------------------------------------------ working lives
def test_masters_come_of_long_lives_and_are_few(world):
    import random
    r, at = random.Random(4), {}
    for k in range(1500):
        own, t = dict(gift=max(.4, min(1.8, r.gauss(1, .25))), drive=r.gauss(0, 1)), r.uniform(3, 7)
        for age in (20, 30, 55):
            at.setdefault(age, []).append(mastery.level_at(dict(age=age), own, t))
    share = {a: sum(x >= craft.MASTER for x in v) / len(v) for a, v in at.items()}
    assert share[20] == 0 and share[30] < .02 and .005 < share[55] < .1
    assert sum(at[20]) < sum(at[30]) < sum(at[55])


def test_hands_go_on_getting_better_while_the_game_is_played(world):
    n = next(n for n in world.all("SELECT * FROM npcs ORDER BY id") if n["id"] in world.get("working", {}))
    d = world.get("working")
    d[n["id"]].update(s=3.0, taught=7, gift=1.2, drive=1.5)
    world.set("working", d)
    for _ in range(52 * 5):
        mastery.week(world)
    assert world.get("working")[n["id"]]["s"] > 3.8 and world.get("makers")[n["id"]] == int(world.get("working")[n["id"]]["s"])
    a, b = dict(d[n["id"]]), world.get("working")
    b[n["id"]] = dict(a)
    world.set("working", b)
    mastery.week(world)
    plain = world.get("working")[n["id"]]["s"]
    world.set("working", {**b, n["id"]: dict(a)})
    mastery.stretched(world, n["id"], 40)
    mastery.week(world)
    assert world.get("working")[n["id"]]["s"] > plain


def test_everyday_work_is_never_perfect_and_giving_everything_may_be(world):
    r = rules.rng(world, "x")
    assert max(craft.others_piece(world, r, 9, "knife blade", 12)[0] for _ in range(3000)) == craft.MASTERWORK
    best = [craft.others_piece(world, r, 9, "knife blade", 14, 6)[0] for _ in range(600)]
    assert craft.PERFECT in best and sum(b == craft.PERFECT for b in best) < 90
    assert max(craft.others_piece(world, r, 6, "knife blade", 14, 6)[0] for _ in range(600)) == 5


def test_an_older_save_gets_all_this_once_and_what_was_met_stands(seed_db, tmp_path):
    p = tmp_path / "old.db"
    shutil.copy(seed_db, p)
    w = World(p)
    known = {n["id"] for n in w.all("SELECT id FROM npcs WHERE known_name=1")}
    seed = build.load_seed()["makers"]
    w.x("DELETE FROM recipes WHERE id LIKE 'fit-%'")
    w.x("DELETE FROM prices WHERE kind='part'")
    levels = w.get("makers")
    w.x("DELETE FROM meta WHERE key='working'")
    w.con.close()
    w = World(p)
    assert not parts.old(w) and w.val("SELECT COUNT(*) FROM prices WHERE kind='part'") >= 1
    now, n = w.get("makers"), w.val("SELECT COUNT(*) FROM recipes")
    assert all(now[k] == levels[k] for k in levels if k in known or k in seed)
    assert set(now) == set(w.get("working"))
    for i in w.all("SELECT * FROM items WHERE holder_type='npc' AND notes LIKE '% work, by %'"):
        assert craft.quality(w, i) <= max(craft.best_of(now[i["owner"]]), 5 if i["owner"] in seed else 0) or i["owner"] in known
    w.con.close()
    w = World(p)
    assert w.val("SELECT COUNT(*) FROM recipes") == n and w.get("makers") == now
    w.con.close()
