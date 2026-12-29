"""Towns with people in them: many who are much alike, those who lead them, and caravans. Everybody here is made up."""
import asyncio
import copy
import json

import pytest

from game import crowd, leaders, makeup, manifest, prompts, sim, table, view
from test_table import PERSON

OFFICERS = dict(title="the test watch", already=[], goods=[], wants="Two more hands for the nights.", against="The porters, who leave loads across the gate.", grumble="They say the second does the first one's work.",
                known_here=["ZZLORE The watch sleeps till noon.", "ZZLORE The first was a cook."],
                people=[{**PERSON, "name": n, "rank": r, "epithet": e, "thinks_of": t} for n, r, e, t in (("Ysolt Brannock", "first", "a tall woman in grey", ["Corwen Teague: too quick"]), ("Corwen Teague", "second", "a man with ink on his cuff", []), ("Idony Pell", "third", "a woman with a crutch", []))])


SORT = dict(one="porter", many="porters", how_many="some", where=["Test tt", "Test tu"], hours="by day", rest_days=True, does=["stacking bales", "waiting to be hired"], self="You carry things for other people by the load.", voice="Loud.", wants="The next load.",
            looks=["a rope belt", "a leather pad", "a sack worn as a hood"], keeps_order=False, led=False, settles="They take turns, and always have.", belong=[])
WATCH = {**SORT, "one": "watchman", "many": "watchmen", "hours": "in turns, day and night", "self": "You keep the test watch for pay.", "keeps_order": True, "led": True, "how_many": "many"}
CARAVAN = {**SORT, "one": "carter", "many": "carters", "where": ["Test tt"], "led": True, "every_days": 12, "stays_days": 2, "next_in": 3}
MAKEUP = dict(sorts=[WATCH, SORT], caravans=[CARAVAN])


@pytest.fixture
def bare(world):
    base = world.one("SELECT * FROM places WHERE id='yard'")
    for pid, x, tags in (("tt", 7000.0, '["open"]'), ("tu", 7000.2, '["open","water"]'), ("tv", 7000.3, '["open"]'), ("ti", 7000.0, '[]')):
        p = {**base, "id": pid, "name": f"Test {pid}", "kind": "town", "x": x, "y": 7000.0, "visited": 1, "known": 1, "indoor": int(pid == "ti"), "tags": tags, "description": "A made-up place."}
        world.x(f"INSERT INTO places({','.join(p)}) VALUES({','.join('?' * len(p))})", *p.values())
    world.set("place", "tt")
    at(world, 1, 10)
    crowd.arrive(world)
    return world


@pytest.fixture
def town(bare):
    assert makeup.check(bare, "tt", MAKEUP) == []
    makeup.put(bare, 500, "tt", copy.deepcopy(MAKEUP))
    return bare


def give(w, **change):
    """The same town, of another make-up."""
    t = w.get("towns"); t["tt"] = dict(ranks={}); w.set("towns", t)
    d = {**copy.deepcopy(MAKEUP), **change}
    assert makeup.check(w, "tt", d) == []
    makeup.put(w, 501, "tt", d)


def at(w, day, hour):
    w.set("minute", day * 1440 + hour * 60)


def lead(w, box, g="g0", d=OFFICERS):
    d = {**copy.deepcopy(d), "group": g}
    assert table.check(w, "tt", g, d) == []
    k = box.add("tt", g, "ready", "", d)
    assert table.apply_ready(w, box) == 1
    return k


def test_a_town_is_full_of_people_and_none_of_them_is_kept(town):
    n = town.val("SELECT COUNT(*) FROM npcs")
    here = crowd.about(town)
    assert 5 <= len(here) <= 20 and {"g0", "g1", "folk"} == {x["sort"] for x in here} and here == crowd.about(town)
    assert town.val("SELECT COUNT(*) FROM npcs") == n and "Others about" in manifest.scene(town) and any("watchmen" in p["name"] for p in view.state(town)["present"])
    at(town, 1, 3)
    assert {x["sort"] for x in crowd.about(town)} == {"g0"}  # by night there is only the watch
    town.set("place", "ti")
    assert not crowd.about(town)


def test_there_are_none_in_hollin(world):
    for p in ("yard", "shop"):
        world.set("place", p); crowd.arrive(world)
        assert not crowd.about(world) and "Others about" not in manifest.scene(world) and not world.get("towns")


