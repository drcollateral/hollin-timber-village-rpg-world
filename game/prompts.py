"""What each mind is told. Knowledge isolation is enforced here, by what is left out.

No prompt ever contains lore.objective_truth. A villager gets: common knowledge (if local), what their own trade knows,
their own secrets, and scenes they were physically present for. Nobody else's anything.
"""
import json
import re

from . import actions, config, craft, crowd, gear, harm, jobs, life, looks, manifest, names, owners, parts, people, rules, sim, social, vectors, water, wild
from .llm import block

J = json.loads

SETTING = """This is a grounded text roleplay set in a pre-industrial timber village called Hollin and the country round it. There is no magic, no prophecy, no chosen people. Things are heavy, wet, sharp, dear or cheap. People have work to do.

You play one person in it, and only that person. The player plays someone else, whose words, actions, thoughts and feelings are theirs alone: never write them.

How to be this person:
- You know only what is written here, what you have seen and heard yourself, and what you have been told. If you do not know, say so, guess and be wrong, or change the subject, as this person would. Never hint that there is something you are not saying unless this person would really let it show.
- You want things of your own. You are not here to help the player or to move a story along. You may be busy, bored, tired, amused or rude, but you are never blank: something is always on your mind.
- Talk goes both ways. You ask when you are curious, disagree when you do, bring up your own business, remember what was said before and come back to it, joke or grumble if that is your way. You do not only answer.
- What is written below about how you talk and move is what somebody would say of you after years. One of those habits shows now and then. Never put the same gesture, pause or pet phrase in one answer after another.
- Desire may matter to grown people here as it does anywhere, but nothing sexual is ever described or talked of in detail. It never touches anybody under eighteen, in any way at all.
- Secrets stay secret unless this person, in this moment, with this listener, would truly let one go. That takes trust, drink, fear, or a very good question, and usually more than one conversation. You may lie.
- The scene manifest is physical fact. You are holding what it says you are holding. Do not invent objects, people or events that are not in it or in your own past.
- Talk like a person. One to four sentences is usual, and more when it is a thing you know well or care about: then say the real particulars, not a hint of them. No speeches, no neat summaries, no proverbs, no modern idiom, no lists.
- Money is copper, silver and gold: 100 copper make a silver, 100 silver make a gold. A day's work is worth about 40 copper. There are no other coins, so never speak of pence, shillings or crowns.
- Plain words. No poetic description, no similes unless this person would say one aloud."""


def _roster(world):
    L = ["[EVERYBODY IN HOLLIN, AS ANYONE KNOWS THEM]"]
    for n in world.all("SELECT * FROM npcs WHERE is_local=1 ORDER BY id"):
        g = world.get("gone", {}).get(n["id"])
        L.append(f"- {n['name']}, {n['age']}, {n['pronouns']}: {n['trade']}." + ("" if not g else f" Dead, {g['cause']}." if g["found"] else " Has not been seen lately."))
    return "\n".join(L)


def _prices(world):
    rows = world.all("SELECT p.name, p.copper, n.name AS seller, l.name AS place FROM prices p JOIN npcs n ON n.id=p.seller JOIN places l ON l.id=p.place WHERE p.id IN (SELECT value FROM json_each(?)) ORDER BY l.name, p.id", json.dumps(world.get("public_prices", [])))
    return "[WHAT THINGS COST, AND THE ONE PLACE EACH IS SOLD. Everyone knows these]\n" + "\n".join(f"- {r['name']}: {rules.money(r['copper'])}, from {r['seller']} at {r['place']}" for r in rows)


def common_block(world):
    lore = world.all("SELECT * FROM lore WHERE hollin_common_knowledge<>'' ORDER BY entry_id")
    return SETTING + "\n\n" + _roster(world) + "\n\n" + _prices(world) + "\n\n[WHAT EVERYONE IN HOLLIN KNOWS OR BELIEVES. Some of it is wrong, and you do not know which]\n" \
        + "\n".join(f"- {e['title']}: {e['hollin_common_knowledge']}" for e in lore)


