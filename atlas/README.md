# The atlas: the book and the board

The wider world, with Hollin somewhere in it. **Nothing in `game/` reads this folder.**

![The board](the-board.jpg)

| Part | What it is |
| :--- | :--- |
| `book/site/` | The Traveller's Encyclopedia: a 3D book with turning pages. 13 powers, 12 chapters of the past, 65 peoples, 70 ordinary places, 18 empty places. |
| `book/site/encyclopedia.md` | The whole book as plain text. The easiest thing to read here, or to give to another chat. |
| `board/site/` | The cork board: every people's own map, pinned where they live. |
| `globe/` | The planet the maps are cut from, and the scripts that made it. |
| `book/canon.md` | One history for the whole world. Anything new has to agree with it. |
| `book/ecology/` | Detailed regional ecology and basin reference write-ups. |

## To open them

GitHub shows the pages as code. From this folder run `python -m http.server 8094 --bind 127.0.0.1`, then open `http://127.0.0.1:8094/book/site/` or `http://127.0.0.1:8094/board/site/`. They need the internet for three.js and the fonts. Links between the book and the board go to the player's private pages on claude.ai.

## To change them

Run everything from this folder. It needs Python with Pillow, NumPy and SciPy, and Node.

- **A chapter:** edit its file in `book/entries`, `plain`, `powers`, `history` or `wild`, then run `python book/pack.py`.
- **A picture:** put a PNG of any shape at `book/art_user/NAME.png` (NAME as in `book/plan.json`), then run `python book/pack.py`. It takes the place of the drawn one. Upright pictures get a tall plate. The five there were brought by the player.
- **A new people:** `book/add_settling.py` shows every file it touches.
- **A map:** `python board/draw2.py NAME`, then `board/pack.py` and `board/plain.py`. After `board/pack.py`, put back each map's `b` in `board/site/maps.json` and the full map in `board/site/g/`; the page loads the maps in those bundles.

The planet's raw data (`globe/sim/out`, about 500 MB) is not kept here. `board/draw2.py`, `board/pack.py` and the scripts in `globe/sim` need it; `globe/sim/one.sh` makes a world from a seed. The finished maps are all here, so the book can be rebuilt without it. The scripts use Windows fonts.

## Next to other branches

`claude/hopeful-ride-133sw2` keeps an older copy of the text, the first draft with 64 peoples, in `book/`. `atlas/book/site/encyclopedia.md` is the newer one. The Settling in this folder is a reworked version of the Veshti from `claude/loving-clarke-wjqbnv`.

## Jobs

`atlas/book/professions/professions.json` lists the jobs a character could have in each of the 65 places: 14 or more found only there, and 141 ordinary trades with letters saying what the land must have. `make.py` (run from `atlas/`) builds it from the text files beside it. Nothing in the game reads it yet.
