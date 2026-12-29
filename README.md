# Hollin

A text roleplay you play in your browser, on your own computer. The world, its clock and its rules run in Python. The 21 villagers and the narrator are played by Claude.

**Don't open anything in `save/`, `game/seed.bin`, `game/packets.bin` or `game/feats.bin` if you want to stay unspoiled.** Everything hidden is in those files.

To see what a game looks like, read [the story so far](saves/juna/story.md) of [Juna](saves/juna/README.md), a flamingo catcher in a raft town a long way from Hollin.

**How it is really played so far, what it still lacks, and where the present story stands:** [HOW-IT-IS-PLAYED.md](HOW-IT-IS-PLAYED.md) (spoilers).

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

## Making things

You start as a beginner who can make a few simple things. Everything past that is earned.

- **Quality.** If you finish a piece, you get the piece. One roll at the finish says how good it is: crude, poor, plain, good, fine, excellent, superb, masterwork or perfect. Everything else in the world has a quality too: look at a thing to see it.
- **Six things count in your favour:** choice wood, keen edges, daylight, being rested, fed and warm, taking your time, and having made at least five of them before.
- **Your skill sets how high you can go.** Anyone can manage fine work on a good day. Excellent needs a skilled hand (5 in the craft it belongs to) and superb an expert (7).
- **Masterwork** needs a master (8 in the craft) and a very good roll. **Perfect** needs a master, a natural 20 (both dice showing ten) and all six of those at once.
- **Skills grow with use.** Going from beginner to master at a craft takes around 500 hours at the bench. What a thing is made of decides which craft makes it, and all of them feed handiness, which helps a little with any making. You learn faster beside a master of the craft, as Odrun is of woodwork, and from work that stretches you.
- **Not knowing how.** You can try to make anything. Without being shown, it is harder, never comes out better than plain (good, on a natural 20), and takes many tries to work out. Or find someone who knows, who is willing, and who thinks your hands are ready, and make one with them beside you.
- **Parts.** A thing made of several parts, like a stool or a knife, gets a roll for each part, then one for fitting them together. The main part decides how good the whole is, but never more than two levels above the worst of the rest. It is **perfect only if every part and the fitting are all perfect**.
- **Other makers** follow the same rules, so a masterwork by somebody else can really exist somewhere.
- **Carrying.** One thing in each hand, three tools at the belt, one long thing on the back, a few small things in the pockets, and the rest in real bags, sacks and boxes, each with its own room. What is in a bag goes where the bag goes. A heavy load makes you slower and tires you.
- **Belongings**, in the Journal, lists all you have, by where it is, and where you last saw what you left. If somebody has moved it since, you will not know until you go back.
- **Money** is copper, silver and gold: 100 copper make a silver, 100 silver make a gold. A day's work is worth about 40 copper.
- **Selling.** Quality is a fact, but worth is up to the buyer. A perfect spoon is still a spoon to most people. Nothing in the rules decides who wants what: ask around. If somebody honestly knows of a person elsewhere, that person is really there. If they were only talking, nobody is.

The Craft page of the Journal lists what you can make and what you are part way to learning.

## Weapons, tools and wounds

- **Every weapon has its own qualities.** A spear has balance, point, shaft and grip; a bow has trueness, draw, cast and carry; a blowpipe has bore, trueness, seal and breath. How well it was made sets them, the wood changes them, and a bought or forged head counts by itself. Only a perfect one has no weak point.
- **You are told in words**, and only as you find out: by using it, or by showing it to somebody who knows.
- **Edges dull, weak things break, arrows get lost.** Better tools make better work.
- **Fights are short and dangerous.** One blow or shot a turn, 2d10 plus skill plus the weapon's aim. Wounds bleed, can go bad, and take days or weeks to heal. Most people would sooner shout, run or give in. They remember who struck whom, they can be killed, and dead people stay dead.
- **Hunting** is finding sign, creeping closer, the shot, and following blood. A dart kills a bird, not a boar. Skins and meat are worth what somebody will give.
- **Plants** you don't know are only what they look like, until somebody who knows them tells you. Some heal, some do nothing, some are poison.
- A smith or woodwright may make you something to order, if they agree to.

## Death

There is no undo. When your character dies, their life is written down and kept in the Journal under "Those before". Then you make somebody new: a name, what they were, and where they begin, either somewhere an earlier character has been, or somewhere nobody has. A few days have passed. The new one knows nothing the last one learned, but the world does: people remember, belongings lie where they fell, and there is a grave.

Without the form, type it: `Maren, she/her, hunter, somewhere new`.

## The Round Table

The world never stops growing. All the time the game is open, the Round Table writes people, goods, happenings, beasts, plants and encyclopedia entries for places you have not found, nearest first. When those are full it makes new country beyond them. One seat writes, another looks for faults, and the program checks every row. It never touches a place you know or anybody in Hollin.

The panel on the right says whether it is writing or resting, and how much there is. Never what.

It uses your Claude plan, and spares it: it stops at 70% of any limit, spends the week's allowance no faster than the week goes by, and starts again by itself. In `.env`, `HOLLIN_TABLE_KEEP=50` leaves you more, and `HOLLIN_TABLE=off` stops it.

    python expand.py --always      run it without the game, for as long as the window is open
    python expand.py --status      how much there is, in counts
    python expand.py --undo 7      throw packet 7 out, if nobody has been there

Another Claude session can oversee it: read what is new, throw out what is poor, and leave standing notes for the writers. `python expand.py --help` lists how. **`--read` prints spoilers.**

The Encyclopedia page of the Journal opens an entry only once you have met with the thing it is about.

## Saves

Your game is in the `save/` folder, with its own git history, apart from the code. Every turn is a commit there. Nothing in it is ever sent to GitHub, and updating the game does not touch it. The search index (`world.index`) is left out because the game can rebuild it. `rewind` is for when something breaks:

    python play.py rewind      list saved turns
    python play.py rewind 3    go back three turns, but never past a death
    python play.py new         put this world aside and start again

## Your plan

The game runs Claude Code on your computer for every villager's reply, so playing counts against your Claude plan's usage limits, the same ones Claude Code and the Claude apps use. There is no API key. If one is set on your computer, the game ignores it, and it refuses to start if Claude Code is signed in to an account billed by use. If you have turned on usage credits for your plan, Claude may use those once you pass its limits.

- A quiet scene is about 5 calls a turn and a full alehouse about 16. The panel on the right counts them.
- If you reach a limit, the turn is taken back, the game tells you when the limit resets, and nothing is lost.
- To use less, copy `.env.example` to `.env` and lower `HOLLIN_MAX_SPEAKERS`, set `HOLLIN_OFFSCREEN_PAIRS=0` or `HOLLIN_GLIMPSE_EVERY=0` (no look at the place while people only talk), or give the narrator the villagers' model.
- This is for your own play with your own sign-in. Anyone else who plays needs to sign in with theirs.

## Tests

`.venv/bin/pip install pytest httpx`, then `.venv/bin/python -m pytest`. They use a stand-in for Claude and cost nothing. Failures print entry ids, never hidden text.
