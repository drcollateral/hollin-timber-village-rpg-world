"""Runs one turn from typed words to committed world state. A turn either happens completely or not at all."""
import asyncio
import re

from . import actions, callings, carry, config, crowd, jobs, leaders, life, lives, looks, owners, prompts, rules, shop, sim, social, table, vectors, view, water, wild
from .actions import record
from .db import asleep, in_hollin
from .llm import Declined, TurnError, PLAN
from .schemas import Chronicle, Reaction, Ruling


# first names that are words as well: at the start of a sentence they may be either
WORDS = frozenset("""amber angel april archer art ash aster august autumn bay bill bishop blaze bob brand bridge brook bud buck carol cat chance chase chip cliff clay cole colt constance coral crispin daisy dale dawn dean
    dell den drew earl ebb eve faith fern finch flint flora ford forest forester fox frank gale gem gene glen grace grant guy hale harmony harp harper hart hawk hazel heath heather hero holly honey hope hunter iris ivy jack
    jade jasper jay jet josh joy june kit lace lark laurel lily linden mace marigold mark mason may mercy merit merry miles mill minnow moss nat ned nettle nick noble norm oak olive opal otter pat patience pearl peg penny perch
    pierce pike pip piper poppy prudence ray raven red reed reeve rich robin rob rocky rod roe roger rook rose rowan ruby rue rush rusty sable sage sally sandy saffron scarlet shaw silver skip skye sky sparrow stew sterling stone
    storm sue summer sunny tab tally tansy tawny teal temperance thorn tern thrift tiller tod tom tor trip tuck verity vale vesper violet ward warden wade wick will willow win winter wood wren""".split())


def named(first, said):
    """Whether a first name is used as a name in what was said: written with its capital, and where that may be only the capital that every sentence
    begins with, no ordinary word, or standing by itself as when somebody is called."""
    for m in re.finditer(rf"\b{re.escape(first)}\b", said):
        before, after = said[:m.start()].rstrip(" \"'\u201c\u2018*_("), said[m.end():]
        begins = not before or bool(re.search(r"[.!?:;\n\u2026\u2014][\"'\u201d\u2019)*_]*$", before))
        if not begins or re.match(r"[,.!?]|['\u2019]s\b|$", after) or not (first.lower() in WORDS or re.search(rf"\b{re.escape(first.lower())}\b", said)):
            return True
    return False


def acquainted(w, a, b):
    """Whether one of them would speak of the other by name: they live in the same parts, or have something to do with one another."""
    return bool(a["is_local"] and b["is_local"] or a["home"] == b["home"] or b["home"] in w.near(pid=a["home"]) or w.val("SELECT 1 FROM relations WHERE a=? AND b=? OR a=? AND b=?", a["id"], b["id"], b["id"], a["id"]))


