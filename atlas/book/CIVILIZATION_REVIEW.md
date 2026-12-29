# Reviewing a civilization

[Workflow](CIVILIZATION_WORKFLOW.md) · [Style](CIVILIZATION_STYLE.md) · [Progress](CIVILIZATION_PROGRESS.md)

## Independent reading

Read the actual entry and journal before the author’s summary. Record the revision you read. Start with the most consequential contradiction. For each finding give the exact field or path, the evidence, what breaks for the reader or player, the smallest repair and how to check it. Distinguish an error from a preference. Keep the useful bits by quoting the line you would save. The writer answers each finding in the same PR and records the resolving revision or the reason for keeping it.

### First pass · can I live here?

- [ ] Walk from bed to water to work and back. Follow the longest leg in the worst season. Check grades, daylight, load, delays and the return.
- [ ] Build a house without borrowing tools or shelter from a town that does not exist yet. Replace a failed member. Who feeds the workers? Do the annual loads fit?
- [ ] Follow a full year, including migration or the off-season. Follow two dependencies through a bad year. Can people change plans? What recovers late?
- [ ] Add two budgets independently. Check paid hours, household sizes, waste, gross receipts, net earnings, stocks and quantities. Trace an import and export against the other end of the road.
- [ ] Test an actual dispute. Whose work, rights or debt change? Who can walk away? Who has reason to stay? Check continuity with the chronology, neighbouring places and public play.

### Second pass · do I believe this witness?

- [ ] Check dates, visibility, local time, units and how each exceptional claim was learned. Is the person who supplied the knowledge still visible? Does the visit span every scene the narrator witnessed?
- [ ] Read greeting, saying, belief and tale together, then just the closing lines across three entries. Cut ceremonial replies invented to fill a field, interchangeable witticisms and tidy morals.
- [ ] Read a page without proper names. Can the reviewer locate it by work, weather, materials and relationships? Is there a resident whose wants differ from the account’s?
- [ ] Compare the globe line, body, journal, map and plate. Check season, scale, direction, clothing, buildings, transport, species and visual repetition. Open the rendered book and board at desktop and phone widths where available. Record omissions.
- [ ] Check direct quotes and invented stories for leaks from private play. Keep the published version intelligible without a save or background chat.

### Third pass · does it ship?

Start in a clean, isolated checkout. Use the repository virtual environment with Pillow available for the atlas. Follow [CLAUDE.md](../../CLAUDE.md) and check current open branches. Commands below run from the root with the example slug replaced for the place under review. Activate the virtual environment first. Skip the profession build and copy together when no job sources changed.

~~~sh
slug=ringstead
python atlas/book/civilization.py tracker
# When professions changed, rebuild from the text sources.
(cd atlas && python book/professions/make.py)
# Read the report. Resolve any bad rows before copying.
cp atlas/book/professions/professions.json game/trades.json
# Rebuild when the entry or description changed. Inspect all warnings.
python atlas/book/pack.py
python atlas/book/civilization.py check "$slug"
git diff --check
git status --short
git diff --stat
.venv/bin/python -m pytest -q
~~~

The two builders can report problems and still exit successfully. The checker exits nonzero on a missing or empty journal, wrong or duplicate entry keys, bad lengths or wording, mismatched chapter exports, globe or map text, differing trade copies, or invalid basic local job totals. It does not judge voice, recalculate history, render images, verify route feasibility, compare all job source text, test gameplay or prove the journal is linked in the reader.

For each changed job inspect land eligibility, verify known skills and equipment through `game/callings.py` and check carrying burden and start choices with [the callings tests](../../tests/test_callings.py). Confirm that common jobs still work in other lands. Limit generated changes to the intended places. Compare the previous and new lists of chapters by slug. Inspect the values in the affected records. Do not include unrelated asset re-encodes. When a base changes, rerun the builders from the reconciled sources. Avoid resolving generated files by accepting a whole side.

For a browser check run `python -m http.server 8094 --directory atlas --bind 127.0.0.1` and inspect `/book/site/` and `/board/site/`. Check navigation away and back, clipping, legibility and whether the intended plate loads. A text-only check leaves visual status Unchecked.

**Example finding from #126 at 831d387.** The new plant entry includes the switch to peat but runs to 57 words. Keep the substitution. One possible repair within 55 words follows. Rebuild both book outputs and check again.

> Low pine grows flat along the north bluffs. When the nut crop fails, some bears stay awake all winter and follow the wood roads. The cutters go out in fours or stay home. At twenty copper a bundle for wood that usually costs six, people burn peat from the south bank.

## What holds up publication?

Correct contradictions with established facts, implausible essentials without explanation, leaked private material, broken checks, stale outputs and regressions before marking Ready. Give each open question an owner. Disclose unperformed checks. Explicitly separate a deferred art improvement or proposed mechanic from a failure in the deliverable. A proposed system does not have to ship to publish a chapter. No prose edit proves a change to a live save.

## A playable consequence

Give the game maintainer a small reproducible case. Choose a shared rule where possible. Follow at least one alternate outcome in which the player’s action or the NPC’s circumstances change the result.

| What to record | Example for an illustrative delivery |
| --- | --- |
| Starting facts | Agreed unit, named parties, due window, funds, capacity, stock at source, recipient and seller |
| Trigger and limits | Rain changes the route before the trip. Is a price already contracted? Can the animal travel? |
| Player evidence | Where can the player learn of delay or refusal? What can they do about it? |
| Expected state | Subtract delivered units once. Record payment to the correct party and any remaining debt. Preserve the reason for failure. |
| Control | Repeat on an open route with the same stocks. Change one variable at a time. |
| Persistence | Reload before delivery, after delivery and while someone is away. Check missed days, duplicate collection and exhausted stock. |
| Verification | Link the rule and repeatable test. State the part that still depends on a human or narrated judgement. |

## Copy into the PR

~~~markdown
## Place and revision
- Name, slug, branch base, author and independent reader
- Core promise and change since previous review
- Public evidence, references, assumptions and owner decisions

## Can the place work?
- Journey, first shelter, maintenance calculation, two households and lean season
- Dependencies, failure and recovery, who has power and who pays
- Trade counterpart and reciprocal check

## Can the account be trusted?
- Witness, visit dates and limits
- Passage retained, passage revised and why
- Globe, plate and local map check

## Verification
- Changed sources and regenerated outputs
- Commands, results, browser sizes and checks skipped
- Tested game behaviour and separate proposals
- Findings resolved, open decisions, next action and owner
- Progress row
~~~
