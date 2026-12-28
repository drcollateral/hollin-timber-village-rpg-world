"""A living country, with made-up kinds in it: what lives where, how many, on what, and what becomes of them when they are hunted or frightened."""
import json

import pytest

from conftest import act
from game import actions, bodies, build, land, life, manifest, prompts, rules, view, wild
from game.db import World


def kind(name, group="bird", size=1, lands=("open",), eats=("seeds",), is_food=("small",), flock=(1, 1), **k):
    i = name.replace(" ", "-")
    return i, {**dict(id=i, name=name, group=group, size=size, lands=list(lands), climates=["cold", "mild", "hot"], eats=list(eats), is_food=list(is_food), flock_low=flock[0], flock_high=flock[1], from_hour=0, to_hour=24, months=[],
                      breeds=[], nest="none", young=0, wary=9, fierce=0, meals=2, skin="", rare=1, looks=f"a made-up {group} of no known sort", seen=["standing about", "sitting still", "moving slowly"], heard="", trace="", people="good to eat", belief=""), **k}


KINDS = dict([
    kind("brine mite", "swimmer", 0, ("brine",), ("algae",), ("swimmers",), (50, 500)),
    kind("pink test wader", size=2, lands=("brine",), eats=("swimmers", "algae"), flock=(10, 80), breeds=list(range(1, 13)), nest="mound", young=1, skin="pink feathers"),
    kind("grass test hen", lands=("open",), eats=("grass", "seeds"), flock=(3, 12), breeds=list(range(1, 13)), nest="ground", young=8),
    kind("test hopper", "beast", 1, ("open",), ("grass",), skin="hopper fur"),
    kind("test stalker", "beast", 2, ("open",), ("small",), ()),
    kind("ice test hen", lands=("open",), climates=["cold"]),
    kind("tree test hen", lands=("forest",)),
    kind("whale eater", "beast", 4, ("open",), ("large",), ()),
    kind("winter test goose", size=2, eats=("grass",), flock=(5, 30), months=[1]),
    kind("house mite", "insect", 0, ("houses",), ("stores",), ("flies",)),
])
WADER, HEN, HOPPER, STALKER = (f"{x}@t0" for x in ("pink-test-wader", "grass-test-hen", "test-hopper", "test-stalker"))


@pytest.fixture
def flats(world, monkeypatch):
    """Salt country with nothing in it but a village and some open ground, far from everywhere."""
    monkeypatch.setattr(life, "_list", lambda: KINDS)
    world.x("DELETE FROM beasts")
    base = world.one("SELECT * FROM places WHERE id='yard'")
    for i, (x, y) in enumerate(((0, 0), (4, 0), (0, 6), (-7, -2))):
        p = {**base, "id": f"t{i}", "name": f"the salt test flat {i}", "kind": "village" if i == 3 else "country", "x": 4000.0 + x, "y": -4000.0 + y, "visited": int(i == 0), "known": int(i == 0), "indoor": 0, "tags": '["open", "low"]',
             "description": "Salt and nothing else, a palm or two, and the heat of the desert. The camels hate it."}
        world.x(f"INSERT INTO places({','.join(p)}) VALUES({','.join('?' * len(p))})", *p.values())
        if i:
            world.x("INSERT INTO links(a,b,minutes,kind,known,hidden_dc,label_ab,label_ba) VALUES('t0',?,60,'path',1,0,'a way','a way back')", f"t{i}")
    world.set("place", "t0"); world.set("minute", 5 * 1440 + 600); world.set("wet", 0)
    world.set("weather", dict(cloud=1, blow=2, wind=1, rain=0, offset=0, dry_hours=60))
    world.x("UPDATE beasts SET known=1")
    life.arrive(world)
    return world


def go_on(w, days, wet=None):
    for _ in range(days):
        w.set("minute", w.minute + 1440)
        if wet is not None:
            w.set("wet", wet)
        life._day(w, "t0")


