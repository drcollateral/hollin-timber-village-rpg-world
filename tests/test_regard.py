"""How people come to feel about the player and one another, and favours that are settled by what really counts. Everybody here is made up."""
import pytest

from conftest import act
from game import actions, prompts, regard, rules, sim, social, view
from game.db import World

A, B, C = "k9_1", "k9_2", "k9_3"


def do(w, verb, target="", **kw):
    c = actions.Ctx(w)
    actions.perform(w, act(verb, target, **kw), c)
    return c, " ".join(c.facts)


@pytest.fixture
def town(world):
    """Two houses in a made-up town the player grew up in, and three neighbours with plain natures."""
    base = world.one("SELECT * FROM places WHERE id='yard'")
    for pid, x, indoor in (("ta", 7000.0, 0), ("tb", 7000.2, 1), ("tc", 7000.3, 1)):
        p = {**base, "id": pid, "name": f"Test {pid}", "kind": "town", "x": x, "y": 7000.0, "visited": 1, "known": 1, "indoor": indoor, "description": "Made up.", "details": "[]"}
        world.x(f"INSERT INTO places({','.join(p)}) VALUES({','.join('?' * len(p))})", *p.values())
    for b in ("tb", "tc"):
        world.x("INSERT INTO links(a,b,minutes,kind,known,hidden_dc,label_ab,label_ba) VALUES('ta',?,1,'lane',1,0,'a lane','a lane')", b)
    for i, name, home in ((A, "Ysolt Brannock", "tb"), (B, "Tam Orrel", "tc"), (C, "Quill Marsh", "tc")):
        n = {**world.npc("odrun"), "id": i, "name": name, "home": home, "place": "ta", "doing": "sweeping", "is_local": 0, "known_name": 1, "knows_player": 1, "roles": "[]", "variants": "[]", "held_until": 0,
             "persona": "You live here.", "voice": "Plain.", "private": "[]", "sched": f"6 {home} up; 8 ta sweeping; 18 {home} at home; 22 {home} asleep", "rest_sched": ""}
        world.x(f"INSERT INTO npcs({','.join(n)}) VALUES({','.join('?' * len(n))})", *n.values())
    world.set("origin", "ta"); world.set("neighbours", [A, B, C]); world.set("place", "ta"); world.set("minute", 3 * 1440 + 600)
    for a in (A, B, C):
        for b in (A, B, C, "player"):
            if a != b:
                world.x("INSERT INTO relations VALUES(?,?,0,0,'')", a, b)
    return world


def like(w, a, t, b="player"):
    w.x("UPDATE relations SET trust=? WHERE a=? AND b=?", t, a, b)


def pick(w, owner=A, home="tb"):
    i = actions.make_item(w, "bone pick", "tool", [], "npc", owner, "pack", owner=owner)
    return i


def asked(w, said="none", **kw):
    do(w, "ask_favour", kw.pop("target", "bone pick"), to=A, detail="leave a bone pick outside the door", **kw)
    regard.answered(w, {A: type("R", (), dict(favour=said))()})


# ------------------------------------------------------------ feelings
def test_people_of_one_town_start_with_a_modest_and_varied_feeling(town):
    town.x("DELETE FROM relations")
    first = [regard.at_first(town, a, b) for a in (A, B, C) for b in (A, B, C, "player") if a != b]
    assert len(set(first)) > 4 and all(-2.5 <= x <= 2.5 for x in first)
    assert first == [regard.at_first(town, a, b) for a in (A, B, C) for b in (A, B, C, "player") if a != b]
    base = town.npc(A)
    spread = []
    for k in range(60):
        n = {**base, "id": f"k8_{k}", "name": f"Test {k}"}
        town.x(f"INSERT INTO npcs({','.join(n)}) VALUES({','.join('?' * len(n))})", *n.values())
        town.set("neighbours", town.get("neighbours") + [n["id"]])
        spread.append(social.feeling(town, n["id"], "player"))
    assert any(x < 0 for x in spread) and any(x > 1 for x in spread) and 0 < sum(spread) / 60 < .8


