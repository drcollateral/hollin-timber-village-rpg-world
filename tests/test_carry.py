"""What goes where, what it weighs, and what the player knows of what they left."""
import json

import pytest

from game import actions, carry, manifest, view
from game.schemas import Act


def act(w, verb, target, to="", n=1):
    c = actions.Ctx(w)
    actions.perform(w, Act(verb=verb, target=target, to=to, quantity=n, minutes=0, copper=0, speech="", quiet=False, skill="none", difficulty="easy", detail="", hours=0, materials=[], tools=[], careful=False, outward=""), c)
    carry.notice(w)
    return " ".join(c.facts)


def thing(w, name, kind="made", tags=(), at=None, n=1, material=""):
    i = actions.make_item(w, name, kind, list(tags), "place", at or w.here, "", material)
    w.x("UPDATE items SET qty=? WHERE id=?", n, i)
    return i


def get(w, i):
    return w.one("SELECT * FROM items WHERE id=?", i)


@pytest.fixture
def bare(world):
    """Nothing carried at all."""
    world.x("DELETE FROM items WHERE holder_type='player'")
    return world


def book(w):
    return {e["title"]: e for e in next(t for t in view.state(w)["journal"] if t["id"] == "things")["entries"]}


def test_without_a_bag_there_are_only_hands_belt_and_pockets(bare):
    for i in range(2):
        act(bare, "take", f"i{thing(bare, 'wool blanket')}")
    small = [thing(bare, "candle stub") for _ in range(6)]
    for i in small:
        act(bare, "take", f"i{i}")
    assert sum(get(bare, i)["holder_type"] == "player" for i in small) == carry.POCKETS
    assert "nowhere to put it" in act(bare, "take", f"i{thing(bare, 'wool blanket')}")


def test_a_bigger_bag_holds_more(bare):
    def held(name):
        bare.x("DELETE FROM items")
        bag = thing(bare, name, "container")
        act(bare, "wear", f"i{bag}")
        n = 0
        while True:
            i = thing(bare, "wool sock", "tool")
            act(bare, "stow", f"i{i}", f"i{bag}")
            if get(bare, i)["inside"] != bag:
                return n
            n += 1
    assert 0 < held("small canvas bag") < held("canvas bag") < held("leather knapsack")


def test_what_is_in_a_thing_goes_where_it_goes(bare):
    box, spoon, purse = thing(bare, "oak box", "container"), thing(bare, "spoon"), thing(bare, "leather pouch", "container")
    act(bare, "stow", f"i{spoon}", f"i{purse}"); act(bare, "stow", f"i{purse}", f"i{box}")
    assert get(bare, spoon)["inside"] == purse and get(bare, purse)["inside"] == box
    act(bare, "hold", f"i{box}")
    assert get(bare, spoon)["holder_type"] == get(bare, purse)["holder_type"] == "player"
    was = bare.here
    bare.set("place", "shop")
    act(bare, "put_down", f"i{box}")
    assert get(bare, spoon)["holder_id"] == "shop" != was
    assert "will not go" in act(bare, "stow", f"i{box}", f"i{purse}") and "will not go" in act(bare, "stow", f"i{box}", f"i{box}")
    act(bare, "take", f"i{spoon}")
    assert get(bare, spoon)["inside"] == 0 and get(bare, spoon)["holder_type"] == "player"


def test_large_things_need_hands_or_a_back(bare):
    act(bare, "wear", f"i{thing(bare, 'knapsack', 'container')}")
    plank = thing(bare, "ash plank", "material", ["ash"])
    assert "nothing the" in act(bare, "stow", f"i{plank}")
    spear = thing(bare, "ash spear")
    act(bare, "stow", f"i{spear}")
    assert get(bare, spear)["slot"] == "back"
    act(bare, "take", f"i{plank}")
    assert "both hands" in act(bare, "take", f"i{thing(bare, 'ladder')}")


def test_a_heavy_load_slows_and_tires(bare):
    from game import sim
    assert carry.burden(bare) == 0 and not carry.words(bare)
    for hand in ("right hand", "left hand"):
        actions.make_item(bare, "ash plank", "material", ["ash"], "player", "player", hand, "ash")
    assert carry.burden(bare) >= 1 and carry.words(bare)[0] in view.state(bare)["me"]["body"]
    tired = lambda: (bare.set("player", {**bare.me, "fatigue": 0}), sim.body(bare, 60, sim.Seen(), "travel"), bare.me["fatigue"])[2]
    laden = tired()
    bare.x("DELETE FROM items WHERE holder_type='player'")
    assert laden > tired()


def test_it_is_known_where_a_thing_was_left_but_not_what_became_of_it(bare):
    i, home = thing(bare, "ash spoon"), bare.here
    act(bare, "take", f"i{i}"); act(bare, "put_down", f"i{i}")
    title = f"Left at {bare.place(home)['name']}"
    bare.set("place", "shop")
    bare.x("UPDATE items SET holder_id='yard' WHERE id=?", i)
    carry.notice(bare)
    said = json.dumps(book(bare))
    assert "ash spoon, last seen" in " ".join(book(bare)[title]["notes"]) and bare.place("yard")["name"] not in said.replace(bare.place("shop")["name"], "")
    bare.set("place", home); carry.notice(bare)
    assert "gone when you last looked" in " ".join(book(bare)[title]["notes"])
    bare.set("place", "yard"); carry.notice(bare)
    assert f"Left at {bare.place('yard')['name']}" in book(bare)


