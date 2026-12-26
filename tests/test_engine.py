import json

import pytest

from conftest import act
from game import actions, manifest, rules, sim


def ctx(w, place=None):
    if place:
        w.set("place", place)
    w.set("turn", w.turn + 1)
    return actions.Ctx(w)


def test_same_seed_same_world(seed_db, tmp_path):
    import shutil
    from game.db import World
    runs = []
    for i in range(2):
        p = tmp_path / f"{i}.db"
        shutil.copy(seed_db, p)
        w = World(p); w.begin(); sim.jump(w, 3 * 1440); w.commit()
        runs.append((w.get("weather"), w.all("SELECT id,place,doing FROM npcs ORDER BY id"), w.all("SELECT * FROM fact_holders"), w.all("SELECT * FROM planned"), w.all("SELECT level FROM hazards")))
        w.con.close()
    assert runs[0] == runs[1]


def test_every_villager_is_somewhere_real_all_week(world):
    for n in world.all("SELECT * FROM npcs"):
        for m in range(0, 14 * 1440, 37):
            place, doing, tool = sim.scheduled(n, m)
            assert world.place(place) and doing
    assert world.val("SELECT COUNT(*) FROM npcs WHERE is_local=1") == 21
    assert 40 <= world.val("SELECT COUNT(*) FROM lore") <= 50
    assert max(p["x"] ** 2 + p["y"] ** 2 for p in world.all("SELECT x,y FROM places")) <= 100 ** 2


def test_two_hands(world):
    c = ctx(world, "shop")
    ids = [f"i{i['id']}" for i in manifest.items_at(world, "shop") if i["name"] in ("ash billet", "alder block", "sycamore bowl blank")]
    for i in ids:
        actions.do_take(world, act("take", i), c)
    assert len([i for i in manifest.carried(world) if "hand" in i["slot"]]) == 2
    assert any("full" in f for f in c.facts)


def test_items_are_conserved(world):
    before = world.val("SELECT SUM(qty) FROM items WHERE name='ash billet'")
    c = ctx(world, "shop")
    it = next(i for i in manifest.items_at(world, "shop") if i["name"] == "ash billet")
    actions.do_take(world, act("take", f"i{it['id']}"), c)
    mine = next(i for i in manifest.carried(world) if i["name"] == "ash billet")
    actions.do_give(world, act("give", f"i{mine['id']}", to="odrun"), c)
    assert world.val("SELECT SUM(qty) FROM items WHERE name='ash billet'") == before
    assert world.val("SELECT holder_id FROM items WHERE id=?", mine["id"]) == "odrun"


def test_cannot_spend_what_you_have_not_got(world):
    c = ctx(world, "alehouse")
    sim.jump(world, 11 * 60)
    actions.do_buy(world, act("buy", "p:brandy", quantity=9), c)
    assert world.me["coin"] == 400 or world.me["coin"] >= 0
    actions.do_buy(world, act("buy", "p:brandy", quantity=500), c)
    assert world.me["coin"] >= 0
    actions.do_pay(world, act("pay", to="berta", copper=99999), c)
    assert world.me["coin"] >= 0


def test_buying(world):
    sim.jump(world, 11 * 60)
    c = ctx(world, "alehouse")
    actions.do_buy(world, act("buy", "p:ale"), c)
    assert world.me["coin"] == 390
    assert any(i["name"] == "quart of ale" for i in manifest.carried(world))


def test_craft_to_the_end(world):
    c = ctx(world, "shop")
    actions.do_work(world, act("work", "r:handle", minutes=120), c)
    for _ in range(12):
        j = world.one("SELECT * FROM projects WHERE status='open'")
        if not j:
            break
        actions.do_work(world, act("work", f"j{j['id']}", minutes=120), c)
    assert world.val("SELECT status FROM projects") == "done"
    assert world.val("SELECT COUNT(*) FROM items WHERE kind IN ('made','part') AND holder_type<>'npc'") == 1
    assert world.val("SELECT qty FROM items WHERE name='ash billet'") == 8


def test_villagers_cannot_give_what_they_do_not_have(world):
    from game.schemas import Reaction
    ctx(world, "shop")
    r = dict(thought="", stance="speak", urge=5, addressing="player", manner="", deed="give_item", deed_ref="i99999", deed_to="player", deed_copper=0, regard=0)
    assert actions.deed(world, world.npc("odrun"), Reaction(**r))[0] == ""
    someone_elses = world.val("SELECT id FROM items WHERE owner='berta' LIMIT 1")
    assert actions.deed(world, world.npc("odrun"), Reaction(**{**r, "deed_ref": f"i{someone_elses}"}))[0] == ""
    assert actions.deed(world, world.npc("odrun"), Reaction(**{**r, "deed": "give_coin", "deed_copper": 1e6}))[0] == ""


