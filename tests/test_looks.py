"""How the player's character looks, who sees it, and the rule that nobody under eighteen has any part in the rest."""
import shutil

import pytest

from game import looks, manifest, people, prompts, rules, social, view
from game.db import World
from game.schemas import Someone

LOOK = "Clev, 26. Five foot two, trim and strong. Short copper-brown hair and a pale chisel scar across the left thumb."


def adults(w):
    return [n for n in w.all("SELECT * FROM npcs WHERE is_local=1 ORDER BY id") if looks.grown(n)]


def young(w):
    return [n for n in w.all("SELECT * FROM npcs ORDER BY id") if not looks.grown(n)]


def bring(w, *folk):
    w.x("UPDATE npcs SET place='edge', sched='0 edge up and about', rest_sched='0 edge up and about', variants='[]' WHERE place=?", w.here)
    for n in folk:
        w.x("UPDATE npcs SET place=?, held_until=?, doing='standing there' WHERE id=?", w.here, w.minute + 500, n["id"])
    return [w.npc(n["id"]) for n in folk]


def of(w, kind):
    return next(n for n in adults(w) if looks.leaning(w, n) == kind and not looks.partner(w, n)[0])


def said_to(llm, name):
    return "\n".join(t for _, t in llm.prompts if f"[YOU ARE {name.upper()}]" in t)


# ------------------------------------------------------------ the look
def test_the_age_is_eighteen_or_more_and_the_look_is_set_once(world):
    for age in (17, 12, 0, -20, "", "seventeen", "17.9"):
        assert looks.put(world, age, LOOK)
    for text in ("Looks about fourteen, with short hair.", "She looks 14 at the most.", "A sixteen-year-old with short hair.", "She could pass for fifteen in any light.", "Tall, and not yet eighteen by the look of it.", "A schoolgirl with short hair.", "She has a childlike face and small hands."):
        assert looks.put(world, 26, text)
    assert not world.me.get("look") and not looks.on(world)
    for text in ("Only five foot tall, with a minor scar and nine fingers.", "Twenty years at the bench show in the hands."):
        assert not looks.problem(26, text)
    assert looks.put(world, "26", LOOK) == ""
    assert world.me["age"] == 26 and world.me["look"].startswith("Five foot two")
    assert looks.put(world, 40, "Tall and grey and altogether different.") and world.me["age"] == 26


def test_only_people_who_can_see_her_are_told_how_she_looks(world, llm, play):
    looks.put(world, 26, LOOK)
    here, away = bring(world, adults(world)[0])[0], adults(world)[1]
    world.x("UPDATE npcs SET place='edge', held_until=? WHERE id=?", world.minute + 500, away["id"])
    assert play("say Morning to you.")[0]
    assert "copper-brown" in said_to(llm, here["name"]) and "copper-brown" not in said_to(llm, away["name"])
    assert not any("copper-brown" in t for k, t in llm.prompts if k in ("Chronicle",))
    pair = prompts.npc_messages(world, away, "ask", place="Elsewhere")
    assert "copper-brown" not in str(pair)


def test_in_the_dark_there_is_only_a_shape(world):
    looks.put(world, 26, LOOK)
    n = adults(world)[0]
    world.set("place", "yard")
    world.set("minute", (rules.day(world.minute) + 1) * 1440 + 60)
    assert rules.light(world, world.minute) == "dark"
    assert "copper-brown" not in " ".join(looks.seen(world, n))


def test_a_child_is_told_only_the_plain_things(world):
    looks.put(world, 26, LOOK)
    for n in young(world):
        assert "copper-brown" not in manifest.scene(world, n["id"])


def test_work_makes_dirt_and_washing_takes_it_off(world, play):
    looks.put(world, 26, LOOK)
    me = world.me
    looks.wear_on(me, 480, "work")
    world.set("player", me)
    assert "sawdust" in " ".join(looks.today(world))
    assert play("wash")[0]
    assert "freshly washed" in looks.today(world) and "sawdust" not in " ".join(looks.today(world))


