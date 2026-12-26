"""Odrun's shop is a poor one. Worlds begun before that was settled had a pole lathe and a long shell auger in it.

There they turn out to be lent. The people of the shop know it from the start, and the two things go back to their owner
the first time the player is not there to see it, so that nothing vanishes in front of anybody and nothing already said becomes untrue."""
import json
import zlib
from pathlib import Path

from . import social

LENT = ("pole lathe", "long shell auger")
NOW = ("The pole lathe and the long shell auger are not the shop's. A turner at Askham lent them, and the Askham carrier is to fetch them back the next time he passes. "
       "The shop is too poor to own such things. If anyone counts on using them, say so; otherwise there is no need to bring it up.")
GONE = "The pole lathe and the long shell auger were only lent, by a turner at Askham. The carrier has fetched them back, and the shop is too poor to own such things."
FACT = "The turner at Askham has had his lathe and long auger back from the woodshop."
WRITTEN = dict(npcs=("persona", "sched", "rest_sched"), places=("description",), lore=("objective_truth", "specialist_knowledge"), recipes=("name", "output", "note"))


def _pairs():
    return json.loads(zlib.decompress((Path(__file__).parent / "shop.bin").read_bytes()))  # packed, since some of it is not for the player to read


def _swap(t, pairs):
    for a, b in pairs:
        t = t.replace(a, b)
    return t


def _private(w, change):
    for n in w.all("SELECT id, private FROM npcs WHERE id IN ('odrun', 'tam')"):
        w.x("UPDATE npcs SET private=? WHERE id=?", json.dumps(change(json.loads(n["private"]))), n["id"])


def old(w):
    return w.get("lent") is None


def upgrade(w):
    """Mark a world as looked at, and in an older one let the shop's people know whose the two things are."""
    due = bool(w.val("SELECT 1 FROM items WHERE holder_id='shop' AND name=? AND kind='fixture'", LENT[0]))
    w.set("lent", due)
    if due:
        _private(w, lambda p: p + [NOW])


def fetch(w):
    """The carrier comes for them while the player is somewhere else. He cannot take what the player has walked off with, so then he waits."""
    if not w.get("lent") or w.here in ("shop", "loft", "yard") or w.val("SELECT 1 FROM items WHERE holder_type='player' AND qty>0 AND name IN (?,?)", *LENT):
        return
    w.set("lent", False)
    pairs = _pairs()
    _private(w, lambda p: [GONE if t == NOW else _swap(t, pairs) for t in p])
    for table, columns in WRITTEN.items():
        for r in w.all(f"SELECT rowid AS _r,* FROM {table}"):
            for c in columns:
                if _swap(r[c], pairs) != r[c]:
                    w.x(f"UPDATE {table} SET {c}=? WHERE rowid=?", _swap(r[c], pairs), r["_r"])
    w.set("almanac", _swap(w.get("almanac"), pairs))
    w.x("UPDATE recipes SET tools=?, hours=5 WHERE id='bowl'", json.dumps(["gouge", "shape"]))
    for j in w.all("SELECT id, name, output FROM projects WHERE recipe='bowl' AND status='open'"):  # one already begun is finished by hand
        w.x("UPDATE projects SET tools=?, name=?, output=? WHERE id=?", json.dumps(["gouge", "shape"]), _swap(j["name"], pairs), _swap(j["output"], pairs), j["id"])
    w.x("UPDATE items SET name='bowl gouge' WHERE name='turning gouge' AND owner='tam'")
    w.x("DELETE FROM items WHERE owner='odrun' AND holder_type='place' AND name IN (?,?)", *LENT)
    social.add_fact(w, FACT, 0, [n for n in ("odrun", "tam") if w.npc(n)["doing"] != "dead"])