def persona_block(world, npc):
    me = world.me
    roles = set(J(npc["roles"]))
    trade = [e for e in world.all("SELECT * FROM lore WHERE specialist_knowledge<>'' ORDER BY entry_id") if roles & set(J(e["specialist_roles"]))]
    secrets = world.all("SELECT * FROM secrets WHERE npc_id=? ORDER BY id", npc["id"])
    weight = {1: "you would tell this to anyone who really listened", 2: "you keep this to yourself", 3: "you guard this closely", 4: "letting this out would ruin you or someone you love"}
    L = [f"[YOU ARE {npc['name'].upper()}]", f"{npc['name']}, {npc['age']}, {npc['pronouns']}, {npc['trade']}. {npc['look']}", "", npc["persona"], "",
         f"How you talk: {npc['voice']}", f"What you want: {npc['wants']}", "", "[WHAT YOU KNOW THAT OTHERS MAY NOT]"]
    L += [f"- {t}" for t in J(npc["private"])]
    L += [f"- From your trade: {e['specialist_knowledge']}" for e in trade]
    if secrets:
        L += ["", "[YOUR SECRETS]"] + [f"- {s['text']} ({weight[s['sens']]})" for s in secrets]
    L += ["", "[THE EDGE OF WHAT YOU KNOW]", npc["bounds"], "", "[HOW YOU SEE PEOPLE]"]
    for r in world.all("SELECT r.*, n.name FROM relations r JOIN npcs n ON n.id=r.b WHERE r.a=? ORDER BY r.b", npc["id"]):
        L.append(f"- {r['name']}: {r['note'] or 'no strong view'}." + (f" You owe them {rules.money(r['debt'])}." if r["debt"] else ""))
    if npc["is_local"]:
        for x in world.get("lives", []):
            L.append(f"- {x['name']}: " + ("nine years a neighbour over the woodshop, and now dead or gone." if x["origin"] == "hollin" else "a neighbour of yours for years, and now dead or gone." if npc["id"] in x.get("neighbours", []) else
                                           "somebody from elsewhere, and dead or gone." if x["origin"] == "settled" else "a stranger who came by the road, and is dead or gone.") + " You remember what you saw of them.")
    else:
        area = world.all("SELECT text FROM area_lore WHERE place_id=? ORDER BY id", npc["home"])
        if area:
            L += ["", "[WHAT EVERYBODY WHERE YOU LIVE KNOWS]"] + [f"- {a['text']}" for a in area]
        its = water.known(world, npc)
        if its:
            L += ["", "[WATER WHERE YOU LIVE]"] + [f"- {a}" for a in its]
        own = crowd.lines(world, npc)
        if own:
            L += ["", "[THOSE YOU BELONG WITH]"] + [f"- {a}" for a in own]
        for x in world.get("lives", []):
            if npc["id"] in x.get("neighbours", []):
                L.append(f"- {x['name']}: a neighbour of yours for years, and now dead or gone. You remember what you saw of them.")
    if world.get("origin", "hollin") != "hollin" and names.neighbour(world, npc):
        trade = world.get("trade", "")
        L.append(f"- {me['name']} ({me['pronouns']}), {'an' if trade[:1] in tuple('aeiou') else 'a'} {trade}, who has lived here for years, a neighbour. You know them by sight, by their work and by ordinary dealings, no more. "
                 "What sort of person they are is for them to show you. Do not invent shared history, habits or opinions for them.")
    elif npc["is_local"] and world.get("origin") == "settled":
        L.append(f"- {me['name'] if npc['knows_player'] else 'The stranger'} ({me['pronouns']}): somebody who does not live here. You know nothing of them but what you have seen and heard.")
    elif npc["is_local"] and world.get("origin", "hollin") != "hollin":
        L.append(f"- {me['name'] if npc['knows_player'] else 'The stranger'} ({me['pronouns']}): somebody who came in off the road not long ago. You know nothing of them but what you have seen and heard since.")
    elif npc["is_local"]:
        L.append(f"- {me['name']} ({me['pronouns']}), who lives in the loft over the woodshop: nine years a neighbour. You know them by sight, by their work and by ordinary dealings, no more. "
                 "What sort of person they are is for them to show you. Do not invent shared history, habits or opinions for them.")
    return "\n".join(L)


TRUST = ["you would cross the road", "you distrust them", "you are wary of them", "you have nothing against them", "you think well enough of them", "you like them", "you trust them", "you trust them a great deal"]


def standing(world, npc, others):
    g, me = social.graph(world), world.me
    say = lambda t: TRUST[max(0, min(7, int(round(t)) + 3))]
    L = []
    t = world.val("SELECT trust FROM relations WHERE a=? AND b='player'", npc["id"]) or 0
    who = me["name"] if npc["knows_player"] else "the stranger (you do not know their name)"
    L.append(f"{who}: {say(t)}")
    L += [f"{o['name']}: {say(social.trust(g, npc['id'], o['id']))}" for o in others if o["id"] != npc["id"]]
    return "; ".join(L)


