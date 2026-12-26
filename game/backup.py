"""One git commit per turn, so any turn can be gone back to, except past a death."""
import json
import os
import re
import sqlite3
import subprocess

from . import config

ID = ["-c", "user.name=Hollin", "-c", "user.email=save@hollin.invalid", "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false"]


def git(*a, check=True):
    # the save folder's own .git is named outright, so that a save can never end up in the history of the code around it
    r = subprocess.run(["git", "--git-dir=.git", "--work-tree=.", *ID, *a], cwd=config.WORLD_DB.parent, capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(r.stderr.strip() or f"git {a[0]} failed")
    return r.stdout


def available():
    """Saves are kept in a folder of their own: never in the code's, nor in any other history that was there before."""
    here = config.WORLD_DB.parent
    try:
        subprocess.run(["git", "--version"], capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return False
    return here.resolve() != config.ROOT.resolve() and (not (here / ".git").exists() or git("config", "hollin.saves", check=False).strip() == "true")


def ensure():
    here = config.WORLD_DB.parent
    if not (here / ".git").exists():
        subprocess.run(["git", "init", "-q", "-b", "main", "."], cwd=here, capture_output=True, check=True)
        git("config", "hollin.saves", "true")
    if not turns(1):
        git("add", "-f", config.WORLD_DB.name)
        git("commit", "-q", "-m", "as it was when saving began", "--", config.WORLD_DB.name)


def move_in():
    """A save from before saves had their own folder is moved there. The packets go with it, and first: a world must never be without its own."""
    if "HOLLIN_DB" in os.environ:
        return
    new = config.WORLD_DB.parent
    new.mkdir(exist_ok=True)
    if not (config.ROOT / "world.db").exists() or config.WORLD_DB.exists():
        return
    for name in ("packets.db-journal", "packets.db", "world.db-journal", "world.db"):
        if (config.ROOT / name).exists():
            (config.ROOT / name).rename(new / name)


def save(turn, when):
    name = config.WORLD_DB.name
    git("add", "-f", name)
    if git("status", "--porcelain", "--", name).strip():
        git("commit", "-q", "-m", f"turn {turn}: {when}", "--", name)
    if turn % 40 == 0:
        git("gc", "-q", "--prune=now", check=False)  # the world file changes a little each turn; packing keeps history small


def turns(limit=30):
    out = git("log", f"-{limit}", "--format=%h%x09%s", "--", config.WORLD_DB.name, check=False)
    return [l.split("\t", 1) for l in out.splitlines() if l]


def rewind(n):
    """Go back n turns by restoring the older file as a new commit. Nothing is lost."""
    past = turns(n + 1)
    if len(past) <= n:
        raise RuntimeError(f"There are only {max(0, len(past) - 1)} saved turns to go back through.")
    ref, what = past[n]
    now = sqlite3.connect(config.WORLD_DB)
    try:
        row = now.execute("SELECT value FROM meta WHERE key='lives'").fetchone()
        ended = json.loads(row[0])[-1] if row and row[0] != "[]" else None
        turn = re.search(r"turn (\d+)", what)
        if ended and int(turn[1] if turn else 0) < ended["turn"]:
            raise RuntimeError(f"{ended['name']} is dead, and that cannot be taken back. You can go back no further than that turn.")
        # written through SQLite, not over the file, so that it works on Windows while something has the world open
        old = config.WORLD_DB.with_suffix(".building")
        old.write_bytes(subprocess.run(["git", "--git-dir=.git", "show", f"{ref}:{config.WORLD_DB.name}"], cwd=config.WORLD_DB.parent, capture_output=True, check=True).stdout)
        src = sqlite3.connect(old)
        try:
            src.backup(now)
        finally:
            src.close()
            old.unlink()
    finally:
        now.close()
    git("commit", "-q", "-m", f"back to {what}", "--", config.WORLD_DB.name, check=False)
    return what
