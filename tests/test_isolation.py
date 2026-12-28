"""The two promises that matter most: the player sees no spoilers, and no villager knows what they should not."""
import json
import re

from game import prompts, sim, view


def shingles(text, n=7):
    t = re.findall(r"[a-z0-9']+", text.lower())
    return {" ".join(t[i:i + n]) for i in range(len(t) - n + 1)}


def hidden_text(w):
    out = {}
    for e in w.all("SELECT entry_id, objective_truth, specialist_knowledge FROM lore"):
        out[e["entry_id"]] = e["objective_truth"] + "\n" + e["specialist_knowledge"]
    for e in w.all("SELECT entry_id, hollin_common_knowledge AS t FROM lore WHERE discovered_by_player=0"):
        out["undiscovered " + e["entry_id"]] = e["t"]
    for i, s in enumerate(w.all("SELECT text FROM secrets")):
        out[f"secret{i}"] = s["text"]
    for n in w.all("SELECT * FROM npcs"):
        out["npc " + n["id"]] = "\n".join([n["persona"], n["wants"], n["voice"], n["bounds"], *json.loads(n["private"])])
    for i, m in enumerate(w.all("SELECT text FROM memories")):
        out[f"memory{i}"] = m["text"]
    for p in w.all("SELECT id, name, description, details, known FROM places"):
        for k, d in enumerate(json.loads(p["details"])):
            out[f"detail {p['id']}{k}"] = d["text"]
        if not p["known"]:
            out["place " + p["id"]] = p["name"] + "\n" + p["description"]
    return out


def assert_clean(w, payload, hidden, allowed=""):
    public = w.val("SELECT group_concat(hollin_common_knowledge, ' | ') FROM lore WHERE discovered_by_player=1") or ""
    seen = shingles(payload) - shingles(allowed) - shingles(public)
    leaks = [k for k, t in hidden.items() if shingles(t) & seen]
    if leaks:
        raise AssertionError(f"{len(leaks)} hidden texts leaked: {leaks[:5]}")


def test_the_leak_detector_works(world):
    """Plant one real hidden sentence and make sure the check above would catch it."""
    import pytest
    planted = view.state(world) | {"oops": world.val("SELECT objective_truth FROM lore WHERE entry_id='G5'")}
    with pytest.raises(AssertionError):
        assert_clean(world, json.dumps(planted, ensure_ascii=False), hidden_text(world))


def test_day_one_payload_has_no_spoilers(world):
    hidden = hidden_text(world)
    payload = json.dumps([view.state(world), view.log(world)], ensure_ascii=False)
    assert_clean(world, payload, hidden)
    assert_clean(world, view.almanac(world), {k: v for k, v in hidden.items() if not k.startswith("undiscovered")})
    for p in world.all("SELECT id,name FROM places WHERE known=0"):
        assert p["name"].lower() not in payload.lower(), "an undiscovered place is named"
    for n in world.all("SELECT name FROM npcs WHERE known_name=0"):
        assert n["name"].lower() not in payload.lower(), "a stranger is named"


def test_everything_sent_over_two_days_is_clean(world, play):
    """Live a while, and check every single event the browser would get."""
    hidden, sent = hidden_text(world), []
    for t in ["go shop", "say @odrun Morning.", "work shop minutes=240", "go yard; look", "go alehouse; buy p:ale", "say Any news?", "wait minutes=60",
              "go loft; sleep", "go sawpit; look; say Cold today.", "go store; search", "go pegs; say @peg How do you do.", "go burners; look", "wait minutes=300", "go loft; sleep"]:
        ok, ev = play(t)
        assert ok, t
        sent += ev
    # what the player legitimately found by looking is allowed; it was given to them as a fact
    found = "\n".join(json.loads(world.place(k.split(":")[0]) and json.dumps(world.place(k.split(":")[0])["details"]))[int(k.split(":")[1])]["text"] for k in world.get("details_seen", []))
    payload = json.dumps([sent, view.state(world), view.log(world)], ensure_ascii=False)
    assert "PRIVATE-THOUGHT" not in payload
    disc = {f"undiscovered {e['entry_id']}" for e in world.all("SELECT entry_id FROM lore WHERE discovered_by_player=1")}
    assert_clean(world, payload, {k: v for k, v in hidden.items() if k not in disc}, found)


