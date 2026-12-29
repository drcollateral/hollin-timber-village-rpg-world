"""SQLite storage. All hidden truth lives here and is read only by the engine."""
import hashlib
import json
import re
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE places(id TEXT PRIMARY KEY, name TEXT, kind TEXT, x REAL, y REAL, vx REAL, vy REAL,
  known INT, visited INT DEFAULT 0, indoor INT, tags TEXT, description TEXT, details TEXT);
CREATE TABLE links(id INTEGER PRIMARY KEY, a TEXT, b TEXT, minutes INT, kind TEXT, known INT, hidden_dc INT, label_ab TEXT, label_ba TEXT);
CREATE TABLE npcs(id TEXT PRIMARY KEY, name TEXT, age INT, pronouns TEXT, trade TEXT, roles TEXT, home TEXT, look TEXT,
  epithet TEXT, persona TEXT, voice TEXT, wants TEXT, private TEXT, bounds TEXT, sched TEXT, rest_sched TEXT, variants TEXT,
  talk INT, is_local INT, coin REAL DEFAULT 240, known_name INT, knows_player INT,
  place TEXT, doing TEXT, held_until INT DEFAULT 0, seeded_at INT DEFAULT 0);
CREATE TABLE secrets(id INTEGER PRIMARY KEY, npc_id TEXT, text TEXT, sens INT);
CREATE TABLE items(id INTEGER PRIMARY KEY, name TEXT, kind TEXT, tags TEXT, holder_type TEXT, holder_id TEXT, slot TEXT,
  rest_type TEXT, rest_id TEXT, rest_slot TEXT, owner TEXT, material TEXT, qty REAL DEFAULT 1, cond INT DEFAULT 100, notes TEXT, hidden INT DEFAULT 0, inside INT DEFAULT 0,
  litres REAL DEFAULT 0, salt REAL DEFAULT 0, foul REAL DEFAULT 0, holds REAL DEFAULT 0);
CREATE TABLE lore(entry_id TEXT PRIMARY KEY, category TEXT, title TEXT, keywords TEXT, objective_truth TEXT, hollin_common_knowledge TEXT,
  specialist_roles TEXT, specialist_knowledge TEXT, distance_from_woodshop_miles REAL, discovered_by_player INT, place_id TEXT);
CREATE TABLE relations(a TEXT, b TEXT, trust REAL, debt REAL, note TEXT, PRIMARY KEY(a,b));
CREATE TABLE facts(id INTEGER PRIMARY KEY, text TEXT, sens INT, about TEXT, minute INT);
CREATE TABLE fact_holders(fact_id INT, npc_id TEXT, from_npc TEXT, minute INT, PRIMARY KEY(fact_id,npc_id));
CREATE TABLE lines(id INTEGER PRIMARY KEY, turn INT, minute INT, place TEXT, speaker TEXT, kind TEXT, text TEXT, visible INT, embedding BLOB);
CREATE TABLE witness(line_id INT, npc_id TEXT, version TEXT, PRIMARY KEY(line_id,npc_id));
CREATE INDEX witness_npc ON witness(npc_id, line_id);
CREATE TABLE inner_life(id INTEGER PRIMARY KEY, npc_id TEXT, turn INT, minute INT, text TEXT);
CREATE TABLE memories(id INTEGER PRIMARY KEY, npc_id TEXT, minute INT, kind TEXT, text TEXT, embedding BLOB);
CREATE INDEX mem_npc ON memories(npc_id);
CREATE TABLE journal(id INTEGER PRIMARY KEY, tab TEXT, title TEXT, body TEXT, minute INT);
CREATE TABLE prices(id TEXT PRIMARY KEY, name TEXT, kind TEXT, copper REAL, place TEXT, seller TEXT, stock INT, tags TEXT, known INT, material TEXT);
CREATE TABLE offers(id INTEGER PRIMARY KEY, npc_id TEXT, ref TEXT, label TEXT, copper REAL, minute INT, open INT DEFAULT 1);
CREATE TABLE recipes(id TEXT PRIMARY KEY, name TEXT, hours REAL, dc INT, dc_unknown INT, materials TEXT, tools TEXT, output TEXT, known INT, teachers TEXT, sell REAL, note TEXT);
CREATE TABLE projects(id INTEGER PRIMARY KEY, name TEXT, recipe TEXT, hours REAL, done REAL DEFAULT 0, dc INT, quality INT DEFAULT 0,
  tools TEXT, output TEXT, material TEXT, place TEXT, status TEXT DEFAULT 'open', owner TEXT);
