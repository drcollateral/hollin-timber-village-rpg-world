# How this game is really played

Read this before changing or running anything. The code shows a game that runs itself. In practice one player has been playing it through a chat with Claude, by phone, and a good part of what makes it work was done by that chat. This page is that part, so that it lives on if the chat is lost. **It has spoilers for the present character.** Written at turn 106.

## What a newcomer gets wrong

1. **It does not run alone yet.** `play.py` needs Claude Code signed in on the same computer. That has never been done, so playing it on its own is untested.
2. **Not everything in the save came from the rules.** Promises, loans and some prices were put in by hand (see "Known gaps").
3. **Rolls for favours and haggling were made in the chat**, not by the code. The odds were fixed before each roll. Pull request 86 (`favours`) would bring this into the game; it was tested and not installed.
4. **The present story is not in Hollin.** The character is Juna, a flamingo catcher in **Quillamar**, about 1,100 people living in plank houses on log rafts on a salt flat, half a world away. Hollin still exists.
5. **The best talk came from instructions that are not in `game/prompts.py`** (see "How people should talk").
6. **More places and more systems are not what it needs.** It needs what is already there to really happen.

## What the player wants

- The player *is* the character: write "you". End a scene with "What do you do?". Plain, short words. Times as 6:38 pm.
- Volunteer what the character would know already: prices, where people are, trade knowledge.
- Put a person's work after the name: Fermin (baker), Quiteria (goggle carver).
- Conversation, not checklists. One subject at a time, and room for the other to speak.
- Nothing is spawned in to please the player. If something was never settled, say so, or settle it by a rule fixed before the dice.
- Fair and permanent: no rerolls, no undo, death is real. No hints and no lists of options unless asked. Never give away what the character has not found out.
- What people do for the player depends on how they stand with them: trust, debts, what they gain, what it costs them. Show in plain words what helped and what hurt.
- No sexual or romantic content, for anyone.
- **Riding the mirror board is the player's own invention.** Never suggest how to do or improve it, never tie it to catching birds, never let a character advise on it.
- Quillamar is small and fairly poor. Towns must work: food, water, fuel and trade have to add up. Any job a villager has, the player may have.
- Ask before a new feature or a rule change goes in. Test on a copy of the save, back it up, and update between turns.

## How a turn is run through a chat

`tools/chat-play/` holds the three small programs. Nothing in the game changes: its questions are written to files, and helpers answer them.

1. Start the host once and leave it on: `python tools/chat-play/host.py GAME_FOLDER JOBS_FOLDER 8010`
2. From the game folder, in the background: `echo "the player's words" | bash tools/chat-play/act.sh JOBS_FOLDER 8010`
3. `python tools/chat-play/wait.py JOBS_FOLDER` names each question file `NNNNNN-NNNN.txt`. A helper writes the answer beside it as `.out`, in the form the file asks for.
4. The scene ends up in `JOBS_FOLDER/scene.log`. One more question can follow a few seconds later, and the turn is only safe once `save/` has its new commit, "turn N".

Rules for the helper: one helper per turn, and wait until it has finished before the next turn. The player's steps come first and fast. Each "YOU ARE ..." file is one person who knows only what that file says. The narrator uses only the facts given. Talk and walking away go in separate turns, or the answer is lost. To enter a building, go to the town first. Buildings are named in the view.

The chat should not read the question files or run `expand.py --read`: they hold what the player has not found out.

To go on from the saved game, see `saves/juna`.

## How people should talk

Flat answers were the player's biggest complaint. This is what worked:

- A whole person with a day behind them, using everything their file holds: trade, temper, wants, how they stand with the player.
- React to what was actually said, before or while answering.
- A real opinion, with the particulars of the trade. Tease, grumble, disagree, or wander onto something of their own.
- Four to eight short, ordinary sentences when it matters, clear at once, and left open.
- No answering in list order, no speeches, no neat closing line, no proverbs, no made-up facts about others. Do not invent relatives or belongings for the player.
- Use the strongest model for the person spoken to. A cheaper one will do for the rest.

## Known gaps, most important first