def test_a_closed_box_is_not_seen_into_and_others_never_see_inside(bare, llm):
    box, coin = thing(bare, "oak box", "container"), thing(bare, "bone whistle")
    bare.x("UPDATE items SET inside=? WHERE id=?", box, coin)
    assert "bone whistle" not in manifest.referee_view(bare) and "bone whistle" not in json.dumps(view.state(bare)["here"])
    assert "bone whistle" in act(bare, "look", f"i{box}")
    assert "bone whistle" in manifest.referee_view(bare) and "bone whistle" not in manifest.scene(bare, "odrun")


def test_nothing_is_lost_when_an_older_world_is_opened(seed_db, tmp_path):
    import shutil
    from game.db import World
    p = tmp_path / "old.db"
    shutil.copy(seed_db, p)
    w = World(p)
    before = w.all("SELECT id,name,qty,holder_type,holder_id FROM items ORDER BY id")
    w.x("ALTER TABLE items DROP COLUMN inside")
    w.x("UPDATE items SET slot='pack' WHERE holder_type='player' AND slot<>'worn'")
    w.con.close()
    for _ in range(2):
        w = World(p)
        assert w.all("SELECT id,name,qty,holder_type,holder_id FROM items ORDER BY id") == before
        assert any(i["inside"] for i in carry.on(w)) and any(carry.slung(i) and i["slot"] == "worn" for i in carry.on(w))
        w.con.close()


def test_the_list_tells_quality_and_whose(world):
    said = json.dumps(book(world))
    assert "work knife: " in said and "quality" in said and "Purse" in said and "In the small canvas bag" in book(world)


def test_a_bag_sold_is_emptied_first_and_a_bag_given_is_not(bare):
    from game.schemas import Reaction
    bare.x("UPDATE npcs SET place=?, doing='at the bench', held_until=99999 WHERE id='odrun'", bare.here)
    who = f"n{bare.val('SELECT rowid FROM npcs WHERE id=?', 'odrun')}"
    bag, spoon = thing(bare, "canvas bag", "container"), thing(bare, "spoon")
    act(bare, "wear", f"i{bag}"); act(bare, "stow", f"i{spoon}", f"i{bag}")
    bare.set("for_sale", dict(item=bag, npc="odrun", copper=10, turn=bare.turn))
    r = Reaction(thought="", stance="speak", urge=5, addressing="player", manner="", deed="buy_item", deed_ref=f"i{bag}", deed_to="player", deed_copper=10, regard=0)
    assert "takes the canvas bag" in actions.deed(bare, bare.npc("odrun"), r)[0]
    assert get(bare, bag)["holder_id"] == "odrun" and get(bare, spoon)["holder_type"] == "place" and not get(bare, spoon)["inside"]
    bag, spoon = thing(bare, "canvas bag", "container"), get(bare, spoon)["id"]
    act(bare, "wear", f"i{bag}"); act(bare, "stow", f"i{spoon}", f"i{bag}"); act(bare, "give", f"i{bag}", who)
    assert get(bare, spoon)["holder_id"] == "odrun" == get(bare, spoon)["owner"]


def test_one_taken_off_a_stack_is_the_one_put_away(bare, play):
    bag, stubs = thing(bare, "canvas bag", "container"), thing(bare, "candle stub", n=2)
    act(bare, "wear", f"i{bag}")
    c = actions.Ctx(bare)
    for verb, to in (("take", ""), ("stow", f"i{bag}")):
        actions.perform(bare, Act(verb=verb, target=f"i{stubs}", to=to, quantity=1, minutes=0, copper=0, speech="", quiet=False, skill="none", difficulty="easy", detail="", hours=0, materials=[], tools=[], careful=False, outward=""), c)
    assert get(bare, stubs)["qty"] == 1 and get(bare, stubs)["holder_type"] == "place"
    assert [i["name"] for i in carry.within(bare, bag)] == ["candle stub"] and not any("hand" in i["slot"] for i in carry.on(bare))


def test_what_is_in_a_thing_never_opened_is_not_told_by_carrying_it(bare):
    w = bare
    box = thing(w, "small box", "container")
    ring = thing(w, "brass ring")
    w.x("UPDATE items SET inside=? WHERE id=?", box, ring)
    act(w, "take", f"i{box}")
    told = lambda: json.dumps([carry.ledger(w), carry.stowed(w), view.state(w)["bag"], manifest.scene(w), manifest.referee_view(w)])
    assert "brass ring" not in told() and "You have not looked in it." in told()
    assert get(w, ring)["holder_type"] == "player"  # it came along all the same
    assert "brass ring" in act(w, "look", f"i{box}") and "brass ring" in told()


def test_a_sack_in_a_chest_weighs_what_is_in_the_sack(bare):
    w = bare
    chest, sack, lumps = thing(w, "oak chest", "container"), thing(w, "sack", "container"), thing(w, "iron lump", "tool", n=12)
    w.x("UPDATE items SET inside=? WHERE id=?", chest, sack)
    w.x("UPDATE items SET inside=? WHERE id=?", sack, lumps)
    assert "cannot lift" in act(w, "take", f"i{chest}")


@pytest.mark.parametrize("verb", ["take", "hold", "stow"])
def test_a_thing_of_nobodys_is_yours_however_you_pick_it_up(bare, verb):
    cup = thing(bare, "tin cup")
    bare.x("UPDATE items SET owner='' WHERE id=?", cup)
    act(bare, verb, f"i{cup}")
    assert get(bare, cup)["owner"] == "player"


def test_nobody_starts_a_life_weighed_down_or_with_a_bow_in_a_pocket(world):
    from game import lives
    for trade in lives.TRADES:
        world.x("DELETE FROM items WHERE holder_type='player'")
        world.set("dead", True)
        lives.begin(world, "Ann", "she/her", trade, world.here)
        assert carry.burden(world) == 0, trade
        assert all(carry.size(i) == carry.SMALL for i in carry.pocket(world)), trade
