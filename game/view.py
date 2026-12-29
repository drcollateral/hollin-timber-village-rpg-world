"""The spoiler lock. Every byte sent to the browser is built in this file, from an explicit list of safe columns.

Nothing here may read: lore.objective_truth, lore.specialist_knowledge, secrets, npcs.persona/private/wants/bounds/sched,
inner_life, memories, facts, planned, events, hazards.rule, or any lore row with discovered_by_player = 0.
"""
import json

from . import almanac as book
from . import callings, carry, craft, crowd, feats, harm, lives, llm, looks, manifest, rules, sim, wild

TABS = [("things", "Belongings"), ("people", "People"), ("places", "Places"), ("craft", "Craft"), ("prices", "Prices"), ("timber", "Timber"), ("hearsay", "Hearsay"), ("known", "Common knowledge"), ("book", "Encyclopedia"), ("before", "Those before")]


def cap(s):
    return s[:1].upper() + s[1:]


def state(w):
    me, now, p, we = w.me, w.minute, w.place(w.here), w.get("weather")
    npcs = w.present(awake=False)
    return dict(
        begun=w.get("begun"), dead=dict(how=w.get("dead"), life=lives.past(w)[-1] if lives.past(w) else None, starts=[{**s, "trades": callings.here(w, s["id"])} for s in lives.starts(w)]) if w.get("dead") else None, turn=w.turn, calls=llm.calls(w),
        when=rules.stamp(w, now), rest_day=rules.is_rest(now), light=rules.light(w, now), weather=cap(rules.weather_words(w, now, we)),
        place=dict(name=cap(p["name"]), indoor=bool(p["indoor"])),
        me=dict(name=me["name"], today=looks.today(w), look=dict(age=me["age"], text=me["look"], today=looks.today(w)) if me.get("look") else None, coin=rules.money(me["coin"]), body=manifest.body_words(me) + carry.words(w) + harm.words(w), owed=rules.money(round(w.get("wages_due", 0))) if w.get("wages_due", 0) >= 1 else ""),
        hands=[dict(where=i["slot"], name=manifest.qty(i)) for i in manifest.carried(w) if "hand" in i["slot"]],
        belt=[manifest.qty(i) for i in manifest.carried(w, "belt")], back=[manifest.qty(i) for i in manifest.carried(w, "back")], worn=[manifest.qty(i) for i in manifest.carried(w, "worn")], bag=[manifest.qty(i) for i in manifest.carried(w, "pack")],
        present=[dict(name=sim.label(n), doing=n["doing"]) for n in npcs] + [dict(name=cap(n), doing=does) for n, does in crowd.words(w)],
        here=[said for _, said in manifest.lying(w, w.here)] + ([f"{wild.quarry(w)['name']}, about {wild.quarry(w)['paces']} paces off"] if wild.quarry(w) else []),
        ways=[dict(name=e["name"], minutes=e["minutes"]) for e in manifest.exits(w)],
        work=[dict(name=j["name"], done=round(100 * j["done"] / j["hours"]), left=round(j["hours"] - j["done"], 1)) for j in w.all("SELECT name,done,hours FROM projects WHERE status='open'")],
        skills=craft.skills(w), journal=journal(w), map=map_(w))


