"""What an animal is like inside is settled when it is first met, and what can be seen of it is true."""
import json

import pytest

from game import actions, bodies, craft, manifest, wild
from test_bodies import item

BIRD = dict(id="tb", name="grey wader", size=2, meat=3, hide="grey feathers", tags='["open"]', wary=9, fierce=0, hours="[0, 24]", known=1, area="")


@pytest.fixture
def out(world):
    world.x("INSERT INTO beasts(%s) VALUES(%s)" % (",".join(BIRD), ",".join("?" * len(BIRD))), *BIRD.values())
    world.set("place", world.val("SELECT id FROM places WHERE kind='woods' LIMIT 1"))
    return world


def meet(w, n=0, **k):
    its = {**bodies.born(w, "tb", w.here, n), **k}
    q = dict(id="tb", name="grey wader", size=2, wary=9, fierce=0, paces=50, first=50, alert=0, depth=1, place=w.here, minute=w.minute, **its)
    w.set("quarry", q)
    return q


def test_the_same_bird_has_the_same_bones_whatever_becomes_of_it(out):
    """Killed at once or caught and killed later, plucked first or not, it is the bird it was."""
    got = []
    for way in range(3):
        k = meet(out, 7)
        c = actions.Ctx(out)
        if way == 1:
            i = actions.make_item(out, "live grey wader", "animal", ["alive"], "place", out.here, "")
            out.set("alive", {str(i): dict(id="tb", name="grey wader", depth=0, tip=0, **bodies.same(k))})
            wild.dispatch(out, out.one("SELECT * FROM items WHERE id=?", i), c)
        else:
            wild.kill(out, k, 1, c, "")
        it = item(out, "dead grey wader")
        if way == 2:
            out.set("rolls", 5)
            wild.pluck(out, it, out.get("carcass")[str(it["id"])], BIRD, c)
            wild.joint(out, out.one("SELECT * FROM items WHERE id=?", it["id"]), BIRD, c)
        else:
            wild.butcher(out, it, c, "cut up")
            if out.val("SELECT COUNT(*) FROM items WHERE id=? AND qty>0", it["id"]):
                wild.butcher(out, out.one("SELECT * FROM items WHERE id=?", it["id"]), c, "cut up")
        rec = out.get("bones")[str(item(out, "set of grey wader bones")["id"])]
        ends = [craft.quality(out, item(out, x)) for x in ("grey wader bill", "pair of grey wader feet")]
        got.append((rec["Q"], rec["L"], ends))
        out.x("UPDATE items SET qty=0 WHERE name LIKE '%grey wader%'")
    assert got[0] == got[1] == got[2]


def test_each_bird_is_its_own(out):
    assert len({json.dumps(bodies.bones(out, BIRD, 0, bodies.born(out, "tb", "x", n)["born"])["Q"]) for n in range(30)}) == 30


def test_a_thriving_one_has_better_bones_and_a_well_fed_kind_thrives(out):
    def mean(fit):
        Q = [t for n in range(80) for t in bodies.bones(out, BIRD, 0, "k", n, rec=dict(fit=fit))["Q"]["ribs"]]
        return sum(Q) / len(Q)
    assert mean(-1) + .3 < mean(0) < mean(1) - .3
    fits = {f: sum(bodies.born(out, "tb", n, fed=f)["fit"] for n in range(400)) / 400 for f in (.1, .65, 1)}
    assert fits[.1] < -.3 and abs(fits[.65]) < .12 and fits[1] > .3


def test_taken_together_they_are_as_good_as_before(out):
    Q = [t for n in range(300) if (r := bodies.born(out, "tb", n)) for t in bodies.bones(out, BIRD, r["s"], r["born"], rec=r)["Q"]["ribs"]]
    was = sum(i * g for i, g in enumerate(bodies.GRADES)) / 100
    assert abs(sum(Q) / len(Q) - was) < .1


def test_from_far_off_only_the_size_and_a_lame_leg(out):
    k = meet(out, s=.8, hurt="left lower leg", fit=1)
    assert wild.seen(out, k) == "a big one of its kind, going lame"
    near = wild.seen(out, {**k, "paces": 10})
    assert near.startswith("a big one of its kind, going lame") and "well fleshed" in near and "quality" not in near and not any(t in near.split() for t in craft.TIERS if t != "fine")
    assert "going lame" in manifest.scene(out) and "well fleshed" not in manifest.scene(out)


def test_what_is_seen_is_true(out):
    seen = {}
    for n in range(300):
        k = {**meet(out, n), "paces": 5}
        t = bodies.plumage(out, k, "feathers", k["born"])
        seen.setdefault(t, set()).add(next((x for x in ("ragged", "dull", "very fine", "sleek") if x in wild.seen(out, k)), ""))
    assert seen[0] == {"ragged"} and seen[1] == {"dull"} and seen[2] == {""} and seen[3] == {"sleek"} and seen[4] == {"very fine"}
    crooked = {**meet(out, 1), "hurt": "left upper wing", "paces": 40}
    assert "one wing crooked" in wild.seen(out, crooked) and bodies.bones(out, BIRD, 0, crooked["born"], rec=crooked)["Q"]["upper wing"]["left"] == 0


def test_dying_badly_breaks_something(out):
    k = bodies.born(out, "tb", 3)
    whole, torn = (bodies.bones(out, BIRD, 0, k["born"], rec={**k, "torn": t})["Q"] for t in (False, True))
    changed = [(b, s) for b, q in whole.items() if isinstance(q, dict) for s in q if q[s] != torn[b][s]]
    assert len(changed) <= 1 and all(torn[b][s] == 0 for b, s in changed)


def test_what_was_met_before_this_stays_as_it_was(out):
    """A carcass in an older save has no key of its own, and its bones are drawn as they always were."""
    i = actions.make_item(out, "dead grey wader", "carcass", ["carcass", "small"], "place", out.here, "", notes="clean killed")
    out.set("carcass", {str(i): dict(id="tb", torn=False, tip=0, s=0)})
    wild.butcher(out, out.one("SELECT * FROM items WHERE id=?", i), actions.Ctx(out), "bones")
    from game import rules
    rec = out.get("bones")[str(item(out, "set of grey wader bones")["id"])]
    drawn = [r.choices(range(5), bodies.GRADES, k=2) for r in (rules.rng(out, "bones", i), rules.rng(out, "bones", f"{i}:1"))]
    assert list(rec["Q"]["upper leg"].values()) in drawn