def test_no_prompt_ever_contains_objective_truth(world, play, llm):
    for t in ["go shop; say @odrun What do you know of the grey?", "go alehouse; say Tell me about the reeve.", "go loft; sleep"]:
        play(t)
    truths = {e["entry_id"]: e["objective_truth"] for e in world.all("SELECT entry_id, objective_truth, hollin_common_knowledge, specialist_knowledge FROM lore")}
    known = "\n".join(e["t"] for e in world.all("SELECT hollin_common_knowledge||' '||specialist_knowledge AS t FROM lore"))
    known += "\n".join(s["text"] for s in world.all("SELECT text FROM secrets")) + "\n".join(n["private"] + n["persona"] for n in world.all("SELECT private,persona FROM npcs"))
    for kind, text in llm.prompts:
        assert_clean(world, text, truths, known)


def test_each_villager_gets_only_their_own_mind(world):
    """Build every villager's prompt and look in it for anybody else's secrets, thoughts, memories or trade knowledge."""
    npcs = world.all("SELECT * FROM npcs")
    minds = {n["id"]: "\n".join([n["persona"], n["wants"], *json.loads(n["private"]), *[s["text"] for s in world.all("SELECT text FROM secrets WHERE npc_id=?", n["id"])],
                                 *[m["text"] for m in world.all("SELECT text FROM memories WHERE npc_id=?", n["id"])]]) for n in npcs}
    world.set("turn", 1)
    for n in npcs:
        world.set("place", n["place"])
        system, msgs = prompts.npc_messages(world, n, prompts.react_ask(world, n, []))
        text = "\n".join(b["text"] for b in system + msgs[0]["content"])
        assert_clean(world, text, {k: v for k, v in minds.items() if k != n["id"]}, minds[n["id"]])
        roles = set(json.loads(n["roles"]))
        closed = {e["entry_id"]: e["specialist_knowledge"] for e in world.all("SELECT * FROM lore") if not roles & set(json.loads(e["specialist_roles"]))}
        assert_clean(world, text, closed, minds[n["id"]] + world.val("SELECT group_concat(hollin_common_knowledge,' ') FROM lore"))
        if not n["is_local"]:
            assert "WHAT EVERYONE IN HOLLIN KNOWS" not in text
            assert world.me["name"] + " (the player)" not in text


def test_only_witnesses_remember(world, play, llm):
    play("go shop; say @odrun The password is marmalade.")
    play("go alehouse; say Good day.")
    for n in world.all("SELECT * FROM npcs WHERE is_local=1"):
        heard = world.val("SELECT COUNT(*) FROM lines l JOIN witness w ON w.line_id=l.id WHERE w.npc_id=? AND l.text LIKE '%marmalade%'", n["id"])
        text = "\n".join(c["text"] for c in prompts.transcript(world, n)[0])
        assert ("marmalade" in text) == bool(heard)
        assert bool(heard) == (n["id"] in ("odrun", "tam")), n["id"]


def test_whispers_are_not_overheard(world):
    from game import actions
    from conftest import act
    world.set("place", "shop"); world.set("turn", 1)
    c = actions.Ctx(world)
    actions.do_say(world, act("say", to="odrun", speech="Mind the marmalade.", quiet=True), c)
    get = lambda n: "\n".join(l["text"] for l in prompts.now_lines(world, world.npc(n)))
    assert "marmalade" in get("odrun")
    assert "marmalade" not in get("tam") and "under their breath" in get("tam")


def test_private_thoughts_stay_with_their_owner(world, play, llm):
    play("go shop; say @odrun Morning.")
    llm.prompts.clear()
    play("say @odrun Cold.")
    for kind, text in llm.prompts:
        who = re.search(r"\[YOU ARE (\w+)", text)
        for t in re.findall(r"PRIVATE-THOUGHT-(\w+)", text):
            assert who and t.lower() == who[1].lower()


def test_text_shared_by_all_villagers_holds_nobodys_secrets(world):
    """The first block goes to every villager and passes through a temporary file, so it must be the same public text for all of them."""
    firsts = {prompts.npc_messages(world, n, "x")[0][0]["text"] for n in world.all("SELECT * FROM npcs WHERE is_local=1")}
    assert firsts == {prompts.common_block(world)}
    for s in world.all("SELECT * FROM secrets"):
        assert not any(isinstance(v, str) and len(v) > 25 and v in prompts.common_block(world) for v in s.values()), s["id"]
    for e in world.all("SELECT entry_id, objective_truth FROM lore"):
        assert e["objective_truth"] not in prompts.common_block(world), e["entry_id"]
