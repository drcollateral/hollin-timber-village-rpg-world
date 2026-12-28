"""No two animals are the same size, and every bone has a quality of its own."""
import json
import re

import pytest

from conftest import act
from game import bodies, craft, gear, rules
from test_catching import dice, do, near  # noqa: F401
from test_hunting import flat  # noqa: F401
from test_plucking import have, kill, knife  # noqa: F401

BYHAND = ("every bone of one bird, unbroken, without the feet and bill. Length and width at the middle, in inches: 2 lower leg 9 3/4 by 1/4; 2 upper leg 11 by 1/4; 2 thigh 3 1/8 by 5/16; 2 hand 3 1/4; "
          "19 neck bones, longest 2 1/4; the rest small or flat. Quality: upper leg left fine, right crude; lower leg left plain, right good; thigh left good, right good; wing hand left good, right plain; "
          "breastbone plain; hip and lower back poor; neck bones 1 crude, 4 poor, 9 plain, 4 good, 1 fine; ribs 2 crude, 4 poor, 4 plain, 4 good")


def animal(name="flamingo", size=2, meat=2, hide=""):
    return dict(id="b1", name=name, size=size, meat=meat, hide=hide)


def item(w, name):
    return w.one("SELECT * FROM items WHERE name=? AND qty>0 ORDER BY id DESC", name)


def test_they_differ_within_what_is_natural(world):
    legs = [bodies.bones(world, animal(), bodies.grown(world, "x", i), i)["L"]["upper leg"][0] for i in range(400)]
    assert 10.45 <= min(legs) < 10.8 and 11.7 < max(legs) <= 12.05 and len(set(legs)) > 60
    assert all(round(L["lower leg"][0] / L["upper leg"][0], 2) == .89 for L in [bodies.bones(world, animal(), .4, 1)["L"]])


def test_most_bones_are_plain_and_few_are_fine(world):
    q = [t for i in range(300) for t in bodies.bones(world, animal(), 0, i)["Q"]["upper leg"].values()]
    share = [q.count(t) / len(q) for t in range(9)]
    assert .02 < share[0] < .09 and .37 < share[2] < .53 and .04 < share[4] < .13 and not sum(share[5:])
    assert any(a["left"] != a["right"] for a in [bodies.bones(world, animal(), 0, i)["Q"]["upper leg"] for i in range(9)])


@pytest.mark.parametrize("name,size,has,lacks", [("grey wader", 1, "breastbone", ""), ("hill goat", 2, "lower hind leg", "wishbone"), ("marsh adder", 1, "ribs", "thigh"), ("bog tortoise", 1, "shell", "ribs"), ("big stag", 3, "lower jaw", "")])
def test_every_kind_has_the_bones_it_should(world, name, size, has, lacks):
    rec = bodies.bones(world, animal(name, size, hide="feathers" if name == "grey wader" else "skin"), 0, 1)
    assert has in rec["Q"] and lacks not in rec["Q"] and set(rec["L"]) <= set(rec["Q"])


def test_a_crab_has_none(world):
    assert bodies.bones(world, animal("river crab", 1), 0, 1) is None


def test_what_is_written_can_be_read_again(world):
    for a in (animal(), animal("hill goat", 2, hide="skin"), animal("teal", 1)):
        rec = bodies.bones(world, a, .3, a["name"])
        back = bodies.read(bodies.tell(rec), a["name"])
        assert {b: sorted(q) if isinstance(q, list) else q for b, q in rec["Q"].items()} == {b: sorted(q) if isinstance(q, list) else q for b, q in back["Q"].items()}
        assert all(abs(back["L"][b][0] - v[0]) <= 1 / 16 for b, v in rec["L"].items())


def test_taken_apart_it_gives_everything_and_uses_nobody_mentions(knife, monkeypatch):  # noqa: F811
    dice(monkeypatch, 5)
    ref = kill(knife)
    c = do(knife, act("butcher", ref, detail="cut up"))
    for name in ("raw flamingo", "set of flamingo bones", "flamingo bill", "pair of flamingo feet", "bundle of flamingo feathers"):
        assert have(knife, name), name
    assert "Put by with it: the bones" in c.text and not re.search(r"\b(could|useful|good for|make|flute|needle|dart)\b", c.text.replace("feathers make", ""))
    for name in ("flamingo bill", "pair of flamingo feet", "bundle of flamingo feathers"):
        assert craft.quality(knife, item(knife, name)) in range(5) and "inch" in item(knife, name)["notes"]


