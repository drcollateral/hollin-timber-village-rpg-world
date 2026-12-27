"""What could not be done did not happen: nobody sees it, and if that was all there was, it costs nothing."""
from conftest import act
from game import actions


def seen(w):
    return [x["text"] for x in w.all("SELECT text FROM lines WHERE kind='act' AND visible=0")]


def shirts(w):
    w.set("place", "shop")
    return [actions.make_item(w, n, "made", [], "player", "player", s) for n, s in (("low v-necked shirt", "right hand"), ("crude makeshift shirt", "left hand"))]


def test_nobody_sees_thread_that_was_never_made(world):
    """'Tear down the shirts to reusable thread roll in around my wrist loosely', when there was not the wool for it."""
    i, _ = shirts(world)
    c = actions.Ctx(world)
    actions.perform(world, act("work", f"i{i}", detail="loose thread", hours=.5, materials=["moonsilver"], outward="Clev winds thread round her wrist."), c)
    assert c.facts and not c.happened and not c.did
    assert not any("wrist" in x for x in seen(world))


def test_a_turn_in_which_nothing_could_be_done_costs_nothing(world, play, llm):
    shirts(world)
    world.set("begun", True)
    turn, minute = world.turn, world.minute
    ok, out = play("wear i999999; put_down i999998")
    assert ok is False and (world.turn, world.minute) == (turn, minute)
    said = [k["text"] for kind, k in out if kind == "aside"]
    assert len(said) == 1 and "not carrying" in said[0]
    assert [k for k, _ in llm.prompts] == ["Ruling"]  # nobody else was asked anything
    assert not seen(world)


def test_what_was_done_is_kept_when_the_rest_could_not_be(world, play):
    i, _ = shirts(world)
    ok, _ = play(f"put_down i{i}; wear i999999 outward=NEVER")
    assert ok and world.val("SELECT holder_type FROM items WHERE id=?", i) == "place"
    assert not any("NEVER" in x for x in seen(world)) and any("does something" in x for x in seen(world))


def test_looking_listening_and_a_gesture_are_always_something(world):
    shirts(world)
    for verb in ("look", "gesture", "wait"):
        c = actions.Ctx(world)
        actions.perform(world, act(verb), c)
        assert c.happened, verb


def test_nobody_is_shown_what_the_player_has_not_got(world):
    shirts(world)
    c = actions.Ctx(world)
    actions.perform(world, act("show", "i999999", to="odrun", outward="Clev holds out a gold ring."), c)
    assert not c.happened and not any("gold ring" in x for x in seen(world))
