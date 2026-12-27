# The Traveller's Encyclopedia

The book of the wider world. It is kept beside the game: nothing in `game/` reads this folder.

| File | What it is |
| :--- | :--- |
| `Travellers_Encyclopedia.md` | The first draft, unchanged: 64 peoples and 18 empty places. The reference for facts. |
| `Fivefoot.md` | A new people, first draft. Not in the encyclopedia yet. Meant for Morvane, on the high ground in the Greenroof. |
| `Ideas.md` | Peoples that might be added. |
| `Ringstead_second_draft_test.md` | One chapter as the round table left it. A test: Hemmingway-1.5 did not write it. |
| `round_table.py` | Writes the second draft: Hemmingway-1.5 on your own graphics card, judged section by section by six critics through Claude Code. How to run it is at the top of the file. |
| `make_prints.py` | Makes woodblock pictures of Fivefoot on your own graphics card. Not yet run on one. |

`round_table.py` writes to `book/out/` and `make_prints.py` to `book/prints/`. Neither folder is kept in git.

## To start the writer

    llama-server -hf bartowski/HemmingwayAI_Hemmingway-1.5-GGUF:Q4_K_M -c 16384 -np 1 -ngl 99

Then, in this folder, `python round_table.py --try`. The table uses the same Claude plan as the game.

Hemmingway-1.5 is free for non-commercial use, with credit (CC BY-NC 4.0).

## Still to change in the round table

- A hard word limit for each section. The Ringstead test ran to 1.6 times the first draft.
- Beliefs that sound like jokes must be kept as beliefs.
- Tellers may use their own lives where the facts support it.