def test_an_old_save_opens_and_nothing_of_this_exists_in_it_until_she_is_described(seed_db, tmp_path):
    p = tmp_path / "old.db"
    shutil.copy(seed_db, p)
    w = World(p)
    w.set("begun", True)
    me = w.me
    assert "age" not in me and "look" not in me
    s = view.state(w)
    assert s["me"]["look"] is None
    for n in w.all("SELECT * FROM npcs"):
        assert looks.leaning(w, n) is None and looks.inner(w, n) == [] and not any("To look at" in x for x in looks.seen(w, n))
    w.con.close()


def test_an_advance_goes_nowhere_until_she_has_an_age(world, play):
    n = bring(world, adults(world)[0])[0]
    turn = world.turn
    ok, out = play(f"gesture to={n['id']} advance=ask")
    assert not ok and world.turn == turn and any("18" in k.get("text", "") for _, k in out)


# ------------------------------------------------------------ the age rule
def test_nobody_under_eighteen_ever_has_a_leaning(world):
    looks.put(world, 26, LOOK)
    world.x("UPDATE npcs SET age=17 WHERE id=?", adults(world)[0]["id"])
    world.x("UPDATE npcs SET age=NULL WHERE id=?", adults(world)[0]["id"]) if not world.val("SELECT \"notnull\" FROM pragma_table_info('npcs') WHERE name='age'") else None
    assert len(young(world)) >= 3
    for n in young(world):
        for life in range(12):  # whoever the player is
            world.set("lives", [{}] * life)
            assert looks.leaning(world, n) is None
        world.set("lives", [])
        looks.stir(world, n, 1)
        assert looks.drawn(world, n["id"]) == 0 and not looks.willing(world, n) and looks.inner(world, n) == []


@pytest.mark.parametrize("how", ["hint", "bare", "ask"])
def test_an_advance_on_anybody_under_eighteen_takes_the_whole_turn_back(world, llm, play, how):
    looks.put(world, 26, LOOK)
    kid, grown = bring(world, young(world)[0], adults(world)[0])
    before = world.con.execute("SELECT COUNT(*) FROM lines").fetchone()[0], world.turn, world.minute
    for ref in (kid["id"], kid["name"], kid["name"].split()[0], f"n{world.val('SELECT rowid FROM npcs WHERE id=?', kid['id'])}"):
        for part in (f"to={ref}", ref):
            if " " in part:
                continue
            ok, _ = play(f"gesture {part} advance={how}")
            assert not ok
    assert not play(f"gesture advance={how}")[0]  # at nobody in particular, with a child there
    assert before == (world.con.execute("SELECT COUNT(*) FROM lines").fetchone()[0], world.turn, world.minute)
    assert not any(k in ("Reaction", "speak") for k, _ in llm.prompts)


def test_a_child_in_the_room_neither_sees_nor_answers(world, llm, play):
    looks.put(world, 26, LOOK)
    kid, n = bring(world, young(world)[0], of(world, "interested"))
    assert not play(f"gesture to={n['id']} advance=ask")[0]
    llm.prompts.clear()
    assert play(f"gesture to={n['id']} advance=hint")[0]
    assert said_to(llm, n["name"]) and not said_to(llm, kid["name"])
    assert not world.val("SELECT COUNT(*) FROM witness w JOIN lines l ON l.id=w.line_id WHERE w.npc_id=? AND l.turn=?", kid["id"], world.turn)
    assert not world.grown_only


def test_a_villager_under_eighteen_cannot_agree_even_if_the_model_says_so(world, llm, play):
    looks.put(world, 26, LOOK)
    kid = bring(world, young(world)[0])[0]
    llm.reactions[kid["name"].split()[0].lower()] = dict(deed="go_with", drew=1)
    assert play("say Good day.")[0]
    world.set("asked", dict(npc=kid["id"], turn=world.turn))
    assert play("say Good day.")[0]
    assert not world.get("affairs") and not world.get("drawn")