def anew(w):
    """The country as if nobody had ever been there."""
    w.x("DELETE FROM links WHERE b LIKE 't0!_w%' ESCAPE '!'"); w.x("DELETE FROM places WHERE id LIKE 't0!_w%' ESCAPE '!'"); w.x("DELETE FROM beasts"); w.x("DELETE FROM living")
    for k in ("regions", "feeds", "waters"):
        w.set(k, {})


def n(w, i, place=None):
    return w.val("SELECT COALESCE(SUM(n),0) FROM living WHERE kind=? AND place " + ("=?" if place else "NOT LIKE '@%'"), i, *([place] if place else []))


# ------------------------------------------------------------ who lives where
def test_a_region_has_what_its_ground_and_climate_and_food_allow(flats):
    R = flats.get("regions")["t0"]
    assert R["climate"] == "hot" and R["salt"]
    assert {"pink-test-wader", "test-hopper", "test-stalker", "brine-mite"} <= set(R["cast"])
    assert not {"ice-test-hen", "tree-test-hen"} & set(R["cast"]) and "whale-eater" not in R["cast"]  # too warm, no trees, and nothing so big to eat


def test_without_what_it_eats_it_is_not_there(flats, monkeypatch):
    monkeypatch.setattr(life, "_list", lambda: {k: v for k, v in KINDS.items() if k not in ("test-hopper", "grass-test-hen", "pink-test-wader", "winter-test-goose")})
    anew(flats)
    life.region(flats)
    assert "test-stalker" not in flats.get("regions")["t0"]["cast"]


def test_what_was_written_for_a_country_stays_and_is_not_doubled(flats):
    anew(flats)
    flats.x("INSERT INTO beasts(id,name,size,tags,wary,fierce,meat,hide,hours,known,area) VALUES('k9b0','great test wader',2,'[\"low\"]',10,0,2,'white feathers','[0,24]',1,'t0')")
    life.arrive(flats)
    names = [b["name"] for b in life.beasts(flats, "t0").values()]
    assert "great test wader" in names and "pink test wader" not in names
    assert life.nature(flats.one("SELECT * FROM beasts WHERE id='k9b0'"))["flock_high"] == 80  # it lives as its own sort do


def test_there_are_several_waters_and_they_stay_where_they_are(flats):
    W = flats.get("waters")
    assert 4 <= len(W) <= 6 and 2 <= sum(x["lasting"] for x in W.values()) < len(W) and {True, False} == {x["salt"] for x in W.values()}
    spots = [flats.place(p) for p in W]
    assert all(1 <= ((p["x"] - 4000) ** 2 + (p["y"] + 4000) ** 2) ** .5 <= 23 and not p["known"] for p in spots) and len({p["name"] for p in spots}) == len(W)
    assert all(flats.val("SELECT COUNT(*) FROM links WHERE b=?", p) for p in W)
    assert all((land.standing(flats, flats.place(p)) >= 2) == x["lasting"] for p, x in W.items())
    life.arrive(flats)
    assert flats.get("waters") == W


# ------------------------------------------------------------ water, food and numbers
def test_the_birds_are_where_the_water_is_and_come_some_days_after_rain(flats):
    lasting = [p for p, x in flats.get("waters").items() if x["lasting"] and x["salt"]]
    assert n(flats, WADER, "t0") < 6 and max(n(flats, WADER, p) for p in lasting) > 20
    go_on(flats, 1, 40)
    first = n(flats, WADER, "t0")
    swim = flats.get("feeds")["t0"]["swimmers"]
    go_on(flats, 14, 40)
    assert swim == 0 and flats.get("feeds")["t0"]["swimmers"] > .3 and n(flats, WADER, "t0") > first + 8
    go_on(flats, 14, 0)
    assert n(flats, WADER, "t0") < 6 and flats.get("feeds")["t0"]["swimmers"] < .02