1. **Promises to the player do not come true.** The game tracks work done *for* others, not what others make, lend, bring or do for the player. Wanted: who, what, for what, ready when, on what condition. Real time and materials, a real quality roll, handed over in person. Loans, standing orders, and orders described in the player's own words that may pass through more than one trade.
2. **Hardly anybody comes to the player.** Wanted: visits now and then for reasons already true of that person.
3. **Talk**, as above.
4. **Trade without dice** (the player's design, wanted after the first three). Each person weighs a trade by their own life: use, what they can make or resell, scarcity, urgency, storage, sentiment, what they give up. The last litre is worth far more than the first. They know only what they know, and can be wrong. Friendship is a real reason, not a discount. Counteroffers come out of the same sums. They accept when life after looks better than life before, including the worth of waiting, so the same offer can go differently at 8 am and at 4 pm, always with a reason. Suggested with it: work it out only when something is offered; let the game decide and the voice explain; never show the numbers; let buyers fill up and purses run out. Keep dice for whether a thing you try works.
5. A table, a lamp or a shelf should really help the work done at it.
6. Reputation should grow out of the talk that already spreads between people, with different views, never one score.

Dropped as systems of their own: invention, and progress bars for long projects.

## Where the story stands

13th of Nutting, 6:50 pm, the Dorn house. 2 silver 30 copper. Tired, could eat. The rains are about seven weeks off; when the flat floods, the rafts float and flamingos come.

**Carrying:** slotted goggles (just bought, fitted), a hot quinoa cake from Quiteria, Oyelle's water jar (half full, lent), Veronka's filled fat lamp (lent, no bird fat in it), twelve thin wicks, cooked flamingo bones, leg tendons, a lump of pan fat, a cup that is really Maite's, knife, tinderbox.

**At home** (one room, last raft of its row): cold stove, dung cakes, mat, mirror board, stamped salt block (10 x 7 x 4 in, 20 lb), raw bones for the pipe (0% done, about an hour, hard), two bone darts without tails, three pink feather bundles, a few black feathers, two lots of salted flamingo (the older first), Benat's (raft freer) pick, to go back.

**Promised, and to be made real by hand**
- 14th, about 8 am, Oyelle's (sweet water carrier) door: hold her llama's rope for an hour while Ilario (foot raft maker) ties on four foot rafts, without talking to it. She pays 5 copper, fills the lent jar free and ties a sling on it. Jar back that evening. She pays Ilario 260.
- 14th, evening: an egg cup of glue from Quiteria (goggle carver), for six flamingo feet already given.
- Oyelle fills the player's own jar daily once they own one. Water for everybody from the 14th: 3 copper a jar in dry weather, 1 after heavy rain, 5 at most in a long drought. The player talked her into it.
- Veronka (lamp maker) gets first pick of the fat of the next birds, six thin wicks a lump. If she sees Nazario (pot carrier from the Toyomi kiln, every ten days or so) she tells him which door. The lamp goes back when he is found.
- Veronka also asks: find out from Evaristo (slaughterer) which day the llamas are killed, and whether she can have fat. Not answered.
- Fermin (baker) would like another whole bird, not this week.
- Maite (sawyer) may drop in any evening after 8 pm when the stove is lit: roll 2d10 once an evening, 16 or more, 13 after a rest day.

**Plans:** Chakiri on the 14th after the llama (three hours west; back by dark, so leave by 2 pm) for a table stone, 18 x 24 x 2 in or two halves, carried by Apolonia's (llama driver) llamas, and a plain wool blanket to stuff with feathers that are not pink. Also wanted: a cooking pot for water and rain, one or two water jars to own, a small deep closed lamp for bird fat with a narrow spout, better boots. Dream: a coat, trousers and hat of the pinkest flamingos, about thirty birds, good but not perfect. Once the player owns a lamp, fill it from every bird.

**To ask each person once:** when Nazario is next due, and whether they have a water jar or a pot to sell (not lend). Asked: Oyelle, Saturnina (trader), Ilario; Veronka about the jar. Nobody knows. Tell each person once about the bone blowpipe, the board and the pink outfit; Ilario has heard all three.

**Prices changed by hand:** salt block 15 copper, fine salt 12, quinoa cake 4, water 3. Townspeople's purses were raised by half when salt went up.
