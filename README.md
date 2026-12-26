# Hollin

A text roleplay you play in your browser, on your own computer. The world, its clock and its rules run in Python. The 21 villagers and the narrator are played by Claude.

**Don't open `world.db` or `game/seed.bin` if you want to stay unspoiled.** Everything hidden is in those two files.

## Start

You need a paid Claude plan (Pro or Max), [Python 3.11+](https://www.python.org/downloads/) and [git](https://git-scm.com/downloads) (git is only for the per-turn saves).

1. Install [Claude Code](https://code.claude.com/docs/en/setup) and sign in once with your Claude plan:

       claude auth login

2. Run `python play.py` (on some computers `python3 play.py`). The first run sets itself up and takes a minute or two.
3. Your browser opens <http://localhost:8000>.

## Playing

Type what you do or say in your own words. Things to know:

- The rules engine decides what happens: time, travel, coin, what's in your hands, dice, craft. Dice are two ten-sided plus skill, against 8 (easy), 11, 14, 17 or 20.
- Whether you convince or fool someone is never a dice roll. That person decides.
- Saying something quietly to one person keeps the rest of the room from hearing the words, not from noticing.
- Sleeping, working or travelling moves everyone else's day on too.
- The Journal fills in from what you see and hear.

## Saves

Every turn is a git commit. Stop the game (Ctrl+C) first, then:

    python play.py rewind      list saved turns
    python play.py rewind 3    go back three turns
    python play.py new         put this world aside and start again

## Your plan

The game runs Claude Code on your computer for every villager's reply, so playing counts against your Claude plan's usage limits, the same ones Claude Code and the Claude apps use. There is no API key. If one is set on your computer, the game ignores it, and it refuses to start if Claude Code is signed in to an account billed by use. If you have turned on usage credits for your plan, Claude may use those once you pass its limits.

- A quiet scene is about 5 calls a turn and a full alehouse about 16. The panel on the right counts them.
- If you reach a limit, the turn is taken back, the game tells you when the limit resets, and nothing is lost.
- To use less, copy `.env.example` to `.env` and lower `HOLLIN_MAX_SPEAKERS`, set `HOLLIN_OFFSCREEN_PAIRS=0`, or give the narrator the villagers' model.
- This is for your own play with your own sign-in. Anyone else who plays needs to sign in with theirs.

## Tests

`.venv/bin/pip install pytest httpx`, then `.venv/bin/python -m pytest`. They use a stand-in for Claude and cost nothing. Failures print entry ids, never hidden text.
