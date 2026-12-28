"""Feats: once in a life, decided by what the rules settled, and never hinted at. No test here says what is on the list."""
import json
from pathlib import Path

import pytest

from conftest import act
from game import actions, craft, feats, harm, rules, view
from test_catching import flat, near, sight  # noqa: F401

SKILLS = {"woodwork", "timber", "fieldcraft", "notice", "footing", "labour", "healing", "shooting", "fighting"}
MADE_UP = [dict(id="x1", skill="fieldcraft", rank=2, name="took a wading bird by the leg in broad daylight", kind="caught", when=[["tool", "==", 0], ["light", "==", 2]]),
           dict(id="x2", skill="footing", rank=1, name="walked an hour with a heavy pack", kind="walked", when=[["minutes", ">=", 60], ["burden", ">=", 2]])]
WELL = dict(dice=[8, 9], bonus=2, total=19, dc=12, margin=7, ok=True)


@pytest.fixture
def made_up(monkeypatch):
    monkeypatch.setattr(feats, "_list", lambda: MADE_UP)


def hours(w, skill):
    return round(sum(craft.NEED[:w.me["skills"][skill]]) + w.me.get("practice", {}).get(skill, 0), 2)


def saw(w, kind="walked", r=None, **facts):
    c = actions.Ctx(w)
    feats.saw(w, c, kind, r, **facts)
    return [x for x in c.rolls if x.startswith("A feat")]


def laden(monkeypatch, n=2):
    from game import carry
    monkeypatch.setattr(carry, "burden", lambda w: n)


def test_the_list_holds_together():
    L = feats._list()
    assert len({f["id"] for f in L}) == len({f["name"] for f in L}) == len(L) >= 60
    for s in SKILLS:
        assert len({f["rank"] for f in L if f["skill"] == s}) >= 4, "a skill has too narrow a spread"
    for f in L:
        skills, facts = feats.KINDS[f["kind"]]
        assert f["skill"] in skills and 1 <= f["rank"] <= 5 and len(f["when"]) >= 2, f["id"]
        assert all(k in facts + feats.ALWAYS and t in feats.TESTS for k, t, _ in f["when"]), f["id"]


def test_the_list_cannot_be_read_by_accident():
    """Neither the list nor anything on it is in a file that can be read as it is."""
    root = Path(feats.__file__).parent.parent
    names = [f["name"].encode() for f in feats._list()]
    for p in [*root.glob("game/*"), *root.glob("tests/*.py"), *root.glob("web/*"), *root.glob("*.md"), *root.glob("*.py")]:
        if p.is_file():
            text = p.read_bytes()
            assert not any(n in text for n in names), p.name


def test_it_pays_once_and_says_so_in_one_line(world, made_up, monkeypatch):
    laden(monkeypatch)
    was = hours(world, "footing")
    said = saw(world, minutes=90, new=False)
    assert said == ["A feat: walked an hour with a heavy pack. It is worth 10 hours of practice at footing."]
    assert hours(world, "footing") == was + feats.HOURS[0]
    assert saw(world, minutes=90, new=False) == [] and hours(world, "footing") == was + feats.HOURS[0]


def test_every_condition_has_to_hold(world, made_up, monkeypatch):
    laden(monkeypatch, 1)
    assert not saw(world, minutes=90) and not world.get("feats")
    laden(monkeypatch)
    assert not saw(world, minutes=59) and not saw(world, "hired", minutes=90) and not saw(world)


def test_one_thing_done_is_one_feat_of_a_skill(world, made_up, monkeypatch):
    harder = {**MADE_UP[1], "id": "x3", "rank": 3, "name": "walked half a day with a heavy pack", "when": [["minutes", ">=", 300], ["burden", ">=", 2]]}
    monkeypatch.setattr(feats, "_list", lambda: [*MADE_UP, harder])
    laden(monkeypatch)
    assert "half a day" in " ".join(saw(world, minutes=360)) and [x["id"] for x in world.get("feats")] == ["x3"]
    assert "walked an hour" in " ".join(saw(world, minutes=360)) and len(world.get("feats")) == 2


def test_it_is_outside_the_days_three(world, made_up, monkeypatch):
    laden(monkeypatch)
    full = {"day": rules.day(world.minute), "footing": [4, 4, 4]}
    world.set("tried", full)
    assert saw(world, minutes=90) and world.get("tried") == full


def test_from_a_real_catch_with_the_dice(near, made_up, monkeypatch):  # noqa: F811
    monkeypatch.setattr(rules, "roll", lambda w, s, bonus, dc: dict(WELL))
    monkeypatch.setattr(rules, "light", lambda w, m: "daylight")
    sight(near)
    c = actions.Ctx(near)
    actions.perform(near, act("catch", "q"), c)
    said = [x for x in c.rolls if x.startswith("A feat")]
    assert said == ["A feat: took a wading bird by the leg in broad daylight. The dice: 8+9+2 against 12. It is worth 20 hours of practice at fieldcraft."]