def test_years_go_by_and_nothing_dies_out_or_swamps_the_rest(flats):
    was = {i: n(flats, i) + flats.val("SELECT n FROM living WHERE kind=? AND place='@t0'", i) for i in (WADER, HEN, HOPPER, STALKER)}
    for d in range(800):
        go_on(flats, 1, 45 if d % 90 < 25 else 0)
    now = {i: n(flats, i) + flats.val("SELECT n FROM living WHERE kind=? AND place='@t0'", i) for i in was}
    assert all(.25 * was[i] < now[i] < 4 * was[i] for i in was), (was, now)


def test_what_makes_no_nest_has_young_all_the_same(flats, monkeypatch):
    monkeypatch.setitem(KINDS, "test-hopper", {**KINDS["test-hopper"], "breeds": list(range(1, 13)), "young": 2, "nest": "none"})
    go_on(flats, 90, 20)
    assert flats.val("SELECT SUM(young) FROM living WHERE kind=?", HOPPER) > 0
    assert not any(b["id"] == HOPPER for b, _, _ in life.nesting(flats, flats.place("t0")))


def test_who_comes_for_one_season_is_gone_in_the_others(flats):
    goose = "winter-test-goose@t0"
    m = lambda: rules.date(flats, flats.minute)[0] + 1
    seen = {}
    for _ in range(420):
        go_on(flats, 1, 20)
        seen.setdefault(m() == 1, []).append(n(flats, goose))
    assert max(seen[True]) > 5 and sorted(seen[False])[len(seen[False]) // 2] < .5


def test_taking_too_many_leaves_fewer_and_is_noticed(flats):
    flats.x("UPDATE npcs SET home='t3',trade='fowler' WHERE id='odrun'")
    facts = flats.val("SELECT COUNT(*) FROM facts")
    go_on(flats, 14, 40)
    before = n(flats, WADER)
    for _ in range(14):
        spot = flats.val("SELECT place FROM living WHERE kind=? AND place NOT LIKE '@%' ORDER BY n DESC LIMIT 1", WADER)
        life.taken(flats, spot, WADER, 20)
        go_on(flats, 1, 40)
    assert n(flats, WADER) < .75 * before and flats.val("SELECT COUNT(*) FROM facts") > facts


# ------------------------------------------------------------ frightened, and nesting
def test_put_up_again_and_again_they_go_elsewhere_and_peace_brings_them_back(flats):
    go_on(flats, 20, 40)
    there = n(flats, WADER, "t0")
    for _ in range(3):
        life.disturb(flats, "t0", WADER, 10, False)
    go_on(flats, 2, 40)
    fled = n(flats, WADER, "t0")
    go_on(flats, 30, 40)
    assert there > 8 and fled < .8 * there and life.fear(flats, "t0", WADER) < .1 and n(flats, WADER, "t0") > 1.2 * fled


def test_what_nests_in_crowds_does_it_in_one_place_and_gives_up_if_it_is_not_left_alone(flats):
    go_on(flats, 25, 40)
    at = [r["place"] for r in flats.all("SELECT place FROM living WHERE kind=? AND eggs>=1", WADER)]
    assert len(at) == 1
    life.disturb(flats, at[0], WADER, 40, False)
    once = flats.val("SELECT eggs FROM living WHERE kind=? AND place=?", WADER, at[0])
    assert once > 1
    for _ in range(4):
        life.disturb(flats, at[0], WADER, 40, False)
    go_on(flats, 10, 40)
    assert flats.val("SELECT SUM(eggs) FROM living WHERE kind=? AND place=?", WADER, at[0]) < 1


def test_eggs_can_be_found_taken_and_cooked(flats, monkeypatch):
    go_on(flats, 25, 40)
    at = flats.val("SELECT place FROM living WHERE kind=? AND eggs>=1", WADER)
    flats.set("place", at); flats.x("UPDATE places SET known=1 WHERE id=?", at)
    flats.x("UPDATE beasts SET known=1")
    monkeypatch.setattr(rules, "roll", lambda w, s, bonus, dc: dict(dice=[8, 8], bonus=bonus, total=dc + 5, dc=dc, margin=5, ok=True))
    before = flats.val("SELECT eggs FROM living WHERE kind=? AND place=?", WADER, at)
    c = actions.Ctx(flats)
    actions.perform(flats, act("gather", detail="eggs of the pink test wader", minutes=30), c)
    it = flats.one("SELECT * FROM items WHERE name='raw pink test wader eggs' AND qty>0")
    assert it and it["kind"] == "food" and flats.val("SELECT eggs FROM living WHERE kind=? AND place=?", WADER, at) < before - it["qty"] + 1 and life.fear(flats, at, WADER) >= 1
    assert "low mud mounds" in " ".join(c.facts)


# ------------------------------------------------------------ hunting a flock
def quarry(w, flock=39, paces=30, **k):
    b = w.one("SELECT * FROM beasts WHERE id=?", WADER)
    scared = life.fear(w, "t0", WADER)
    w.x("INSERT OR REPLACE INTO living(place,kind,n,eggs,young,laid,fed,fear) VALUES('t0',?,60,0,0,0,.9,?)", WADER, scared)
    edge = [bodies.born(w, WADER, i, fed=.9, tint="pink") for i in range(3)]
    edge[0].update(s=0, hurt=""); edge[1].update(s=.9, hurt=""); edge[2].update(s=0, hurt="left lower leg")
    w.set("quarry", {**dict(id=WADER, name=b["name"], size=2, wary=9, fierce=0, paces=paces, first=paces, alert=0, depth=0, place="t0", minute=w.minute, flock=flock, edge=edge), **edge[0], **k})
    return wild.quarry(w)


def test_a_flock_is_met_as_a_flock(flats, monkeypatch):
    go_on(flats, 20, 60)
    monkeypatch.setattr(rules, "roll", lambda w, s, bonus, dc: dict(dice=[8, 8], bonus=bonus, total=dc + 5, dc=dc, margin=5, ok=True))
    monkeypatch.setattr(life, "abroad", lambda w, p, b: True)
    c = actions.Ctx(flats)
    for _ in range(3):
        if not wild.quarry(flats):
            wild.hunt(flats, act("hunt", detail="pink test wader", minutes=60), c)
    k = wild.quarry(flats)
    assert k["flock"] >= 5 and len(k["edge"]) == 3 and "flock of about" in " ".join(c.facts) and "flock or herd" in manifest.scene(flats)


def test_many_eyes_make_it_harder():
    assert [wild.eyes(dict(flock=x)) for x in (0, 3, 20, 200)] == [0, 1, 2, 3]


@pytest.mark.parametrize("said,which", [("the big one", 1), ("the lame one", 2), ("another", 1), ("", 0)])
def test_one_at_the_edge_can_be_chosen(flats, said, which):
    k = quarry(flats)
    edge = k["edge"]
    wild._choose(flats, flats.one("SELECT * FROM beasts WHERE id=?", WADER), k, said)
    assert k["born"] == edge[which]["born"]


def test_put_up_they_often_come_down_again_and_less_often_each_time(flats):
    back = {}
    for scared in (0, 3):
        for i in range(60):
            quarry(flats)
            flats.x("UPDATE living SET fear=? WHERE kind=?", scared, WADER)
            flats.set("minute", flats.minute + 1)
            c = actions.Ctx(flats)
            wild.startle(flats, quarry(flats), c, 2, "")
            k = wild.quarry(flats)
            back[scared] = back.get(scared, 0) + bool(k)
            assert not k or k["paces"] > 60 and k["flock"] == 39 and "come down again" in " ".join(c.facts)
    assert 25 < back[0] < 52 and back[3] < back[0] - 10


def test_one_killed_is_one_fewer(flats):
    k = quarry(flats)
    wild.kill(flats, k, 2, actions.Ctx(flats), "It drops.")
    gone = flats.val("SELECT n FROM living WHERE place='t0' AND kind=?", WADER)
    left = wild.quarry(flats)
    assert gone in (59, 20) and (not left or left["flock"] == 38) and flats.get("regions")["t0"]["toll"][WADER] == 1


def test_colour_follows_food(flats):
    b = flats.one("SELECT * FROM beasts WHERE id=?", WADER)
    assert life.tinted(dict(name="great flamingo")) == "pink" and not life.tinted(b)
    look = lambda fed: bodies.look(flats, b, {**bodies.born(flats, "x", 1, fed=fed, tint="pink"), "fit": 0, "hurt": "", "paces": 60})
    assert "deep pink" in look(.9) and "almost white" in look(.1)


# ------------------------------------------------------------ what is seen, and what people know
def test_living_things_are_there_to_be_seen_and_strangers_have_no_names(flats):
    said = set()
    flats.x("UPDATE beasts SET known=0"); flats.set("creatures", [])
    for h in range(40):
        flats.set("minute", flats.minute + 60)
        L = life.about(flats)
        assert L == life.about(flats) and len(L) <= 3
        said |= set(L)
    assert said and not any(k["name"] in x for x in said for k in KINDS.values()) and any("no known sort" in x for x in said)
    assert any(k["name"].split()[-1] in x for h in range(12) for x in life.about(flats, True) if not flats.set("minute", flats.minute + 60) for k in KINDS.values())
    assert "Living things about" in "".join(manifest.scene(flats) for _ in range(6) if not flats.set("minute", flats.minute + 60))
    assert not any(k["name"] in json.dumps(view.state(flats)) for k in KINDS.values())


def test_who_lives_there_knows_them_by_name(flats):
    flats.x("UPDATE beasts SET known=0"); flats.set("creatures", [])
    life.at_home(flats, "t0", settled=False)
    assert flats.get("creatures") == ["house-mite"]
    life.at_home(flats, "t0")
    assert "pink-test-wader" in flats.get("creatures") and flats.val("SELECT known FROM beasts WHERE id=?", WADER) == 1


def test_people_talk_of_them_when_it_comes_up_and_a_fowler_knows_where(flats):
    flats.x("UPDATE npcs SET home='t3',place='t0',trade='fowler' WHERE id='odrun'")
    n_ = flats.npc("odrun")
    assert life.talk(flats, n_, "Nice weather.") == []
    where = life.talk(flats, n_, "Seen any waders lately?")
    lasting = [flats.place(p)["name"] for p in flats.get("waters")]
    assert any("good to eat" in x for x in where) and any(p in x for x in where for p in lasting)
    flats.x("UPDATE npcs SET trade='baker' WHERE id='odrun'")
    assert not any(p in x for x in life.talk(flats, flats.npc("odrun"), "Seen any waders lately?") for p in lasting)


def test_people_can_point_the_way_to_the_waters(flats):
    flats.x("UPDATE npcs SET home='t3',place='t0',trade='fowler' WHERE id='odrun'")
    W = flats.get("waters")
    ways = lambda said: [x for x in life.talk(flats, flats.npc("odrun"), said) if x.startswith("The way to")]
    assert len(ways("Where is the nearest water?")) == min(4, len(W)) and all(" of here" in x and "on foot" in x or "close by" in x for x in ways("Is there any water?"))
    one = flats.place(next(iter(W)))["name"]
    assert len(ways(f"How do I get to {one}?")) == 1 and not ways("Nice weather.")
    flats.x("UPDATE npcs SET trade='baker' WHERE id='odrun'")
    home = flats.place("t3")
    near = {flats.place(i)["name"] for i, x in W.items() if x["lasting"] and ((flats.place(i)["x"] - home["x"]) ** 2 + (flats.place(i)["y"] - home["y"]) ** 2) ** .5 <= 10}
    assert len(ways("Is there any water?")) == min(4, len(near))


@pytest.mark.parametrize("miles,said", [(.4, "close by"), (1.5, "30 minutes"), (3, "an hour on foot"), (4, "hour and a half"), (6, "two hours"), (12, "4 hours")])
def test_how_far_is_said_as_people_say_it(miles, said):
    assert said in life._far(miles)


@pytest.mark.parametrize("words,loud,paces,after", [("claps both hands and shouts", False, 40, "up"), ("", True, 20, "wary"), ("", True, 90, "still"), ("", False, 10, "still"), ("nods", False, 10, "still"), ("whistles", False, 100, "up")])
def test_an_animal_hears_what_is_going_on(flats, words, loud, paces, after):
    k = quarry(flats, paces=paces)
    c = actions.Ctx(flats)
    wild.noise(flats, c, words, loud)
    now = flats.get("quarry")
    up = "go up all together" in " ".join(c.facts)
    assert up == (after == "up") and (up or now["alert"] == (after == "wary"))


@pytest.mark.parametrize("a", [dict(verb="attempt", detail="clapping hands to put them up", minutes=1), dict(verb="gesture", outward="Tam claps both hands."), dict(verb="say", speech="Hey! Up you go!")])
def test_noise_counts_whatever_it_was_meant_as(flats, a):
    quarry(flats, paces=20)
    c = actions.Ctx(flats)
    actions.perform(flats, act(a.pop("verb"), **a), c)
    assert "go up all together" in " ".join(c.facts)


def test_a_water_somebody_names_can_be_gone_to(flats):
    pid = next(iter(flats.get("waters")))
    assert not life.told(flats, f"There is {flats.place(pid)['name'].lower()} water, and that is all.")
    pid, p = next((i, flats.place(i)) for i in flats.get("waters"))
    assert not life.told(flats, "There is nothing out there.") and life.told(flats, f"They are out at {p['name']}, most of them.") == [p["name"]]
    assert flats.place(pid)["known"] and actions.route(flats, pid)[0]


# ------------------------------------------------------------ saves from before
def test_an_older_save_goes_on_as_it_was(tmp_path):
    p = tmp_path / "w.db"
    build.build(p, "life-7")
    w = World(p)
    w.set("begun", True)
    w.x("DROP TABLE IF EXISTS living"); w.x("DELETE FROM meta WHERE key IN ('regions','waters','feeds','creatures')")
    w.x("DELETE FROM beasts WHERE id LIKE '%@%'"); w.x("DELETE FROM places WHERE id LIKE '%\\_w%' ESCAPE '\\'")
    before = {t: w.val(f"SELECT COUNT(*) FROM {t}") for t in ("items", "npcs", "lines", "journal", "beasts")}
    me, w.con = w.me, w.con
    w.con.commit()
    again = World(p)
    assert again.me == me and again.get("regions") and all(again.val(f"SELECT COUNT(*) FROM {t}") >= x if t == "beasts" else again.val(f"SELECT COUNT(*) FROM {t}") == x for t, x in before.items())
    third = World(p)
    assert third.get("regions") == again.get("regions") and third.get("waters") == again.get("waters")


def test_the_kinds_are_whole():
    """Counts and shapes only: nobody who plays should read them here."""
    L = life._list.__wrapped__()
    assert len(L) >= 250 and all(k["id"] == i and k["lands"] and k["eats"] and k["climates"] and len(k["seen"]) == 3 and 0 <= k["size"] <= 4 and 1 <= k["flock_low"] <= k["flock_high"] for i, k in L.items())
    assert all(sum(c in k["climates"] and bool(set(k["lands"]) & g) for k in L.values()) >= 25 for c in ("cold", "mild", "hot") for g in ({"open", "low"}, {"forest"}, {"fresh", "bog"}))
    assert all((k["group"] == "bird") == land.bird(k["name"], k["skin"]) for k in L.values() if k["size"])