def test_somebody_who_never_met_the_player_feels_nothing_and_hollin_keeps_its_own_web(town, world):
    town.x("DELETE FROM relations WHERE a=?", A)
    town.set("neighbours", [B, C])
    assert social.feeling(town, A, "player") == 0
    assert regard.at_first(town, "odrun", "player") == 0


def test_kindness_adds_a_little_less_each_time_and_talk_counts_once_a_day(town):
    for _ in range(5):
        regard.grow(town, A, "talk")
    assert social.feeling(town, A, "player") == .1
    town.set("minute", town.minute + 1440)
    regard.grow(town, A, "talk")
    assert .19 < social.feeling(town, A, "player") < .2


def test_a_gift_is_felt_and_owed_and_things_handed_back_are_no_gift(town):
    i = actions.make_item(town, "wooden bowl", "made", [], "player", "player", "right hand", owner="player")
    do(town, "give", f"i{i}", to=A)
    assert social.feeling(town, A, "player") == .3 and town.get("owed") == {A: -1}
    i = actions.make_item(town, "old bowl", "made", [], "player", "player", "right hand", owner=B)
    do(town, "give", f"i{i}", to=B)
    assert social.feeling(town, B, "player") == 0


def test_talk_in_a_real_turn_counts_and_a_question_let_go_by_is_felt(town, play, llm):
    play(f"say @{A} good morning")
    assert social.feeling(town, A, "player") > 0
    t = social.feeling(town, A, "player")
    town.set("awaiting", {A: town.turn})
    play("wait minutes=5")
    assert social.feeling(town, A, "player") < t and not town.get("awaiting")


def test_the_player_can_tell_how_somebody_seems_in_words_and_never_in_numbers(town):
    said = []
    for t in (-4, -1, 0, 1, 2, 3.5, 5):
        like(town, A, t)
        said.append(regard.seems(town, town.npc(A)))
    assert len(set(said)) == 7 and not any(ch.isdigit() for s in said for ch in s)
    assert said[-1] in str(view.journal(town))
    assert said[-1].rstrip(".") in do(town, "look", A)[1]
    town.set("neighbours", [B])
    assert regard.seems(town, town.npc(A)) == ""  # never met


# ------------------------------------------------------------ favours
def test_a_favour_left_unanswered_is_settled_later_and_the_thing_is_really_there(town):
    i = pick(town)
    like(town, A, 5)
    asked(town, difficulty="easy")
    f = town.get("favours")[0]
    assert f["item"] == i and f["due"] > town.minute and 390 <= rules.tod(f["due"]) <= 1230
    town.set("place", "tb"); town.set("minute", f["due"])
    town.set("place", "ta")
    regard.hour(town)
    it = town.one("SELECT * FROM items WHERE id=?", i)
    assert (it["holder_type"], it["holder_id"], it["owner"]) == ("place", "ta", A)
    c = actions.Ctx(town)
    regard.tell(town, c)
    assert "left for you" in " ".join(c.facts) and "trusts you (+5)" in c.rolls[0] and "hardly any trouble" in c.rolls[0]
    assert not town.get("outcomes") and town.get("owed") == {A: 1}
    assert town.val("SELECT COUNT(*) FROM memories WHERE npc_id=? AND text LIKE '%favour%you did it%'", A) == 1
    c, said = do(town, "take", f"i{i}")
    assert "You have the bone pick" in said and not town.get("missing")  # lent, not stolen


def test_what_counts_is_trust_debt_gain_nature_trouble_and_a_lender(town):
    pick(town, owner=B)
    like(town, A, 2); like(town, A, -2, B); like(town, B, -2, A)
    town.set("owed", {A: -1})
    town.x("UPDATE npcs SET persona='You are kind and generous.' WHERE id=?", A)
    asked(town, copper=12)
    got = {t: x for x, t in regard._weighed(town, town.get("favours")[0])}
    assert got["likes you"] == 2 and got["owes you a good turn"] == 2 and got["stands to get 12 copper for it"] == 2 and got["is the sort to do a good turn"] == 2
    assert next(x for t, x in got.items() if "borrow it of Tam Orrel" in t and "do not get on" in t) == -4