def test_words_alone_do_nothing(world, made_up):
    """An attempt has its difficulty from a model, so it never counts."""
    c = actions.Ctx(world)
    actions.perform(world, act("attempt", detail="catch a wading bird by the leg with bare hands in daylight", skill="fieldcraft", difficulty="easy", minutes=90), c)
    assert not world.get("feats")


def test_the_journal_shows_only_what_was_done(world, made_up, monkeypatch):
    assert "feats" not in [t["id"] for t in view.journal(world)]
    laden(monkeypatch)
    saw(world, minutes=90)
    page = next(t for t in view.journal(world) if t["id"] == "feats")
    assert [e["title"] for e in page["entries"]] == ["Walked an hour with a heavy pack"]
    assert MADE_UP[0]["name"] not in json.dumps(view.journal(world)).lower()


def test_an_older_save_pays_nothing_for_the_past(world, made_up, monkeypatch):
    world.x("DELETE FROM meta WHERE key='feats'")
    was = dict(world.me["practice"]) if world.me.get("practice") else {}
    view.journal(world)
    assert (world.me.get("practice") or {}) == was
    laden(monkeypatch)
    assert saw(world, minutes=90)


def test_a_new_life_begins_with_none():
    src = (Path(feats.__file__).parent / "lives.py").read_text()
    assert "feats=[]" in src


@pytest.mark.parametrize("began,counts", [(False, True), (True, False)])
def test_only_against_somebody_who_came_at_them(world, monkeypatch, began, counts):
    seen = []
    monkeypatch.setattr(feats, "saw", lambda w, c, kind, r=None, **f: seen.append(kind))
    monkeypatch.setattr(rules, "roll", lambda w, s, bonus, dc: dict(WELL))
    n = world.one("SELECT * FROM npcs WHERE is_local=1 AND age BETWEEN 20 AND 60 AND doing<>'dead'")
    world.x("UPDATE npcs SET place=?, held_until=? WHERE id=?", world.here, world.minute + 500, n["id"])
    world.set("foe", dict(npc=n["id"], turn=world.turn, kill=False, began=began))
    harm.strike(world, "player", n["id"], None, False, actions.Ctx(world))
    assert ("defended" in seen) == counts


# ------------------------------------------------------------ what the rules see happen, through the acts themselves
@pytest.fixture
def seen(monkeypatch):
    out = {}

    def spy(w, c, kind, r=None, **f):
        assert set(feats.KINDS[kind][1]) == set(f) | (set(feats.ROLLED) if r else set()), kind
        out[kind] = f
    monkeypatch.setattr(feats, "saw", spy)
    monkeypatch.setattr(rules, "roll", lambda w, s, bonus, dc: dict(WELL))
    return out


def test_a_wound_well_tended(world, seen):
    x = harm.add_wound(world, "player", 2, "edge")
    actions.perform(world, act("tend"), actions.Ctx(world))
    assert seen["tended"]["depth"] == x["depth"] and seen["tended"]["own"] and not seen["tended"]["gone_bad"]


def test_an_animal_struck_with_the_bare_hand(near, seen):  # noqa: F811
    actions.perform(near, act("attack", "q"), actions.Ctx(near))
    assert seen["struck"]["bare"] and not seen["struck"]["charging"]


def test_a_blood_trail_followed_to_its_end(near, seen):  # noqa: F811
    near.set("quarry", None)
    near.set("trail", dict(id="b1", name="flamingo", size=2, wary=10, fierce=0, paces=20, alert=1, depth=2, place=near.here, minute=near.minute))
    actions.perform(near, act("hunt"), actions.Ctx(near))
    assert seen["tracked"]["depth"] == 2 and seen["tracked"]["hours"] > .5


def test_a_hidden_way(world, seen):
    a, b = world.here, world.val("SELECT id FROM places WHERE id<>?", world.here)
    world.x("UPDATE links SET known=1")
    world.x("INSERT INTO links(a,b,minutes,known,hidden_dc,label_ab,label_ba) VALUES(?,?,30,0,2,'a gap','a gap')", a, b)
    actions.perform(world, act("search"), actions.Ctx(world))
    assert seen["way_found"]["dc"] == 2


@pytest.fixture
def foe(world):
    n = world.one("SELECT * FROM npcs WHERE is_local=1 AND age BETWEEN 20 AND 60 AND doing<>'dead'")
    world.x("UPDATE npcs SET place=?, held_until=? WHERE id=?", world.here, world.minute + 500, n["id"])
    world.set("foe", dict(npc=n["id"], turn=world.turn, kill=False, began=False))
    return n["id"]


def test_getting_away(world, foe, seen):
    assert actions._get_away(world, actions.Ctx(world)) and "got_away" in seen


def test_a_blow_that_misses(world, foe, seen, monkeypatch):
    monkeypatch.setattr(rules, "roll", lambda w, s, bonus, dc: {**WELL, "margin": -4, "ok": False})
    harm.strike(world, foe, "player", None, False, actions.Ctx(world))
    assert seen["evaded"]["missed_by"] == 4
    seen.clear()
    world.set("foe", {**world.get("foe"), "began": True})
    harm.strike(world, foe, "player", None, False, actions.Ctx(world))
    assert not seen