@pytest.mark.parametrize("words,left,whole", [("take off the feet and bill", {"flamingo bill", "pair of flamingo feet"}, True), ("cut off the feet", {"pair of flamingo feet"}, True), ("bones", {"flamingo bill", "pair of flamingo feet", "set of flamingo bones"}, False)])
def test_parts_come_off_apart_from_the_plucking(knife, monkeypatch, words, left, whole):  # noqa: F811
    dice(monkeypatch, 5)
    ref = kill(knife)
    do(knife, act("butcher", ref))
    do(knife, act("butcher", ref, detail=words))
    names = {i["name"] for i in knife.all("SELECT * FROM items WHERE qty>0 AND kind='material' AND name LIKE '%flamingo%'")} - {"bundle of flamingo feathers", "lump of flamingo fat"}
    assert names == left and bool(have(knife, "plucked flamingo")) == whole
    if whole:  # and they do not grow again
        do(knife, act("butcher", ref, detail=words))
        do(knife, act("butcher", ref, detail="cut up"))
        assert have(knife, "pair of flamingo feet") == 1 and have(knife, "flamingo bill") == 1


def test_a_big_one_gives_more(knife, monkeypatch):  # noqa: F811
    dice(monkeypatch, 5)
    got = {}
    for s in (-1, 0, 1):
        monkeypatch.setattr(bodies, "grown", lambda w, *k: s)
        knife.x("UPDATE items SET qty=0 WHERE name LIKE '%flamingo%'")
        do(knife, act("butcher", kill(knife), detail="cut up"))
        rec = bodies.set_of(knife, item(knife, "set of flamingo bones"))
        got[s] = (have(knife, "raw flamingo"), have(knife, "lump of flamingo fat"), have(knife, "bundle of flamingo feathers"), rec["L"]["upper leg"][0], item(knife, "flamingo bill")["notes"])
    assert [got[s][0] for s in got] == [1, 2, 3] and [got[s][1] for s in got] == [0, 1, 2] and [got[s][2] for s in got] == [1, 1, 2]
    assert got[-1][3] < got[0][3] < got[1][3] and len({g[4] for g in got.values()}) == 3


def test_its_size_is_seen_when_it_is_met_and_goes_with_it(near, monkeypatch):  # noqa: F811
    dice(monkeypatch, 9)
    near.set("quarry", {**near.get("quarry"), "s": .8})
    c = do(near, act("catch", "q"))
    iid = near.val("SELECT MAX(id) FROM items WHERE kind='animal'")
    assert near.get("alive")[str(iid)]["s"] == .8
    do(near, act("butcher", f"i{iid}"))
    assert near.get("carcass")[str(iid)]["s"] == .8 and c
    assert bodies.word(.8) and bodies.word(-.8) and not bodies.word(.2)


# ------------------------------------------------------------ one bone out of the set
@pytest.fixture
def bones(knife, monkeypatch):  # noqa: F811
    from game.actions import make_item
    iid = make_item(knife, "set of flamingo bones", "material", [], "place", knife.here, "", "bone", notes=BYHAND)
    bodies.upgrade(knife)
    return knife, f"i{iid}"


@pytest.mark.parametrize("said,name,tier", [("left upper leg", "left upper leg bone of a flamingo", 4), ("the right upper leg bone", "right upper leg bone of a flamingo", 0), ("an upper leg bone", "left upper leg bone of a flamingo", 4),
                                            ("a neck bone", "neck bone of a flamingo", 4), ("breastbone", "breastbone of a flamingo", 2), ("one rib", "rib of a flamingo", 3)])
def test_one_bone_is_taken_out_with_its_own_quality(bones, said, name, tier):
    w, ref = bones
    do(w, act("take", ref, detail=said))
    it = item(w, name)
    assert it and craft.quality(w, it) == tier and it["holder_type"] == "player" and json.loads(it["tags"]) == ["bone"]
    if "upper leg" in name:
        assert it["notes"] == "11 inches long, 1/4 of an inch across at the middle"


def test_it_is_not_in_the_set_any_more(bones):
    w, ref = bones
    do(w, act("take", ref, detail="left upper leg"))
    do(w, act("take", ref, detail="left upper leg"))
    c = do(w, act("take", ref, detail="left upper leg"))
    assert w.val("SELECT COUNT(*) FROM items WHERE name LIKE 'left upper leg bone%'") == 1 and "upper leg right crude" in item(w, "set of flamingo bones")["notes"] and "left fine" not in item(w, "set of flamingo bones")["notes"]
    do(w, act("take", ref, detail="neck bones", quantity=19))
    assert w.val("SELECT COUNT(*) FROM items WHERE name='neck bone of a flamingo'") == 19 and "neck" not in item(w, "set of flamingo bones")["notes"] and c


def test_no_such_bone(bones):
    w, ref = bones
    c = do(w, act("take", ref, detail="antler"))
    assert "no such bone" in c.text


def test_the_whole_set_is_never_used_up_for_one_thing(bones):
    w, ref = bones
    c = do(w, act("work", ref, detail="bone peg", hours=1, materials=["bone"], tools=["carve"], minutes=60, difficulty="ordinary"))
    assert "Say which of them" in c.text and have(w, "set of flamingo bones") == 1


