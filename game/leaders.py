"""Those who lead a town's guards, porters and the like: the first, the second and the third of each. The Round Table writes them as it writes everybody of note, a group at a time, once."""
import json
from typing import Literal

from pydantic import BaseModel, Field

from . import crowd, rules, table

D = json.dumps


class Officer(table.Person):
    rank: Literal["first", "second", "third"] = Field(description="who gives the orders, who stands next to them, and who comes after")


class Holder(BaseModel):
    name: str = Field(description="full name, exactly as given, of somebody already living here")
    rank: Literal["first", "second", "third"]


class RanksPacket(BaseModel):
    title: str = Field(description="what the group calls itself, two to five plain words, e.g. 'the quay watch'")
    already: list[Holder] = Field(description="ranks that somebody already living here plainly holds, going by what is written of them. Usually empty. Never give that rank to anybody new")
    people: list[Officer] = Field(description="one for each rank that nobody holds yet")
    goods: list[table.Goods] = Field(description="only for a caravan: three to six things it sells. Otherwise empty")
    wants: str = Field(description="what the group is after in this town, one plain sentence that any member would say aloud")
    against: str = Field(description="whom or what it is at odds with here, and over what, one plain sentence that any member would say aloud")
    grumble: str = Field(description="what those at the bottom say of the ones who lead them, one sentence")
    known_here: list[str] = Field(description="two or three things people of the town say about the group, one of them wrong")


SEAT = table.WORLD + """

You are the Chronicler, and write those who lead one group of ordinary working people in a town: the first, the second and the third. They are people before they are ranks. They came to it by different roads, differ in how the thing ought to be run, and each has something they are not telling the other two; that goes in 'private', and how they see one another in 'thinks_of', by full name. Nobody is a tyrant or a saint. What the group wants is small and matters: dues, hours, a gate, a pitch, water, who is asked first.
Everything they want or quarrel over must fit what is already true of the town."""
TITLES = dict(guards="the guards who keep the peace", porters="the porters", boatmen="the hands who work other people's boats", hawkers="the hawkers", labourers="the day labourers", caravaners="a caravan that comes to this town every few weeks, stops a day or two and goes on")


def brief(w, key, g):
    p, sort = w.place(key), g.rstrip("12")
    ids = D(sorted(w.near(1, key)))
    folk = w.all("SELECT name,age,trade,persona,wants FROM npcs WHERE home IN (SELECT value FROM json_each(?)) AND id NOT LIKE 'crowd%'", ids)
    lore = [x["text"] for x in w.all("SELECT text FROM area_lore WHERE place_id IN (SELECT value FROM json_each(?)) LIMIT 40", ids)] + table.spoken_of(w, p)
    others = [f"{x['title']}: they want this: {x['wants']} And: {x['against']}" for x in crowd.town(w, key)[1]["ranks"].values()]
    L = ["[THE TOWN] " + " ".join(f"{q['name']}: {q['description']}" for q in (w.place(x) for x in sorted(w.near(1, key))) if q)[:6000]]
    if folk:
        L.append("[ALREADY LIVING HERE, and not to be changed] " + " ".join(f"{n['name']}, {n['age']}, {n['trade']}. {n['persona']} Wants: {n['wants']}" for n in folk[:40]))
    if lore:
        L.append("[KNOWN OR SAID OF IT, and must stay true]\n" + "\n".join(f"- {x}" for x in lore))
    if others:
        L.append("[OTHER GROUPS HERE, whom this one has to live with]\n" + "\n".join(f"- {x}" for x in others))
    L.append("[NAMES IN USE] " + ", ".join(sorted(table.names_near(w, p))))
    L.append("[PRICES, for measure, in copper; 100 to the silver, 100 silver to the gold] a day's work 40; a meal 8; a knife 110; a blanket 220")
    L.append(f"The group is {TITLES[sort]}. Most of them are much alike: {crowd.SORTS[sort]['self']} Write the first, the second and the third of them." + (" They are not from here." if sort == "caravaners" else ""))
    return "\n\n".join(L)


WHY = dict(RANKS="The first, the second and the third must each be held once, by somebody new or by somebody already living here under their exact name.", GROUP_WORDS="title, wants, against and grumble must each be filled, and short; known_here has two or three entries.", GROUP_GOODS="Three to six goods for a caravan, and none for anybody else.")


def check(w, key, d):
    bad, p = set(), w.place(key)
    if table.BANNED.search(" ".join(table._texts(d)).lower()):
        bad.add("WORDING")
    if any(len(t) > 700 for t in table._texts(d)):
        bad.add("TOO_LONG")
    t = crowd.town(w, key)[1] if p else None
    if not t or d.get("group") in t["ranks"]:
        return sorted(bad | {"PLACE_CLOSED"})
    held = [w.one("SELECT id FROM npcs WHERE lower(name)=lower(?) AND doing<>'dead' AND home IN (SELECT value FROM json_each(?))", x["name"], D(sorted(w.near(1, key)))) for x in d["already"]]
    if sorted(x["rank"] for x in d["people"] + d["already"]) != ["first", "second", "third"] or not all(held) or any(x["age"] < 18 for x in d["people"]):
        bad.add("RANKS")
    if not 3 <= len(d["title"]) <= 50 or not 2 <= len(d["known_here"]) <= 3 or any(not 10 <= len(d[k]) <= 300 for k in ("wants", "against", "grumble")):
        bad.add("GROUP_WORDS")
    if not (3 <= len(d["goods"]) <= 6 if d["group"].startswith("caravaners") else not d["goods"]):
        bad.add("GROUP_GOODS")
    return sorted(bad | table.check_people(w, p, dict(people=d["people"], goods=d["goods"], happenings=[], details=[]), 0))


def put(w, k, key, d):
    """Into the world: each where the group is mostly to be found, and known to all of it."""
    d = {**d, "things": [], "happenings": []}
    t, sort = w.get("towns")[key], d["group"].rstrip("12")
    spots = [q["id"] for q in (w.place(x) for x in sorted(w.near(1, key))) if q and not q["indoor"] and sort in crowd.sorts(w, q)] or [key]
    post = {x["name"]: key if sort == "caravaners" else rules.rng(w, "post", key, d["group"], x["rank"]).choice(spots) for x in d["people"]}

    def day(x):
        at = post[x["name"]]
        return f"6 {at} up and about; 8 {at} {table.clean(x['morning'])}; 12 {at} at a meal; 13 {at} {table.clean(x['afternoon'])}; 18 {at} {table.clean(x['evening'])}; 22 {at} asleep"
    ids = table.put_people(w, k, d, lambda x: post[x["name"]], day)
    table.put_things(w, k, d, ids, key, lambda x: key)
    names = {x["rank"]: x["name"] for x in d["people"] + d["already"]}
    t["ranks"][d["group"]] = dict(packet=k, title=d["title"], wants=d["wants"], against=d["against"], grumble=d["grumble"], names=names, days={ids[x["name"].lower()]: [day(x)] * 2 for x in d["people"]})
    w.set("towns", {**w.get("towns"), key: t})
    for x in d["known_here"]:
        table._add(w, k, "area_lore", dict(place_id=key, text=x))


def due(w, box):
    """Who is to be written next. What has been tried twice is let be, and does not hold up the rest."""
    return crowd.wanting(w, lambda key, g: box.con.execute("SELECT COUNT(*) FROM packets WHERE place=? AND kind=?", (key, g)).fetchone()[0] >= 2)
