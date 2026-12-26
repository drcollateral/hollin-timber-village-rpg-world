"""People who come into the world because somebody spoke of them.

Nothing here decides that anyone is wanted or where. A villager who honestly knows of a person says so, and from then on that person is
really there, with their own purse and their own mind. A villager who is lying or guessing only talks, and then there is nobody."""
from . import rules

SPARE = ("Merrin Holt", "Avery Lund", "Robin Sayle", "Jocelyn Marsh", "Linnet Crane", "Ellis Thorne", "Marlow Pike", "Sorrel Venn", "Hollis Wray", "Wren Aldous")


def places(w):
    """Where a person could be found: settled places the player has heard how to reach."""
    return w.all("SELECT id,name FROM places WHERE known=1 AND kind IN ('hamlet','town') ORDER BY id")


def told_of(w, teller, s):
    want = s.place.strip().lower().removeprefix("the ")
    spot = next((p for p in places(w) if want in (p["id"], p["name"].lower().removeprefix("the "))), None)
    if not spot or not s.about.strip():
        return "You cannot place this person well enough to send anybody to them. Say only what you would say of a thing half heard."
    name = " ".join(s.name.split())[:40]
    old = w.one("SELECT * FROM npcs WHERE lower(name)=lower(?)", name) if name else None
    if old:
        return f"{old['name']} is somebody people already know of. Say what you know."
    if not name:
        taken = {n["name"] for n in w.all("SELECT name FROM npcs")}
        name = next((n for n in SPARE if n not in taken), f"Stranger {len(taken)}")
    nid = f"told{w.val('SELECT COUNT(*) FROM npcs')}"
    until = w.minute + s.days * 1440 if s.days > 0 else 0
    trade, about = s.trade.strip() or "a stranger here", s.about.strip()
    sched = f"6 {spot['id']} up and about; 12 {spot['id']} at a meal; 13 {spot['id']} about their own business; 19 {spot['id']} sitting with company; 22 {spot['id']} asleep"
    stay = "You live there." if not until else f"You are only staying there, and leave after {rules.stamp(w, until)}."
    w.x("INSERT INTO npcs(id,name,age,pronouns,trade,roles,home,look,epithet,persona,voice,wants,private,bounds,sched,rest_sched,variants,talk,is_local,coin,known_name,knows_player,place,doing) "
        "VALUES(?,?,?,?,?,'[]',?,?,?,?,?,?,'[]',?,?,?,'[]',5,0,?,0,0,?,'about their own business')",
        nid, name, max(14, min(85, s.age or 40)), s.pronouns, trade, spot["id"], f"Looks what they are: {trade}.", f"{trade}, not from here" if not trade.startswith("a stranger") else trade,
        f"{about} {stay} You are an ordinary person with your own business and your own opinions, and you owe this caller nothing.", "In your own way, as somebody of your trade and age would.",
        "To get on with your own affairs, on your own terms.", f"You know {spot['name']} and your own trade. Of Hollin you know the name and what carters say. You know nobody there well.",
        sched, sched, max(0, min(600, s.purse)), spot["id"])
    if s.can_teach.strip():
        w.set("skilled", {**w.get("skilled", {}), nid: s.can_teach.strip()})
    if until:
        w.set("leaving", {**w.get("leaving", {}), nid: until})
    return f"This person is real, and you know of them: {name}, {trade}, at {spot['name']}. {about} Tell it as you would, no more exactly than you would know it."


def depart(w):
    """Visitors go home when they said they would."""
    left = w.get("leaving", {})
    gone = [n for n, t in left.items() if w.minute >= t]
    for n in gone:
        w.x("UPDATE npcs SET place='', doing='gone', home='', sched='0 gone away', rest_sched='0 gone away', held_until=? WHERE id=?", 10 ** 12, n)
        del left[n]
    if gone:
        w.set("leaving", left)
