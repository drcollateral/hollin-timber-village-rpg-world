"""What people can see of the player's character: clothes, dirt, tiredness, scars. And that there is no sexual content or flirting in the game."""
import inspect
import shutil

from game import config, looks, manifest, prompts, schemas, server, view
from game.db import World

LOOK = "Clev has a LOOKMARK build and red hair."


def by(w, *ids):
    w.x("UPDATE npcs SET place='edge', held_until=99999999 WHERE place=?", w.here)
    for i in ids:
        w.x("UPDATE npcs SET place=?, doing='about', held_until=99999999 WHERE id=?", w.here, i)


def everything_said(llm):
    return "\n".join(t for _, t in llm.prompts)


def test_people_see_clothes_and_dirt_and_only_when_they_are_there(world):
    world.set("place", "shop")
    world.set("minute", 10 * 60)
    by(world, "odrun")
    me = world.me
    me["grime"], me["dust"] = 90, 80
    world.set("player", me)
    line = " ".join(looks.seen(world, world.npc("odrun")))
    assert "leather boots" in line and "dirty" in line and "covered in sawdust" in line
    assert line.strip() in manifest.scene(world, "odrun") and line.strip() not in manifest.scene(world)


def test_in_the_dark_there_is_only_a_shape(world):
    world.set("place", "yard")
    world.set("minute", 23 * 60 + 30)
    assert "too dark" in looks.seen(world, world.npc("odrun"))[0]


def test_work_makes_dirt_and_washing_takes_it_off(world, play):
    world.set("place", "shop")
    world.set("minute", 9 * 60)
    before = world.me.get("grime", 20)
    play("work shop minutes=240")
    assert world.me["grime"] > before and world.me["dust"] >= 20
    world.set("place", "loft")
    play("wash")
    assert world.me["grime"] < 5 and world.me["dust"] < 5 and "freshly washed" in looks.today(world)


def test_the_rule_is_in_front_of_everybody_who_writes(world):
    rule = "No sexual content and no flirting, by anybody or towards anybody"
    for n in world.all("SELECT * FROM npcs"):
        assert rule in str(prompts.npc_messages(world, n, "Say something."))
    assert rule in str(prompts.narrator_messages(world, ["You wait."], [], "wait")) and "Nothing sexual happens in this game" in str(prompts.referee_messages(world, "wait"))


def test_nothing_of_it_is_left_in_the_rules():
    assert "advance" not in schemas.Act.model_fields and "drew" not in schemas.Reaction.model_fields
    assert not {"go_with", "show_self", "ask_to_bed"} & set(schemas.Reaction.model_fields["deed"].annotation.__args__)
    assert not hasattr(World, "grown_only") and not [n for n in ("leaning", "couples", "bared", "go_with", "put") if hasattr(looks, n)]


def test_a_flirting_line_is_only_words(world, llm, play):
    world.set("place", "shop")
    world.set("minute", 10 * 60)
    by(world, "odrun")
    keys = {r["key"] for r in world.all("SELECT key FROM meta")}
    ok, _ = play("say @odrun You look well this morning.")
    assert ok and world.val("SELECT 1 FROM lines WHERE text LIKE '%You look well this morning%'")
    assert not (set(looks.GONE) & {r["key"] for r in world.all("SELECT key FROM meta")} - keys)


def test_what_is_barred_takes_the_whole_turn_back(world, llm, play, monkeypatch):
    world.set("place", "shop")
    world.set("minute", 10 * 60)
    by(world, "odrun")
    ask = llm.ask

    async def barred(schema, *a, **k):
        r = await ask(schema, *a, **k)
        return r.model_copy(update={"barred": True}) if schema is schemas.Ruling else r
    monkeypatch.setattr(llm, "ask", barred)
    before = world.turn, world.minute, world.val("SELECT COUNT(*) FROM lines"), world.val("SELECT COUNT(*) FROM memories")
    ok, out = play("say @odrun Something of that kind.; wash")
    assert ok is False and [k["text"] for x, k in out if x == "aside"] == ["That is not part of this game."]
    assert (world.turn, world.minute, world.val("SELECT COUNT(*) FROM lines"), world.val("SELECT COUNT(*) FROM memories")) == before
    assert [k for k, _ in llm.prompts] == ["Ruling"]  # nobody else ever hears of it