def test_somebody_who_cannot_stand_the_player_hardly_ever_does_it(town):
    done = {}
    for t in (-4, 4):
        like(town, A, t)
        done[t] = 0
        for _ in range(40):
            asked(town, target="")
            town.set("favours", [{**town.get("favours")[0], "due": town.minute}])
            town.set("owed", {})
            regard.hour(town)
            done[t] += town.get("outcomes")[-1]["ok"]
    assert done[-4] <= 5 and done[4] >= 30


def test_no_is_no_and_a_word_given_weighs(town):
    asked(town, said="no")
    assert not town.get("favours") and "you would not" in town.val("SELECT text FROM memories WHERE npc_id=? ORDER BY id DESC", A)
    asked(town, said="yes")
    assert (6, "gave you their word") in regard._weighed(town, town.get("favours")[0])


def test_what_does_not_exist_cannot_be_left_however_well_they_like_the_player(town):
    like(town, A, 5)
    asked(town, said="yes", difficulty="easy", target="silver trumpet")
    town.set("minute", town.get("favours")[0]["due"])
    regard.hour(town)
    c = actions.Ctx(town)
    regard.tell(town, c)
    assert "is not here" in " ".join(c.facts) or "none to be had" in " ".join(c.facts)
    assert town.val("SELECT COUNT(*) FROM items WHERE name='silver trumpet'") == 0


def test_food_is_given_and_nobody_waits_for_it_back(town):
    i = actions.make_item(town, "barley loaf", "food", ["food"], "npc", A, "pack", owner=A)
    like(town, A, 5)
    asked(town, said="yes", difficulty="easy", target="loaf")
    town.set("minute", town.get("favours")[0]["due"])
    regard.hour(town)
    it = town.one("SELECT * FROM items WHERE id=?", i)
    assert (it["holder_id"], it["owner"]) == ("ta", "player") and not town.get("borrowed")


def test_a_shop_can_lend_from_what_it_sells(town):
    town.x("INSERT INTO prices(id,name,kind,copper,place,seller,stock,tags,known,material) VALUES('k9g1','hoof pick','tool',8,'ta',?,2,'[]',1,'bone')", B)
    like(town, A, 5)
    asked(town, said="yes", difficulty="easy", target="hoof pick")
    town.set("minute", town.get("favours")[0]["due"])
    regard.hour(town)
    it = town.one("SELECT * FROM items WHERE name='hoof pick'")
    assert (it["holder_id"], it["owner"], it["material"]) == ("ta", B, "bone") and town.val("SELECT stock FROM prices WHERE id='k9g1'") == 1


def _lent(town):
    i = pick(town, owner=B)
    like(town, A, 5); like(town, A, 5, B); like(town, B, 5, A)
    asked(town, said="yes", difficulty="easy")
    town.set("minute", town.get("favours")[0]["due"])
    regard.hour(town)
    do(town, "take", f"i{i}")
    like(town, A, 1); like(town, B, 1)
    return i


def test_a_borrowed_thing_brought_back_in_time_pleases_both(town):
    i = _lent(town)
    for n in (A, B):
        town.x("UPDATE npcs SET place='ta', doing='sweeping' WHERE id=?", n)
    do(town, "give", f"i{i}", to=A)
    town.set("minute", town.minute + 90)
    regard.hour(town)
    it = town.one("SELECT * FROM items WHERE id=?", i)
    assert (it["holder_id"], it["owner"]) == (B, B) and not town.get("borrowed")
    assert social.feeling(town, A, "player") > 1 and social.feeling(town, B, "player") > 1


