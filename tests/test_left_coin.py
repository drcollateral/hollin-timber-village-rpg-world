"""Goods taken while their seller is out: the money left for them, some of it, or none."""
import pytest

from conftest import act
from game import actions, owners, sim, wares
from test_wares import town  # noqa: F401


@pytest.fixture
def house(town):  # noqa: F811
    """The player alone in the peat house, its gatherer out in the town."""
    town.set("place", "zz_in1")
    town.x("UPDATE npcs SET place='zz' WHERE id IN ('zza','zzb')")
    return town


def do(w, *acts):
    c = actions.Ctx(w)
    for a in acts:
        actions.perform(w, a, c)
    return " ".join(c.facts)


def stock(w):
    return w.val("SELECT stock FROM prices WHERE id='peat'")


def peat(w):
    return w.one("SELECT * FROM items WHERE name='sack of peat' AND holder_type='player' AND qty>0")


def memory(w):
    return " ".join(r["text"] for r in w.all("SELECT text FROM memories WHERE npc_id='zza' AND kind='event'"))


def back(w, hours=1):
    w.x("UPDATE npcs SET place='zz_in1' WHERE id='zza'")
    for _ in range(hours):
        w.set("minute", w.minute + 60)
        owners.hour(w)
        wares.hour(w)


def test_taken_with_the_full_price_left(house):
    t = do(house, act("take", "p:peat", copper=5.0))
    assert "You take the sack of peat." in t and "You leave 5 copper for it." in t
    assert peat(house)["owner"] == "player" and stock(house) == 8 and house.me["coin"] == 95 and not house.get("missing", [])
    assert house.npc("zza")["coin"] == 0  # not until they find it
    back(house)
    assert house.npc("zza")["coin"] == 5 and "found 5 copper lying there, and a sack of peat gone" in memory(house) and "You do not know who it was" in memory(house)
    back(house)
    assert house.npc("zza")["coin"] == 5 and house.get("coin_left") == []


def test_somebody_who_saw_can_tell_them(house):
    house.x("UPDATE npcs SET place='zz_in1' WHERE id='zzb'")
    do(house, act("take", "p:peat", copper=5.0))
    fact = house.one("SELECT * FROM facts WHERE text LIKE '%left the money for it%'")
    assert fact and house.val("SELECT npc_id FROM fact_holders WHERE fact_id=?", fact["id"]) == "zzb"
    house.x("INSERT INTO fact_holders VALUES(?,'zza','zzb',?)", fact["id"], house.minute)
    back(house)
    assert f"You have heard it was {house.me['name']}." in memory(house) and house.val("SELECT trust FROM relations WHERE a='zza' AND b='player'") > 0


def test_taken_and_the_money_put_down_after(house):
    t = do(house, act("take", "sack of peat"), act("pay", copper=5.0))
    assert "You leave 5 copper for the sack of peat." in t and not house.get("missing") and peat(house)["owner"] == "player" and len(house.get("coin_left")) == 1


def test_taken_for_nothing_is_a_theft_like_any_other(house):
    do(house, act("take", "p:peat"))
    m = house.get("missing")[0]
    assert m["owner"] == "zza" and peat(house)["owner"] == "zza" and stock(house) == 8 and house.me["coin"] == 100 and m["fact"] is None
    back(house, 30)
    assert "Your sack of peat has gone from the stacked house. You did not see who had it." in memory(house)
    house.x("UPDATE items SET slot='right hand' WHERE id=?", peat(house)["id"])
    owners.recognise(house)
    assert house.get("missing")[0]["told"] and house.val("SELECT trust FROM relations WHERE a='zza' AND b='player'") <= -3


def test_too_little_left_is_found_and_counts_for_what_it_is(house):
    t = do(house, act("take", "p:peat", copper=4.0))
    assert "less than it costs" in t and house.get("missing")[0]["left"] == 4 and peat(house)["owner"] == "zza"
    back(house, 30)
    assert house.npc("zza")["coin"] == 4 and "4 copper had been left in its place, and it costs 5 copper." in memory(house)
    house.x("UPDATE items SET slot='right hand' WHERE id=?", peat(house)["id"])
    owners.recognise(house)
    assert house.val("SELECT trust FROM relations WHERE a='zza' AND b='player'") > -2 and house.npc("zza")["coin"] == 4


def test_the_rest_put_down_later_makes_it_good(house):
    do(house, act("take", "p:peat", copper=2.0), act("pay", copper=3.0))
    assert not house.get("missing") and house.get("coin_left")[0]["copper"] == 5 and house.me["coin"] == 95


def test_two_at_once_and_more_than_there_are(house):
    do(house, act("take", "p:peat", quantity=2.0, copper=10.0))
    assert peat(house)["qty"] == 2 and stock(house) == 7 and house.get("coin_left")[0]["name"] == "sack of peat (x2)"
    assert "There is only 7 left." in do(house, act("take", "p:peat", quantity=20.0)) and stock(house) == 7


def test_with_the_seller_there_it_is_bought(house):
    house.x("UPDATE npcs SET place='zz_in1' WHERE id='zza'")
    assert "You buy sack of peat for 5 copper." in do(house, act("take", "p:peat", copper=5.0)) and house.npc("zza")["coin"] == 5


def test_goods_of_somebody_out_do_not_lie_about_in_the_street(house):
    house.set("place", "zz")
    house.x("UPDATE npcs SET place='zz_in1' WHERE id='zza'")
    assert "not left lying about" in do(house, act("take", "p:peat")) and stock(house) == 9


def test_what_cannot_be_carried_stays_and_costs_nothing(house, monkeypatch):
    monkeypatch.setattr(actions, "into_hands", lambda *a: None)
    assert "it stays where it is" in do(house, act("take", "p:peat", copper=5.0))
    assert stock(house) == 9 and house.me["coin"] == 100 and not house.get("coin_left") and not house.val("SELECT 1 FROM items WHERE name='sack of peat'")


def test_nobody_to_pay_and_nothing_taken(house):
    assert do(house, act("pay", copper=5.0)) == "There is nobody here to pay." and house.me["coin"] == 100


def test_the_hours_go_by_and_it_is_found(house):
    do(house, act("take", "p:peat", copper=5.0))
    house.x("UPDATE npcs SET held_until=0 WHERE id='zza'")
    house.set("place", "zz")
    sim.jump(house, 1440 + 180)
    assert house.npc("zza")["coin"] >= 5 and house.get("coin_left") == []
