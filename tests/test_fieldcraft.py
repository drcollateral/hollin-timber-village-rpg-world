"""Woodcraft is called fieldcraft now. A save from before comes through with its level, its practice and the day's tries as they were."""
import json
from pathlib import Path

from game import build, craft, lives, rules, skills, table
from game.db import World


def everything(w):
    return {t: w.all(f"SELECT rowid AS _r,* FROM {t} ORDER BY rowid") for t in ("meta", "places", "npcs", "items", "lines", "journal", "recipes", "projects")}


def older(w):
    """The same save, as it was before the name was changed."""
    me = w.me
    me["skills"]["fieldcraft"], me["practice"] = 4, {"fieldcraft": 23.5, "notice": 4}
    w.set("player", me)
    w.set("tried", {"day": 2, "fieldcraft": 3})
    w.set("jobs", [dict(id=1, skill="fieldcraft", work="talk of fieldcraft")])
    w.x("INSERT INTO lines(turn,minute,place,speaker,kind,text,visible) VALUES(1,1,'shop','','roll','Creeping nearer: woodcraft, 5+5',1)")
    w.commit() if w.con.in_transaction else None
    now = everything(w)
    for t, c in skills.HELD:
        w.x(f"UPDATE {t} SET {c}=replace({c}, '\"fieldcraft\"', '\"woodcraft\"')")
    return now


def test_a_save_from_before_comes_through_unchanged_but_for_the_name(world, tmp_path):
    path = tmp_path / "world.db"
    now = older(world)
    assert "fieldcraft" not in world.me["skills"] and world.me["skills"]["woodcraft"] == 4 and skills.old(world)
    world.con.close()
    w = World(path)
    assert w.me["skills"]["fieldcraft"] == 4 and w.me["practice"] == {"fieldcraft": 23.5, "notice": 4} and w.get("tried") == {"day": 2, "fieldcraft": 3}
    assert "woodcraft" not in w.me["skills"] and list(w.me["skills"]) == list(json.loads(next(r["value"] for r in now["meta"] if r["key"] == "player"))["skills"])
    assert everything(w) == now and not skills.old(w)  # what was told at the time is left as it was told
    assert [x["done"] for x in craft.skills(w) if x["name"] == "fieldcraft"] == [39]  # 23.5 hours of 60
    w.con.close()
    w = World(path)
    assert everything(w) == now
    w.con.close()


def test_a_packet_written_before_is_read_with_the_new_name():
    d = dict(details=[dict(text="An old woman's woodcraft.", skill="woodcraft", dc=12)])
    assert skills.packet(d) == dict(details=[dict(text="An old woman's woodcraft.", skill="fieldcraft", dc=12)]) and skills.packet(None) is None
    box = table.Box(":memory:")
    k = box.add("shop", "detail", "ready", "", d)
    assert next(p for p in box.ready() if p["id"] == k)["body"]["details"][0]["skill"] == "fieldcraft" == box.read(k)["body"]["details"][0]["skill"]


def test_the_old_name_is_nowhere_in_the_game():
    root = Path(build.__file__).parent
    assert '"woodcraft"' not in json.dumps(build.load_seed()) and "woodcraft" not in (root / "trades.json").read_text(encoding="utf8")
    assert "fieldcraft" in lives.SKILLS and "fieldcraft" in rules.SKILLS
    assert [p.name for p in root.glob("*.py") if "woodcraft" in p.read_text(encoding="utf8")] == ["skills.py"]
