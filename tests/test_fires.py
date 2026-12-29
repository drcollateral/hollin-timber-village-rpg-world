"""Working by the light of a stove, and what becomes of a piece of work that cannot be gone on with."""
import json

import pytest

from conftest import act
from game import actions, fires, manifest, prompts, schemas, sim


def do(w, verb, target="", **kw):
    c = actions.Ctx(w)
    actions.perform(w, act(verb, target, **kw), c)
    return c, " ".join(c.facts)


def put(w, name, kind="material", tags=(), qty=1, at="player"):
    i = actions.make_item(w, name, kind, list(tags), "player" if at == "player" else "place", at, "pack" if at == "player" else "", "player")
    w.x("UPDATE items SET qty=? WHERE id=?", qty, i)
    return i


row = lambda w, i: w.one("SELECT * FROM items WHERE id=?", i)
PIPE = dict(detail="open-ended leg bone", hours=2, materials=["bone"], tools=["carve"], skill="bonework")


@pytest.fixture
def night(world):
    """Midnight in the loft with a stove, a knife and a bone, and nobody by."""
    world.x("DELETE FROM items WHERE holder_type='player' OR holder_id='loft'")
    world.x("UPDATE npcs SET place='shop' WHERE place='loft'")
    world.set("place", "loft"); world.set("minute", 5 * 1440 + 60)
    world.ids = dict(stove=put(world, "small stove", "fixture", at="loft"), cakes=put(world, "dung cake", qty=6), knife=put(world, "belt knife", "tool", ["cut", "carve"]), tinder=put(world, "tinderbox", "tool", ["fire"]), bone=put(world, "leg bone", tags=["bone"]))
    return world


def test_nothing_is_used_up_in_the_dark(night):
    for verb, kw in (("work", PIPE), ("alter", dict(detail="carved leg bone", materials=["bone"]))):
        _, said = do(night, verb, f"i{night.ids['bone']}" if verb == "alter" else "", **kw)
        assert "too dark" in said and row(night, night.ids["bone"])["qty"] == 1
    assert night.val("SELECT COUNT(*) FROM projects") == 0


def test_a_lit_stove_gives_light_to_work_by_until_it_burns_out(night):
    s = night.ids["stove"]
    assert fires.light(night) == 0
    _, said = do(night, "kindle", f"i{s}", weapon=f"i{night.ids['cakes']}")
    assert row(night, night.ids["cakes"])["qty"] == 5 and "small stove (lit)" in manifest.scene(night) and 60 < fires.light(night) <= 90
    c, said = do(night, "work", minutes=300, **PIPE)
    assert "too dark" not in said and c.minutes <= 100 and night.val("SELECT COUNT(*) FROM projects") == 1
    sim.advance(night, 60)
    assert fires.light(night) == 0 and "lit" not in manifest.scene(night) and json.loads(row(night, s)["tags"]) == []
    j = night.val("SELECT id FROM projects")
    done = night.val("SELECT done FROM projects")
    if night.val("SELECT status FROM projects") == "open":
        assert "too dark" in do(night, "work", f"j{j}")[1] and night.val("SELECT done FROM projects") == done


def test_it_burns_whether_or_not_anybody_is_there(night):
    night.set("minute", 5 * 1440 - 120)
    do(night, "kindle", weapon=f"i{night.ids['cakes']}", quantity=2)
    assert fires.light(night) > 120
    night.set("place", "yard"); sim.jump(night, 240); night.set("place", "loft")
    assert fires.light(night) == 0


def test_more_can_be_put_on_and_only_so_much(night):
    do(night, "kindle", weapon=f"i{night.ids['cakes']}")
    first = fires.light(night)
    do(night, "kindle", weapon=f"i{night.ids['cakes']}")
    assert fires.light(night) > first + 60
    _, said = do(night, "kindle", weapon=f"i{night.ids['cakes']}", quantity=6)
    assert "no more" in said and row(night, night.ids["cakes"])["qty"] == 4


def test_what_a_fire_wants(night):
    assert "not something to burn" in do(night, "kindle", weapon=f"i{night.ids['bone']}")[1]
    night.x("UPDATE items SET qty=0 WHERE id=?", night.ids["tinder"])
    assert "strike a light" in do(night, "kindle", weapon=f"i{night.ids['cakes']}")[1] and row(night, night.ids["cakes"])["qty"] == 6
    night.x("UPDATE items SET qty=0 WHERE id=?", night.ids["stove"])
    assert "no stove" in do(night, "kindle")[1]


def test_a_basket_of_fuel_is_more_than_one(night):
    b = put(night, "basket of dung cakes")
    for n in range(12):
        assert row(night, b)["name"] == "basket of dung cakes"
        do(night, "kindle", weapon=f"i{b}"); sim.jump(night, 100)
    assert (row(night, b)["name"], row(night, b)["kind"], row(night, b)["qty"]) == ("basket", "container", 1)


def test_other_peoples_hearths_are_kept_in_while_they_are_up(night):
    night.x("UPDATE items SET owner='odrun' WHERE id=?", night.ids["stove"])
    assert fires.light(night) == 0
    night.x("UPDATE npcs SET place='loft',doing='sitting up' WHERE id='odrun'")
    assert fires.light(night) is None
    night.x("UPDATE npcs SET doing='asleep' WHERE id='odrun'")
    assert fires.light(night) == 0


def test_giving_up_work_nothing_was_done_to_gives_the_stuff_back(night):
    night.set("minute", 5 * 1440 + 12 * 60)
    j = actions._start(night, act("work", **PIPE), actions.Ctx(night))
    bone = night.ids["bone"]
    assert j and row(night, bone)["qty"] == 0
    _, said = do(night, "take_apart", f"j{j['id']}")
    assert row(night, bone)["qty"] == 1 and row(night, bone)["holder_type"] == "player" and "as before" in said and not night.val("SELECT 1 FROM projects WHERE status='open'")


def test_giving_up_work_begun_gives_nothing_back(night):
    night.set("minute", 5 * 1440 + 12 * 60)
    do(night, "work", minutes=30, **PIPE)
    j = night.one("SELECT * FROM projects")
    assert j["status"] == "open"
    _, said = do(night, "take_apart", f"j{j['id']}")
    assert row(night, night.ids["bone"])["qty"] == 0 and "no use" in said and night.val("SELECT status FROM projects") == "left"


def test_an_attempt_stays_an_attempt(night):
    night.set("minute", 5 * 1440 + 12 * 60)
    do(night, "attempt", detail="scoring round a bone", skill="bonework")
    assert night.val("SELECT COUNT(*) FROM projects") == 0


def test_the_referee_is_told(world):
    assert "kindle" in schemas.Verb.__args__ and "- kindle:" in prompts.REFEREE and "j id" in prompts.REFEREE
