#!/usr/bin/env python3
"""Hollin.

    python play.py            start the game
    python play.py rewind     list saved turns
    python play.py rewind 3   go back three turns, but never past a death
    python play.py new        put the current world aside and start again
"""
import os
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def bootstrap(script=None):
    """Run inside a private virtual environment, making it the first time."""
    if sys.version_info < (3, 11):
        sys.exit("Hollin needs Python 3.11 or newer.")
    venv = ROOT / ".venv"
    py = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if Path(sys.prefix).resolve() == venv.resolve():
        return
    stamp, want = venv / "installed.txt", (ROOT / "requirements.txt").read_text()
    if not py.exists() or not stamp.exists() or stamp.read_text() != want:
        print("Setting up (first time only, a minute or two)...")
        if not py.exists():
            subprocess.check_call([sys.executable, "-m", "venv", str(venv)])
        subprocess.check_call([str(py), "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", str(ROOT / "requirements.txt")])
        stamp.write_text(want)
    try:
        sys.exit(subprocess.call([str(py), str(script or ROOT / "play.py"), *sys.argv[1:]]))
    except KeyboardInterrupt:
        sys.exit(0)


def main():
    bootstrap()
    sys.path.insert(0, str(ROOT))
    from game import backup, build, config
    from game.db import World
    from game.vectors import embed

    backup.move_in()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "start"
    if cmd == "rewind":
        if len(sys.argv) < 3:
            for i, (_, what) in enumerate(backup.turns()):
                print(f"  {'now' if i == 0 else i:>4}  {what}")
            return
        try:
            print("Now at", backup.rewind(int(sys.argv[2])))
        except RuntimeError as e:
            sys.exit(str(e))
        return
    if cmd == "new":
        if config.WORLD_DB.exists():
            aside = config.WORLD_DB.with_name(f"world-{time.strftime('%Y%m%d-%H%M%S')}.db")
            config.WORLD_DB.rename(aside)
            print(f"The old world is kept as {aside.name}.")
    elif cmd != "start":
        sys.exit(__doc__)

    if not embed.ready():
        print("Fetching the memory model (80 MB, once)...")
        embed.download()
    if not config.WORLD_DB.exists():
        build.build()
    if backup.available():
        backup.ensure()

    import uvicorn
    from game.llm import Claude, trouble as check
    from game.server import create_app
    from game.director import Director
    from game.table import Box
    world, llm, box = World(config.WORLD_DB), Claude(), Box()
    Director(world, llm, box).table_talk()
    trouble = check()
    url = f"http://localhost:{config.PORT}"
    print(f"\n{url}\n\n{world.get('almanac')}")
    if trouble:
        print(f"\nBefore you can play: {trouble}")
    if not os.environ.get("HOLLIN_NO_BROWSER"):
        threading.Timer(1.0, webbrowser.open, [url]).start()
    uvicorn.run(create_app(world, llm, trouble=trouble, box=box, writer=None if trouble else Claude()), host=config.HOST, port=config.PORT, log_level="warning")


if __name__ == "__main__":
    main()
