"""A stand-in for Claude, so the engine can be tested without spending anything. It is never used by the game itself."""
import re
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from game import build, schemas, table  # noqa: E402
from game.db import World  # noqa: E402


def act(verb, target="", to="", speech="", **k):
    d = dict(verb=verb, target=target, to=to, quantity=1, minutes=0, copper=0, speech=speech, quiet=False, skill="none", difficulty="ordinary",
             detail="", hours=0, materials=[], tools=[], parts=[], careful=False, outward="" if verb == "say" else "Clev does something.")
    return schemas.Act(**{**d, **k})


class FakeClaude:
    """Records every prompt. The player's text is a tiny script: `verb target key=value; ...`."""

    def __init__(self):
        self.prompts, self.reactions, self.fail_on, self.packets, self.objection = [], {}, None, {}, dict(approve=True, faults=[])

    def _log(self, kind, system, messages):
        text = "\n".join(b["text"] for b in system) + "\n"
        c = messages[0]["content"]
        text += c if isinstance(c, str) else "\n".join(b["text"] for b in c)
        self.prompts.append((kind, text))
        if self.fail_on == kind:
            raise RuntimeError("planted failure")
        return text

    async def ask(self, schema, model, system, messages, effort="low"):
        text = self._log(schema.__name__, system, messages)
        if schema is schemas.Ruling:
            acts = []
            for part in text.rsplit("[THE PLAYER TYPES]\n", 1)[1].split(";"):
                if part.strip().startswith("say "):
                    m = re.match(r"\s*say (?:@(\w+) )?(.*)", part)
                    acts.append(act("say", to=m[1] or "", speech=m[2]))
                elif part.strip().startswith("!"):
                    return schemas.Ruling(acts=[], aside="No.")
                else:
                    bits = part.split()
                    kw = dict(b.split("=", 1) for b in bits[1:] if "=" in b)
                    pos = [b for b in bits[1:] if "=" not in b]
                    for f in ("minutes",):
                        if f in kw:
                            kw[f] = int(kw[f])
                    for f in ("copper", "hours", "quantity"):
                        if f in kw:
                            kw[f] = float(kw[f])
                    for f in ("careful", "to_kill", "quiet"):
                        if f in kw:
                            kw[f] = kw[f] == "1"
                    if "detail" in kw:
                        kw["detail"] = kw["detail"].replace("_", " ")
                    for f in ("materials", "tools"):
                        if f in kw:
                            kw[f] = [x for x in kw[f].split(",") if x]
                    acts.append(act(bits[0], pos[0] if pos else "", **kw))
            return schemas.Ruling(acts=acts, aside="")
        if schema in (table.PlacePacket, table.NaturePacket, table.NewPlacePacket, table.NewNaturePacket, table.leaders.RanksPacket, table.makeup.MakeupPacket):
            return schema(**self.packets[schema.__name__].pop(0))
        if schema is table.Objection:
            return schema(**self.objection)
        if schema is schemas.Reaction:
            name = re.search(r"\[YOU ARE (.+?)\]", text)[1].title()
            d = dict(thought=f"PRIVATE-THOUGHT-{name.split()[0]}", stance="speak", urge=6, addressing="player", manner="", deed="none", deed_ref="", deed_to="", deed_copper=0, someone=None, regard=0)
            return schemas.Reaction(**{**d, **self.reactions.get(name.split()[0].lower(), {})})
        return schemas.Chronicle(people=[], places=[], prices=[], timber=[], hearsay=[schemas.Note(title="The well", note="Somebody mentioned the rope.")], talk=["Clev asked about ash."])

    async def speak(self, model, system, messages, effort="medium"):
        text = self._log("speak", system, messages)
        m = re.search(r"\[YOU ARE (.+?)\]", text)
        for piece in ('"Morning.', ' Mind the step."') if m else ("You do it. ", "It is quiet."):
            yield piece

    def drain(self, world):
        pass


@pytest.fixture(scope="session")
def seed_db(tmp_path_factory):
    p = tmp_path_factory.mktemp("w") / "seed.db"
    build.build(p, "test-seed")
    return p


@pytest.fixture
def world(seed_db, tmp_path):
    p = tmp_path / "world.db"
    shutil.copy(seed_db, p)
    w = World(p)
    w.set("begun", True)
    yield w
    w.con.close()


@pytest.fixture
def llm():
    return FakeClaude()


@pytest.fixture
def box():
    return table.Box(":memory:")


@pytest.fixture
def play(world, llm, box):
    import asyncio
    from game.director import Director
    d = Director(world, llm, box)

    def run(text):
        out = []

        async def emit(kind, **k):
            out.append((kind, k))
        ok = asyncio.run(d.turn(text, emit))
        return ok, out
    return run
