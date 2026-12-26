"""The Round Table only ever adds, only where nobody has been, and says nothing about what it wrote."""
import asyncio
import copy
import json

import pytest

from game import sim, table, view

PERSON = dict(age=40, pronouns="she/her", trade="net maker", look="Tall, in a patched coat.", epithet="a tall woman in a patched coat", persona="You mend nets. You are careless with money.", voice="Quick.", wants="To sell two nets.",
              private=["ZZPRIVATE You owe your brother."], bounds="You know nothing of the coast.", morning="mending a net by the door", afternoon="setting lines", evening="sitting indoors", can_teach="", purse=200, memories=["You lost a boat."], thinks_of=[], passes_hollin=False)
PLACE = dict(people=[{**PERSON, "name": "Ysolt Brannock", "thinks_of": ["Corwen Teague: slow to pay"], "passes_hollin": True}, {**PERSON, "name": "Corwen Teague"}, {**PERSON, "name": "Idony Pell"}],
             goods=[dict(name="tarred net", kind="tool", copper=300, seller="Idony Pell", stock=3)], things=[dict(name=n, kind="material", material="ash", note="", hidden=False) for n in ("ash poles", "split rails", "cut stakes")],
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
    Director(world, None)._names_and_places(["x", "A tarred net."])
    assert "Tarred net" not in book()  # the same words far off are about something else
    world.set("place", open_place(world))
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
                                         ("GOODS", dict(goods=[dict(name="n", kind="tool", copper=90, seller="Nobody Here", stock=1)])), ("NAME_TAKEN", dict(people=[{**PERSON, "name": "Odrun Vale"}, *PLACE["people"][1:]])),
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


LIE = dict(name="Harrock", description="A few low houses under a long wall, with a pond at one end.", way_there="a walled track going east", way_back="a walled track going west")


def fill_all(w, box):
    while (got := table.pick(w, box)):
        box.add(*got, "ready", "", {"known_here": [], "encyclopedia": [], "beasts": [], "plants": [], "people": [], "things": [], "details": [], "happenings": [], "goods": []})


def test_when_everything_is_full_there_is_new_country(world, box, llm):
    fill_all(world, box)
    ways = {json.dumps(l) for l in world.all("SELECT * FROM links")}
    made = 0
    for i in range(6):
        new = table.survey(world)
        body = json.loads(json.dumps(PLACE if new["kind"] in table.SETTLED else NATURE))
        text = json.dumps(body)
        for old in ("Ysolt", "Corwen", "Idony", "moor stoat", "greywort", "saddlemoss", "tinker's cup"):
            text = text.replace(old, f"{old[:-1]}{'abdefg'[i]}{old[-1]}")
        body = {**json.loads(text), "new": new, "lie": {**LIE, "name": f"Harrock {'abdefg'[i]}"}}
        kind = "place" if new["kind"] in table.SETTLED else "nature"
        assert table.check(world, new["id"], kind, body) == [], new
        box.add(new["id"], kind, "ready", "", body)
        made += table.apply_ready(world, box)
        p = world.place(new["id"])
        assert p and not p["known"] and not p["visited"]
    assert made == 6
    assert ways <= {json.dumps(l) for l in world.all("SELECT * FROM links")}
    for l in world.all("SELECT l.* FROM links l JOIN packet_rows r ON r.tab='links' AND r.row_id=l.id"):
        assert not any(world.place(x)["visited"] or world.place(x)["known"] for x in (l["a"], l["b"]))  # no new way out from anywhere the player has been
        assert 20 <= l["minutes"] <= 330
    # taking out the first takes out whatever hangs from it, and leaves no loose ends
    first = min(r["packet"] for r in world.all("SELECT packet FROM packet_rows WHERE tab='places'"))
    assert table.undo(world, box, first) == "off"
    ids = {p["id"] for p in world.all("SELECT id FROM places")}
    assert all(l["a"] in ids and l["b"] in ids for l in world.all("SELECT a,b FROM links"))


def test_the_overseer_can_throw_out_and_advise(world, box, llm):
    pid = open_place(world)
    k = box.add(pid, "place", "ready", "", P(PLACE)); table.apply_ready(world, box)
    assert box.unread() == [k] and box.read(k)["body"]["people"]
    box.seen(k); assert box.unread() == []
    box.set(k, "off"); table.apply_ready(world, box)
    assert not world.val("SELECT COUNT(*) FROM npcs WHERE home=? AND id LIKE 'k%'", pid)
    box.con.execute("INSERT INTO advice(text) VALUES('Fewer net makers.')")
    llm.packets = dict(PlacePacket=[P(PLACE)])
    asyncio.run(table.sit(world, llm, box, pid, "place"))
    assert "Fewer net makers." in llm.prompts[0][1]


def test_it_writes_without_end_and_rests_to_spare_the_plan(world, box, llm, monkeypatch):
    import time
    from game import llm as claude
    monkeypatch.setattr(claude, "PLAN", {"five_hour": (.2, time.time() + 9000), "seven_day": (.3, time.time() + 3 * 86400)})
    llm.packets = dict(NaturePacket=[P(NATURE)], PlacePacket=[P(PLACE)])
    told, naps = [], []

    async def tell(what, wait=0, why=""):
        told.append((what, wait))

    async def copy():
        return table.copy_of(world)

    async def nap(s):
        naps.append(s)
        if len(naps) == 2:
            claude.PLAN["five_hour"] = (.75, time.time() + 5000)
        if len(naps) == 4:
            raise asyncio.CancelledError
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(table.always(copy, llm, box, tell, nap=nap))
    assert box.written() == 2 and [t[0] for t in told] == ["writing", "writing", "resting", "resting"] and told[2][1] > 4900
    assert not world.val("SELECT COUNT(*) FROM packet_rows")  # only the copy was written on


def test_the_plan_is_spread_over_the_week(monkeypatch):
    import time
    from game import llm as claude
    now, day = time.time(), 86400
    for plan, rests in (({}, None), ({"five_hour": (.69, now + 99)}, False), ({"five_hour": (.71, now + 99)}, True), ({"five_hour": (.99, now - 1)}, False),
                        ({"seven_day": (.5, now + 6 * day)}, True), ({"seven_day": (.5, now + 2 * day)}, False), ({"seven_day": (.72, now + day)}, True)):
        monkeypatch.setattr(claude, "PLAN", plan)
        got = claude.rest(.3)
        assert (got is None) if rests is None else (got > 0) == rests, plan


def test_only_one_table_writes(box):
    assert box.take_pen("a") and box.take_pen("a") and not box.take_pen("b")
    box.drop_pen("a")
    assert box.take_pen("b")


def test_two_people_far_apart_may_share_a_first_name(world, play):
    world.x("UPDATE npcs SET is_local=0, known_name=0, name='Tamsin Orr', home='far', place='far' WHERE id='peg'")
    world.x("INSERT INTO places VALUES('far','far off','hamlet',900,900,NULL,NULL,0,0,0,'[]','','[]')")
    from game.director import Director
    Director(world, None)._names_and_places(["x", "That will be Tamsin at the door."])
    assert not world.npc("peg")["known_name"]
    Director(world, None)._names_and_places(["x", "They mean Tamsin Orr."])
    assert world.npc("peg")["known_name"]


def test_it_survives_a_cold_start_and_a_fault(world, box, llm, monkeypatch):
    import time
    from game import llm as claude
    monkeypatch.setattr(claude, "PLAN", {})
    llm.packets = dict(NaturePacket=[P(NATURE)], PlacePacket=[P(PLACE)])  # the third time there is nothing to pop, which is a fault
    told, naps = [], []

    async def tell(what, wait=0, why=""):
        told.append((what, why))

    async def copy():
        return table.copy_of(world)

    async def nap(s):
        naps.append(s)
        claude.PLAN["five_hour"] = (.2, time.time() + 9000)  # known once Claude has answered
        if len(naps) == 4:
            raise asyncio.CancelledError
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(table.always(copy, llm, box, tell, nap=nap))
    assert box.written() == 2 and "does not say" in told[1][1] and "IndexError at" in told[-1][1] and len(naps) == 4
    assert box.take_pen("somebody else")
