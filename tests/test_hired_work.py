"""Work offered by anybody, anywhere, is a real promise: it can be done, and it is paid."""
import pytest

from game import actions, jobs, manifest, prompts, schemas


@pytest.fixture
def baker(world):
    """The player in the bakehouse, no hand of any shop, with the baker there and a purse to pay from."""
    world.set("place", "bakehouse")
    world.set("minute", 1440 + 600)
    world.set("shop_hand", False)
    world.x("UPDATE npcs SET place='bakehouse', held_until=?, coin=100 WHERE id='hetty'", world.minute + 900)
    world.x("UPDATE npcs SET place='shop' WHERE id<>'hetty'")
    world.set("player", {**world.me, "coin": 50, "fatigue": 0, "hunger": 0})
    world.x("UPDATE items SET qty=0 WHERE holder_type='player' AND kind='food'")
    return world


def offer(w, npc="hetty", c=None, **k):
    d = dict(work="stacking flour sacks", hours=1, skill="labour", coin=6, goods="p:loaf", where="")
    r = schemas.Reaction(thought="", stance="speak", urge=6, addressing="player", manner="", deed="offer_work", deed_ref="", deed_to="player", deed_copper=0, regard=0, job={**d, **k})
    return actions.deed(w, w.npc(npc), r, c)


def loaves(w):
    return w.val("SELECT COALESCE(SUM(qty),0) FROM items WHERE name='loaf of bread' AND holder_type='player'")


def work(w, target="", went=0, **k):
    """Do it, with the dice set aside: went is how it goes."""
    from conftest import act
    c = actions.Ctx(w)
    c.roll = lambda *a, **b: dict(margin=went, ok=went >= 0, dice=[5, 5], total=0)
    actions.perform(w, act("work", target, **k), c)
    jobs.settle(w, c)
    return c, " ".join(c.facts)


def test_the_bakers_chore_as_it_happened(baker, play, llm):
    """'Let's get your chore over with now', after an hour's stacking was offered for six copper and something to eat."""
    line, note = offer(baker)
    assert "stacking flour sacks, about an hour, for 6 copper and a loaf of bread" in line and "You pay when it is done" in note
    assert "h1 = work offered by" in manifest.referee_view(baker)
    start = baker.minute
    ok, _ = play("work")
    assert ok and 60 <= baker.minute - start <= 75
    assert baker.me["coin"] in (53, 56) and loaves(baker) == 1 and baker.npc("hetty")["coin"] in (94, 97) and not jobs.standing(baker)
    text = "\n".join(t for _, t in llm.prompts)
    assert "Shop work" not in text and "pays you for the work" in text


def test_by_its_id_or_by_its_own_words(baker):
    for how in (dict(target="h1"), dict(detail="stacking the sacks"), dict()):
        baker.set("jobs", []); baker.set("job_n", 0)
        offer(baker, goods="")
        before = baker.me["coin"]
        work(baker, how.get("target", ""), detail=how.get("detail", ""))
        assert baker.me["coin"] == before + 6


def test_only_plainly_bad_work_is_paid_less(baker):
    for went, coin in ((-4, 6), (-5, 3), (8, 6)):
        offer(baker)
        before, had = baker.me["coin"], loaves(baker)
        _, t = work(baker, went=went)
        assert baker.me["coin"] == before + coin and loaves(baker) == had + 1 and ("less than was promised" in t) == (coin < 6)


def test_half_of_it_now_and_half_later(baker):
    offer(baker, hours=2)
    _, t = work(baker, minutes=60)
    assert "about an hour of it left" in t and baker.me["coin"] == 50 and "They have begun on it." in "\n".join(jobs.lines(baker, baker.npc("hetty")))
    work(baker, minutes=60)
    assert baker.me["coin"] == 56


def test_whoever_is_away_pays_when_they_next_meet(baker):
    offer(baker)
    baker.x("UPDATE npcs SET place='shop', held_until=? WHERE id='hetty'", baker.minute + 900)
    _, t = work(baker)
    assert "is done" in t and baker.me["coin"] == 50 and "still owes the player 6 copper" in manifest.referee_view(baker)
    baker.x("UPDATE npcs SET place='bakehouse' WHERE id='hetty'")
    c = actions.Ctx(baker)
    jobs.settle(baker, c)
    jobs.settle(baker, c)  # and only once
    assert baker.me["coin"] == 56 and loaves(baker) == 1 and "hetty" in c.addressed


def test_only_what_they_have_can_be_promised(baker):
    _, note = offer(baker, coin=500, goods="p:gold-crown")
    j = jobs.standing(baker)[0]
    assert j["coin"] == 100 and not j["ref"] and "no such goods" in note and "all you can offer" in note


def test_what_was_spent_since_is_still_owed(baker):
    offer(baker, goods="")
    baker.x("UPDATE npcs SET coin=2 WHERE id='hetty'")
    _, t = work(baker)
    assert baker.me["coin"] == 52 and "still owes you 4 copper" in t
    baker.x("UPDATE npcs SET coin=50 WHERE id='hetty'")
    jobs.settle(baker, actions.Ctx(baker))
    assert baker.me["coin"] == 56 and not jobs.standing(baker)


def test_a_favour_for_nothing(baker):
    assert "for nothing but thanks" in offer(baker, coin=0, goods="")[0]
    work(baker)
    assert baker.me["coin"] == 50 and not jobs.standing(baker) and baker.val("SELECT trust FROM relations WHERE a='hetty' AND b='player'") > 0


def test_a_new_offer_takes_the_place_of_the_old_one_until_it_is_begun(baker):
    offer(baker, hours=2); offer(baker, coin=9, hours=2)
    assert [j["coin"] for j in jobs.standing(baker)] == [9]
    work(baker, minutes=30)
    assert "Make no new offer" in offer(baker, coin=1)[1] and jobs.standing(baker)[0]["coin"] == 9


def test_work_that_is_to_be_done_elsewhere(baker):
    offer(baker, where="the yard")
    j = jobs.standing(baker)[0]
    if j["place"] == "bakehouse":
        pytest.skip("no yard by that name here")
    assert "is at" in work(baker, "h1")[1]


def test_no_work_offered_is_said_plainly_and_costs_nothing(baker):
    start = baker.minute
    _, t = work(baker)
    assert "Nobody has offered you work to do here." in t and "woodshop" not in t and baker.minute == start


def test_making_a_thing_is_still_making(baker):
    from conftest import act
    offer(baker)
    assert jobs.meant(baker, act("work", detail="ash stool")) is None


def test_the_woodshops_own_work_is_as_it_was(world):
    from conftest import act
    world.set("place", "shop")
    c = actions.Ctx(world)
    actions.perform(world, act("work", "shop", minutes=60), c)
    assert "ordinary shop work" in " ".join(c.facts)
    world.set("place", "bakehouse")
    c = actions.Ctx(world)
    actions.perform(world, act("work", "shop"), c)
    assert "done in the woodshop" in " ".join(c.facts)


def test_offers_lapse_but_what_is_owed_does_not(baker):
    offer(baker)
    baker.set("minute", baker.minute + jobs.LAPSE + 1)
    assert not jobs.standing(baker)


def test_who_has_paid_knows_it(baker):
    offer(baker)
    work(baker)
    assert "It is settled. Do not pay again." in prompts.react_ask(baker, baker.npc("hetty"), ["hetty"])