def test_a_borrowed_thing_kept_too_long_costs_once(town):
    _lent(town)
    town.set("minute", town.minute + 4 * 1440)
    regard.hour(town); regard.hour(town)
    assert social.feeling(town, A, "player") == .5 and social.feeling(town, B, "player") == .5


def test_coin_promised_is_remembered_kept_or_broken(town):
    town.set("player", {**town.me, "coin": 50})
    like(town, A, 1)
    town.set("promised", {A: dict(copper=10, by=town.minute + 100, what="leave a pick")})
    do(town, "pay", to=A, copper=10)
    assert not town.get("promised") and social.feeling(town, A, "player") > 1
    like(town, A, 1)
    town.set("promised", {A: dict(copper=10, by=town.minute, what="leave a pick")})
    regard.hour(town)
    assert social.feeling(town, A, "player") == 0 and not town.get("promised")


def test_a_favour_goes_through_real_turns_and_the_page_says_nothing_beforehand(town, play, llm):
    pick(town)
    like(town, A, 5)
    llm.reactions["ysolt"] = dict(favour="none")
    ok, out = play(f"say @{A} would you leave me a pick?; ask_favour pick to={A} detail=leave_a_pick_here difficulty=easy")
    assert ok and any("They have just asked a favour of you" in t for k, t in llm.prompts if k == "Reaction")
    assert town.get("favours")[0]["due"] and "likes you" not in str(out)
    play("wait minutes=400")
    assert not town.get("favours")


def test_a_favour_done_in_front_of_the_player_is_seen_and_one_done_in_the_night_is_not(town):
    for seen in (sim.Seen(), None):
        pick(town)
        like(town, A, 5)
        asked(town, said="yes", difficulty="easy", target="pick")
        town.x("UPDATE npcs SET place='tb' WHERE id=?", A)
        town.set("favours", [{**town.get("favours")[0], "due": town.minute}])
        regard.hour(town, seen)
        assert town.npc(A)["place"] == ("ta" if seen else "tb")
        assert not seen or "comes with the bone pick" in seen.lines[0]


def test_what_was_between_them_ends_with_a_life(town):
    from game import lives
    import inspect
    src = inspect.getsource(lives)
    for k in ("warmed", "owed", "favours", "outcomes", "did", "borrowed", "promised", "awaiting"):
        assert f"{k}=" in src


def test_ties_the_round_table_writes_are_not_all_alike(town):
    plain = [regard.tie(town, f"a{i}", "b", "works the next stall") for i in range(80)]
    warm = [regard.tie(town, f"a{i}", "b", "my sister, and a help to me") for i in range(80)]
    cold = [regard.tie(town, f"a{i}", "b", "cheated me over a goat") for i in range(80)]
    assert len(set(plain)) > 15 and sum(cold) < 0 < sum(plain) < sum(warm)


# ------------------------------------------------------------ old saves
def test_an_old_save_is_warmed_once(town, tmp_path):
    p = tmp_path / "world.db"
    town.x("DELETE FROM relations WHERE b='player' AND a<>?", A)
    like(town, A, .5)
    for t in range(1, 4):
        town.x("INSERT INTO lines(turn,minute,place,speaker,text,kind,visible) VALUES(?,?,'ta','','hello','speech',1)", t, 10)
        i = town.val("SELECT MAX(id) FROM lines")
        town.x("INSERT INTO witness VALUES(?,?,NULL)", i, B)
        town.x("INSERT INTO lines(turn,minute,place,speaker,text,kind,visible) VALUES(?,?,'ta','Tam Orrel','hm','voice',0)", t, 10)
    town.set("life_from", 0)
    town.x("DELETE FROM meta WHERE key='regard'")
    was = regard.at_first(town, B, "player")
    town.con.commit() if town.con.in_transaction else None
    w = World(p)
    assert social.feeling(w, B, "player") == pytest.approx(was + .24) and not regard.old(w)
    before = w.all("SELECT * FROM relations ORDER BY a,b")
    w.con.close()
    w = World(p)
    assert before == w.all("SELECT * FROM relations ORDER BY a,b")
    w.con.close()