def test_speaking_to_one_makes_a_person_of_them_who_stays_one(town, play, llm):
    play("say @watchman Morning.")
    n = town.one("SELECT * FROM npcs WHERE id LIKE 'crowd%'")
    assert n["trade"] == "watchman" and [k for k, _ in llm.prompts].count("Reaction") == 1
    assert "You keep the test watch for pay" in next(t for k, t in llm.prompts if k == "Reaction") and n["name"] not in json.dumps(view.state(town))
    assert n["id"] not in {x["id"] for x in crowd.about(town)}
    play("say @watchman And again.")
    assert town.val("SELECT COUNT(*) FROM npcs WHERE id LIKE 'crowd%'") == 1  # the same guard, not another
    for d, h, there in ((1, 3, None), (2, 10, None), (3, 10, None)):
        at(town, d, h)
        assert sim.scheduled(n, town.minute)[0] in ("tt", "off_" + n["id"])
    assert {sim.scheduled(n, m * 60)[0] for m in range(24)} == {"tt", "off_" + n["id"]}


def test_only_those_spoken_to_have_anything_to_say(town, play, llm):
    play("say @watchman Morning.")
    for _ in range(3):
        play("say @porter Hello.")
    llm.prompts.clear()
    town.set("talking", {})
    play("go tu")
    assert "Reaction" not in [k for k, _ in llm.prompts]


def test_a_word_to_nobody_is_answered_by_one(town, play, llm):
    play("say Is anybody hiring?")
    assert [k for k, _ in llm.prompts].count("Reaction") == 1


def test_the_same_faces_every_day(town):
    faces = lambda: {(x["id"], x["epithet"], x["look"]) for x in crowd.about(town)}
    a = faces(); at(town, 2, 10)
    assert a & faces() and {x["id"].split("_")[-1] for x in crowd.about(town)}


def test_a_guard_comes_when_there_are_blows(town, play, llm):
    play("attack townsperson")
    assert town.val("SELECT COUNT(*) FROM npcs WHERE id LIKE 'crowd%' AND trade='watchman'") == 1 and any("comes over, fast" in t for _, t in llm.prompts)


def test_a_town_gets_leaders_who_are_people(town, box, llm):
    assert crowd.wanting(town) == ("tt", "g0")
    assert "you do not say who" in prompts.persona_block(town, crowd.person(town, "watchman"))
    k = lead(town, box)
    assert crowd.wanting(town) != ("tt", "g0")
    first = town.one("SELECT * FROM npcs WHERE name='Ysolt Brannock'")
    says = prompts.persona_block(town, first)
    assert "You are the first." in says and "ZZPRIVATE" in says and first["home"] in ("tt", "tu", "tv") and first["coin"] == PERSON["purse"]
    g = crowd.person(town, "watchman")
    says = prompts.persona_block(town, g)
    assert "Ysolt Brannock is first" in says and "does the first one's work" in says and "ZZPRIVATE" not in says and "ZZLORE" in says
    p = crowd.person(town, "townsperson")
    assert "Ysolt Brannock is first" not in prompts.persona_block(town, p)
    assert "Ysolt" not in json.dumps(view.state(town))
    assert table.undo(town, box, k) == "off" and crowd.wanting(town) == ("tt", "g0") and not town.val("SELECT 1 FROM npcs WHERE name='Idony Pell'")


def test_leaders_that_have_been_met_stay(town, box):
    k = lead(town, box)
    town.x("INSERT INTO lines(turn,minute,place,speaker,kind,text,visible) VALUES(1,1,'tt','Somebody','voice_seen','You want Corwen Teague for that.',1)")
    assert "stays" in table.undo(town, box, k)


def test_somebody_who_leads_already_goes_on_leading(town, box):
    town.x("UPDATE npcs SET home='tu' WHERE id='odrun'")
    who, before = town.npc("odrun")["name"], town.npc("odrun")
    lead(town, box, d={**OFFICERS, "already": [dict(name=who, rank="first")], "people": OFFICERS["people"][1:]})
    assert town.npc("odrun") == before and f"{who} is first" in prompts.persona_block(town, crowd.person(town, "watchman"))


@pytest.mark.parametrize("change,code", [(dict(people=OFFICERS["people"][:2]), "RANKS"), (dict(already=[dict(name="No Body", rank="first")]), "RANKS"), (dict(title=""), "GROUP_WORDS"),
                                         (dict(goods=[dict(name="rope", kind="material", copper=30, seller="Idony Pell", stock=3)]), "GROUP_GOODS"), (dict(wants="A prophecy fulfilled for them all."), "WORDING")])
