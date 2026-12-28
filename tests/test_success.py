"""Success and failure are worth differently. A failure teaches something, and never costs the day's place for a better try."""
import pytest

from conftest import act
from game import actions, craft, rules
from test_craft import shop  # noqa: F401


def went(margin):
    return dict(margin=margin, ok=margin >= 0, dc=14, dice=[5, 5])


def practice(w, skill="footing"):
    return round(sum(craft.NEED[:w.me["skills"][skill]]) + w.me.get("practice", {}).get(skill, 0), 2)


@pytest.fixture
def plain(world):
    """Nothing learned yet, at the start of a day."""
    world.set("player", {**world.me, "skills": {k: 0 for k in world.me["skills"]}, "practice": {}})
    world.set("tried", {})
    return world


def tries(w, *margins, dc=8):
    was = practice(w)
    for m in margins:
        craft.tried(w, "footing", dc, actions.Ctx(w), went(m))
    return round(practice(w) - was, 2)


@pytest.mark.parametrize("margin,dc,hours", [(2, 8, 4), (9, 8, 4), (9, 9, 5), (2, 9, 4), (0, 8, 4), (-1, 8, 3), (-2, 8, 3), (-3, 8, 2), (-12, 9, 2)])
def test_what_one_try_is_worth(plain, margin, dc, hours):
    assert tries(plain, margin, dc=dc) == hours


@pytest.mark.parametrize("margins,hours", [((-5, -5, -5), 6), ((-5, -5, -5, 2, 2, 2), 12), ((2, 2, 2, -5, -5), 12), ((-5, 2, 2, 2), 12), ((2, -1, -5, -1), 10), ((2,) * 9, 12)])
def test_the_days_best_three_count_in_whatever_order(plain, margins, hours):
    assert tries(plain, *margins) == hours


def test_tomorrow_is_a_new_day(plain):
    tries(plain, 2, 2, 2)
    plain.set("minute", plain.minute + 1440)
    assert tries(plain, -5) == 2


def test_too_easy_teaches_nothing_however_well_it_goes(plain):
    assert tries(plain, 9, dc=5) == 0 and not plain.get("tried")


def test_a_day_begun_before_the_change_goes_on_as_it_was(plain):
    """An older save says only how many tries there were. Each had been paid in full."""
    plain.set("tried", {"day": rules.day(plain.minute), "footing": 3})
    assert tries(plain, 2, -5) == 0 and plain.get("tried")["footing"] == 3
    plain.set("tried", {"day": rules.day(plain.minute), "footing": 2})
    assert tries(plain, -5, 2) == 4 and plain.get("tried")["footing"] == [4, 4, 4]


@pytest.mark.parametrize("margin,hard,easy,hours", [(2, False, False, 6), (-1, False, False, 4.5), (-6, False, False, 3), (2, True, False, 7.5), (9, True, False, 7.5), (2, False, True, 3), (-6, False, True, 1.5)])
def test_hunting_by_the_hour_looks_at_the_result_too(margin, hard, easy, hours):
    assert craft.learned([4, 4, 4], 360, went(margin), hard, easy) == (hours, [4, 4, 4])


def test_nothing_is_paid_twice():
    paid, got = craft.learned([], 60, went(2), False)
    assert (paid, got) == (4, [4])  # as a try, so the hour is not paid as well
    paid, got = craft.learned([4, 4, 4], 60, went(2), False)
    assert (paid, got) == (1, [4, 4, 4])


def test_at_the_bench_as_well(shop, monkeypatch):  # noqa: F811
    def day(margin):
        monkeypatch.setattr(rules, "roll", lambda w, s, bonus, dc: dict(dice=[5, 5], bonus=bonus, total=dc + margin, dc=dc, margin=margin, ok=margin >= 0))
        was = practice(shop, "woodwork")
        c = actions.Ctx(shop)
        actions.perform(shop, act("work", "shop", minutes=60), c)
        return (practice(shop, "woodwork") - was) / (c.minutes / 60)
    good, near, bad = day(2), day(-1), day(-6)
    assert round(near / good, 2) == .75 and round(bad / good, 2) == .5
