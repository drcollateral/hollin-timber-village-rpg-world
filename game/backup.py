"""One git commit per turn, so any turn can be gone back to, except past a death."""
import json
import re
import sqlite3
import subprocess

from . import config

ID = ["-c", "user.name=Hollin", "-c", "user.email=save@hollin.invalid", "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false"]


def git(*a, check=True):
    r = subprocess.run(["git", *ID, *a], cwd=config.ROOT, capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(r.stderr.strip() or f"git {a[0]} failed")
    return r.stdout


def available():
    try:
        subprocess.run(["git", "--version"], capture_output=True, check=True)
        return config.WORLD_DB.parent == config.ROOT
    except (OSError, subprocess.CalledProcessError):
        return False


def ensure():
    if not (config.ROOT / ".git").exists():
        git("init", "-q", "-b", "main")
        git("add", ".")
        git("commit", "-q", "-m", "Hollin, as built")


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
        old.write_bytes(subprocess.run(["git", "show", f"{ref}:./{config.WORLD_DB.name}"], cwd=config.ROOT, capture_output=True, check=True).stdout)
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