def test_what_is_refused(town, change, code):
    assert code in table.check(town, "tt", "g0", {**copy.deepcopy(OFFICERS), "group": "g0", **change})


def test_it_is_written_while_the_player_reads(bare, box, llm):
    from game.director import Director
    llm.packets = dict(MakeupPacket=[copy.deepcopy(MAKEUP)], RanksPacket=[copy.deepcopy(OFFICERS)])
    d = Director(bare, llm, box)

    async def go():
        async def emit(*a, **k):
            pass
        await d.turn("say Morning.", emit)
        assert "sorts" not in crowd.town(bare)[1]
        await d.leading
        await d.turn("say @porter Morning.", emit)
        assert len(crowd.town(bare)[1]["sorts"]) == 3
        await d.leading
        await d.turn("say @porter Morning.", emit)
        if d.leading:
            d.leading.cancel()
    asyncio.run(go())
    assert bare.val("SELECT 1 FROM npcs WHERE name='Ysolt Brannock'") and llm.packets == dict(MakeupPacket=[], RanksPacket=[])


def test_until_it_is_written_there_are_only_people_going_by(bare):
    assert {x["sort"] for x in crowd.about(bare)} == {"folk"} and crowd.wanting(bare) == ("tt", "makeup")
    makeup.put(bare, 500, "tt", dict(sorts=[], caravans=[]))  # and some places are no more than that
    assert {x["sort"] for x in crowd.about(bare)} == {"folk"} and crowd.wanting(bare) is None


def test_the_writer_is_given_what_the_town_is(bare, monkeypatch):
    monkeypatch.setattr(makeup, "atlas", lambda name: ["ZZATLAS They settle it at the well."] if name == "Test tt" else [])
    monkeypatch.setattr(makeup.callings, "of_book", lambda what, p: [dict(name="zz weed raker", knows="")] if p["id"] == "tt" and what == "local" else None)
    bare.x("INSERT INTO area_lore(place_id,text) VALUES('tu','ZZLORE Nobody here has ever paid a watchman.')")
    bare.x("UPDATE npcs SET home='ti' WHERE id='odrun'")
    told = makeup.brief(bare, "tt", "makeup")
    assert all(x in told for x in ("ZZATLAS", "zz weed raker", "ZZLORE Nobody", bare.npc("odrun")["name"], bare.npc("odrun")["trade"], "Test tu"))
    private = [t for t in json.loads(bare.npc("odrun")["private"]) if len(t) > 20]
    assert not any(t in told for t in private)


@pytest.mark.parametrize("change,code", [(dict(sorts=[SORT, SORT]), "SORTS"), (dict(sorts=[{**SORT, "where": ["Nowhere"]}]), "WHERE"), (dict(sorts=[{**SORT, "belong": ["No Body"]}]), "BELONG"), (dict(caravans=[{**CARAVAN, "stays_days": 0}]), "TIMES"),
                                         (dict(caravans=[{**CARAVAN, "every_days": 0, "stays_days": 0}]), "TIMES"), (dict(sorts=[{**SORT, "one": "Porter!"}]), "SORTS"), (dict(sorts=[{**SORT, "one": "child", "many": "children"}]), "GROWN")])
def test_what_a_town_may_not_be_made_up_of(bare, change, code):
    assert code in makeup.check(bare, "tt", {**copy.deepcopy(MAKEUP), **change})


def test_no_boats_without_water_and_no_second_of_what_somebody_is(bare):
    hand = dict(sorts=[{**SORT, "one": "boat hand", "many": "boat hands"}], caravans=[])
    assert makeup.check(bare, "tt", hand) == []
    bare.x("UPDATE places SET tags='[\"open\"]' WHERE id='tu'")
    assert makeup.check(bare, "tt", hand) == ["NO_WATER"]
    bare.x("UPDATE npcs SET home='tu',trade='porter' WHERE id='odrun'")
    d = dict(sorts=[copy.deepcopy(SORT)], caravans=[])
    assert makeup.check(bare, "tt", d) == ["DOUBLED"]
    d["sorts"][0]["belong"] = [bare.npc("odrun")["name"]]
    assert makeup.check(bare, "tt", d) == []