def test_the_referee_is_told_who_is_under_eighteen(world):
    young = world.all("SELECT rowid AS rid,* FROM npcs WHERE age<18")
    assert young
    for n in world.all("SELECT rowid AS rid,* FROM npcs"):
        world.x("UPDATE npcs SET place=? WHERE id=?", world.here, n["id"])
        line = next(x for x in manifest.referee_view(world).splitlines() if x.startswith(f"n{n['rid']} = "))
        assert ("(under 18)" in line) == (n["age"] < 18)


def test_a_save_with_a_look_and_affairs_in_it_is_cleaned_once(seed_db, tmp_path, llm):
    p = tmp_path / "old.db"
    shutil.copy(seed_db, p)
    w = World(p)
    w.set("begun", True)
    me = w.me
    me["look"], me["age"] = LOOK, 26
    w.set("player", me)
    for k in looks.GONE:
        w.set(k, {})
    w.set("scars", ["left hand"])
    facts, held, mem = (w.val(f"SELECT COUNT(*) FROM {t}") for t in ("facts", "fact_holders", "memories"))
    add = lambda t: w.x("INSERT INTO facts(text,sens,about,minute) VALUES(?,1,'',5)", t).lastrowid
    known, kept = add("Something said in such a turn."), add("Clev asked Odrun to mend the bed, at the shop.")
    w.set("grown_facts", [known])
    for t in ("Odrun and Clev have been to bed together.", "Clev bared their chest or more to Odrun on purpose, at the shop."):
        w.x("INSERT INTO fact_holders VALUES(?,'edda',NULL,5)", add(t))
    for t in ("You went to bed with Clev, at the loft.", "You have begun to look out for Edda.", "Clev asked you about ash."):
        w.x("INSERT INTO memories(npc_id,minute,kind,text) VALUES('odrun',5,'event',?)", t)
    assert looks.old(w)
    items = w.val("SELECT SUM(qty) FROM items")
    w.con.close()
    w = World(p)
    assert not looks.old(w) and "look" not in w.me and w.get("scars") == ["left hand"] and w.val("SELECT SUM(qty) FROM items") == items
    assert (w.val("SELECT COUNT(*) FROM facts"), w.val("SELECT COUNT(*) FROM fact_holders")) == (facts + 1, held) and w.val("SELECT 1 FROM facts WHERE id=?", kept)
    assert w.val("SELECT COUNT(*) FROM memories") == mem + 1 and w.val("SELECT 1 FROM memories WHERE text='Clev asked you about ash.'")
    assert "LOOKMARK" not in str(view.state(w)) + manifest.scene(w, "odrun") + manifest.referee_view(w) + str(prompts.narrator_messages(w, ["You wait."], [], "wait"))
    now = w.con.total_changes
    w.con.close()
    w = World(p)
    assert w.con.total_changes < 3 and now  # the second opening has nothing to do
    w.con.close()


def test_the_page_shows_the_day_and_asks_for_no_look(world):
    s = view.state(world)["me"]
    assert "look" not in s and s["today"] == looks.today(world)
    page = "".join((config.ROOT / "web" / f).read_text() for f in ("app.js", "index.html"))
    assert "looktext" not in page and "askLook" not in page and 'type: "look"' not in page
    assert '"look"' not in inspect.getsource(server)


def test_the_round_table_is_told_to_leave_it_out():
    from game import table
    assert "No sexual content, no flirting and no romance" in table.WORLD
    assert table.BANNED.search("a brothel by the gate") and not table.BANNED.search("a lustre on the glaze")
