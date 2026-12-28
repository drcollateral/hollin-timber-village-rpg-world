"""A small animal can be taken alive: by hand, or with a net, noose or hook."""
import pytest

from conftest import act
from game import actions, carry, craft, manifest, prompts, schemas, wild
from test_hunting import flat  # noqa: F401


@pytest.fixture
def near(flat):  # noqa: F811
    """A flamingo three paces off, and somebody with empty hands who catches them for a living."""
    flat.x("DELETE FROM items WHERE holder_type='player'")
    flat.set("trade", "flamingo catcher")
    flat.set("player", {**flat.me, "fatigue": 0, "cold": 0, "skills": {**flat.me["skills"], "fieldcraft": 3}})
    sight(flat)
    return flat


def sight(w, **k):
    w.set("quarry", dict(dict(id="b1", name="flamingo", size=2, wary=10, fierce=0, paces=3, alert=0, depth=0, place="zz", minute=w.minute), **k))


def do(w, *acts):
    c = actions.Ctx(w)
    for a in acts:
        actions.perform(w, a, c)
    c.text = " ".join(c.facts)
    return c


def dice(monkeypatch, n):
    """Both dice show n."""
    seen = []

    def roll(w, stream, bonus, dc):
        seen.append((bonus, dc))
        return dict(dice=[n, n], bonus=bonus, total=2 * n + bonus, dc=dc, margin=2 * n + bonus - dc, ok=2 * n + bonus >= dc)
    monkeypatch.setattr(actions.rules, "roll", roll)
    return seen


def bird(w):
    return w.one("SELECT * FROM items WHERE name LIKE '% flamingo' AND qty>0 AND holder_type='player'")


def test_taken_by_the_leg_and_alive(near, monkeypatch):
    dice(monkeypatch, 6)
    c = do(near, act("catch", "q"))
    b = bird(near)
    assert b["name"] == "live flamingo" and "hand" in b["slot"] and "alive, in your" in c.text and not near.get("quarry")
    assert "live flamingo in" in manifest.scene(near) and "catch" in schemas.Verb.__args__


def test_a_fair_chance_for_whoever_does_it_for_a_living_and_a_long_shot_for_others(near, monkeypatch):
    def chance():
        sight(near)
        bonus, dc = (seen := dice(monkeypatch, 1)) and seen or do(near, act("catch", "q")) and seen[0]
        return sum(a + b + bonus >= dc for a in range(1, 11) for b in range(1, 11)) / 100
    trade = chance()
    near.set("trade", "cobbler")
    near.set("player", {**near.me, "skills": {**near.me["skills"], "fieldcraft": 0}})
    other = chance()
    assert .6 <= trade <= .85 and .1 <= other <= .35


def test_nearer_and_calmer_is_easier_and_a_net_helps(near, monkeypatch):
    seen = dice(monkeypatch, 1)

    def odds(weapon="", **k):
        sight(near, **k)
        do(near, act("catch", "q", weapon=weapon))
        bonus, dc = seen[-1]
        return bonus - dc
    best = odds()
    assert odds(paces=6) == best - 3 and odds(alert=1) == best - 3 and odds(depth=1) == best + 2
    net = actions.make_item(near, "hand net", "tool", [], "player", "player", "pack")
    monkeypatch.setattr(craft, "quality", lambda *a: 2)
    assert odds(f"i{net}") == best + 3
    monkeypatch.setattr(craft, "quality", lambda *a: 0)
    assert odds(f"i{net}") == best + 2


def test_a_miss_startles_it(near, monkeypatch):
    dice(monkeypatch, 1)
    c = do(near, act("catch", "q"))
    assert "off and gone" in c.text and not near.get("quarry") and not bird(near) and near.get("sign")


def test_too_far_too_big_or_no_hand_free_costs_nothing(near):
    for k, said in ((dict(paces=42), "42 paces off, too far"), (dict(size=3), "far too big")):
        sight(near, **k)
        c = do(near, act("catch", "q"))
        assert said in c.text and near.get("quarry") and not c.rolls and not c.minutes
    sight(near)
    for h in ("right hand", "left hand"):
        actions.make_item(near, "mallet", "tool", [], "player", "player", h)
    assert "no hand free" in do(near, act("catch", "q")).text and near.get("quarry")


def test_it_can_be_killed_and_dressed(near, monkeypatch):
    dice(monkeypatch, 6)
    c = do(near, act("catch", "q"), act("attack", "q"))
    b = bird(near)
    assert "You kill the flamingo." in c.text and b["name"] == "dead flamingo" and b["kind"] == "carcass" and carry.size(b) == carry.MIDDLING
    actions.make_item(near, "knife", "tool", ["cut", "carve"], "player", "player", "belt")
    assert "is dressed" in do(near, act("butcher", f"i{b['id']}", detail="skin")).text and not bird(near)


def test_dressing_it_kills_it_first(near, monkeypatch):
    dice(monkeypatch, 6)
    actions.make_item(near, "knife", "tool", ["cut", "carve"], "player", "player", "belt")
    do(near, act("catch", "q"))
    t = do(near, act("butcher", f"i{bird(near)['id']}")).text
    assert "You kill the flamingo." in t and "one whole bird still" in t


def test_put_down_it_goes_and_in_a_sack_it_stays(near, monkeypatch):
    dice(monkeypatch, 6)
    sack = actions.make_item(near, "sack", "container", [], "player", "player", "left hand")
    do(near, act("catch", "q"))
    do(near, act("stow", f"i{bird(near)['id']}", to=f"i{sack}"), act("put_down", f"i{sack}"))
    b = near.one("SELECT * FROM items WHERE name='live flamingo'")
    assert b["qty"] == 1 and b["inside"] == sack and b["holder_type"] == "place"
    c = do(near, act("take", f"i{b['id']}"), act("put_down", f"i{b['id']}"))
    assert "loose, and off and gone" in c.text and not near.one("SELECT 1 FROM items WHERE name='live flamingo' AND qty>0") and near.get("alive") == {}


def test_it_can_be_sold_alive(near, monkeypatch):
    dice(monkeypatch, 6)
    do(near, act("catch", "q"))
    near.x("UPDATE npcs SET place='zz', coin=500 WHERE id='hetty'")
    b = bird(near)
    do(near, act("sell", f"i{b['id']}", to="hetty", copper=40.0))
    r = schemas.Reaction(thought="", stance="speak", urge=6, addressing="player", manner="", deed="buy_item", deed_ref="", deed_to="player", deed_copper=40, own="", regard=0)
    said, _ = actions.deed(near, near.npc("hetty"), r)
    assert "takes the live flamingo and pays you" in said
    do(near, act("wait", minutes=5))
    assert near.one("SELECT * FROM items WHERE id=?", b["id"])["holder_id"] == "hetty"


def test_a_way_of_their_own_counts_and_grows(near, monkeypatch):
    seen = dice(monkeypatch, 1)
    do(near, act("catch", "q"))
    sight(near)
    do(near, act("catch", "q", way="lying on a board", way_helps=2))
    assert seen[1][0] == seen[0][0] + 2 and "lying on a board" in near.me["ways"]


def test_something_fierce_bites(near, monkeypatch):
    dice(monkeypatch, 5)
    sight(near, fierce=2, wary=12)
    assert "bitten or clawed" in do(near, act("catch", "q")).text and bird(near)


def test_the_referee_is_told_and_never_suggests_it():
    line = next(l for l in prompts.REFEREE.splitlines() if l.startswith("- catch:"))
    assert "Never suggest catching" in line and "board" not in prompts.REFEREE.lower().split("- catch:")[1].split("\n")[0]