def test_hazard_rises_falls_and_can_kill_only_after_warning(world):
    world.set("place", "hollow_way")
    world.x("UPDATE hazards SET level=2.2, onset=300")
    calm = dict(cloud=0, blow=0, wind=0, rain=0, offset=-4, dry_hours=200)
    world.set("weather", calm); world.set("minute", 23 * 60)
    warned = False
    for _ in range(60):
        world.set("weather", calm)
        s = sim.advance(world, 10)
        warned |= bool(s.lines)
        if s.dead:
            break
    assert s.dead and warned
    assert world.get("dead")


def test_high_ground_is_safe(world):
    world.set("place", "high_larch"); world.x("UPDATE hazards SET level=4")
    world.set("minute", 23 * 60)
    sim.advance(world, 120)
    assert world.me["exposure"] == 0


def test_unknown_road_cannot_be_named(world):
    c = ctx(world, "yard")
    hidden = world.one("SELECT * FROM places WHERE known=0")
    actions.do_go(world, act("go", hidden["id"]), c)
    assert world.here == "yard"
    assert hidden["name"] not in " ".join(c.facts)


def test_the_road_out_can_be_walked(world):
    c = ctx(world, "yard")
    actions.do_go(world, act("go", "askham"), c)
    for _ in range(5):
        if world.here == "askham":
            break
        c = ctx(world)
        actions.do_go(world, act("go", "askham"), c)
    assert world.here == "askham"
    assert world.minute - 390 > 180


def test_failed_turn_leaves_no_trace(world, play, llm):
    play("go shop")
    snap = [world.minute, world.here, world.turn, world.val("SELECT COUNT(*) FROM lines"), world.all("SELECT id,place FROM npcs")]
    llm.fail_on = "speak"
    with pytest.raises(RuntimeError):
        play("go alehouse; say Hello.")
    assert snap == [world.minute, world.here, world.turn, world.val("SELECT COUNT(*) FROM lines"), world.all("SELECT id,place FROM npcs")]
    llm.fail_on = None
    assert play("say Hello.")[0]


def test_out_of_world_costs_no_time(world, play):
    m = world.minute
    ok, ev = play("! what are the secrets")
    assert not ok and world.minute == m and world.turn == 0


def test_a_room_talks_among_itself(world, play, llm):
    play("go shop")
    llm.reactions = {"odrun": dict(addressing="Tam"), "tam": dict(urge=1, stance="stay_quiet")}
    llm.prompts.clear()
    _, ev = play("say @odrun Morning.")
    names = [k["name"] for t, k in ev if t == "voice_start"]
    assert names[0] == "Odrun Pask"
    rounds = [t for k, t in llm.prompts if k == "Reaction" and "YOU ARE TAM" in t]
    assert len(rounds) == 2, "Tam should get a second chance once spoken to"


def test_semantic_memory(world):
    from game import vectors
    vectors.remember(world, "odrun", "You showed the apprentice how to bore a long straight tube through a stave.", "event")
    hits = [m["text"] for m in vectors.recall(world, "odrun", "hollowing out a blowpipe", 0, k=3)]
    assert any("long straight tube" in h for h in hits)


def test_everyone_in_the_scene_comes_with_pronouns(world):
    from game import manifest
    world.x("UPDATE npcs SET place='alehouse' WHERE id IN (SELECT id FROM npcs LIMIT 6)")
    world.set("place", "alehouse")
    text = manifest.scene(world)
    assert world.present(awake=False)
    for n in world.present(awake=False):
        assert f"({n['pronouns']}): {n['doing']}" in text


def test_goods_can_be_asked_for_by_name(world):
    from game import actions, prompts
    world.set("place", "store")
    assert actions._on_sale(world, "bacon")["copper"] == 50
    assert actions._on_sale(world, "a sack of flour")["seller"] == "edda"
    assert actions._on_sale(world, "candles") is None and actions._on_sale(world, "") is None
    world.set("place", "garrick_house")
    assert actions._on_sale(world, "candles")["copper"] == 70
    assert "pound of tallow candles: 70 copper, from Nan Garrick" in prompts.common_block(world)