def test_talk_of_it_never_reaches_a_child(world):
    looks.put(world, 26, LOOK)
    n, kid = adults(world)[0], next(k for k in young(world) if k["is_local"])
    f = social.add_fact(world, "seen", 0, [n["id"]])
    plain = social.add_fact(world, "plain", 0, [n["id"]])
    world.set("grown_facts", [f])
    world.x("UPDATE npcs SET place='edge', talk=10, doing='about' WHERE id IN (?,?)", n["id"], kid["id"])
    social.shift(world, n["id"], kid["id"], 5)
    m = world.minute
    for h in range(200):
        world.set("minute", m + 60 * h)
        social.gossip_hour(world)
    knows = lambda x: world.val("SELECT 1 FROM fact_holders WHERE fact_id=? AND npc_id=?", x, kid["id"])
    assert knows(plain) and not knows(f)


def test_somebody_told_of_may_be_young_and_then_the_rule_holds_for_them_too(world):
    looks.put(world, 26, LOOK)
    world.x("UPDATE places SET known=1")
    spot = people.places(world)[0]
    people.told_of(world, adults(world)[0], Someone(name="Tam Reed", pronouns="he/him", age=15, trade="a drover's boy", about="You mind the beasts.", place=spot["name"], days=0, purse=5, can_teach=""))
    n = world.one("SELECT * FROM npcs WHERE name='Tam Reed'")
    assert n and looks.leaning(world, n) is None


# ------------------------------------------------------------ grown people
def test_leanings_differ_and_stay_and_are_seen_by_nobody_else(world, llm, play):
    looks.put(world, 26, LOOK)
    kinds = {n["id"]: looks.leaning(world, n) for n in adults(world)}
    assert len(set(kinds.values())) >= 3 and kinds == {n["id"]: looks.leaning(world, n) for n in adults(world)}
    a, b = bring(world, of(world, "interested"), of(world, "not"))
    assert play("say Morning.")[0]
    assert "could lean towards" in said_to(llm, a["name"]) and "could lean towards" not in said_to(llm, b["name"])
    for kind, text in llm.prompts:
        if "[YOU ARE " not in text:
            assert "could lean" not in text and "PRIVATE, and nobody knows it" not in text
    assert "lean" not in str(view.state(world)["present"])


def test_being_drawn_takes_days_and_looks_alone_do_nothing(world):
    looks.put(world, 26, LOOK)
    n, cold = of(world, "interested"), of(world, "not")
    for _ in range(9):
        looks.stir(world, n, 1)
        looks.stir(world, cold, 1)
    assert looks.drawn(world, n["id"]) == 1 and looks.drawn(world, cold["id"]) == 0 and not looks.willing(world, n)
    world.set("minute", world.minute + 1440)
    looks.stir(world, n, 1)
    assert looks.willing(world, n)
    looks.stir(world, n, -1)
    assert not looks.willing(world, n)


def _alone(world, n):
    world.x("UPDATE npcs SET sched='0 edge about', rest_sched='0 edge about', variants='[]'")
    return bring(world, n)[0]


def test_yes_needs_asking_being_drawn_and_a_shut_door(world, llm, play):
    looks.put(world, 26, LOOK)
    n = _alone(world, of(world, "interested"))
    llm.reactions[n["name"].split()[0].lower()] = dict(deed="go_with")
    assert play("say Good evening.")[0] and not world.get("affairs")  # nobody asked
    assert play(f"gesture to={n['id']} advance=ask")[0] and not world.get("affairs")  # not drawn enough
    world.set("drawn", {n["id"]: 3})
    start = world.minute
    ok, out = play(f"gesture to={n['id']} advance=ask")
    assert ok and len(world.get("affairs")) == 1 and world.minute - start >= 75
    assert any("door is shut" in k.get("text", "") for e, k in out if e == "deed")
    assert "Not a word about the thing itself" in said_to(llm, n["name"])


