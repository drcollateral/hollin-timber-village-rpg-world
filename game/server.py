"""Local web server. Sends the browser nothing that did not come through view.py or was not written for the player."""
import asyncio
import sys
import time
import traceback
from contextlib import asynccontextmanager
from urllib.parse import urlparse

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import backup, config, looks, rules, table, view
from .director import Director
from .llm import TurnError

PRONOUNS = ("she/her", "they/them", "he/him")


def create_app(world, llm, saves=True, trouble=None, box=None, writer=None):
    @asynccontextmanager
    async def life(_):
        job = asyncio.create_task(table.always(copy, writer, box, tell)) if writer and box and config.TABLE else None
        yield
        if job:
            job.cancel()
            await asyncio.gather(job, return_exceptions=True)

    app = FastAPI(lifespan=life, docs_url=None, redoc_url=None, openapi_url=None)
    director, lock, sockets = Director(world, llm, box), asyncio.Lock(), set()
    saves = saves and backup.available()
    status = {"trouble": trouble, "table": None}

    async def emit(kind, **data):
        for s in list(sockets):
            try:
                await s.send_json(dict(type=kind, **data))
            except Exception:
                sockets.discard(s)

    async def copy():
        async with lock:  # never in the middle of a turn
            return table.copy_of(world)

    async def written():
        """People of the town the player is in have been written: they are there now, not only after the next turn."""
        async with lock:
            director.table_talk()
            director.lead()
            await emit("state", state=view.state(world), almanac=view.almanac(world))
    director.written = written

    async def tell(what, wait=0, why=""):
        """What the page says about the Round Table: that it is writing or resting, and how much there is. Never what."""
        text = "writing now" if what == "writing" else f"resting until {time.strftime('%H:%M' if wait < 72000 else '%a %H:%M', time.localtime(time.time() + wait))}, {why}"
        box.say(text)
        status["table"] = dict(text=text, written=box.written())
        await emit("table", **status["table"])

    async def save():
        if saves:
            try:
                await asyncio.to_thread(backup.save, world.turn, rules.stamp(world, world.minute))
            except Exception as e:
                await emit("notice", text=f"The turn is kept, but the git backup failed: {e}")

    async def look(age, text):
        """How the player's character looks: set once, between turns."""
        async with lock:
            bad = "There is nobody to describe." if not world.get("begun") or world.get("dead") else looks.put(world, age, text)
            await emit("look_no" if bad else "notice", text=bad or "That is how you look from now on.")
            if not bad:
                await save()
            await emit("state", state=view.state(world))

    async def play(text, new=None):
        async with lock:
            await emit("begin_turn", text=text)
            was_dead = bool(world.get("dead"))
            try:
                if await (director.new_life(*new, emit) if new else director.turn(text, emit)):
                    await save()
                    if was_dead and not world.get("dead"):
                        await emit("fresh", log=view.log(world))
                    await emit("state", state=view.state(world), almanac=view.almanac(world))
                    await emit("open")
                else:
                    await emit("unsaid")
            except TurnError as e:
                await emit("void", text=str(e), log=view.log(world))
            except Exception as e:
                # Never print the message: it could quote hidden text. The place in the code is enough.
                tb = traceback.extract_tb(e.__traceback__)[-1]
                print(f"  [fault] {type(e).__name__} at {tb.filename.rsplit('/', 1)[-1]}:{tb.lineno}", file=sys.stderr)
                await emit("void", text="Something broke, and the turn was taken back. The world is as it was.", log=view.log(world))

    async def begin(name, pronouns):
        async with lock:
            if world.get("begun"):
                return
            me = world.me
            me["name"] = "".join(ch for ch in name if ch.isalpha() or ch in " -'").strip()[:30] or "Clev"
            me["pronouns"] = pronouns if pronouns in PRONOUNS else "she/her"
            world.set("player", me)
            world.set("begun", True)
            director.table_talk()
            await save()
            await emit("state", state=view.state(world), almanac=view.almanac(world))

    @app.websocket("/ws")
    async def ws(s: WebSocket):
        host = urlparse(s.headers.get("origin") or "").hostname
        if host not in ("localhost", "127.0.0.1", "testserver"):
            await s.close(1008)  # other web pages may not talk to your game
            return
        await s.accept()
        await s.send_json(dict(type="hello", state=view.state(world), log=view.log(world), almanac=view.almanac(world), trouble=status["trouble"], busy=lock.locked(), table=status["table"]))
        sockets.add(s)
        tasks = set()
        try:
            while True:
                m = await s.receive_json()
                if m.get("type") == "begin":
                    await begin(str(m.get("name", "")), str(m.get("pronouns", "")))
                elif m.get("type") == "look":
                    await look(str(m.get("age", "")), str(m.get("text", "")))
                elif m.get("type") in ("act", "new_life") and world.get("begun"):
                    new = [str(m.get(k, "")) for k in ("name", "pronouns", "trade", "where")] if m["type"] == "new_life" else None
                    if not new and not str(m.get("text", "")).strip():
                        continue
                    t = asyncio.create_task(play(f"{new[0][:30]} sets out." if new else str(m["text"]), new))
                    tasks.add(t)
                    app.state.tasks.add(t)
                    t.add_done_callback(app.state.tasks.discard)
        except (WebSocketDisconnect, ValueError, RuntimeError):
            pass
        finally:
            sockets.discard(s)  # a turn already under way finishes even if the page is closed

    app.state.tasks = set()

    @app.get("/")
    async def index():
        return FileResponse(config.WEB_DIR / "index.html", headers={"Cache-Control": "no-cache"})

    app.mount("/web", StaticFiles(directory=config.WEB_DIR), name="web")
    return app
