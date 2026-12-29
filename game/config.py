"""Settings. Anything here can be overridden in a .env file next to play.py."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_env():
    f = ROOT / ".env"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                if v.strip():
                    os.environ.setdefault(k.strip(), v.strip().strip("\"'"))


_load_env()
_e = os.environ.get

WORLD_DB = Path(_e("HOLLIN_DB", ROOT / "save" / "world.db"))  # with packets.db and a history of its own, apart from the code
SEED_FILE = ROOT / "game" / "seed.bin"
PACKETS_FILE = ROOT / "game" / "packets.bin"
MODEL_DIR = Path(_e("HOLLIN_EMBED_DIR", ROOT / ".embed"))
WEB_DIR = ROOT / "web"
HOST = "127.0.0.1"
PORT = int(_e("HOLLIN_PORT", "8000"))

NPC_MODEL = _e("HOLLIN_NPC_MODEL", "claude-sonnet-5-6")
NARRATOR_MODEL = _e("HOLLIN_NARRATOR_MODEL", "claude-opus-5-6")
REFEREE_MODEL = _e("HOLLIN_REFEREE_MODEL", "claude-sonnet-5-6")
NPC_EFFORT = _e("HOLLIN_NPC_EFFORT", "medium")
REFEREE_EFFORT = _e("HOLLIN_REFEREE_EFFORT", "low")

MAX_SPEAKERS = int(_e("HOLLIN_MAX_SPEAKERS", "4"))      # voices per round
ROUNDS = int(_e("HOLLIN_ROUNDS", "2"))                  # villagers may answer each other
GLIMPSE_EVERY = int(_e("HOLLIN_GLIMPSE_EVERY", "2"))    # after this many turns of nothing but talk, a short look at the place; 0 for never
OFFSCREEN_PAIRS = int(_e("HOLLIN_OFFSCREEN_PAIRS", "2"))  # private conversations simulated per long gap
OFFSCREEN_LINES = int(_e("HOLLIN_OFFSCREEN_LINES", "4"))
TABLE = _e("HOLLIN_TABLE", "on").lower() != "off"        # the Round Table writes all the time the game is open
LEADERS = _e("HOLLIN_LEADERS", "on").lower() != "off"    # those who lead a town's guards, porters and the like are written the first time the player is there
TABLE_KEEP = min(95, max(0, int(_e("HOLLIN_TABLE_KEEP", "30")))) / 100  # the share of the plan it never touches, so that there is always some left to play with
TRANSCRIPT_CHARS = int(_e("HOLLIN_TRANSCRIPT_CHARS", "500000"))  # verbatim history kept in a villager's context; older scenes are recalled word for word when they matter
