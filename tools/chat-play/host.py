"""Run Hollin with its Claude calls answered through files, by helpers of the chat session.  host.py GAME_FOLDER JOBS_FOLDER PORT
Each call becomes NNNN.txt; whoever answers writes NNNN.out. Nothing in the game's own code is changed."""
import asyncio, json, sys, time
from pathlib import Path
root, jobs, port = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), int(sys.argv[3])
sys.path.insert(0, str(root))
import uvicorn
from pydantic import ValidationError
from game import backup, config
from game.db import World
from game.llm import SYSTEM, TurnError, _read
from game.director import Director
from game.server import create_app
from game.table import Box


class Files:
    n = 0

    async def _call(self, system, messages, tail=""):
        c = messages[0]["content"]
        text = "\n\n".join([SYSTEM, *(b["text"] for b in system), *([c] if isinstance(c, str) else [b["text"] for b in c]), *([tail] if tail else [])])
        Files.n += 1
        stem = f"{time.strftime('%H%M%S')}-{Files.n:04d}"
        tmp, ask, out = jobs / f"{stem}.tmp", jobs / f"{stem}.txt", jobs / f"{stem}.out"
        tmp.write_text(text, encoding="utf-8"); tmp.replace(ask)
        try:
            last, end = None, time.monotonic() + 480
            while time.monotonic() < end:
                if out.exists():
                    size = out.stat().st_size
                    if size and size == last:
                        return out.read_text(encoding="utf-8-sig").strip()
                    last = size
                await asyncio.sleep(.25)
            raise TurnError("A voice took too long to answer. Try again.")
        finally:
            ask.unlink(missing_ok=True); out.unlink(missing_ok=True)

    async def ask(self, schema, model, system, messages, effort="low"):
        form = "[HOW TO ANSWER]\nOne JSON object that fits this JSON Schema, with every field present. No other text, no code fence.\n" + json.dumps(schema.model_json_schema(), separators=(",", ":"))
        for _ in range(2):
            try:
                return _read(schema, await self._call(system, messages, form))
            except ValidationError:
                continue
        raise TurnError("An answer could not be read twice running. Try again.")

    async def speak(self, model, system, messages, effort="medium"):
        yield await self._call(system, messages)

    def drain(self, world):
        pass


for f in jobs.glob("*-*.*"):
    f.unlink()
backup.move_in()
if backup.available():
    backup.ensure()
world, box = World(config.WORLD_DB), Box()
Director(world, None, box).table_talk()  # what the Round Table has ready goes in; nothing new is written from here
uvicorn.run(create_app(world, Files(), box=box), host="127.0.0.1", port=port, log_level="warning")