CREATE TABLE hazards(id TEXT PRIMARY KEY, rule TEXT, level REAL DEFAULT 0, onset INT DEFAULT 0, streak INT DEFAULT 0, last_day INT DEFAULT -1);
CREATE TABLE events(id TEXT PRIMARY KEY, spec TEXT, last_day INT DEFAULT -99);
CREATE TABLE planned(id INTEGER PRIMARY KEY, event_id TEXT, minute INT, tries INT DEFAULT 0, done INT DEFAULT 0);
CREATE TABLE usage(model TEXT PRIMARY KEY, calls INT, input INT, cache_write INT, cache_read INT, output INT);
"""
# Added since the first version. An older saved world gets them the first time it is opened.
ADDED = """
CREATE TABLE IF NOT EXISTS beasts(id TEXT PRIMARY KEY, name TEXT, size INT, tags TEXT, wary INT, fierce INT, meat INT, hide TEXT, hours TEXT, known INT, area TEXT);
CREATE TABLE IF NOT EXISTS plants(id TEXT PRIMARY KEY, name TEXT, looks TEXT, tags TEXT, months TEXT, dc INT, use TEXT, power INT, known INT, area TEXT);
CREATE TABLE IF NOT EXISTS area_lore(id INTEGER PRIMARY KEY, place_id TEXT, text TEXT);
CREATE TABLE IF NOT EXISTS encyclopedia(id INTEGER PRIMARY KEY, title TEXT, kind TEXT, text TEXT, place_id TEXT, known INT DEFAULT 0);
CREATE TABLE IF NOT EXISTS packet_rows(packet INT, tab TEXT, row_id INT);
"""


class World:
    """Thin helper around one SQLite connection."""

    def __init__(self, path):
        self.con = sqlite3.connect(str(path), isolation_level=None, check_same_thread=False)
        self.con.row_factory = sqlite3.Row
        # The memory search index sits beside the world and out of the saves: it is large, and can always be made again from the text.
        self.con.execute("ATTACH ? AS idx", (":memory:" if str(path) == ":memory:" else str(Path(path).with_suffix(".index")),))
        self.con.execute("CREATE TABLE IF NOT EXISTS idx.vectors(k TEXT PRIMARY KEY, embedding BLOB) WITHOUT ROWID")
        self.con.create_function("textkey", 1, lambda t: hashlib.sha256((t or "").encode()).hexdigest()[:24], deterministic=True)
        self.has_vec = False
        try:
            import sqlite_vec
            self.con.enable_load_extension(True)
            sqlite_vec.load(self.con)
            self.con.enable_load_extension(False)
            self.has_vec = True
        except Exception:
            pass  # some Python builds cannot load extensions; vectors.py falls back to numpy
        if self.val("SELECT 1 FROM main.sqlite_master WHERE name='meta'") and self.get("player"):
            from . import bodies, carry, coins, crafts, life, looks, parts, regard, shop, skills, water
            money, rows = coins.old(self), not self.val("SELECT 1 FROM main.sqlite_master WHERE name='packet_rows'")
            bags = not self.val("SELECT 1 FROM pragma_table_info('items') WHERE name='inside'")
            if money or rows or water.old(self) or regard.old(self) or bags or not self.get("makers") or self.get("neighbours") is None or shop.old(self) or parts.old(self) or bodies.old(self) or crafts.old(self) or life.old(self) or looks.old(self) or skills.old(self):
                self.begin()
                try:
                    if skills.old(self):  # first, before anything looks for a skill by name
                        skills.rename(self)
                    if water.old(self):
                        water.upgrade(self)
                    if money:
                        coins.convert(self)
                    if rows:
                        self.upgrade()
                    self.makers()
                    if bags:
                        carry.upgrade(self)
                    if shop.old(self):
                        shop.upgrade(self)
                    if parts.old(self):
                        parts.upgrade(self)
                    if crafts.old(self):
                        crafts.upgrade(self)
                    if bodies.old(self):
                        bodies.upgrade(self)
                    if life.old(self):
                        life.upgrade(self)
                    if looks.old(self):
                        looks.leave_out(self)
                    if regard.old(self):
                        regard.upgrade(self)
                    self.commit()
                except BaseException:
                    self.rollback()
                    raise

    def makers(self):
        """Settle once how good each maker in the world is, and what they still have by them that is worth keeping."""
        from . import build, callings, craft
        if not self.get("makers"):
            self.set("makers", build.load_seed()["makers"])
            craft.years_past(self)
        if self.get("neighbours") is None:
            callings.known_at_home(self)

    def upgrade(self):
        """Bring a world up to the present rules without changing anything that has happened in it."""
        from . import build, crafts, lives, wild
        for q in ADDED.split(";"):
            if q.strip():
                self.x(q)
        wild.base(self)
        me = self.me
        me["skills"] = {**{k: 0 for k in lives.SKILLS if k not in crafts.ALL + (crafts.OVER,)}, **me["skills"]}
        if not self.get("begun") and self.turn == 0:
            me["pronouns"] = "she/her"
        self.set("player", me)
        self.set("public_prices", [p["id"] for p in build.load_seed()["prices"] if p["known"]])
        self.set("shop_hand", True)
        for nid, looks in lives.STRANGERS.items():
            self.x("UPDATE npcs SET epithet=? WHERE id=? AND epithet=''", looks, nid)

    def x(self, sql, *a):
        return self.con.execute(sql, a)

    def all(self, sql, *a):
        return [dict(r) for r in self.con.execute(sql, a)]

    def one(self, sql, *a):
        r = self.con.execute(sql, a).fetchone()
        return dict(r) if r else None

    def val(self, sql, *a):
        r = self.con.execute(sql, a).fetchone()
        return r[0] if r else None

    def get(self, key, default=None):
        v = self.val("SELECT value FROM meta WHERE key=?", key)
        return default if v is None else json.loads(v)

    def set(self, key, value):
        self.x("INSERT INTO meta VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", key, json.dumps(value))

    def begin(self):
        self.x("BEGIN IMMEDIATE")

    def commit(self):
        self.x("COMMIT")

    def rollback(self):
        if self.con.in_transaction:
            self.x("ROLLBACK")

    # -- shorthand for things everybody asks for
    @property
    def minute(self):
        return self.get("minute")

    @property
    def turn(self):
        return self.get("turn")

    @property
    def here(self):
        return self.get("place")

    @property
    def me(self):
        return self.get("player")

    def place(self, pid):
        p = self.one("SELECT * FROM places WHERE id=?", pid)
        if p:
            p["tags"] = json.loads(p["tags"])
            p["details"] = json.loads(p["details"])
        return p

    def near(self, miles=30, pid=None):
        """Ids of the places within so many miles, as the crow flies."""
        p = self.one("SELECT x,y FROM places WHERE id=?", pid or self.here)
        return {r["id"] for r in self.con.execute("SELECT id FROM places WHERE (x-?)*(x-?)+(y-?)*(y-?)<=?", (p["x"], p["x"], p["y"], p["y"], miles * miles))} if p else set()

    def npc(self, nid):
        return self.one("SELECT * FROM npcs WHERE id=?", nid)

    def present(self, place=None, awake=True):
        rows = self.all("SELECT * FROM npcs WHERE place=? ORDER BY id", place or self.here)
        return [r for r in rows if not awake or not asleep(r)]


def in_hollin(p):
    """Hollin's own places all stand at the middle of the map. There are other villages."""
    return p["kind"] == "village" and abs(p["x"]) < .5 and abs(p["y"]) < .5


# Day plans are written in plain words, and there is more than one way to say that somebody sleeps. Not a sleeping child, or the sleeping loft, or cloth being napped.
SLEEP = re.compile(r"((still|fast|sound|half|lightly) )*(asleep|sleeping(?! (loft|quarters|room|child|baby|dog))|sleeps|dozing|dozes|in bed|abed|snoring|nodding off|napping(?! (cloth|wool|flint))|(having|taking) (a |an )?(\w+ )?(nap|doze|sleep))\b"
                   r"|(lying|sitting|slumped|sprawled|stretched|curled|flat|propped|leaning)\b[^,;]*\b(asleep|dozing|snoring)\b|lying senseless|dead\b")


def asleep(npc):
    return bool(SLEEP.match((npc["doing"] or "").lower()))
