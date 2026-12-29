"""Towns with people in them: many who are much alike, those who lead them, and caravans. Everybody here is made up."""
import asyncio
import copy
import json

import pytest

from game import crowd, manifest, prompts, rules, sim, table, view
from test_table import PERSON

OFFICERS = dict(title="the test watch", already=[], goods=[], wants="Two more hands for the nights.", against="The porters, who leave loads across the gate.", grumble="They say the second does the first one's work.",
                known_here=["ZZLORE The watch sleeps till noon.", "ZZLORE The first was a cook."],
                people=[{**PERSON, "name": n, "rank": r, "epithet": e, "thinks_of": t} for n, r, e, t in (("Ysolt Brannock", "first", "a tall woman in grey", ["Corwen Teague: too quick"]), ("Corwen Teague", "second", "a man with ink on his cuff", []), ("Idony Pell", "third", "a woman with a crutch", []))])


@pytest.fixture
def town(world):
    base = world.one("SELECT * FROM places WHERE id='yard'")
    for pid, x, tags in (("tt", 7000.0, '["open"]'), ("tu", 7000.2, '["open","water"]'), ("tv", 7000.3, '["open"]'), ("ti", 7000.0, '[]')):
        p = {**base, "id": pid, "name": f"Test {pid}", "kind": "town", "x": x, "y": 7000.0, "visited": 1, "known": 1, "indoor": int(pid == "ti"), "tags": tags, "description": "A made-up place."}
        world.x(f"INSERT INTO places({','.join(p)}) VALUES({','.join('?' * len(p))})", *p.values())
    world.set("place", "tt")
    at(world, 1, 10)
    crowd.arrive(world)
    return world


def at(w, day, hour):
    w.set("minute", day * 1440 + hour * 60)


def lead(w, box, g="guards", d=OFFICERS):
    d = {**copy.deepcopy(d), "group": g}
    assert table.check(w, "tt", g, d) == []
    k = box.add("tt", g, "ready", "", d)
    assert table.apply_ready(w, box) == 1
    return k


def test_a_town_is_full_of_people_and_none_of_them_is_kept(town):
    n = town.val("SELECT COUNT(*) FROM npcs")
    here = crowd.about(town)
    assert 5 <= len(here) <= 25 and {"guards", "folk"} <= {x["sort"] for x in here} and here == crowd.about(town)
    assert town.val("SELECT COUNT(*) FROM npcs") == n and "Others about" in manifest.scene(town) and any("guards" in p["name"] for p in view.state(town)["present"])
    at(town, 1, 3)
    assert {x["sort"] for x in crowd.about(town)} == {"guards"}  # by night there is only the watch
    town.set("place", "ti")
    assert not crowd.about(town)


def test_there_are_none_in_hollin(world):
    for p in ("yard", "shop"):
        world.set("place", p); crowd.arrive(world)
        assert not crowd.about(world) and "Others about" not in manifest.scene(world) and not world.get("towns")


def test_speaking_to_one_makes_a_person_of_them_who_stays_one(town, play, llm):
    play("say @guard Morning.")
    n = town.one("SELECT * FROM npcs WHERE id LIKE 'crowd%'")
    assert n["trade"] == "guard" and [k for k, _ in llm.prompts].count("Reaction") == 1
    assert "You keep watch for pay" in next(t for k, t in llm.prompts if k == "Reaction") and n["name"] not in json.dumps(view.state(town))
    assert n["id"] not in {x["id"] for x in crowd.about(town)}
    play("say @guard And again.")
    assert town.val("SELECT COUNT(*) FROM npcs WHERE id LIKE 'crowd%'") == 1  # the same guard, not another
    for d, h, there in ((1, 3, None), (2, 10, None), (3, 10, None)):
        at(town, d, h)
        assert sim.scheduled(n, town.minute)[0] in ("tt", "off_" + n["id"])
    assert {sim.scheduled(n, m * 60)[0] for m in range(24)} == {"tt", "off_" + n["id"]}


def test_only_those_spoken_to_have_anything_to_say(town, play, llm):
    play("say @guard Morning.")
    for _ in range(3):
        play("say @porter Hello.") if "porters" in town.get("towns")["tt"]["has"] else play("say @townsperson Hello.")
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
    assert town.val("SELECT COUNT(*) FROM npcs WHERE id LIKE 'crowd%' AND trade='guard'") == 1 and any("comes over, fast" in t for _, t in llm.prompts)


def test_a_town_gets_leaders_who_are_people(town, box, llm):
    assert crowd.wanting(town) == ("tt", "guards")
    assert "you do not say who" in prompts.persona_block(town, crowd.person(town, "guard"))
    k = lead(town, box)
    assert crowd.wanting(town) != ("tt", "guards")
    first = town.one("SELECT * FROM npcs WHERE name='Ysolt Brannock'")
    says = prompts.persona_block(town, first)
    assert "You are the first." in says and "ZZPRIVATE" in says and first["home"] in ("tt", "tu", "tv") and first["coin"] == PERSON["purse"]
    g = crowd.person(town, "guard")
    says = prompts.persona_block(town, g)
    assert "Ysolt Brannock is first" in says and "does the first one's work" in says and "ZZPRIVATE" not in says and "ZZLORE" in says
    p = crowd.person(town, "townsperson")
    assert "Ysolt Brannock is first" not in prompts.persona_block(town, p)
    assert "Ysolt" not in json.dumps(view.state(town))
    assert table.undo(town, box, k) == "off" and crowd.wanting(town) == ("tt", "guards") and not town.val("SELECT 1 FROM npcs WHERE name='Idony Pell'")


