#!/usr/bin/env python3
"""The Round Table. Fills in places nobody has found yet, on your Claude plan. Prints counts only, never what was written.

    python expand.py               five packets
    python expand.py --packets 12  as many as you like; each takes two to four Claude calls
    python expand.py --status      how much there is
    python expand.py --undo 7      take packet 7 out again, if nobody has been there

It may run while you play. What it writes comes into the world between turns.
"""
import asyncio
import sys
import traceback
from pathlib import Path

import play


async def main():
    from game import config, table
    from game.db import World
    from game.llm import Claude, trouble
    if not config.WORLD_DB.exists():
        sys.exit("There is no world yet. Start the game once first: python play.py")
    w, box, args = World(config.WORLD_DB), table.Box(), sys.argv[1:]
    if args[:1] == ["--status"]:
        print("\n".join(table.status(w, box)))
    elif args[:1] == ["--undo"] and len(args) == 2 and args[1].isdigit():
        w.begin()
        print(f"packet {args[1]}: {table.undo(w, box, int(args[1]))}")
        w.commit()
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
    except Exception as e:  # only where it broke: the message could quote what was written
        tb = traceback.extract_tb(e.__traceback__)[-1]
        sys.exit(f"stopped: {type(e).__name__} at {Path(tb.filename).name}:{tb.lineno}")
