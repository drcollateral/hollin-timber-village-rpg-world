# Hollin

A text roleplay you play in your browser, on your own computer. The world, its clock and its rules run in Python. The 21 villagers and the narrator are played by Claude.

**Don't open `world.db` or `game/seed.bin` if you want to stay unspoiled.** Everything hidden is in those two files.

## Start

You need [Python 3.11+](https://www.python.org/downloads/) and [git](https://git-scm.com/downloads) (git is only for the per-turn saves).

1. Give the game access to Claude. This is a Claude Console account, billed by use, and separate from a Claude subscription.

       ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart

   To use a key, copy `.env.example` to `.env` and paste it after `ANTHROPIC_API_KEY=` (remove the `#`).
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

## Settings and cost

`.env.example` lists the settings. Each person in the room is a separate set of Claude calls, so crowded rooms cost more. The panel on the right shows an estimate of what you've spent. To spend less, lower `HOLLIN_MAX_SPEAKERS` or set `HOLLIN_OFFSCREEN_PAIRS=0`.

## Tests

`.venv/bin/pip install pytest httpx`, then `.venv/bin/python -m pytest`. They use a stand-in for Claude and cost nothing. Failures print entry ids, never hidden text.
