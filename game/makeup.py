"""What sorts of ordinary people a town is full of. It is read out of what is already written of the place: its ground, its trades, its law, who lives there, what is said of it."""
import json
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from . import callings, crowd, rules, table

D = json.dumps


class Sort(BaseModel):
    one: str = Field(description="what one of them is called: the town's own word if it has one, else the plainest everyday word, never an antique one ('street seller', not 'hawker'). Lower case, no 'a'")
    many: str = Field(description="the same for several of them")
    how_many: Literal["few", "some", "many"]
    where: list[str] = Field(description="exact names of the outdoor places of this town where they are seen at it")
    hours: Literal["by day", "early", "late", "in turns, day and night"]
    rest_days: bool = Field(description="whether they are at it on the rest day too")
    does: list[str] = Field(description="two to four things one of them is seen doing, each a few words such as 'stacking bales'")
    self: str = Field(description="what nearly all of them are like, in the second person, one to three sentences. Plain working people, no secrets")
    voice: str = Field(description="how they talk, a few words")
    wants: str = Field(description="what one of them wants of an ordinary day, a few words")
    looks: list[str] = Field(description="three or four things one of them might have on, each a few words such as 'a rope belt'")
    keeps_order: bool = Field(description="true only if the town is known to keep people whose work it is to stop fights and thieves")
    led: bool = Field(description="whether they have a first, a second and a third among them. False if they work alone, by family, by turns or by common consent")
    settles: str = Field(description="how they settle things among themselves, one plain sentence")
    belong: list[str] = Field(description="full names, exactly as given, of people already living here who are of this sort. Often empty")


class Caravan(Sort):
    every_days: int = Field(description="how many days from one coming to the next, 5 to 90. 0 if people already written are its crew, who come and go by their own days")
    stays_days: int = Field(description="how many days it stops, 1 to 6; 0 if every_days is 0")
    next_in: int = Field(description="days from today until it is next in, 0 if it is in now; keep to whatever has been said of it")


class MakeupPacket(BaseModel):
    sorts: list[Sort] = Field(description="up to four. None at all is a good answer for a small place")
    caravans: list[Caravan] = Field(description="those that come here regularly: the ones already written of, and only if there are none, at most one that the place would draw. None if none would come")


PACKET = MakeupPacket
SEAT = table.WORLD + """

You are the Surveyor. You say what sorts of ordinary, unnamed people are to be seen about a town, so that it has as many people in it as it should. You invent as little as you can. Everything must follow from what is written of the place: its ground, size and wealth, its trades, how it is ruled and settles its quarrels, who lives there and what they have been told.
Ask of each sort: would somebody who has lived here for years say 'of course'? If it is only what towns in stories have, leave it out.
- Watchmen or guards only where the place is known to keep some, or is plainly rich or strict enough to pay for it. A place that settles its own quarrels has none.
- Work comes from the ground and the trades: nobody works boats where there are none.
- A trade that one or two people already living here follow between them is theirs. Do not fill the street with more of it, unless it is plainly the work of many; then name them in 'belong'.
- A caravan crew, timetable or trader already written of is the town's caravan. Use it, name its people in 'belong', keep to its days, and add no other.
- Many sorts of people have nobody over them.
- All of them are grown people. Children are not a sort."""
WHY = dict(SORTS="At most four sorts and two caravans, no two called the same; 'one' and 'many' 3 to 40 letters in lower case; two to four 'does', three or four 'looks', and every text filled and short.", WHERE="'where' must hold exact names of outdoor places of this town.",
           BELONG="'belong' must hold exact full names of people already living here.", DOUBLED="Somebody already living here is of this very trade: leave the sort out, or name them in 'belong' if it is plainly the work of many.", NO_WATER="There is no water here for boats.",
           GROWN="Children are not a sort; leave them out.", TIMES="every_days 5 to 90 with stays_days 1 to 6 and less than every_days, and next_in less than every_days; or all three 0 with the crew named in 'belong'.")


