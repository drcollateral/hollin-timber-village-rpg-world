"""Who has been told the player's name. The record keeps the name everywhere; somebody who has not been told it must not find it there."""
import re

SPOKEN = re.compile(r'["\u201c][^"\u201d]*["\u201d]')


def _pattern(world, loose):
    from .table import COMMON
    full = world.me["name"]
    parts = sorted({full, *(x for x in full.split() if len(x) > 2 and x[0].isupper())}, key=len, reverse=True)
    word = lambda x: re.escape(x) if x.lower() in COMMON or not loose else f"(?i:{re.escape(x)})"  # 'will you come' does not name Will
    return re.compile(r"\b(?:" + "|".join(map(word, parts)) + r")\b")


def said(world, text):
    """Whether the player's name is said aloud in this, as a whole word: 'clever' does not give away Clev."""
    return any(_pattern(world, True).search(q) for q in SPOKEN.findall(text))


def neighbour(world, npc):
    """Whether this person has lived beside the player for years: Hollin for the first character, or wherever somebody of a local trade began."""
    return bool(npc["is_local"]) if world.get("origin", "hollin") == "hollin" else npc["id"] in world.get("neighbours", [])


def folk(world, where):
    """Everybody whose home is that place."""
    return [n["id"] for n in (world.all("SELECT id FROM npcs WHERE is_local=1 ORDER BY id") if where in ("hollin", "yard") else world.all("SELECT id FROM npcs WHERE home=? ORDER BY id", where))]


def hidden(world, npc, text):
    """The text as this person may read it: 'the stranger' for the name, except inside words they heard said."""
    if npc["knows_player"] or neighbour(world, npc):
        return text
    who, lines = _pattern(world, False), []
    for line in text.split("\n"):  # line by line, so that one stray quotation mark cannot spoil the rest
        out, at = [], 0
        for q in SPOKEN.finditer(line):
            out += [who.sub("the stranger", line[at:q.start()]), q[0]]
            at = q.end()
        lines.append("".join(out) + who.sub("the stranger", line[at:]))
    return "\n".join(lines)