def test_not_where_anybody_else_is(world, llm, play):
    looks.put(world, 26, LOOK)
    n = of(world, "interested")
    other = next(x for x in adults(world) if x["id"] != n["id"])
    _alone(world, n)
    bring(world, n, other)
    world.set("drawn", {n["id"]: 5})
    llm.reactions[n["name"].split()[0].lower()] = dict(deed="go_with")
    assert play(f"gesture to={n['id']} advance=ask")[0] and not world.get("affairs")


def test_a_wife_or_husband_who_finds_out_will_not_sell_to_her(world, monkeypatch):
    looks.put(world, 26, LOOK)
    a, b = adults(world)[:2]
    pair = {a["id"]: b["id"], b["id"]: a["id"]}
    monkeypatch.setattr(looks, "partner", lambda w, n: (n["id"] in pair, pair.get(n["id"])))
    f = social.add_fact(world, "x", 1, [a["id"]])
    world.set("affairs", [dict(npc=a["id"], minute=world.minute, facts=[f])])
    trust = lambda: world.val("SELECT trust FROM relations WHERE a=? AND b='player'", b["id"]) or 0
    before = trust()
    looks.reckon(world)
    assert not looks.wronged(world, b["id"]) and trust() == before
    world.x("INSERT INTO fact_holders VALUES(?,?,NULL,?)", f, b["id"], world.minute)
    looks.reckon(world)
    looks.reckon(world)
    assert looks.wronged(world, b["id"]) and trust() == max(-5, before - 3)


def test_the_round_table_is_told_to_leave_it_out():
    from game import table
    assert "No sexual content, no flirting and no romance" in table.WORLD
    assert table.BANNED.search("a brothel by the gate") and not table.BANNED.search("a lustre on the glaze")


def test_the_page_can_describe_her_once(world, llm):
    from fastapi.testclient import TestClient
    from game.server import create_app

    def until(ws, *kinds):
        while (m := ws.receive_json())["type"] not in kinds:
            pass
        return m
    with TestClient(create_app(world, llm, saves=False)) as c, c.websocket_connect("/ws", headers={"origin": "http://localhost"}) as ws:
        assert ws.receive_json()["state"]["me"]["look"] is None
        ws.send_json(dict(type="look", age="16", text=LOOK))
        assert "18" in until(ws, "look_no", "notice")["text"] and until(ws, "state")["state"]["me"]["look"] is None
        ws.send_json(dict(type="look", age="26", text=LOOK))
        assert until(ws, "look_no", "notice")["type"] == "notice" and until(ws, "state")["state"]["me"]["look"]["age"] == 26


def test_a_bold_sight_wins_some_over_and_costs_with_others(world, play):
    looks.put(world, 26, LOOK)
    folk = [n for n in adults(world) if not looks.partner(world, n)[0]]
    for life in range(40):  # some life in which there is one of each
        world.set("lives", [{}] * life)
        led = next((n for n in folk if looks.leaning(world, n) == "interested" and looks.easy(world, n)), None)
        not_led = next((n for n in folk if looks.leaning(world, n) == "interested" and not looks.easy(world, n)), None)
        cold = next((n for n in folk if looks.leaning(world, n) in ("not", "uneasy")), None)
        if led and not_led and cold:
            break
    bring(world, led, not_led, cold)
    trust = lambda n: world.val("SELECT trust FROM relations WHERE a=? AND b='player'", n["id"]) or 0
    before = trust(cold)
    for n in (led, not_led, cold):
        assert play(f"gesture to={n['id']} advance=bare")[0]
    assert looks.willing(world, led) and not looks.willing(world, not_led) and not looks.willing(world, cold)
    assert trust(cold) < before
    assert len(world.get("grown_facts")) >= 3 and set(world.get("grown_facts")) <= {f["id"] for f in world.all("SELECT id FROM facts")}