def journal(w):
    out = {k: [] for k, _ in TABS}
    out["things"] = carry.ledger(w)
    for n in w.all("SELECT name,age,trade,look,epithet FROM npcs WHERE known_name=1 ORDER BY is_local DESC, name"):
        notes = [x["body"] for x in w.all("SELECT body FROM journal WHERE tab='people' AND lower(title)=lower(?) ORDER BY id", n["name"])]
        out["people"].append(dict(title=n["name"], sub=f"{n['age']}, {n['trade']}", body=n["look"], notes=notes))
    names = {p["title"].lower() for p in out["people"]}
    for tab in ("people", "places", "timber", "hearsay", "prices"):
        grouped = {}
        for x in w.all("SELECT title,body FROM journal WHERE tab=? ORDER BY id", tab):
            if tab == "people" and x["title"].lower() in names:
                continue
            grouped.setdefault(cap(x["title"]), []).append(x["body"])
        out[tab] += [dict(title=t, sub="", body="", notes=b) for t, b in grouped.items()]
    seen_prices = [dict(title=cap(p["name"]), sub=rules.money(p["copper"]), body="", notes=[]) for p in w.all("SELECT name,copper FROM prices WHERE known=1 ORDER BY place,copper")]
    out["prices"] = seen_prices + out["prices"]
    for e in w.all("SELECT category,title,hollin_common_knowledge AS text FROM lore WHERE discovered_by_player=1 AND hollin_common_knowledge<>'' ORDER BY category,entry_id"):
        out["known"].append(dict(title=e["title"], sub=e["category"], body=e["text"], notes=[]))
    for e in w.all("SELECT title,kind,text FROM encyclopedia WHERE known=1 ORDER BY kind,title"):
        out["book"].append(dict(title=cap(e["title"]), sub=e["kind"], body=e["text"], notes=[]))
    for p in w.all("SELECT * FROM plants WHERE known=1 ORDER BY name"):
        out["book"].append(dict(title=cap(p["name"]), sub="plant", body=f"{cap(p['looks'])}, {wild.USE[p['use']]}.", notes=[]))
    for x in lives.past(w):
        out["before"].append(dict(title=x["name"], sub=f"died {x['died']}", body=x["account"], notes=x["stats"]))
    made, half = w.get("made", {}), w.get("learning", {})
    for r in w.all("SELECT * FROM recipes ORDER BY hours, name"):
        if r["known"] or r["id"] in half or r["id"] in w.get("lessons", {}):  # never that a method exists which the player has not begun on
            who = w.npc(w.get("lessons", {}).get(r["id"], ""))
            out["craft"].append(dict(title=cap(r["name"]), sub=f"about {r['hours']:g} hour{'' if r['hours'] == 1 else 's'}; {', '.join(f'{n:g} {m}' for m, n in json.loads(r['materials']).items()) or 'whatever is to hand'}",
                                     body="" if r["known"] else f"You do not properly know how to make this yet: {round(100 * craft.grasp(w, r))}% of the way.", notes=[*([f"{who['name']} has agreed to show you."] if who and not r["known"] else []), *([f"You have made {made[r['output']]}."] if r["output"] in made else [])]))
    tabs = [dict(id=k, name=label, entries=out[k]) for k, label in TABS]
    if w.get("feats"):  # no empty page, which would be a hint
        tabs.insert([k for k, _ in TABS].index("craft") + 1, dict(id="feats", name="Feats", entries=feats.earned(w)))
    return tabs


def map_(w):
    places = w.all("SELECT rowid AS n,id,name,x,y,vx,vy,visited,kind,indoor FROM places WHERE known=1")
    num = {p["id"]: p["n"] for p in places}
    links = [[num[l["a"]], num[l["b"]]] for l in w.all("SELECT a,b FROM links WHERE known=1") if l["a"] in num and l["b"] in num]
    return dict(places=[dict(n=p["n"], name=p["name"], x=p["x"], y=p["y"], vx=p["vx"], vy=p["vy"], kind="hamlet" if p["kind"] == "village" and abs(p["x"]) + abs(p["y"]) > 1 else p["kind"], here=p["id"] == w.here) for p in places], links=links)


def log(w, limit=400):
    rows = w.all("SELECT speaker,kind,text,minute FROM lines WHERE visible=1 AND id>? ORDER BY id DESC LIMIT ?", lives.since(w), limit)[::-1]
    return [dict(speaker=r["speaker"], kind=r["kind"], text=r["text"]) for r in rows]


def almanac(w):
    return book.read(w)