def test_leaders_that_have_been_met_stay(town, box):
    k = lead(town, box)
    town.x("UPDATE npcs SET knows_player=1 WHERE name='Corwen Teague'")
    assert "stays" in table.undo(town, box, k)


def test_somebody_who_leads_already_goes_on_leading(town, box):
    town.x("UPDATE npcs SET home='tu' WHERE id='odrun'")
    who, before = town.npc("odrun")["name"], town.npc("odrun")
    lead(town, box, d={**OFFICERS, "already": [dict(name=who, rank="first")], "people": OFFICERS["people"][1:]})
    assert town.npc("odrun") == before and f"{who} is first" in prompts.persona_block(town, crowd.person(town, "guard"))


@pytest.mark.parametrize("change,code", [(dict(people=OFFICERS["people"][:2]), "RANKS"), (dict(already=[dict(name="No Body", rank="first")]), "RANKS"), (dict(title=""), "GROUP_WORDS"),
                                         (dict(goods=[dict(name="rope", kind="material", copper=30, seller="Idony Pell", stock=3)]), "GROUP_GOODS"), (dict(wants="A prophecy fulfilled for them all."), "WORDING")])
def test_what_is_refused(town, change, code):
    assert code in table.check(town, "tt", "guards", {**copy.deepcopy(OFFICERS), "group": "guards", **change})


def test_they_are_written_while_the_player_reads(town, box, llm):
    from game.director import Director
    llm.packets = dict(RanksPacket=[copy.deepcopy(OFFICERS)])
    d = Director(town, llm, box)

    async def go():
        async def emit(*a, **k):
            pass
        await d.turn("say @guard Morning.", emit)
        assert not town.val("SELECT 1 FROM npcs WHERE name='Ysolt Brannock'")
        await d.leading
        await d.turn("say @guard Morning.", emit)
        if d.leading:
            d.leading.cancel()
    asyncio.run(go())
    assert town.val("SELECT 1 FROM npcs WHERE name='Ysolt Brannock'")


def when(w, inside):
    for h in range(60 * 24):
        w.set("minute", 1440 + h * 60)
        if bool(crowd.stay(w, "tt")) == inside and (not inside or 10 <= h % 24 <= 13):
            return
    raise AssertionError


def test_a_caravan_comes_stops_and_goes_and_the_same_faces_come_back(town, box):
    when(town, True); crowd.arrive(town)
    which, goes = crowd.stay(town, "tt")
    assert town.minute < goes <= town.minute + 3 * 1440 and "caravaners" in crowd.sorts(town, town.place("tt")) and "caravaners" not in crowd.sorts(town, town.place("tu"))
    n = crowd.person(town, "caravaner")
    lead(town, box, f"caravaners{which}", {**OFFICERS, "goods": [dict(name=x, kind="material", copper=30, seller="Ysolt Brannock", stock=3) for x in ("blue cloth", "lamp wick", "salt block")]})
    assert town.val("SELECT COUNT(*) FROM prices WHERE place='tt'") == 3 and "Ysolt Brannock is first" in prompts.persona_block(town, n)
    town.set("minute", goes); crowd.arrive(town)
    first = lambda: town.one("SELECT * FROM npcs WHERE name='Ysolt Brannock'")
    assert first()["place"] == crowd.GONE and town.npc(n["id"])["place"] == crowd.GONE and not town.val("SELECT COUNT(*) FROM prices WHERE place='tt'")
    sim.advance(town, 180, "idle")
    assert first()["place"] == crowd.GONE and town.npc(n["id"])["place"] == crowd.GONE
    for h in range(200 * 24):
        town.set("minute", goes + h * 60)
        s = crowd.stay(town, "tt")
        if s and s[0] == which:
            break
    crowd.arrive(town)
    assert first()["place"] == "tt" and town.val("SELECT COUNT(*) FROM prices WHERE place='tt'") == 3 and town.npc(n["id"])["held_until"] == 0


def test_weeks_go_by_in_a_town(town, box):
    lead(town, box); crowd.person(town, "guard")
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
    names = ("table", "crowd", "leaders", "director", "manifest", "sim", "actions", "view")
    runs = [subprocess.Popen([sys.executable, "-c", f"import game.{n}"], cwd=root.parent, stderr=subprocess.PIPE) for n in names]
    assert [n for n, r in zip(names, runs) if r.wait()] == []


def test_what_cannot_be_written_does_not_hold_up_the_rest(town, box):
    from game import leaders
    assert leaders.due(town, box) == ("tt", "guards")
    for _ in range(2):
        box.add("tt", "guards", "dropped", "RANKS")
    assert leaders.due(town, box)[1] != "guards"