def test_nobody_is_bared_to_with_a_child_in_the_room(world, llm, play):
    looks.put(world, 26, LOOK)
    kid, n = bring(world, young(world)[0], of(world, "interested"))
    turn = world.turn
    assert not play(f"gesture to={n['id']} advance=bare")[0] and not play(f"gesture to={kid['id']} advance=bare")[0]
    assert world.turn == turn and not world.get("bared") and not llm.reactions
    looks.bared(world, kid)  # not even if it were asked for directly
    assert not world.get("bared") and not looks.easy(world, kid)


# ------------------------------------------------------------ what villagers do of their own accord
def _first(n):
    return n["name"].split()[0].lower()


def test_a_villager_may_ask_and_only_her_own_yes_makes_anything_of_it(world, llm, play):
    looks.put(world, 26, LOOK)
    n = _alone(world, of(world, "interested"))
    world.set("drawn", {n["id"]: 4})
    llm.reactions[_first(n)] = dict(deed="ask_to_bed", deed_to="player")
    ok, out = play("say Good evening.")
    assert ok and looks.offered(world, n) and "asked the player to bed" in manifest.referee_view(world)
    llm.reactions[_first(n)] = dict(deed="go_with")
    assert play("say Not tonight.")[0] and not world.get("affairs")
    world.set("offered", dict(npc=n["id"], turn=world.turn))
    assert play(f"gesture to={n['id']} advance=ask")[0] and len(world.get("affairs")) == 1


def test_hardly_anybody_comes_forward_and_never_twice_in_a_row(world, llm, play):
    looks.put(world, 26, LOOK)
    n = _alone(world, next(x for x in adults(world) if not looks.bold(world, x)))
    for deed in ("show_self", "ask_to_bed"):
        llm.reactions[_first(n)] = dict(deed=deed, deed_to="player")
        assert play("say Good evening.")[0]
    assert not world.get("offered") and not world.get("forward")


def test_a_bold_villager_may_try_it_on_another(world, llm, play, monkeypatch):
    looks.put(world, 26, LOOK)
    monkeypatch.setattr(looks, "kin", lambda w, a, b: False)
    a, b = bring(world, *adults(world)[:2])
    monkeypatch.setattr(looks, "bold", lambda w, n: n["id"] == a["id"])
    llm.reactions[_first(a)] = dict(deed="show_self", deed_to=b["name"].split()[0])
    llm.reactions[_first(b)] = dict(stance="stay_quiet", urge=0)
    ok, out = play("say Morning.")
    assert ok and any("clothes open to" in k.get("text", "") for e, k in out if e == "deed")
    assert a["id"] in world.get("forward") and not looks.forward(world, world.npc(a["id"]))


def test_no_villager_comes_forward_where_a_child_is_or_to_a_child_or_if_young(world, llm, play, monkeypatch):
    looks.put(world, 26, LOOK)
    monkeypatch.setattr(looks, "bold", lambda w, n: looks.grown(n))
    kid, n = bring(world, young(world)[0], adults(world)[0])
    for to in ("player", kid["name"].split()[0]):
        for deed in ("show_self", "ask_to_bed"):
            for who in (kid, n):
                llm.reactions[_first(who)] = dict(deed=deed, deed_to=to)
            ok, out = play("say Morning.")
            assert ok and not any("clothes open" in k.get("text", "") or "real question" in k.get("text", "") for e, k in out if e == "deed")
    assert not world.get("forward") and not world.get("offered")
    world.x("UPDATE npcs SET place='edge' WHERE id=?", kid["id"])
    assert looks.forward(world, n) and looks.come_forward(world, n, "show_self", kid)[0] == "" and looks.forward(world, kid) == set()


def test_what_grows_between_villagers_is_only_between_grown_people_who_are_not_kin(world):
    looks.put(world, 26, LOOK)
    for i in range(400):
        world.set("minute", world.minute + 1440)
        looks.couples(world)
    met = {tuple(k.split("+")) for k in world.get("warm", {})}
    assert met
    for a, b in met:
        assert looks.grown(world.npc(a)) and looks.grown(world.npc(b)) and not looks.kin(world, a, b)
    assert all(p["fact"] in world.get("grown_facts") for p in world.get("pairs", []))


