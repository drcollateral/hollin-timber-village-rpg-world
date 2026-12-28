"""Hunting teaches by the hour, once the day's few quick tries are used up. No stretch of it counts twice."""
import pytest

from conftest import act
from game import actions, craft, wild
from test_catching import near, sight  # noqa: F401
from test_hunting import flat  # noqa: F401

SKILL = "fieldcraft"


@pytest.fixture(autouse=True)
def comes_off(monkeypatch):
    """Every try comes off, and not by much."""
    from game import feats, rules
    monkeypatch.setattr(feats, "_list", lambda: [])  # what a feat pays comes on top
    monkeypatch.setattr(rules, "roll", lambda w, stream, bonus, dc: dict(dice=[5, 5], bonus=bonus, total=dc + 2, dc=dc, margin=2, ok=True))


def learned(w):
    """Every hour of practice there has been, whatever level it has come to."""
    me = w.me
    return round(sum(craft.NEED[:me["skills"][SKILL]]) + me.get("practice", {}).get(SKILL, 0), 2)


def do(w, *acts, wary=10):
    was, c = learned(w), actions.Ctx(w)
    for a in acts:
        w.x("UPDATE beasts SET wary=?", wary)
        actions.perform(w, a, c)
    return round(learned(w) - was, 2), c


@pytest.fixture
def spent(near):  # noqa: F811
    """The day's tries are used up, as they were by 8:21 in the morning."""
    near.set("wet", 60)
    near.set("quarry", None)
    near.set("tried", {"day": near.minute // 1440, SKILL: craft.DAILY})
    return near


def test_the_first_tries_of_a_day_count_as_they_always_did(near):  # noqa: F811
    for n in range(1, craft.DAILY + 1):
        sight(near, paces=40)
        assert do(near, act("hunt", "q"))[0] == craft.POINT and len(near.get("tried")[SKILL]) == n


def test_after_them_the_time_counts(spent):
    assert do(spent, act("hunt", detail="flamingo", minutes=120))[0] == 2
    sight(spent, paces=40)
    assert do(spent, act("hunt", "q"))[0] == .17  # ten minutes of creeping
    sight(spent)
    assert do(spent, act("catch", "q"))[0] == .02
    assert spent.get("tried")[SKILL] == [craft.POINT] * craft.DAILY


def test_a_long_stretch_counts_by_its_hours_and_leaves_the_try(near):  # noqa: F811
    near.set("wet", 60)
    near.set("quarry", None)
    assert do(near, act("hunt", detail="flamingo", minutes=300))[0] == 5 and not (near.get("tried") or {}).get(SKILL)


def test_only_its_own_time_counts(spent):
    assert do(spent, act("wait", minutes=60), act("hunt", detail="flamingo", minutes=60))[0] == 1


def test_work_that_stretches_teaches_more_and_easy_work_less(spent):
    assert do(spent, act("hunt", detail="flamingo", minutes=120), wary=13)[0] == 2.5
    spent.set("quarry", None); spent.set("sign", None)
    assert do(spent, act("hunt", detail="flamingo", minutes=120), wary=5)[0] == 1


def test_a_day_of_it_adds_up(near):  # noqa: F811
    """Creeping from first light, then hunting until past four in the afternoon."""
    near.set("minute", 5 * 1440 + 480)
    near.set("wet", 60)
    whole = 0
    for _ in range(3):
        sight(near, paces=40)
        whole += do(near, act("hunt", "q"))[0]
    for _ in range(7):
        near.set("quarry", None)
        whole += do(near, act("hunt", detail="flamingo", minutes=60))[0]
    assert whole == craft.DAILY * craft.POINT + 7 and near.minute < 6 * 1440


def test_quick_tries_at_other_things_keep_their_limit(near):  # noqa: F811
    for _ in range(6):
        actions.Ctx(near).roll("x", "notice", 14, "Looking")
    me = near.me
    assert len(near.get("tried")["notice"]) == craft.DAILY and sum(craft.NEED[:me["skills"]["notice"]]) + me["practice"]["notice"] <= sum(craft.NEED[:3]) + craft.DAILY * craft.POINT


def test_a_way_of_their_own_learns_the_same_way(near):  # noqa: F811
    for _ in range(5):
        sight(near, paces=40)
        do(near, act("hunt", "q", way="lying flat", way_helps=1))
    x = near.me["ways"]["lying flat"]
    assert len(x["tries"]) == craft.DAILY and round(sum(craft.NEED[:x["level"]]) + x["hours"], 2) == craft.DAILY * craft.POINT + .34


def test_the_top_is_the_top(spent):
    spent.set("player", {**spent.me, "skills": {**spent.me["skills"], SKILL: craft.TOP}, "practice": {}})
    do(spent, act("hunt", detail="flamingo", minutes=360))
    assert spent.me["skills"][SKILL] == craft.TOP and not spent.me["practice"].get(SKILL)