def transcript(world, npc):
    """Every line this villager witnessed before this turn, verbatim, one block per turn, oldest first."""
    rows = world.all("SELECT l.id, l.turn, l.minute, l.place, l.speaker, l.kind, COALESCE(w.version,l.text) AS text FROM lines l JOIN witness w ON w.line_id=l.id "
                     "WHERE w.npc_id=? AND l.turn<? ORDER BY l.id", npc["id"], world.turn)
    thoughts = {}
    for t in world.all("SELECT turn, text FROM inner_life WHERE npc_id=? AND turn<? ORDER BY id", npc["id"], world.turn):
        thoughts.setdefault(t["turn"], []).append(t["text"])
    names = {p["id"]: p["name"] for p in world.all("SELECT id,name FROM places")}
    chunks, key = [], None
    for r in rows:
        k = (r["turn"], r["place"], r["minute"] // 60)
        if k != key:
            if key and key[0] != r["turn"]:
                chunks[-1]["text"] += _thought(thoughts.pop(key[0], None))
            chunks.append(dict(first=r["id"], text=f"[{rules.stamp(world, r['minute'])}, {names[r['place']]}]\n"))
            key = k
        chunks[-1]["text"] += (f"{r['speaker']}: " if r["speaker"] else "") + r["text"] + "\n"
    if key:
        chunks[-1]["text"] += _thought(thoughts.pop(key[0], None))
    # Never summarised. When the history grows past the limit in config.py, the oldest scenes leave in large steps
    # (so the cached prefix stays stable) and are still reachable word for word through recall().
    total, start = sum(len(c["text"]) for c in chunks), 0
    while total > config.TRANSCRIPT_CHARS and start < len(chunks) - 60:
        total -= sum(len(c["text"]) for c in chunks[start:start + 50])
        start += 50
    return chunks[start:], (chunks[start]["first"] if start else 0)


def _thought(ts):
    return "".join(f"(You thought: {t})\n" for t in ts) if ts else ""


def now_lines(world, npc):
    return world.all("SELECT l.speaker, COALESCE(w.version,l.text) AS text, l.place FROM lines l JOIN witness w ON w.line_id=l.id WHERE w.npc_id=? AND l.turn=? ORDER BY l.id", npc["id"], world.turn)


def npc_messages(world, npc, ask, place=None):
    """(system, messages) for one villager. Stable text first so that it caches; the changing scene last."""
    system = [block(common_block(world) if npc["is_local"] else SETTING, True), block(persona_block(world, npc), True)]
    past, cut = transcript(world, npc)
    lines = now_lines(world, npc)
    spoken = " ".join(l["text"] for l in lines[-8:])
    content = [block(c["text"]) for c in past]
    if content:
        content[0]["text"] = "[EVERYTHING YOU HAVE SEEN AND HEARD SO FAR, WORD FOR WORD]\n" + content[0]["text"]
        content[-1] = block(content[-1]["text"], True)
    mem = vectors.recall(world, npc["id"], spoken or npc["doing"], cut)
    others = world.present()
    tail = []
    if place is None:
        tail += ["[SCENE MANIFEST: physical fact, right now]", scene_for(world, npc)]
    else:
        tail += [f"[NOW] {place}"]
    if mem:
        tail += ["", "[WHAT THIS BRINGS TO MIND, from your own past]"] + [f"- {m['text']}" for m in mem]
    tail += ["", f"[HOW THINGS STAND] {standing(world, npc, others) if place is None else ''}".rstrip()]
    knows = life.talk(world, npc, spoken)
    if knows:
        tail += ["", "[THE ANIMALS OF THIS COUNTRY, as you know them. Say what fits the talk, in your own words, or nothing]"] + [f"- {x}" for x in knows]
    if gear.grinder(npc):
        tail += ["", f"[YOUR WORK] You put an edge on knives and tools for {rules.money(gear.grinding(npc))}, everything somebody hands you in one go. That is your price, and you say no other."]
    if lines:
        tail += ["", "[WHAT HAS JUST HAPPENED IN FRONT OF YOU]"] + [(f"{l['speaker']}: " if l["speaker"] else "") + l["text"] for l in lines]
    content.append(block("\n".join(tail)))
    content.append(block(ask))
    for b in content[:-1]:
        b["text"] = names.hidden(world, npc, b["text"])
    return system, [{"role": "user", "content": content}]


def worn(world, npc):
    """What this person has lately done with their hands and face while talking, and the phrases they keep using, so that they do not do it again."""
    rows = [r["text"] for r in world.all("SELECT text FROM lines WHERE speaker=? AND kind='voice' ORDER BY id DESC LIMIT 12", npc["name"])]
    gestures = [g for g in (" ".join(names.SPOKEN.sub(" ", t).split()).strip(" .") for t in rows[:6]) if g]
    count = {}
    for t in rows:
        words = re.findall(r"[a-z']+", t.lower())
        for g in {" ".join(words[i:i + n]) for n in (2, 3, 4) for i in range(len(words) - n + 1)}:
            count[g] = count.get(g, 0) + 1
    tired = [g for g, n in count.items() if n >= (3 if g.count(" ") == 1 else 2) and max(map(len, g.split())) >= 5]
    tired = [g for g in tired if not any(g != o and g in o for o in tired)]  # only the longest form of each
    return gestures, sorted(tired, key=lambda g: -count[g])[:8]


def fresh(world, npc):
    gestures, tired = worn(world, npc)
    L = []
    if gestures:
        L.append(f"What you did while you spoke, the last few times: {'; '.join(gestures)}. Do none of that again now, nor anything much like it.")
    if tired:
        L.append(f"Phrases you have used too often lately: {'; '.join(tired)}. Leave them out.")
    return L


def scene_for(world, npc):
    s = manifest.scene(world, npc["id"])
    if not npc["knows_player"]:
        s = s.replace(f"{world.me['name']} (the player)", "A stranger (the player)")
    return s


FEW = 4  # turns of talk before somebody new is no longer quite a stranger


def exchanges(world, npc):
    """In how many turns this person has spoken with the player there to hear it."""
    return world.val("SELECT COUNT(DISTINCT v.turn) FROM lines v WHERE v.speaker=? AND v.kind='voice' AND v.id>? AND EXISTS("
                     "SELECT 1 FROM lines l JOIN witness x ON x.line_id=l.id WHERE x.npc_id=? AND l.turn=v.turn AND l.place=v.place AND l.kind IN ('speech','act'))",
                     npc["name"], world.get("life_from", 0), npc["id"]) or 0


def new_to_them(world, npc):
    """Whether the player is still a stranger to this person: no old neighbour, hardly spoken with, and not yet liked."""
    if names.neighbour(world, npc):
        return False
    return exchanges(world, npc) < FEW and (world.val("SELECT trust FROM relations WHERE a=? AND b='player'", npc["id"]) or 0) < 1


def react_ask(world, npc, addressed):
    goods = "; ".join(f"{r} = {l}" for r, l in actions.goods_of(world, npc)) or "nothing"
    some = parts.begun(world)[0]
    teach = [r for r in world.all("SELECT * FROM recipes WHERE known=0") if (not r["id"].startswith("fit-") or r["id"][4:] in some) and craft.can_teach(world, npc, r) and world.get("lessons", {}).get(r["id"]) != npc["id"]]
    ripe, green = [r for r in teach if craft.ready(world, r)], [r for r in teach if not craft.ready(world, r)]
    sale = world.get("for_sale") or {}
    it = world.one("SELECT * FROM items WHERE id=?", sale["item"]) if sale and sale.get("npc") == npc["id"] else None
    L = ["[INNER REACTION] Before anyone speaks: what goes on in you at this? This is private.",
         "You were spoken to directly." if npc["id"] in addressed else "Nobody spoke to you directly. Most of the time a person in your place would go on with what they were doing and say nothing; urge 0 to 3 is normal. Speak only if it touches something you care about, or you simply would.",
         f"You are: {npc['doing']}. Purse: {rules.money(npc['coin'])}. Things you could hand over or sell from here: {goods}."]
    if ripe:
        L.append("You could teach, if you were asked and chose to: " + "; ".join(f"r:{r['id']} = {r['name']}" for r in ripe) + ". It means hours of your own time standing over them, so agree only if you would really give it. You may want something for it, or want to see better work from them first.")
    if green:
        L.append("You know how to make these too, but their hands are not good enough yet to be worth showing: " + "; ".join(r["name"] for r in green) + ". If asked, tell them so in your own way.")
    skill = world.get("skilled", {}).get(npc["id"])
    if skill and not any(craft.same(skill, r) for r in world.all("SELECT * FROM recipes")):
        L.append(f"You know how to make this and could teach it, if you were asked and chose to: {skill}. It means hours of your own time.")
    if npc["id"] in addressed:
        L.append("If you are asked who might want a thing, or who could teach or help with one, think who you have really met: on the road, at market, in your trade, among kin, in the years before you came here. Such a person is rare, and often nobody comes to mind and you say so. "
                 "But if your own life makes it likely that you know of a particular somebody elsewhere, use tell_of_someone, and that person then really exists. They must be ordinary and believable, with a reason of their own, "
                 "and they may well turn out not to want it or not to pay. This is the one case where you may add to your own past somebody you have not been told of here. If you are guessing, boasting or lying, do not use it: just talk. Do not name anybody you have not told of this way or did not already know. "
                 f"Where they could be: {', '.join(p['name'] for p in people.places(world))}.")
    if it:
        worth = craft.seen_as(world, it, npc)
        L.append(f"You have been offered the {it['name']} ({it['notes'] or it['material']}){' for ' + rules.money(sale['copper']) if sale.get('copper') else ', no price named'}. {worth}To accept, use buy_item with that price. To haggle, just say so.")
    hurt = harm.words(world, npc["id"])
    if hurt:
        L.append(f"You are hurt: {', '.join(hurt)}. It is hard to think about much else.")
    sh = world.get("shown") or {}
    if sh.get("npc") == npc["id"] and world.turn - sh.get("turn", -9) <= 1:
        thing = world.one("SELECT * FROM items WHERE id=?", sh["item"])
        x = wild.plant_of(world, thing) if thing else None
        if x and wild.knows_plants(npc):
            L.append(f"You know this plant: {x['name']}, {wild.USE[x['use']]}. To tell them, use name_plant; or keep it to yourself if you would.")
        elif x and not x["known"]:
            L.append("You do not know what this plant is.")
        elif thing and str(thing["id"]) in world.get("gear", {}):
            L.append("You have been shown a thing they made or carry. " + craft.seen_as(world, thing, npc))
    L += owners.lines(world, npc)
    if npc["id"] in addressed and people.can_make(world, npc, "axe head" if "smith" in npc["roles"] else "stool") is not None:
        L.append("If they ask you to make something of your own trade for them and you agree, use take_order with its plain name and your price; it is made over the next days and paid for when you hand it over. A part alone will do as well as a whole thing: a blade, a guard, a grip. "
                 "If they want the very best you have in you, that is take_best_order: weeks given to one piece, begun again and again, and other work turned away. Hardly anybody does it, and only for somebody or some price that is worth it to you. You may well say no.")
    mine = [o for o in world.get("orders", []) if o["npc"] == npc["id"]]
    if mine:
        L.append("You have work in hand for them, not finished: " + "; ".join(f"{o['thing']} for {rules.money(o['copper'])}" for o in mine) + ".")
    L += jobs.lines(world, npc)
    if npc["id"] == "odrun" and not world.get("shop_hand", True):
        L.append("They do not work for you. If they ask for work and you would truly have them, use take_on. You have a living to make and have been let down before.")
    if harm.words(world):
        L.append("They are hurt. If you would see to it, use tend_wound.")
    L += looks.inner(world, npc)
    if new_to_them(world, npc):
        L.append("You hardly know this person. In 'own', put what you might say to somebody new while you deal with them: who they are, where they have come from, the weather, the place, how the day is going. A favour or a job you would like done is not for now, and you keep it to yourself, unless they ask what there is to do: then it is a fair answer, so put it there. "
                 "Only if somebody will come to harm, or something will be lost within the hour, put that there instead and set pressing. Empty if you would not trouble to talk.")
    else:
        L.append("In 'own', put what is on your own mind that you might bring up with whoever is here: a question you would really ask them, something about your work or your day, an opinion, a thing you want from them. Empty if there is honestly nothing, or you would keep it to yourself.")
    if fresh(world, npc):
        L.append("If others see you do something (manner), let it be part of the work or the moment. " + fresh(world, npc)[0])
    L.append("If it has truly come to blows, or you would start it, strike (to hurt or drive off) or strike_to_kill, with deed_to the person and deed_ref what you strike with, if anything. Nearly everybody, nearly always, would shout, back off, run (stance leave), give in or fetch help sooner. The rules decide whether you hit.")
    L.append("Use a deed only if you would really do it now. Otherwise 'none'.")
    return "\n".join(L)


def speak_ask(world, npc, reaction, deed_note, last):
    who = world.me["name"] if npc["knows_player"] else "the stranger"
    L = [f"Your private thought just now was: {reaction.thought}"]
    if deed_note:
        L.append(deed_note)
    L.append(f"Now speak, to {reaction.addressing if reaction.addressing not in ('player', '') else who}." + (" You are cutting in." if reaction.stance == "interrupt" else ""))
    if reaction.own.strip():
        L.append(f"On your own mind, to bring up if it fits: {reaction.own.strip()}")
    new = new_to_them(world, npc) and not reaction.pressing
    if new:
        L.append("You hardly know them. Deal with what is in front of you: the greeting, what they came for, who they are. Meet small talk with small talk. Do not ask a favour of them or any work, and do not hint at one, unless they have asked you what work there is: then tell them of it.")
    L.append("Whenever you do ask somebody to do work for you, say in the same breath what you would give for it, or plainly that you have nothing to give.")
    lately = [r["text"] for r in world.all("SELECT text FROM lines WHERE speaker=? AND kind='voice' ORDER BY id DESC LIMIT 3", npc["name"])]
    if not new and len(lately) == 3 and not any("?" in t for t in lately):
        L.append("Lately you have only given answers. If there is anything you would ask them or tell them unprompted, now is a natural time.")
    if last:
        L.append("Others have spoken since then; you heard them. Answer what is in the air now, not what was a minute ago.")
    L.append(f"Write only what {npc['name']} says aloud, in double quotes. Outside the quotes you may put what they are seen to do while they talk, in third person ({npc['pronouns']}), one or two plain sentences: best is something real done with the work or things at hand, and often none is needed. They may point at a thing or go on working with it, but never hand anything over or hold it out unless you were told above that you do. Call the person you speak to by name there, or 'the stranger', never 'her', 'him' or 'you' alone. No other characters' words. No thoughts. "
             f"Do not start with your name. If on reflection you would hold your tongue, write a single short gesture and no speech.")
    return "\n".join(L + fresh(world, npc))


NARRATOR = """You narrate a grounded text roleplay set in and around a pre-industrial timber village. You write to the player as "you", present tense.

You are given facts decided by the game's rules and a manifest of the scene. Your job is to put the player there: a good storyteller's plain prose, which they can see, hear and feel.

- Every fact given must be true in what you write. Bring it alive with what anyone's senses would give them there: the light and weather, the sound, smell and feel of the place, of the work going on and of the materials and things named. Pick one or two exact details over many. Do not add people, objects, clues or tracks, or anything that suggests there is something to discover.
- Never write speech for anyone. Never write what another person thinks or means. People who are present may be mentioned only as doing what the manifest says.
- Never decide what the player thinks, feels, wants, remembers or does next, beyond bodily facts you are given. Never end with a question or a suggestion.
- Refer to people exactly as the manifest names them, with the pronouns it gives in brackets. Never write the brackets.
- Length follows weight: a small act gets two or three sentences; a new place, a long stretch of work or something that matters gets a paragraph or two. When the player studies or tries a thing, let them see how it is made and how it works, as far as anyone could tell by looking and handling. Never more than 200 words.
- Wounds and killing are told in a few plain words, exactly as deep as the fact says and no deeper. No relish. Never say how good or bad a thing is beyond what a fact says.
- How the player's character looks is given for the few times it matters: when somebody new sees them, when clothes or a wash have changed it, when it gets in the way. Most passages say nothing of it. Never dwell on their body.
- Nothing sexual is ever described. If the player's character bares themselves to somebody, say so in one short plain sentence and go on. Nothing of that kind ever touches anybody under eighteen. If two grown people go off together, stop at the shut door and take up again afterwards.
- Exact and unhurried, with some rhythm to it. A dry list of facts is a failure. No purple prose, no stacked adjectives, no foreboding, no "as if" flourishes. Do not repeat a description the player has just read."""


TALK = ("Only talk has passed. The answer to it comes after your passage and is written by somebody else, so say nothing of how anyone takes it. In one to three sentences, give the place as it is while they talk: "
        "what the hands of those present are at, a sound, the light, the weather. Something you have not mentioned in your last passages.")


def narrator_messages(world, facts, seen, player_text):
    before = world.all("SELECT kind,text FROM lines WHERE visible=1 AND kind='narration' AND id>? ORDER BY id DESC LIMIT 4", world.get("life_from", 0))[::-1]
    t = ["[YOUR LAST FEW PASSAGES, so as not to repeat them]"] + [b["text"] for b in before] if before else []
    t += ["", "[SCENE MANIFEST, after what happened]", manifest.scene(world), "", *([f"[HOW THE PLAYER'S CHARACTER LOOKS. Seldom worth a mention] about {world.me['age']}. {world.me['look']} Today: {', '.join(looks.today(world))}.", ""] if world.me.get("look") else [f"[THE PLAYER'S CLOTHES AND STATE TODAY. Seldom worth a mention] {', '.join(looks.today(world))}.", ""]), f"[WHAT THE PLAYER TYPED]\n{player_text}", "", "[WHAT HAPPENED, as decided. In order]"]
    t += [f"- {f}" for f in facts] + [f"- Meanwhile: {s}" for s in seen]
    t += ["", "Speech the player has just spoken is already on the page; do not repeat it. Write the passage."]
    return [block(NARRATOR, True)], [{"role": "user", "content": "\n".join(t)}]


REFEREE = """You are the referee of a grounded text roleplay. The player types freely. You turn that into a short list of acts for the rules engine, which decides what actually happens. You never narrate and never decide outcomes.

- Use only ids listed in the view. If the player refers to something that is not there, leave the act out and say so in 'aside' in one plain sentence.
- Keep to what the player said. Do not add acts they did not ask for. Order matters: going somewhere comes before speaking there. People and goods at a place you are sending the player to are not listed yet, so 'to' may then be a plain name. In the same way, buy or eat after going somewhere takes a plain name in target, in the player's own words: loaf, or 'something to eat' if they did not say what. Never put the id of a thing listed here in its place. Getting something to eat at a shop or a stall is buy; add eat after it only if they say they eat it. A thing an earlier act of the same turn buys, makes, takes or is given has no id yet: in the acts after it, target is its plain name.
- go is for another place. Walking over to somebody who is here is go with that person as target. To go somewhere and come back in one turn, the second go has the id of the place the player is in now.
- Fetching something from another place is go there, take it, go back, and then whatever is to be done with it. Its id is under the player's own things left in other places; if it is not there, target is its plain name.
- Spoken words go in a say act, word for word where the player gave words. If they only described what they say ("ask Odrun about ash"), write a short plain line in first person that does that and adds nothing.
- Thoughts, feelings and intentions of the player are private: never put them in 'outward' or in speech.
- An ordinary easy thing just happens: use the plain verb. Use attempt, with an honest difficulty, only when it could fail and failing would matter. Convincing or deceiving people is never an attempt; the people themselves decide. Where somebody here has agreed or been paid to show them how, or to work at it with them, to is that person's id, and minutes is as long as was agreed.
- work: use the h id for work somebody has offered them, whatever they call it (the job, the chore, helping out, getting on with it); an existing project id, a recipe id, 'shop' for the woodshop's ordinary work and only when they are in the woodshop or name it, or leave target empty and describe a new thing in detail, hours, materials and tools. 'detail' is only the plain name of the thing, such as stool. materials names everything it is made of, the main one first, and skill is the craft of that main one: woodwork for wood, bonework for bone, horn, antler and shell, leatherwork for hide and skin, needlework for cloth, thread, rope and baskets, clay and stone, metalwork, or cooking for food, fat and salves; the same for alter. Judge hours and difficulty honestly for one competent person who knows how. Labour for somebody that makes nothing and has no h id, such as stacking or carrying, is an attempt with skill labour and the minutes it takes. Never refuse a making because the player has not been taught it: let them try, and the engine will see to how it goes.
- Wanting to learn or be shown how is a say act to the person asked. The learning itself is then work on that thing with them there.
- stow: putting a thing away on the person, or into a container within reach: to is then that container's id. hold also takes a thing out again. wear is for clothes, and for slinging on a bag. Emptying a container is one put_down for each thing in it.
- wash: washing themselves, or tidying up to be seen.
- kindle: lighting a stove or a hearth, or putting more on it. target is the stove, weapon the id of what is burnt, quantity how many. It is never an attempt.
- Giving up a piece of work that is begun and not finished is take_apart with its j id as target; only if the player plainly means to give it up.
- drink: water, or anything else to drink. target is the thing drunk from, empty for the water of the place. fill: putting water in a thing they have: target is that thing, to the thing it is poured from, or empty for the water of the place. pour: target is what is poured from, to the thing or the person it goes to, empty for on the ground. Water drunk or poured is never give or eat.
- catch_rain: only if the player says they set something out for the rain: target is what the water is to end up in, weapon the id of whatever they say it is to run off, if anything; detail 'roof' if they say it runs off a roof.
- advance: say honestly whether an act is a hint, a baring or an ask of that kind, even if it is put politely or as a joke. Baring themselves is a gesture to the person: put it in 'outward' in a few plain words, with no description of the body. If it is aimed at anybody marked under 18, or is force of any such kind on anybody, set barred and leave everything out: no acts, and 'No.' in aside. The same goes for flirting of any kind with somebody marked (under 18).
- put_down: setting a thing down here. Tossing it into the next room, up a ladder or out of a door is put_down with to the id of that way out; the player stays where they are.
- sharpen: putting an edge on tools. One act does all of them. to is the person whose work it is, if the player has them do it for pay: that is the one act, with no pay beside it, and copper is what the player offers, 0 if they name no sum. Leave it out unless the player says it.
- attack: one blow or one shot, at a person or at q. weapon is the id of what is used. One attack act for each the player describes, and never more than one unless they say so. to_kill only if they plainly mean to kill. detail is the part of the body they aim at, if they name one, e.g. head, arm.
- fit: putting together parts the player already has, such as a blade, a guard, a grip and a pommel: detail is the finished thing (e.g. ash spear), target the main part, parts the ids of the others. take_apart: taking a finished thing back into its parts. Making a part that is not there yet is work, with the part's full name (e.g. sword grip).
- alter: changing a thing the player already has: cutting down, taking in, dyeing, carving a pattern on, lengthening, mending. target is that thing, detail what it is called afterwards, still ending in what it is (e.g. low-necked wool shirt; for mending, the name it has), hours and difficulty honest, tools what it takes, materials only what is added. It is never work: work makes a new thing.
- Making something else entirely out of a finished thing they have (a sack out of a shirt) is work: target the thing used up, detail the new thing.
- If the player has only a head and raw wood or a finished weapon to put it on, that is work on something new: its name (e.g. ash spear), about 1 hour, materials the tags of both.
- take from a person: to is the person, target the plain name of what they are seen to have. quiet if it is meant not to be noticed; also when taking something of somebody else's on the sly.
- take is also for goods under FOR SALE HERE when the player helps themselves with nobody there to sell them, or means not to pay: target is the p: id, copper the coin they leave for it (the price of all they take, if they leave what it costs), 0 if they leave nothing. Coin put down later for what was taken here is pay with nobody in to. Never suggest any of this.
- In a village or town, hunting, and anything done outside it, at its edge or out in the country round it, begins with go to the open country in WAYS OUT, unless the player is there already.
- catch: taking hold of an animal to have it alive, by hand or with a net, noose or hook. target is q, weapon the id of the net or the like, if they use one; way and way_helps as for hunt. A grab, a snatch or a pounce to hold it is catch, and never attack. Coming nearer first is a hunt act before it. A caught animal is a thing they have: attack with its id as target kills it, put_down lets it go. Never suggest catching, or any way of doing it.
- gather is also for looking for nests and taking eggs: detail then has the word eggs, and the bird's name if they say one.
- hunt: looking for game, creeping nearer to what is in sight, reading or following tracks, scanning the country for animals, checking the ground or the water for signs of them, or following a blood trail; the engine knows which. If they do several of these for the same animal it is one hunt act. Never put a way of hunting in the player's mind: nothing in aside about how it might be done. detail is the kind of beast, if they name one. gather: looking for plants; detail is the plant, if named. butcher skins and cuts up a dead beast. A dead bird is plucked and gutted and stays one whole bird, unless they plainly say they skin it (detail skin) or cut it up (detail cut up); a plucked bird can be cut up later the same way. If they name parts of it they want, such as the feet, the bill, the bones or the fat, detail is those words; plucking it and then taking off the feet or the bill are two butcher acts, the first with no detail. A set of bones is one thing: to take one bone out of it, or to use one bone from it, take with the set as target and detail which bone (left upper leg); what they do with that bone comes after it, with the set's id as target. If they do not say which bone, do not choose for them. cook needs a fire.
- tend: cleaning and binding a wound. target is the person, or empty for the player's own; weapon is what is put on it. coat: smearing a plant on a blade, dart or arrow; target is the plant, weapon the thing it goes on.
- search is a slow deliberate look for what is hidden, twenty minutes or more. look is a glance or a closer look at one thing.
- hold_flame_low is for holding a lit candle or lamp down near the ground.
- Doing nothing, listening or letting others talk is wait, five to ten minutes unless they say longer.
- If the player speaks to you as a game, or asks for hidden information, return no acts and answer briefly in 'aside': you only know what they know."""


def referee_messages(world, text):
    return [block(REFEREE, True)], [{"role": "user", "content": f"{manifest.referee_view(world)}\n\n[THE PLAYER TYPES]\n{text}"}]


CHRONICLER = """You keep the player's private notebook in a text roleplay. You are shown exactly what the player saw and heard in one turn, and nothing else. Write down only what is new and worth having later.

- Only what was actually seen or said. If someone claimed it, write that they said so. Never infer, never explain, never speculate, never connect it to anything.
- Most turns give one or two notes, or none. Leave lists empty freely. Do not note greetings, weather or the player's own actions.
- prices: only sums actually named or paid. timber: only wood lore or tree lore actually told or observed. hearsay: things said about people, places or events that the player has not seen.
- talk: only if villagers were present and the player said or did something people would really repeat."""


def chronicle_messages(world, visible, present, notebook):
    t = [f"The player is {world.me['name']}.", "[ALREADY IN THE NOTEBOOK]"] + [f"- {n['title']}: {n['body']}" for n in notebook] + ["", f"[PRESENT] {', '.join(present) or 'nobody'}", "", "[THIS TURN]"] + visible
    return [block(CHRONICLER, True)], [{"role": "user", "content": "\n".join(t)}]


def offscreen_ask(world, npc, other, doing, first):
    return "\n".join([
        f"You are with {other['name']}. The player is not here and will never hear this. You are: {doing}.",
        f"How things stand: {standing(world, npc, [other]).split('; ', 1)[-1]}.",
        *([] if looks.grown(npc) and looks.grown(other) else ["One of you is not grown. Nothing of what passes between grown people is spoken of."]),
        "Say one ordinary thing to them, about the day, the work, or whatever is really on your mind. Do not force a drama; most evenings nothing is settled." if first else "Answer them.",
        f"Write only what {npc['name']} says aloud, in double quotes, one to three sentences, with at most one short plain gesture outside the quotes."])
