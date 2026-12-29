# Hollin: how it fits together

GitHub `main` is the game. Every change starts from the newest `main`, goes on its own branch, and is put up as a pull request. The builder chat reviews and approves it; the chat that wrote it does not merge it. Nothing is built only on the PC.

| Part | Where it lives | Who looks after it |
| :--- | :--- | :--- |
| Code, rules, shipped content | this repository | any chat working on the game, on a branch |
| The game being played | the player's PC: a copy of `main`, or of a branch the player is trying out | the play chat, which runs turns and updates the copy |
| The save (`world.db`) and what the Round Table wrote (`packets.db`) | the player's PC only: `save/`, with a git history of its own, one commit a turn | never pushed, and never added to this repository |
| The Round Table | `game/table.py`; writes while the game is open and Claude Code is signed in | the overseer chat reviews it with `expand.py` and changes no code |

1. Fetch first, and look at the open branches. Do not work on files another open branch is changing.
2. Something shared, such as money, quality levels or database columns, is changed everywhere in one branch: the game, the Round Table's prompts and checks, packets already written, the upgrade for old saves, and the tests. Quality levels are `craft.TIERS`; `gear.TIER_LEVEL` must have one value for each.
3. A save is upgraded once. The game must be able to tell from the save itself that it was done, so nothing is converted twice: `World.__init__` in `game/db.py` looks at what tables and columns there are. Packets in the old money, `packets.bin` among them, are turned over as they are read (`game/coins.py`) and are not rewritten.
4. To update the PC: between turns, stop the game, back up `save/` outside the folder, try the new version on a copy, then switch.
5. The player must not be spoiled. Never show them hidden text from the world, the seed or a packet, in chat, commit messages, branch names or test output. `expand.py --read` prints hidden text; `expand.py --status` prints counts only.
6. Run every file in `tests/` before pushing: `python -m pytest -q`, with the Python in `.venv`. The files can run side by side.

The game can be played without the browser: `chat.py` talks to the running game from a command line and prints only what the player may see.

For a civilization in the atlas, start with [the civilization workflow](atlas/book/CIVILIZATION_WORKFLOW.md). The [progress table](atlas/book/CIVILIZATION_PROGRESS.md) tracks editorial work separately from tested game behaviour.
