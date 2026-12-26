#!/usr/bin/env python3
"""The Round Table. The game runs it by itself all the time it is open; this is for running it without the game.
It uses your Claude plan, and prints counts only, never what was written.

    python expand.py               five packets
    python expand.py --packets 12  as many as you like; each takes two to four Claude calls
    python expand.py --always      go on for as long as this window is open, resting to spare your plan
    python expand.py --status      how much there is
    python expand.py --undo 7      throw packet 7 out; it leaves the world before the next turn, if nobody has been there

For the overseer. THE FIRST OF THESE PRINTS SPOILERS: never run it if you are the player.
    python expand.py --read        everything not yet reviewed, three packets at a time (or --read 7 for one)
    python expand.py --pass 7      mark packet 7 as reviewed
    python expand.py --note "..."  a standing note every writer is given from now on
    python expand.py --notes       list them        --unnote 2   take one away

It may run while you play. What it writes comes into the world between turns.
"""
import asyncio
import sys
import time
import traceback
from pathlib import Path

import play


async def main():
    from game import backup, config, table
    from game.db import World
    from game.llm import Claude, trouble
    backup.move_in()
    if not config.WORLD_DB.exists():
        sys.exit("There is no world yet. Start the game once first: python play.py")
    w, box, args = World(config.WORLD_DB), table.Box(), sys.argv[1:]
    if args[:1] == ["--status"]:
        print("\n".join(table.status(w, box)))
    elif args[:1] == ["--undo"] and len(args) == 2 and args[1].isdigit():
        k = box.read(int(args[1]))
        rows = w.val("SELECT 1 FROM packet_rows WHERE packet=?", int(args[1]))
        p = w.place(k["place"]) if k and rows else None
        if not k or (p and (p["known"] or p["visited"])):
            sys.exit("no such packet" if not k else f"packet {args[1]}: its place has been found, so it stays")
        box.set(int(args[1]), "off")
        print(f"packet {args[1]}: off")
    elif args[:1] == ["--read"]:
        import json
        for i in [int(args[1])] if len(args) == 2 else box.unread()[:3]:
            print(json.dumps(box.read(i), indent=1, ensure_ascii=False))
    elif args[:1] == ["--pass"] and len(args) == 2:
        box.seen(int(args[1]))
        print(f"packet {args[1]}: reviewed")
    elif args[:1] == ["--note"] and len(args) == 2 and args[1].strip():
        if len(box.advice()) >= 15:
            sys.exit("there are fifteen notes already; take one away first")
        box.con.execute("INSERT INTO advice(text) VALUES(?)", (args[1].strip()[:400],))
        print("noted")
    elif args[:1] == ["--notes"]:
        print("\n".join(f"{i}: {t}" for i, t in box.advice()) or "none")
    elif args[:1] == ["--unnote"] and len(args) == 2:
        box.con.execute("DELETE FROM advice WHERE id=?", (int(args[1]),))
        print("gone")
    elif args == ["--always"]:
        why = trouble()
        if why:
            sys.exit(why)

        async def copy():
            return table.copy_of(w)

        async def tell(what, wait=0, why=""):
            box.say(what + (f", {why}" if why else ""))
            print(f"{time.strftime('%H:%M')} {what}" + (f" for {wait / 60:.0f} minutes, {why}" if wait else f", {box.written()} so far"), flush=True)
        await table.always(copy, Claude(), box, tell)
    elif not args or (args[0] == "--packets" and len(args) == 2 and args[1].isdigit()):
        why = trouble()
        if why:
            sys.exit(why)
        await table.expand(w, Claude(), box, int(args[1]) if args else 5)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    play.bootstrap(__file__)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
    except Exception as e:  # only where it broke: the message could quote what was written
        tb = traceback.extract_tb(e.__traceback__)[-1]
        sys.exit(f"stopped: {type(e).__name__} at {Path(tb.filename).name}:{tb.lineno}")
