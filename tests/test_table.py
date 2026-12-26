"""The Round Table only ever adds, only where nobody has been, and says nothing about what it wrote."""
import asyncio
import copy
import json

import pytest

from game import sim, table, view

PERSON = dict(age=40, pronouns="she/her", trade="net maker", look="Tall, in a patched coat.", epithet="a tall woman in a patched coat", persona="You mend nets. You are careless with money.", voice="Quick.", wants="To sell two nets.",
              private=["ZZPRIVATE You owe your brother."], bounds="You know nothing of the coast.", morning="mending a net by the door", afternoon="setting lines", evening="sitting indoors", can_teach="", purse=20, memories=["You lost a boat."], thinks_of=[], passes_hollin=False)
PLACE = dict(people=[{**PERSON, "name": "Ysolt Brannock", "thinks_of": ["Corwen Teague: slow to pay"], "passes_hollin": True}, {**PERSON, "name": "Corwen Teague"}, {**PERSON, "name": "Idony Pell"}],
             goods=[dict(name="tarred net", kind="tool", pence=30, seller="Idony Pell", stock=3)], things=[dict(name=n, kind="material", material="ash", note="", hidden=False) for n in ("ash poles", "split rails", "cut stakes")],
             details=[dict(text="ZZDETAIL The gate has been mended twice.", skill="notice", dc=12), dict(text="ZZDETAIL A post is newer than the rest.", skill="woodwork", dc=11)],
             happenings=[dict(text="ZZHAPPEN A net is carried past, dripping.", who=["Ysolt Brannock"], remembered="You carried the net up.", from_hour=8, to_hour=18)] * 3,
             known_here=["ZZLORE The well is low.", "ZZLORE Pell owns the boats.", "ZZLORE The road floods."], trouble="ZZLORE Somebody has been taking stakes.", encyclopedia=[dict(title="Tarred net", kind="trade", text="A net dipped in tar.", shown_by="tarred net")])
NATURE = dict(beasts=[dict(name="moor stoat", size=1, where=["high"], wary=13, fierce=0, meals=1, skin="stoat skin", from_hour=6, to_hour=20)],
              plants=[dict(name=n, looks=l, where=["forest"], months=[], hard_to_find=9, use=u, power=2) for n, l, u in (("greywort", "a low plant with blue stems", "poison"), ("saddlemoss", "some flat dark moss", "dressing"), ("tinker's cup", "a small yellow flower", "fever"))],
              known_here=["Greywort kills sheep.", "Saddlemoss is good on a cut.", "The stoat brings rain."], encyclopedia=[dict(title="Moor stoat", kind="beast", text="It is seen on high ground.", shown_by="moor stoat")])


def P(d):
    return copy.deepcopy(d)


def open_place(w, kinds=table.SETTLED):
    return next(p["id"] for p in w.all("SELECT * FROM places WHERE known=0 AND visited=0 AND indoor=0 ORDER BY id") if p["kind"] in kinds)


def snapshot(w):
    return {t: {json.dumps(r, sort_keys=True, default=str) for r in w.all(f"SELECT * FROM {t}")} for t in ("npcs", "items", "events", "prices", "relations", "links", "lore", "secrets", "memories", "facts", "journal", "recipes")}


def test_a_packet_only_adds(world, box):
    before, days = snapshot(world), None
    pid = open_place(world)
    box.add(pid, "place", "ready", "", P(PLACE))
    assert table.check(world, pid, "place", PLACE) == []
    assert table.apply_ready(world, box) == 1 and table.apply_ready(world, box) == 0
    after = snapshot(world)
    assert all(before[t] <= after[t] for t in before) and days is None
    assert world.val("SELECT COUNT(*) FROM npcs WHERE home=?", pid) >= 3 and world.val("SELECT COUNT(*) FROM area_lore WHERE place_id=?", pid) == 4
    sim.jump(world, 3 * 1440)
    assert world.val("SELECT COUNT(*) FROM npcs WHERE id LIKE 'k%' AND place=?", pid) >= 2


def test_places_the_player_has_found_are_never_touched(world, box):
    pid = open_place(world)
    world.x("UPDATE places SET visited=1 WHERE id=?", pid)
    box.add(pid, "place", "ready", "", P(PLACE))
    assert table.apply_ready(world, box) == 0
    seen = set()
    while (got := table.pick(world, box)):
        assert got not in seen
        seen.add(got)
        p = world.place(got[0])
        assert not p["known"] and not p["visited"]
        box.add(*got, "ready", "", {})
    assert len(seen) > 15


def test_hollins_days_are_the_same_with_and_without(world, box, seed_db, tmp_path):
    import shutil
    from game.db import World
    shutil.copy(seed_db, tmp_path / "b.db")
    other = World(tmp_path / "b.db")
    box.add(open_place(world), "place", "ready", "", P(PLACE))
    table.apply_ready(world, box)
    for w in (world, other):
        sim.jump(w, 5 * 1440)
    q = "SELECT event_id,minute FROM planned ORDER BY id"
    assert world.all(q) == other.all(q)
    other.con.close()


