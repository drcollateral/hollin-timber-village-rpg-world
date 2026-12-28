"""Somebody is known by name once their name has been heard as a name, from somebody who would know it. A word that happens to be spelled the same is only a word."""
import pytest

from game import sim
from game.director import Director, named

FAR = "INSERT INTO places VALUES('{0}','{0}','{1}',{2},{2},NULL,NULL,1,1,0,'[]','','[]')"


@pytest.fixture
def folk(world):
    """The player is far from Hollin, among a carver and a stranger. The others are at home in Hollin or in a town beyond it."""
    for pid, kind, at in (("camp", "hamlet", 5000), ("beyond", "town", 9000)):
        world.x(FAR.format(pid, kind, at))
    ids = [r["id"] for r in world.all("SELECT id FROM npcs ORDER BY id LIMIT 6")]
    world.x("DELETE FROM relations"); world.x("UPDATE npcs SET known_name=0")
    for nid, name, home, local in zip(ids, ("Peg Orrel", "Will Marsh", "Rose Tamber", "Quill Hathe", "Odo Lunt", "Bram Vesk"), ("yard", "beyond", "camp", "camp", "camp", "beyond"), (1, 0, 0, 0, 0, 0)):
        world.x("UPDATE npcs SET name=?,home=?,place=?,is_local=?,known_name=0,held_until=? WHERE id=?", name, home, home, local, world.minute + 9999, nid)
    world.x("UPDATE npcs SET place='beyond',known_name=0 WHERE id=?", ids[4])  # Odo lives at the camp and is away
    world.set("place", "camp")
    return dict(zip(("peg", "will", "rose", "quill", "odo", "bram"), ids))


def known(w, *said):
    Director(w, None)._names_and_places(["Tam (typed): I ask for Peg and Will and Odo.", *said])
    return {r["name"].split()[0].lower() for r in w.all("SELECT name FROM npcs WHERE known_name=1")}


@pytest.mark.parametrize("said", ["You ease it home and peg it.", "Peg it down at the corners.", "She will. Will you hold this? Rose petals lie about.", "The sun rose. You peg the hide out, and it will dry."])
def test_a_word_is_not_a_name(world, folk, said):
    assert not known(world, said)


def test_far_away_people_are_not_met_by_their_first_names(world, folk):
    assert not known(world, "The knots remind you of the way Peg ties them, and Bram too.")


def test_who_is_here_is_known_when_their_name_is_said(world, folk):
    assert known(world, "The carver looks round when Rose comes up.") == {"rose"}


def test_somebody_who_knows_them_can_name_them(world, folk):
    quill = sim.label(world.npc(folk["quill"]))
    assert not known(world, f"{quill}: You should see Bram about that, or ask Will.")  # Quill has never heard of either: another two of the same names
    assert known(world, f"{quill}: You should see Odo about that.") == {"odo"}
    world.x("INSERT INTO relations VALUES(?,?,1,0,'')", folk["quill"], folk["will"])
    assert known(world, f"{quill}: Or ask Will about it.") == {"odo", "will"}


def test_a_full_name_is_enough_from_anybody(world, folk):
    assert known(world, "The mark on the crate reads Will Marsh.") == {"will"}


def test_giving_ones_own_name(world, folk):
    assert known(world, f"{sim.label(world.npc(folk['rose']))}: Rose. And you are?") == {"rose"}


@pytest.mark.parametrize("said,yes", [("Peg it.", False), ("peg it", False), ("Ask Peg.", True), ("Peg, come here.", True), ("Peg's is the last house.", True), ("Well. Peg is out.", False), ("\"Go home,\" Peg says.", True),
                                      ("Pegs of ash.", False), ("PEG", False), ("He says: Will is a good word.", False), ("If Will is there", True)])
def test_when_it_is_a_name(said, yes):
    assert any(named(n, said) for n in ("Peg", "Will")) == yes


def test_a_name_that_is_no_word_counts_at_the_start_too():
    assert named("Odrun", "Odrun will know.") and not named("Tarn", "Tarn water is cold, and this tarn is deep.")


def test_hollin_matters_are_not_opened_by_a_word_said_elsewhere(world, folk):
    world.x("UPDATE lore SET discovered_by_player=0"); world.x("DELETE FROM lore WHERE rowid NOT IN (SELECT rowid FROM lore WHERE hollin_common_knowledge<>'' LIMIT 1)")
    world.x("UPDATE lore SET keywords='[\"kiln\"]',place_id=NULL")
    found = lambda: world.val("SELECT discovered_by_player FROM lore")
    known(world, "The kiln is cold.")
    assert not found()
    world.x("UPDATE npcs SET place='camp' WHERE id=?", folk["peg"])
    known(world, f"{sim.label(world.npc(folk['peg']))}: We had a kiln at home.")
    assert found()
    world.x("UPDATE lore SET discovered_by_player=0"); world.set("place", "yard")
    known(world, "The kiln is cold.")
    assert found()