def test_some_have_nobody_over_them(town):
    assert crowd.wanting(town) == ("tt", "g0")
    give(town, sorts=[SORT])
    assert crowd.wanting(town) is None and "They take turns" in prompts.persona_block(town, crowd.person(town, "porter"))


def test_where_nobody_keeps_order_kin_come_and_failing_them_whoever_is_by(town, play, llm):
    give(town, sorts=[SORT])
    town.x("UPDATE npcs SET home='tt',place='tt',doing='idling',held_until=999999 WHERE id='odrun'")
    town.x("UPDATE npcs SET home='tu',place='tu',doing='idling',held_until=999999,age=40,name='Test ' || (SELECT substr(name,instr(name,' ')+1) FROM npcs WHERE id='odrun') WHERE id='tam'")
    play("attack odrun")
    assert town.npc("tam")["place"] == "tt" and any("comes running" in t for _, t in llm.prompts) and not town.val("SELECT 1 FROM npcs WHERE trade='watchman'")
    llm.prompts.clear()
    town.x("UPDATE npcs SET place='yard',home='yard' WHERE id IN ('odrun','tam')")
    play("attack porter")
    assert any("to see what it is" in t for _, t in llm.prompts)


def test_at_home_nobody_is_a_stranger(town, box):
    town.x("UPDATE npcs SET home='tu',is_local=0 WHERE id='odrun'")
    town.set("origin", "settled"); town.set("trade", "potter"); town.set("neighbours", ["odrun"])
    assert "known them by sight for years" in crowd.refs(town)[0]
    n = crowd.person(town, "porter")
    says = prompts.persona_block(town, n)
    assert n["knows_player"] and not n["known_name"] and "who has lived here for years, a neighbour" in says and "owe a stranger" not in says
    k = lead(town, box)
    assert town.one("SELECT known_name,knows_player FROM npcs WHERE name='Idony Pell'") == dict(known_name=1, knows_player=1)
    assert table.undo(town, box, k) == "off" and set(town.get("neighbours")) == {"odrun", n["id"]}


def caravan(w):
    return w.get("towns")["tt"]["sorts"]["c0"]["caravan"]


def test_a_caravan_keeps_its_days_and_the_same_faces_come_back(town, box):
    assert not crowd.inside(town, *crowd.town(town)) and "c0" not in crowd.sorts(town, town.place("tt"))
    at(town, 4, 10); crowd.arrive(town)
    assert "c0" in crowd.sorts(town, town.place("tt")) and "c0" not in crowd.sorts(town, town.place("tu"))
    n = crowd.person(town, "carter")
    lead(town, box, "c0", {**OFFICERS, "goods": [dict(name=x, kind="material", copper=30, seller="Ysolt Brannock", stock=3) for x in ("blue cloth", "lamp wick", "salt block")]})
    assert town.val("SELECT COUNT(*) FROM prices WHERE place='tt'") == 3 and "Ysolt Brannock is first" in prompts.persona_block(town, n)
    first = lambda: town.one("SELECT * FROM npcs WHERE name='Ysolt Brannock'")
    at(town, 6, 9); crowd.arrive(town)
    assert first()["place"] == crowd.GONE == town.npc(n["id"])["place"] and not town.val("SELECT COUNT(*) FROM prices WHERE place='tt'")
    sim.advance(town, 180, "idle")
    assert first()["place"] == crowd.GONE == town.npc(n["id"])["place"]
    at(town, 16, 10); crowd.arrive(town)
    assert first()["place"] == "tt" and town.val("SELECT COUNT(*) FROM prices WHERE place='tt'") == 3 and town.npc(n["id"])["held_until"] == 0


def test_a_crew_already_written_of_keeps_its_own_days(town, box):
    name = town.npc("odrun")["name"]
    town.x("UPDATE npcs SET home='tu',place='tu' WHERE id='odrun'")
    give(town, caravans=[{**CARAVAN, "every_days": 0, "stays_days": 0, "next_in": 0, "belong": [name]}])
    assert "c0" in crowd.sorts(town, town.place("tt"))
    before = town.npc("odrun")
    lead(town, box, "c0", {**OFFICERS, "already": [dict(name=name, rank="first")], "people": OFFICERS["people"][1:]})  # what they carry is written already
    crowd.arrive(town)
    assert town.npc("odrun") == before
    town.x("UPDATE npcs SET place='' WHERE id='odrun'"); crowd.arrive(town)
    assert "c0" not in crowd.sorts(town, town.place("tt")) and town.val("SELECT place FROM npcs WHERE name='Idony Pell'") == crowd.GONE and town.npc("odrun")["sched"] == before["sched"]