def atlas(name):
    """What the atlas says of a town by its own name, if there is an atlas and it says anything."""
    bare, out = lambda t: re.sub(r"^the\s+", "", str(t).strip().lower()), []

    def flat(x):
        return [x] if isinstance(x, str) else [t for v in (x.values() if isinstance(x, dict) else x) for t in flat(v)] if isinstance(x, (dict, list)) else []
    for f in sorted((Path(__file__).parent.parent / "atlas").glob("book/**/*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for x in d if isinstance(d, list) else []:
            if isinstance(x, dict) and bare(x.get("name", "")) == bare(name):
                out += [t for k, v in x.items() if k not in ("slug", "name", "map", "wrong") for t in flat(v) if " " in t]
    return list(dict.fromkeys(out))


def told(w, key):
    """Everything there is to know a town by, for whoever writes of it."""
    p, near = w.place(key), [w.place(x) for x in sorted(w.near(1, key))]
    ids = D([q["id"] for q in near])
    folk = w.all("SELECT name,age,trade,persona,wants,bounds FROM npcs WHERE home IN (SELECT value FROM json_each(?)) AND id NOT LIKE 'crowd%' AND doing<>'dead'", ids)
    lore = [x["text"] for x in w.all("SELECT text FROM area_lore WHERE place_id IN (SELECT value FROM json_each(?)) LIMIT 60", ids)] + [t for q in near for t in table.spoken_of(w, q)[-12:]]
    trades = {j["name"]: j.get("knows", "") for q in near for j in callings.of_book("local", q) or []}
    out = [f"[THE TOWN, a {p['kind']}] " + " ".join(f"{q['name']} ({'indoors' if q['indoor'] else 'outdoors'}): {q['description']}" for q in near)[:9000]]
    says = [t for n in dict.fromkeys(q["name"] for q in near if not q["indoor"]) for t in atlas(n)]
    if says:
        out.append("[WHAT THE ATLAS SAYS OF IT, and must stay true] " + " ".join(says)[:7000])
    if trades:
        out.append("[TRADES FOUND HERE AND HARDLY ANYWHERE ELSE] " + "; ".join(trades))
    if folk:
        out.append("[ALREADY LIVING HERE, and not to be changed]\n" + "\n".join(f"- {n['name']}, {n['age']}, {n['trade']}. {n['persona']} Wants: {n['wants']}" for n in folk[:60])[:16000])
    if lore:
        out.append("[KNOWN OR SAID OF IT, and must stay true]\n" + "\n".join(f"- {x}" for x in dict.fromkeys(lore))[:14000])
    return out + ["[NAMES IN USE] " + ", ".join(sorted(table.names_near(w, p))), "[PRICES, for measure, in copper; 100 to the silver, 100 silver to the gold] a day's work 40; a meal 8; a knife 110; a blanket 220"]


def brief(w, key, kind):
    out = ", ".join(q["name"] for q in (w.place(x) for x in sorted(w.near(1, key))) if not q["indoor"])
    return "\n\n".join([*told(w, key), f"[ITS OUTDOOR PLACES, by exact name] {out}", f"Today is {rules.stamp(w, w.minute)}. Say what sorts of people are to be seen about this town."])


def check(w, key, d):
    p, bad = w.place(key), set()
    t = crowd.town(w, key)[1] if p else None
    if not t or "sorts" in t:
        return ["PLACE_CLOSED"]
    if table.BANNED.search(" ".join(table._texts(d)).lower()):
        bad.add("WORDING")
    near = [w.place(x) for x in sorted(w.near(1, key))]
    out = {q["name"].lower() for q in near if not q["indoor"]}
    folk = {n["name"].lower(): n["trade"].lower() for n in w.all("SELECT name,trade FROM npcs WHERE home IN (SELECT value FROM json_each(?)) AND id NOT LIKE 'crowd%' AND doing<>'dead'", D([q["id"] for q in near]))}
    wet = any("water" in q["tags"] for q in near) or re.search(r"\b(river|lake|sea|harbou?r|quay|canal|raft|boat|ferry|shore|tide)", " ".join(q["description"] for q in near).lower())
    every = d["sorts"] + d["caravans"]
    if len(d["sorts"]) > 4 or len(d["caravans"]) > 2 or len({s["one"].lower() for s in every} | {"townsperson"}) < len(every) + 1:
        bad.add("SORTS")
    for s in every:
        if any(not re.fullmatch(r"[a-z][a-z' -]{2,39}", s[k]) for k in ("one", "many")) or not 2 <= len(s["does"]) <= 4 or not 3 <= len(s["looks"]) <= 4 or any(not 3 <= len(x) <= 80 for x in s["does"] + s["looks"]) \
                or not 20 <= len(s["self"]) <= 500 or any(not 3 <= len(s[k]) <= 200 for k in ("voice", "wants", "settles")):
            bad.add("SORTS")
        if re.search(r"\b(child|children|boys?|girls?|kids?|urchins?|lads?|lasses|lass|babies|baby|orphans?|pupils?)\b", f"{s['one']} {s['many']}"):
            bad.add("GROWN")
        if not s["where"] or not {x.lower() for x in s["where"]} <= out:
            bad.add("WHERE")
        if not {x.lower() for x in s["belong"]} <= set(folk):
            bad.add("BELONG")
        if any(tr == s["one"].lower() and n not in {x.lower() for x in s["belong"]} for n, tr in folk.items()):
            bad.add("DOUBLED")
        if re.search(r"\b(boat|ferry|raft|sail)", s["one"].lower()) and not wet:
            bad.add("NO_WATER")
    for c in d["caravans"]:
        if not (5 <= c["every_days"] <= 90 and 1 <= c["stays_days"] <= min(6, c["every_days"] - 1) and 0 <= c["next_in"] < c["every_days"] if c["every_days"] else c["belong"] and not c["stays_days"]):
            bad.add("TIMES")
    return sorted(bad)


def put(w, k, key, d):
    ids, sorts = {q["name"].lower(): q["id"] for q in (w.place(x) for x in sorted(w.near(1, key))) if not q["indoor"]}, {}
    exact = {n["name"].lower(): n["name"] for n in w.all("SELECT name FROM npcs")}
    for g, s in [(f"g{i}", s) for i, s in enumerate(d["sorts"])] + [(f"c{i}", s) for i, s in enumerate(d["caravans"])]:
        sorts[g] = dict(one=s["one"], many=s["many"], slots=crowd.SLOTS[s["how_many"]], shifts=crowd.HOURS[s["hours"]], rest=s["rest_days"], does=[table.clean(x) for x in s["does"]], self=s["self"], voice=s["voice"], wants=s["wants"],
                        looks=[x.strip(" .") for x in s["looks"]], where=[ids[x.lower()] for x in s["where"]], keeps_order=s["keeps_order"], led=s["led"], settles=s["settles"], belong=[exact[x.lower()] for x in s["belong"]])
        if g[0] == "c":
            sorts[g].update(caravan=dict(every=s["every_days"], stays=s["stays_days"], first=rules.day(w.minute) + s["next_in"]), rest=True, where=sorts[g]["where"][:1])
    towns = w.get("towns")
    towns[key].update(sorts=sorts, packet=k)
    w.set("towns", towns)
    w.set("refused", [*w.get("refused", []), k])  # it leaves no rows behind it to be known by, and is not to be put in twice
