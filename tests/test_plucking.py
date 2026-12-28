"""A bird is plucked and gutted and stays one whole bird. Its feathers are a thing of their own."""
import pytest

from conftest import act
from game import carry, land, manifest, wild
from test_catching import dice, do, near  # noqa: F401
from test_hunting import flat  # noqa: F401


def kill(w, name="flamingo", size=2, depth=1, hide="flamingo skin", meat=2):
    w.x("DELETE FROM beasts")
    w.x("INSERT INTO beasts(id,name,size,tags,wary,fierce,meat,hide,hours,known,area) VALUES('b1',?,?,'[\"low\"]',10,0,?,?,'[0,24]',1,'zz')", name, size, meat, hide)
    from game.actions import Ctx
    wild.kill(w, dict(id="b1", name=name, size=size, tip=0), depth, Ctx(w), "")
    return f"i{w.val('SELECT MAX(id) FROM items')}"


@pytest.fixture
def knife(near):  # noqa: F811
    from game.actions import make_item
    make_item(near, "knife", "tool", ["cut", "carve"], "player", "player", "belt")
    return near


def have(w, name):
    return w.val("SELECT SUM(qty) FROM items WHERE name=? AND qty>0", name) or 0


def test_a_bird_is_plucked_and_stays_whole(knife, monkeypatch):
    dice(monkeypatch, 5)
    ref = kill(knife)
    c = do(knife, act("butcher", ref))
    it = knife.one("SELECT * FROM items WHERE id=?", int(ref[1:]))
    assert it["name"] == "plucked flamingo" and it["qty"] == 1 and it["kind"] == "food" and "skin on" in it["notes"] and carry.size(it) == carry.MIDDLING
    assert have(knife, "bundle of flamingo feathers") == 1 and not have(knife, "raw flamingo") and not have(knife, "flamingo skin")
    assert "one whole bird still" in c.text and "a bundle" in c.text and c.minutes == 60 and str(it["id"]) not in knife.get("carcass")


@pytest.mark.parametrize("size,margin,torn,n", [(1, 0, False, 1), (1, 9, False, 1), (1, -1, False, 0), (1, 5, True, 0), (2, 0, False, 1), (2, -4, False, 1), (2, 5, False, 2), (2, -5, False, 0), (2, 0, True, 0), (3, 0, False, 2)])
def test_how_many_feathers_is_settled(size, margin, torn, n):
    assert wild.bundles(size, dict(ok=margin >= 0, margin=margin), torn) == n


def test_badly_done_the_skin_is_torn(knife, monkeypatch):
    dice(monkeypatch, 1)
    ref = kill(knife)
    assert "the skin is torn" in do(knife, act("butcher", ref)).text and not have(knife, "bundle of flamingo feathers")
    assert "torn" in knife.val("SELECT notes FROM items WHERE id=?", int(ref[1:]))


def test_it_can_be_skinned_or_cut_up_if_that_is_what_they_want(knife, monkeypatch):
    dice(monkeypatch, 5)
    do(knife, act("butcher", kill(knife), detail="skin"))
    assert have(knife, "raw flamingo") == 2 and have(knife, "flamingo skin") == 1 and not have(knife, "bundle of flamingo feathers")
    do(knife, act("butcher", kill(knife), detail="cut up"))
    assert have(knife, "raw flamingo") == 4 and have(knife, "bundle of flamingo feathers") == 1 and not have(knife, "plucked flamingo")


def test_a_plucked_one_is_never_cut_up_by_mistake(knife, monkeypatch):
    dice(monkeypatch, 5)
    ref = kill(knife)
    do(knife, act("butcher", ref))
    assert "plucked and gutted already" in do(knife, act("butcher", ref)).text and have(knife, "plucked flamingo") == 1
    do(knife, act("butcher", ref, detail="cut up"))
    assert have(knife, "raw flamingo") == 2 and not have(knife, "plucked flamingo")


def test_it_is_cooked_whole_and_feeds_as_many(knife, monkeypatch):
    dice(monkeypatch, 5)
    ref = kill(knife)
    do(knife, act("butcher", ref))
    from game.actions import make_item
    make_item(knife, "camp fire", "fixture", ["fire"], "place", "zz", "")
    assert "You cook 2 meals" in do(knife, act("cook", ref)).text and have(knife, "cooked flamingo") == 2 and not have(knife, "plucked flamingo")


def test_one_put_right_by_hand_is_as_good(knife, monkeypatch):
    """Two plucked birds written into a save by hand, whatever they were tagged."""
    from game.actions import make_item
    kill(knife)
    i = make_item(knife, "plucked flamingos", "food", ["food"], "player", "player", "left hand")
    knife.x("UPDATE items SET qty=2 WHERE id=?", i)
    make_item(knife, "camp fire", "fixture", ["fire"], "place", "zz", "")
    do(knife, act("cook", f"i{i}"))
    assert have(knife, "cooked flamingo") == 2 and have(knife, "plucked flamingos") == 1


def test_a_beast_is_dressed_as_before(knife, monkeypatch):
    dice(monkeypatch, 5)
    do(knife, act("butcher", kill(knife, "fox", 2, hide="fox pelt")))
    assert have(knife, "raw fox") == 2 and have(knife, "fox pelt") == 1 and not have(knife, "plucked fox")


def test_birds_are_told_by_their_names():
    assert all(land.bird(x) for x in ("flamingo", "wild duck", "woodpigeon", "grouse", "grey geese", "kingfisher", "snowy owl"))
    assert not any(land.bird(x) for x in ("fox", "hare", "red squirrel", "crane fly", "wild boar", "eel", "frog", "otter", "pine marten"))


def test_a_dead_bird_already_in_a_save_takes_one_hand():
    size = lambda n: carry.size(dict(name=n, kind="carcass", tags='["carcass"]', material="", qty=1))
    assert size("dead flamingo") == size("dead hare") == carry.MIDDLING and size("dead fox") == size("dead ostrich") == size("dead roe deer") == carry.HUGE
    assert carry.weight(dict(name="bundle of flamingo feathers", kind="material", tags="[]", material="", qty=1)) < 3