def test_what_leads_hangs_on_what_there_is(bare, box):
    k = box.add("tt", "makeup", "ready", "", copy.deepcopy(MAKEUP))
    assert table.apply_ready(bare, box) == 1 and table.apply_ready(bare, box) == 0 and len(crowd.town(bare)[1]["sorts"]) == 3
    j = lead(bare, box)
    assert "leading them" in table.undo(bare, box, k)
    assert table.undo(bare, box, j) == "off" and table.undo(bare, box, k) == "off" and "sorts" not in crowd.town(bare)[1]


def test_weeks_go_by_in_a_town(town, box):
    lead(town, box); crowd.person(town, "watchman")
    sim.jump(town, 21 * 1440)
    assert crowd.about(town) is not None and town.val("SELECT COUNT(*) FROM npcs WHERE name='Ysolt Brannock'") == 1


def test_leaders_can_be_switched_off(town, box, llm, monkeypatch):
    from game import config
    from game.director import Director
    monkeypatch.setattr(config, "LEADERS", False)
    d = Director(town, llm, box); d.lead()
    assert d.leading is None


def test_any_part_of_the_game_can_be_loaded_first():
    import subprocess
    import sys
    from pathlib import Path
    root = Path(crowd.__file__).parent
    names = ("table", "crowd", "leaders", "makeup", "director", "manifest", "sim", "actions", "view")
    runs = [subprocess.Popen([sys.executable, "-c", f"import game.{n}"], cwd=root.parent, stderr=subprocess.PIPE) for n in names]
    assert [n for n, r in zip(names, runs) if r.wait()] == []


def test_what_cannot_be_written_does_not_hold_up_the_rest(town, box):
    give(town, sorts=[WATCH, {**SORT, "led": True}])
    assert leaders.due(town, box) == ("tt", "g0")
    for _ in range(2):
        box.add("tt", "g0", "dropped", "RANKS")
    assert leaders.due(town, box) == ("tt", "g1")


def test_what_is_written_is_there_before_the_next_turn(bare, box, llm):
    from fastapi.testclient import TestClient
    from game.server import create_app
    bare.set("begun", True)
    llm.packets = dict(MakeupPacket=[copy.deepcopy(MAKEUP)], RanksPacket=[copy.deepcopy(OFFICERS)])
    with TestClient(create_app(bare, llm, saves=False, box=box)) as c, c.websocket_connect("/ws", headers={"origin": "http://localhost"}) as ws:
        ws.receive_json()
        ws.send_json(dict(type="act", text="say Morning."))
        while ws.receive_json()["type"] != "open":
            pass
        states = []
        while len(states) < 3:  # the turn's own, then one for each thing written, with no other turn between
            m = ws.receive_json()
            assert m["type"] in ("state", "open")
            states += [m["state"]] if m["type"] == "state" else []
    assert not any("porters" in p["name"] for p in states[0]["present"]) and any("porters" in p["name"] for p in states[-1]["present"])
    assert bare.val("SELECT 1 FROM npcs WHERE name='Ysolt Brannock'") and llm.packets == dict(MakeupPacket=[], RanksPacket=[])


def test_people_go_to_work_in_another_part_of_town_than_the_player_is_in(bare):
    base = bare.npc("odrun")
    for i, home, work in (("k9_1", "tv", "tu"), ("k9_2", "shop", "tt")):  # one lives and works out of the player's sight; one walks in from miles off
        n = {**base, "id": i, "name": f"Tam Orrel {i}", "home": home, "place": home, "doing": "asleep", "is_local": 0, "roles": "[]", "variants": "[]", "held_until": 0,
             "sched": f"6 {home} up; 8 {work} at work; 18 {home} at home; 22 {home} asleep", "rest_sched": f"6 {home} up; 8 {work} at work; 18 {home} at home; 22 {home} asleep"}
        bare.x(f"INSERT INTO npcs({','.join(n)}) VALUES({','.join('?' * len(n))})", *n.values())
    at(bare, 1, 7)
    sim.jump(bare, 120)
    assert [bare.npc(i)["place"] for i in ("k9_1", "k9_2")] == ["tu", "tt"]
    sim.jump(bare, 600)
    assert [bare.npc(i)["place"] for i in ("k9_1", "k9_2")] == ["tv", "shop"]