@pytest.mark.parametrize("bone,wood,most", [("left upper leg", 1, craft.PERFECT), ("right upper leg", -2, 2), ("breastbone", 0, craft.PERFECT)])
def test_the_bone_goes_into_what_is_made_of_it(bones, monkeypatch, bone, wood, most):
    w, ref = bones
    rolled = []
    real = rules.roll
    monkeypatch.setattr(rules, "roll", lambda w, s, bonus, dc: rolled.append((s, bonus)) or {**real(w, s, bonus, dc), "dice": [9, 9], "margin": 15, "ok": True})
    c = do(w, act("take", ref, detail=bone), act("work", ref, detail="bone peg", hours=1, materials=["bone"], tools=["carve"], minutes=600, difficulty="ordinary"))
    assert "wood" not in [s for s, _ in rolled] and f"of {craft.TIERS[{1: 4, -2: 0, 0: 2}[wood]]} quality" in c.text
    it = w.one("SELECT * FROM items WHERE name LIKE '%bone peg%' AND qty>0")
    assert it and craft.quality(w, it) <= most and not w.val("SELECT COUNT(*) FROM items WHERE qty>0 AND name LIKE ?", f"{bone}%")


# ------------------------------------------------------------ what was written by hand before
def test_what_was_written_by_hand_is_kept_to_the_letter(world):
    from game.actions import make_item
    here = world.here
    s = make_item(world, "set of flamingo bones", "material", [], "place", here, "", "bone", notes=BYHAND)
    b = make_item(world, "plucked flamingo", "food", ["food", "raw"], "npc", "peg", "pack", "", notes="a whole bird, plucked clean and gutted, skin whole, bill and feet taken off; killed on the 3rd of Nutting; "
                  "Its bones in inches: lower leg 9 5/8, upper leg 10 7/8, thigh 3 1/8, longest neck bone 2 1/8. Quality of its bones: upper leg left crude, right plain; skull good; ribs 9 plain, 4 good, 1 fine")
    f = make_item(world, "flamingo bill", "material", [], "place", here, "", "horn", notes="whole; 4 1/4 inches along the curve; crude quality")
    notes = {i: world.val("SELECT notes FROM items WHERE id=?", i) for i in (s, b, f)}
    assert bodies.old(world)
    bodies.upgrade(world)
    assert not bodies.old(world) and notes == {i: world.val("SELECT notes FROM items WHERE id=?", i) for i in notes}
    rec, bird = world.get("bones")[str(s)], world.get("body")[str(b)]
    assert rec["Q"]["upper leg"] == dict(left=4, right=0) and sorted(rec["Q"]["neck"]) == [0] + [1] * 4 + [2] * 9 + [3] * 4 + [4] and rec["L"]["wing hand"][0] == 3.25 and rec["L"]["neck"][0] == 2.25 and rec["of"] == "flamingo"
    assert bird["off"] == ["bill", "feet"] and bird["bones"]["L"]["upper leg"][0] == 10.875 and bird["bones"]["Q"]["upper leg"] == dict(left=0, right=2) and bird["s"] == -.5
    assert craft.quality(world, world.one("SELECT * FROM items WHERE id=?", f)) == 0


def test_and_those_are_the_ones_that_come_out(knife):  # noqa: F811
    from game.actions import make_item
    b = make_item(knife, "plucked flamingo", "food", ["food", "raw"], "place", knife.here, "", "", notes="a whole bird, bill and feet taken off; killed on the 3rd; Its bones in inches: upper leg 10 7/8. Quality of its bones: upper leg left crude, right fine; skull good")
    bodies.upgrade(knife)
    do(knife, act("butcher", f"i{b}", detail="cut up"))
    rec = bodies.set_of(knife, item(knife, "set of flamingo bones"))
    assert rec["Q"] == {"upper leg": dict(left=0, right=4), "skull": [3]} and not have(knife, "flamingo bill") and have(knife, "raw flamingo") == 2


def test_an_older_kill_is_left_as_it_was(knife):  # noqa: F811
    ref = kill(knife)
    d = knife.get("carcass")
    knife.set("carcass", {k: {a: b for a, b in v.items() if a != "s"} for k, v in d.items()})
    assert bodies.own(knife, knife.one("SELECT * FROM items WHERE id=?", int(ref[1:])), knife.get("carcass")[ref[1:]]) == 0


def test_a_stack_split_keeps_it(bones):
    w, ref = bones
    gear.copy(w, int(ref[1:]), 99999)
    assert w.get("bones")["99999"] == w.get("bones")[ref[1:]]


@pytest.mark.parametrize("x,said", [(10.875, "10 7/8"), (11, "11"), (.25, "1/4"), (3.26, "3 1/4"), (0, "0")])
def test_read_off_a_rule(x, said):
    assert bodies.inches(x) == said