class Director:
    def __init__(self, world, llm, box=None):
        self.w, self.llm, self.box, self.leading, self.written = world, llm, box, None, None  # written: whom to tell when the world has something new to take in

    def table_talk(self):
        """Take in whatever the round table has made ready since last time. Only ever adds to places nobody has found."""
        if self.box and self.w.get("begun"):
            self.w.begin()
            try:
                table.apply_ready(self.w, self.box)
                self.w.commit()
            except BaseException:
                self.w.rollback()
                raise

    def lead(self):
        """While the player reads, whoever leads the groups of the town they are in is written, a group at a time, once. It waits if the plan is nearly used up."""
        if not self.box or self.leading or not config.LEADERS or any(used >= .9 for used, _ in PLAN.values()) or not (due := leaders.due(self.w, self.box)):
            return

        async def go(copy):
            try:
                await table.sit(copy, self.llm, self.box, *due)
            except Exception as e:  # the game goes on without them
                self.box.say(f"leaders not written: {type(e).__name__}")
            finally:
                copy.con.close()
                self.leading = None
            if self.written:
                await self.written()
        self.leading = asyncio.create_task(go(table.copy_of(self.w)))

    async def new_life(self, name, pronouns, trade, where, emit):
        """Somebody new, after a death. All or nothing, like a turn."""
        w = self.w
        if not w.get("dead"):
            raise TurnError("There is somebody living this life already.")
        if where not in [s["id"] for s in lives.starts(w)] or pronouns not in ("she/her", "he/him", "they/them"):
            raise TurnError(lives.how_to(w))
        if trade != "any" and trade not in callings.here(w, where):  # before a place is made ready for nothing
            raise TurnError(lives.how_to(w))
        w.begin()
        try:
            if where == "new":
                await emit("busy", text="The round table is making ready a place nobody has been.")
                box = self.box or table.Box(":memory:")
                where = await table.make_ready(w, self.llm, box)
            w.set("turn", w.turn + 1)
            lives.begin(w, name, pronouns, trade, where)
            self.llm.drain(w)
            w.commit()
        except BaseException:
            w.rollback()
            raise
        return True

    async def turn(self, text, emit):
        w = self.w
        self.table_talk()
        if w.get("dead"):
            who = lives.parse(w, text)
            if not who:
                raise TurnError(lives.how_to(w, text))
            return await self.new_life(who["name"], who["pronouns"], who["trade"], who["where"], emit)
        w.begin()
        try:
            committed = await self._turn(text.strip()[:4000], emit)
            self.llm.drain(w)
            w.commit() if committed else w.rollback()
            self.lead()
            return committed
        except BaseException:
            w.rollback()
            raise
        finally:
            w.grown_only = False

    async def _turn(self, text, emit):
        w, start = self.w, self.w.minute
        w.set("turn", w.turn + 1)
        w.set("long_gap", 0)
        shop.fetch(w)
        wild.outskirts(w)
        life.arrive(w)
        crowd.arrive(w)
        water.settle(w)
        looks.reckon(w)
        try:
            ruling = await self.llm.ask(Ruling, config.REFEREE_MODEL, *prompts.referee_messages(w, text), effort=config.REFEREE_EFFORT)
        except Declined:
            raise TurnError("Claude declined to handle that. Try putting it another way.")
        if ruling.barred:  # before anything is written down: it is as if it had never been typed
            await emit("aside", text="No. That does not happen here.")
            return False
        if not ruling.acts:
            await emit("aside", text=ruling.aside or "Nothing comes of that.")
            return False

        no = looks.stopped(w, ruling.acts, lambda ref: looks.anywhere(w, ref))
        if no:
            await emit("aside", text=no)
            return False
        w.grown_only = any(a.advance != "none" for a in ruling.acts)

        c = actions.Ctx(w)
        record(w, text, w.me["name"], "you", 1, witnesses=[])
        if ruling.aside:
            await emit("aside", text=ruling.aside)
        lacking = False
        for act in ruling.acts[:8]:
            if lacking and act.verb != "take":  # it was to be done with something they have not got
                c.fact("You go no further with what you meant to do, not having it.")
                break
            c.missing = False
            actions.perform(w, act, c)
            lacking = lacking or c.missing
            if act.advance in ("bare", "ask"):
                who = actions.person(w, act.to) or actions.person(w, act.target)
                if act.advance == "bare" and looks.grown(who):
                    looks.bared(w, who)
                    c.addressed.append(who["id"])
                elif looks.grown(who):
                    w.set("asked", dict(npc=who["id"], turn=w.turn))
                    c.addressed.append(who["id"])
            if c.seen.cut or c.stuck:  # what they meant to do there cannot be done here
                break
        if c.happened and any(a.verb == "attack" for a in ruling.acts):
            crowd.alarm(w, c)
        if not c.seen.cut:
            jobs.settle(w, c)
        for r in c.rolls:
            record(w, r, "", "roll", 1, witnesses=[])
            await emit("roll", text=r)
        sim.keep_company(w, c.addressed)  # people do not wander off, or drop off, in the middle of being spoken to

        if not c.happened and not c.seen.cut:  # none of it could be done: say why, and let it cost nothing
            await emit("aside", text=" ".join(dict.fromkeys(c.facts)) or "Nothing comes of that.")
            return False
        owners.recognise(w)
        visible = [f"{w.me['name']} (typed): {text}"]
        folk = [] if c.seen.dead or c.seen.cut == "rescued" else [n for n in crowd.heed(w, w.present(), c) if looks.grown(n) or not w.grown_only]
        react = asyncio.create_task(self._react(folk, c.addressed)) if folk else None
        try:
            if c.facts or c.seen.lines or not folk:
                await self._narrate(text, c, emit, visible)
            elif self._quiet_page():
                await self._narrate(text, c, emit, visible, glimpse=True)
            if react:
                await self._scene(await react, folk, emit, visible, c)
        finally:
            if react and not react.done():
                react.cancel()

        if c.seen.dead or w.get("dead"):
            await emit("state", state=view.state(w))
            await lives.end(w, self.llm, emit)
        else:
            if w.minute - start >= 240:
                await emit("busy", text="Elsewhere, the day goes on.")
                await self._offscreen(start, w.minute)
            self._names_and_places(visible)
            carry.notice(w)
            await emit("state", state=view.state(w))
            await emit("open")
            await self._chronicle(visible, [sim.label(n) for n in folk])
        return True

    # ------------------------------------------------------------ narration
    def _quiet_page(self):
        """Talk has run on for a while with nothing but voices: time for a glimpse of where it is happening."""
        last = self.w.val("SELECT MAX(turn) FROM lines WHERE kind='narration' AND visible=1")
        return self.w.turn - (last or 0) >= config.GLIMPSE_EVERY > 0

    async def _narrate(self, text, c, emit, visible, glimpse=False):
        w = self.w
        await emit("narration_start")
        out = ""
        try:
            async for t in self.llm.speak(config.NARRATOR_MODEL, *prompts.narrator_messages(w, [prompts.TALK] if glimpse else c.facts, c.seen.lines, text), effort="low"):
                out += t
                await emit("delta", text=t)
        except Declined:
            out = ""
        if not out.strip() and glimpse:  # nothing happened, so nothing is lost
            await emit("replace", text="")
            await emit("end")
            return
        if not out.strip():  # the bare facts will always do
            out = " ".join(c.facts + c.seen.lines) or "Nothing happens."
            await emit("replace", text=out)
        if c.seen.dead:
            out += "\n\n" + c.seen.dead
            await emit("delta", text="\n\n" + c.seen.dead)
        await emit("end")
        record(w, out.strip(), "", "narration", 1, witnesses=[])
        visible.append(out.strip())

    # ------------------------------------------------------------ people
    async def _react(self, folk, addressed):
        """Everyone present reacts privately, at the same time, each in their own context."""
        async def one(n):
            system, msgs = prompts.npc_messages(self.w, n, prompts.react_ask(self.w, n, addressed))
            try:
                return n["id"], await self.llm.ask(Reaction, config.NPC_MODEL, system, msgs, effort=config.NPC_EFFORT)
            except Declined:
                return n["id"], None
        return dict(await asyncio.gather(*(one(n) for n in folk)))

    async def _scene(self, reactions, folk, emit, visible, c):
        w, by_id, spoken = self.w, {n["id"]: n for n in folk}, []
        addressed = list(c.addressed)
        for round_ in range(max(1, config.ROUNDS)):
            queue = []
            for nid, r in reactions.items():
                if r is None or c.seen.dead or w.npc(nid)["place"] != w.here:
                    continue
                n = by_id[nid]
                w.x("INSERT INTO inner_life(npc_id,turn,minute,text) VALUES(?,?,?,?)", nid, w.turn, w.minute, r.thought)
                if round_ == 0 and r.regard and (c.spoke or c.did):
                    social.shift(w, nid, "player", .5 * max(-1, min(1, r.regard)))
                if round_ == 0 and r.drew and (c.spoke or c.did):
                    looks.stir(w, n, r.drew)
                talks = r.stance in ("speak", "interrupt") and (nid in addressed or r.urge >= 5)
                if talks:
                    queue.append((r.urge + (6 if nid in addressed else 0) + (3 if r.stance == "interrupt" else 0) + by_id[nid]["talk"] / 10, nid))
                elif r.stance in ("gesture", "leave") and r.manner.strip():
                    await self._deed_line(n, r.manner.strip(), emit, visible)
                if r.stance == "leave" and nid not in addressed:
                    p = w.place(w.here)
                    out = n["home"] if n["home"] != w.here else "yard"
                    if in_hollin(p) or n["home"] != w.here:
                        w.x("UPDATE npcs SET place=?, doing='keeping out of the way', held_until=? WHERE id=?", out, w.minute + 40, nid)
                if not talks and r.deed not in ("none", "tell_of_someone"):
                    line, _ = actions.deed(w, n, r, c)
                    if line:
                        await self._deed_line(n, line, emit, visible)
            queue.sort(reverse=True)
            answered = []
            for _, nid in queue[:config.MAX_SPEAKERS]:
                if c.seen.dead or w.npc(nid)["place"] != w.here or asleep(w.npc(nid)):
                    continue
                line, note = actions.deed(w, by_id[nid], reactions[nid], c)
                if line:
                    await self._deed_line(by_id[nid], line, emit, visible)
                await self._voice(by_id[nid], reactions[nid], note, bool(spoken), emit, visible)
                spoken.append(nid)
                answered.append(reactions[nid].addressing.strip().lower())
            if c.seen.dead:
                await self._deed_line(None, c.seen.dead, emit, visible)
                return
            if queue:
                c.seen.cut = None
                sim.advance(w, min(6, 1 + len(queue)), "idle", seen=c.seen)
                if c.seen.cut in ("dead", "rescued"):
                    await self._deed_line(None, c.seen.dead or c.seen.lines[-1], emit, visible)
                    return
            # another round only if somebody spoke to a villager who has not yet answered
            named = [n for n in folk if w.npc(n["id"])["place"] == w.here and n["id"] not in spoken
                     and any(a and a not in ("player", "room") and (a in n["name"].lower() or n["name"].lower() in a) for a in answered)]
            if not named:
                break
            addressed = [n["id"] for n in named]
            reactions = await self._react([w.npc(n) for n in addressed], addressed)
        for s in [s for s in c.seen.lines if s.endswith((" leaves.", " comes in.", " comes along."))]:
            if not any(s in v for v in visible) and not c.facts:
                await self._deed_line(None, s, emit, visible)

    async def _deed_line(self, n, text, emit, visible):
        name = sim.label(n) if n else ""
        if n and not n["known_name"]:
            text = text.replace(n["name"], name).replace(n["name"].split()[0], name)
        record(self.w, text, "", "act", 1)
        visible.append(text)
        await emit("deed", text=text)

    async def _voice(self, n, reaction, note, last, emit, visible):
        w = self.w
        system, msgs = prompts.npc_messages(w, n, prompts.speak_ask(w, n, reaction, note, last))
        await emit("voice_start", name=sim.label(n))
        out = ""
        try:
            async for t in self.llm.speak(config.NPC_MODEL, system, msgs, effort=config.NPC_EFFORT):
                out += t
                await emit("delta", text=t)
        except Declined:
            out = ""
        out = out.strip()
        if not out:
            out = "says nothing."
            await emit("replace", text=out)
        await emit("end")
        record(w, out, n["name"], "voice", 0)
        # the player's copy carries the name the player knows
        record(w, out, sim.label(n), "voice_seen", 1, witnesses=[])
        visible.append(f"{sim.label(n)}: {out}")

    # ------------------------------------------------------------ bookkeeping
    def _names_and_places(self, visible):
        """Names and subjects open up in the journal when they are actually spoken or read. A first name is enough only for somebody who is
        here, or when somebody who knows them says it; a full name is enough from anybody."""
        w, heard = self.w, visible[1:]
        text, near, here = "\n".join(heard).lower(), w.near(), {n["id"] for n in w.present(awake=False)}
        every = w.all("SELECT * FROM npcs")
        by_label = {sim.label(n): n for n in every if n["known_name"] or n["place"] == w.here}
        said = [(by_label.get(v.split(": ", 1)[0]), v) for v in heard]
        for n in every:
            if n["known_name"]:
                continue
            first = n["name"].split()[0]
            if any(re.search(rf"\b{re.escape(n['name'])}\b", v) and " " in n["name"] for _, v in said) or any(
                    (n["id"] in here or by and acquainted(w, by, n)) and named(first, v.split(": ", 1)[1] if by else v) for by, v in said):
                w.x("UPDATE npcs SET known_name=1 WHERE id=?", n["id"])
        import json
        for e in w.all("SELECT entry_id,keywords,place_id FROM lore WHERE discovered_by_player=0 AND hollin_common_knowledge<>''"):
            word = re.compile(rf"\b{re.escape(json.loads(e['keywords'])[0].lower())}\b")
            if any(word.search(v.lower()) and ({"yard", e["place_id"]} & near or by and by["is_local"]) for by, v in said):  # elsewhere the same word is only a word
                w.x("UPDATE lore SET discovered_by_player=1 WHERE entry_id=?", e["entry_id"])
        life.told(w, "\n".join(heard))
        for e in w.all("SELECT id,title,place_id FROM encyclopedia WHERE known=0"):
            if e["place_id"] in near and e["title"].lower().removeprefix("the ") in text and re.search(rf"\b{re.escape(e['title'].lower().removeprefix('the '))}s?\b", text):
                w.x("UPDATE encyclopedia SET known=1 WHERE id=?", e["id"])

    async def _chronicle(self, visible, present):
        """The notebook writer is shown only what the player was shown, so it cannot leak."""
        w = self.w
        try:
            ch = await self.llm.ask(Chronicle, config.REFEREE_MODEL, *prompts.chronicle_messages(w, visible, present, w.all("SELECT title,body FROM journal WHERE tab NOT LIKE '%@%' ORDER BY id DESC LIMIT 60")), effort="low")
        except (Declined, TurnError):
            return  # a missing note is not worth losing a turn over
        for tab in ("people", "places", "prices", "timber", "hearsay"):
            for n in getattr(ch, tab)[:4]:
                if n.title.strip() and n.note.strip() and not w.val("SELECT 1 FROM journal WHERE lower(title)=lower(?) AND body=? AND tab NOT LIKE '%@%'", n.title.strip(), n.note.strip()):
                    w.x("INSERT INTO journal(tab,title,body,minute) VALUES(?,?,?,?)", tab, n.title.strip(), n.note.strip(), w.minute)
        folk = [n["id"] for n in w.present() if n["is_local"] and (looks.grown(n) or not w.grown_only)]
        if folk:
            for t in ch.talk[:2]:
                f = social.add_fact(w, t, 0, folk)
                if w.grown_only:
                    w.set("grown_facts", w.get("grown_facts", []) + [f])

    async def _offscreen(self, start, end):
        """Private conversations between villagers while the player slept, worked or walked. Heard by those two and no one else."""
        w = self.w
        pairs = social.tense_pairs(w, sim.groups_between(w, start, end), config.OFFSCREEN_PAIRS)
        # one conversation after another: each writes to the record, and the next may involve someone who remembers it
        for (a, b), place, minute in pairs:
            now = f"{rules.stamp(w, minute)}, {w.place(place)['name']}."
            for i in range(config.OFFSCREEN_LINES):
                n, other = (w.npc(a), w.npc(b)) if i % 2 == 0 else (w.npc(b), w.npc(a))
                system, msgs = prompts.npc_messages(w, n, prompts.offscreen_ask(w, n, other, sim.scheduled(n, minute)[1], i == 0), place=now)
                out = ""
                try:
                    async for t in self.llm.speak(config.NPC_MODEL, system, msgs, effort="low"):
                        out += t
                except (Declined, TurnError):
                    break
                if out.strip():
                    record(w, out.strip(), n["name"], "voice", 0, place=place, minute=minute, witnesses=[a, b])