def _town(world):
    """A made-up town far from Hollin, with a street, a room, and three people in it. One is sixteen."""
    base = world.one("SELECT * FROM places WHERE id='yard'")
    for pid, x, indoor in (("ta", 7000.0, 0), ("tb", 7000.2, 1)):
        p = {**base, "id": pid, "name": f"Test {pid}", "kind": "town", "x": x, "y": 7000.0, "indoor": indoor, "description": "Made up.", "details": "[]"}
        world.x(f"INSERT INTO places({','.join(p)}) VALUES({','.join('?' * len(p))})", *p.values())
    for i, name, age in (("k9_1", "Ysolt Brannock", 34), ("k9_2", "Tam Orrel", 36), ("k9_3", "Quill Marsh", 16)):
        n = {**world.npc("odrun"), "id": i, "name": name, "age": age, "home": "tb", "place": "ta", "doing": "standing about", "is_local": 0, "roles": "[]", "variants": "[]", "held_until": world.minute + 900,
             "persona": "You live here.", "private": "[]", "sched": "0 ta up and about", "rest_sched": "0 ta up and about"}
        world.x(f"INSERT INTO npcs({','.join(n)}) VALUES({','.join('?' * len(n))})", *n.values())
    world.set("origin", "ta"); world.set("neighbours", ["k9_1", "k9_2", "k9_3"]); world.set("place", "ta")


def test_it_holds_in_other_towns_and_never_in_the_open_street(world, llm, play, monkeypatch):
    looks.put(world, 26, LOOK)
    _town(world)
    assert looks.leaning(world, world.npc("k9_3")) is None and looks.leaning(world, world.npc("k9_1")) in looks.KINDS
    world.x("UPDATE npcs SET place='edge', sched='0 edge up and about', rest_sched='0 edge up and about' WHERE id IN ('k9_2','k9_3')")
    monkeypatch.setattr(looks, "willing", lambda w, n: True)
    llm.reactions["ysolt"] = dict(deed="go_with")
    assert play("gesture to=k9_1 advance=ask")[0] and not world.get("affairs")
    seen = set()
    for d in range(40):
        world.set("minute", world.minute + 1440)
        looks.couples(world)
    seen = {k for k in world.get("warm", {}) if "k9_3" in k}
    assert not seen


def test_what_is_barred_takes_the_whole_turn_back(world, llm, play, monkeypatch):
    looks.put(world, 26, LOOK)
    ask, turn, lines = llm.ask, world.turn, world.val("SELECT COUNT(*) FROM lines")

    async def barred(schema, *a, **k):
        r = await ask(schema, *a, **k)
        return r.model_copy(update=dict(barred=True)) if schema.__name__ == "Ruling" else r
    monkeypatch.setattr(llm, "ask", barred)
    ok, out = play("say Good morning.")
    assert not ok and "does not happen here" in str(out) and world.turn == turn and world.val("SELECT COUNT(*) FROM lines") == lines


def test_clothes_are_seen_before_anybody_is_described(world):
    n = bring(world, adults(world)[0])[0]
    assert any("today" in x for x in looks.seen(world, n)) and not any("To look at" in x for x in looks.seen(world, n))
    assert view.state(world)["me"]["today"] and view.state(world)["me"]["look"] is None


def test_the_rule_is_in_front_of_everybody_who_writes(world):
    for n in world.all("SELECT * FROM npcs"):
        assert "nothing sexual is ever described" in str(prompts.npc_messages(world, n, "Say something."))
    assert "stop at the shut door" in str(prompts.narrator_messages(world, ["You wait."], [], "wait")) and "marked under 18" in str(prompts.referee_messages(world, "wait"))