def test_nothing_from_a_packet_reaches_hollin_or_the_page(world, box, play, llm):
    pid = open_place(world)
    box.add(pid, "place", "ready", "", P(PLACE)); table.apply_ready(world, box)
    play("go shop; say @odrun Morning.")
    assert "ZZ" not in "".join(t for _, t in llm.prompts) and "Ysolt" not in "".join(t for _, t in llm.prompts)
    page = json.dumps(view.state(world)) + json.dumps(view.log(world))
    assert "ZZ" not in page and "Tarred net" not in page
    llm.prompts.clear()
    world.set("place", pid)
    world.x("UPDATE npcs SET held_until=? WHERE home=?", world.minute + 99, pid)
    play("say Hello there.")
    own = [t for k, t in llm.prompts if k == "Reaction"]
    assert own and all("ZZLORE The well is low." in t for t in own)
    assert sum("ZZPRIVATE" in t for t in own) == len(own) and "ZZPRIVATE" not in json.dumps(view.state(world))


def test_the_encyclopedia_opens_when_a_thing_is_met_with(world, box):
    from game.director import Director
    box.add(open_place(world), "place", "ready", "", P(PLACE)); table.apply_ready(world, box)
    book = lambda: [e["title"] for t in view.state(world)["journal"] if t["id"] == "book" for e in t["entries"]]
    assert "Tarred net" not in book()
    Director(world, None)._names_and_places(["x", "She holds up a tarred net."])
    assert "Tarred net" in book()


def test_undo(world, box):
    before = snapshot(world)
    pid = open_place(world)
    was = world.val("SELECT details FROM places WHERE id=?", pid)
    k = box.add(pid, "place", "ready", "", P(PLACE)); table.apply_ready(world, box)
    world.x("UPDATE places SET known=1 WHERE id=?", pid)
    assert "stays" in table.undo(world, box, k)
    world.x("UPDATE places SET known=0 WHERE id=?", pid)
    assert table.undo(world, box, k) == "off" and snapshot(world) == before and world.val("SELECT details FROM places WHERE id=?", pid) == was
    assert table.apply_ready(world, box) == 0


@pytest.mark.parametrize("code,change", [("WORDING", dict(trouble="There is a curse on the well.")), ("TRUTH_WITHOUT_SIGN", dict(encyclopedia=[dict(title="Glass", kind="trade", text="x", shown_by="glassblowing furnace")])), ("TOO_LITTLE", dict(details=[])),
                                         ("GOODS", dict(goods=[dict(name="n", kind="tool", pence=9, seller="Nobody Here", stock=1)])), ("NAME_TAKEN", dict(people=[{**PERSON, "name": "Odrun Vale"}, *PLACE["people"][1:]])),
                                         ("DETAIL_DC", dict(details=[dict(text="a", skill="notice", dc=40)] * 2))])
def test_the_clerk_turns_away(world, code, change):
    assert code in table.check(world, open_place(world), "place", {**P(PLACE), **change})


def test_the_naturalist(world, box):
    pid = open_place(world, ("country", "woods", "ruin"))
    assert table.check(world, pid, "nature", NATURE) == []
    bad = P(NATURE); bad["plants"][0]["name"] = "hemlock"
    assert "REAL_PLANT" in table.check(world, pid, "nature", bad)
    box.add(pid, "nature", "ready", "", P(NATURE)); assert table.apply_ready(world, box) == 1
    assert world.val("SELECT COUNT(*) FROM plants WHERE known=0") == 3 and "greywort" not in json.dumps(view.state(world))


def test_a_round_mends_once_then_drops_and_prints_nothing_written(world, box, llm):
    bad, second = {**P(PLACE), "details": []}, json.loads(json.dumps(PLACE).replace("Ysolt", "Averil").replace("Corwen", "Tobit").replace("Idony", "Maud"))
    llm.packets = dict(PlacePacket=[P(PLACE), P(PLACE), second, bad, bad], NaturePacket=[P(NATURE)])
    out, before = [], snapshot(world)
    asyncio.run(table.expand(world, llm, box, 4, out.append))
    assert all("ready" in o for o in out[:3]) and "dropped (" in out[3] and snapshot(world) == before
    assert "[WHAT IS WRONG WITH IT]" in "".join(t for _, t in llm.prompts) and table.apply_ready(world, box) == 3
    assert not any(x in "".join(out) for x in ("Ysolt", "ZZ", "net"))
    assert "ZZ" not in "".join(table.status(world, box))


def test_somebody_new_somewhere_new(world, box, llm, play):
    world.set("dead", "Clev died."); world.set("lives", [dict(name="Clev", turn=1, origin="hollin", account="a", stats=[], died="x")])
    llm.packets = dict(PlacePacket=[P(PLACE)])
    ok, _ = play("Maren, she/her, pedlar, somewhere new")
    p = world.place(world.here)
    assert ok and p["kind"] in table.SETTLED and world.val("SELECT COUNT(*) FROM npcs WHERE home=?", p["id"]) >= 3 and world.me["name"] == "Maren"
