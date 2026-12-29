# Making a civilization for The Traveller’s Encyclopedia

Start here for any of the 65 peoples in [plan.json](plan.json). Every place already has an entry. This pass asks whether a household could make a life there, what might change that life, and how a visitor would learn about it. Empty Places have a different contract. Keep their competing claims attributed to the explorers who made them.

[Progress](CIVILIZATION_PROGRESS.md) · [Writing](CIVILIZATION_STYLE.md) · [Review](CIVILIZATION_REVIEW.md) · [Worked examples](CIVILIZATION_EXAMPLES.md)

## Start a place

From the repository root on current main, check open work and [repository rules](../../CLAUDE.md). Find the **slug** in Progress. Tezerat, for instance, still uses ringstead.

~~~sh
python atlas/book/civilization.py brief ringstead > /tmp/ringstead.md
~~~

This gives you a working sheet with the existing summary, mapmaker, local jobs, linked places and questions. Fill it as you go. Keep the scratch copy local. Put public evidence, decisions and unresolved questions in the PR so another writer can pick it up. A brief is a starting point, never evidence by itself.

**One place, one branch, one PR.** The writer researches, drafts and revises. A second reader challenges the draft and checks the build. The owner settles changes to established history, geography or the direction of play. The builder reviews and approves under the repository rules. Keep revising the same branch. [Handoff prompts](#handoff-prompts) below give each reader a defined task. If someone is already editing shared exports, do the research first and wait for the base to settle before rebuilding. Avoid competing replacement PRs.

## 1 · Recover the place the player already knows

Read [canon](canon.md), the entry, the globe line, the map, the professions and the relevant passages in powers, history, ordinary places and other peoples. Search by both name and slug, including former names and the local name for the people. Follow each reference in both directions. Check what a neighbouring writer has already promised. A local map has a maker, a strength and a blind spot. A distorted map can be intentional.

Write down the promise of the location in one plain sentence. Record fixed dates, neighbours, distances, territory, season, population and technology. Give each disputed claim a source and status.

| Evidence | How to use it |
| --- | --- |
| Published history or owner decision | Preserve it. Flag contradictions with exact locations before silently changing a fact. |
| Public play event | Date it. Separate a negotiated price, a proposal and an established custom. Use only material cleared for the public atlas. |
| Real geography or historical practice | Cite the source and the mechanism it supports in the PR. Explain what conditions differ here. Keep Earth names outside the voice of the book. |
| Calculation or new invention | Show units, assumptions and a range. Mark it provisional until checked. |
| Report, belief or rumour | Name the speaker or evidence and leave room for error. No hidden authorial confirmation. |

Keep private saves, packet text, seeds, unrevealed events and personal details out of every public artifact. If two sources disagree, preserve the last agreed version, propose the smallest correction and say what else would change. Do the unaffected work.

## 2 · Walk the ground and live through a year

Draw a rough section and route, even if no illustration changes. Mark exposure, slope, shade, drainage, soil, fresh water, landing places, fuel, storage, waste and escape ground. Trace one loaded trip from bed to work and home with actual daylight, detours, queues and return loads. Test it again in the worst season. Check diameter against radius and path length against straight-line distance.

Build a local calendar. Include the quiet months, years of shortage and the period when stores run lowest. Track migration, breeding, planting, harvest, construction, travel closures, debt dates and when labour is already committed. Name the signs residents use. A narrator present for eleven days knows other seasons through witnesses, records or a second visit.

Follow one species through food, shelter, reproduction, predation and use by people. Follow a second chain through a different resource. For each, ask what limits it and what recovers first. Show one ordinary year and one plausible shock with a delay, a substitute and a cost to someone else. Some things should remain unaffected. Check that hunting, fuel gathering and extraction can continue at the implied rate or explain the depletion.

## 3 · Build the first house, then the hundredth

Explain arrival before local industry existed. Where did the first party sleep, drink and obtain a working tool? What could they bring on the last stretch? Why stay after the original reason ended? Compare a less dangerous site and name what would be lost by moving there.

Trace a house from raw material to occupation. Include who has rights to cut or quarry, lengths and weights that can travel, drying or seasoning, joins and lifting, roof load, ventilation, cooking, sanitation and fire. Walk through a repair with people still inside. Divide the stock of parts by their service life to estimate annual replacements. Check whether transport, skilled hands, food and weather windows cover the work. Account for old infrastructure left by a larger population.

Use the same test for the shared work that makes the settlement possible. Who owns the well, pays the marker crew, dredges the harbour or replaces the bridge? Who takes over if they fail? Where do children, elders, visitors, disabled workers and people without property fit?

## 4 · Balance a household and a route

Choose two households with different access to resources. Spend a normal week with each and revisit the leanest week. Work in copper, retaining the unit sold and the date. Check current coin rules in the game. Label retail, wholesale, barter, exceptional bargain and hearsay separately.

- Income comes from paid shifts, piecework and sales. Record who gets paid, in cash or in kind. Count food kept for home once.
- Account for food, water, rent, heat, lighting, fodder, tolls, dependants, interest and the slow replacement of tools. Include unpaid labour and who does it. A person cannot spend the same six hours carrying water and cutting salt.
- Test daily demand against usable output, containers, carrying capacity, round trips and losses. One seller’s round need not supply the town. Find the other sources or leave the gap visible.
- Price a finished good through its inputs, waste, skilled hours, failed attempts, quality, demand and buyer. An exceptional sale in another court gives no guaranteed local payout.
- Trace one import and one export through the hands involved. Compare the cost of the alternate route. Include the empty return trip unless there is a backhaul. Explain why a profitable difference survives competition.

Record each important link as **origin → load and unit → carrier → time and season → toll or loss → receiver → return cargo**. Check the other end’s entry. Name an unresolved reciprocal edit and its owner in the PR. A new claim that contradicts the other end needs reconciliation now. A missing mention can follow later.

## 5 · Find the people who disagree

Follow one scarce right from allocation to appeal. Who decides, who pays, who lacks a vote and who can enforce a judgement on the other side of the border? Try a dispute between a resident and a passing carrier. Tie political stakes to a route, revenue, inheritance or labour. Respect gaps where a kingdom or boundary has yet to be established.

Spend an uneventful morning with someone outside the signature trade. Then follow an apprentice, a household with little cash and a visitor through the same place. Let work, affection, grief, privacy, embarrassment, leisure and unequal obligations have consequences beyond economics. Look for regional ties, changes across generations and people who simply do things differently. Give each important occupation a customer, a tool, a source of training and something to do out of season.

## 6 · Write once at length, then select

Choose a witness whose job grants access and limits it. Draft the dated local journal in `atlas/book/ecology/SLUG.md`. Include a reason to arrive, an itinerary, a reason to stay or leave, visible work, a mistaken assumption corrected by a resident and a place the witness cannot go when the material supports them. Let the structure follow the journey. Keep the research arithmetic available in the PR. The journal is public prose.

Distil the journey into the 32 fields in `entries/SLUG.json`. Follow the [style guide](CIVILIZATION_STYLE.md). Let the book stand on its own. Write the short globe description last so the season, distances and central image agree. The packer publishes the short entry. The journal remains a separate Markdown file until the reader supports it.

## 7 · Check the plate, map and work people can do

Compare the plate at phone size with the globe, the local map and the two nearest plates in reading order. Can you see the defining physical constraint, scale, building method, season and activity? Could an inhabitant have chosen this viewpoint and medium? Vary horizon, distance, direction, human placement and negative space. A figure in the foreground is optional. Document any discrepancy. Keep maps and existing artwork intact during prose work. Track replacement art separately if needed. See [legacy plate specifications](style.md).

Inspect the locality’s rows in `professions/list.txt`, `more*.txt` and `land.txt` against the jobs in the entry. Common jobs depend on land letters. Check each changed trade’s tools, six skill points, knowledge, usable starting load and whether its title collides with another job. A starting kit does not establish that NPCs can produce or sell the good. Record which details exist only in the book.

## 8 · Build, review, hand off

Use [the review guide](CIVILIZATION_REVIEW.md) for commands and the PR body. Update the row in Progress. Recheck after corrections. The next person should be able to identify the current draft, remaining question and next action without reading chat history.

Publication, art and simulation can move independently. Record a concrete play example while the research is fresh. A separate game change can implement a shared mechanism across several places. Mark behaviour tested only when a repeatable check shows the result in game state.

## Handoff prompts

Use the same record across conversations. Replace the placeholders. Keep the public review evidence on the PR and any private notes off GitHub.

**Writer at the start**

> Take PLACE (SLUG) through CIVILIZATION_WORKFLOW.md. Start with the progress row, brief and relevant public canon. Show me the most consequential uncertainty and your proposed witness before committing to a new history. Keep settled facts intact. Develop the year, households and external dependencies. Build the journal, entry and related outputs, run the checks and open one PR when requested. Include a short account of what a player can do today and what still needs a shared rule.

**Independent reader**

> Review PR NUMBER at its latest revision. Read as a traveller first. Then try to disprove one important number, check one cross-border claim and trace a failure from ecology to household and back to recovery. Compare the narrator’s route with what they claim to have seen. Read the greeting and paragraph endings aloud. Identify the strongest passage, separate errors from taste and give replacement text for any line you challenge. Report the evidence you checked, the checks you skipped and your recommendation. Leave a public comment only when authorised.

**Writer after review**

> Keep the approved scenes. Reconcile each finding in the same branch against the sources, including the neighbouring end of a changed route. For any rejected suggestion give the reason. Rebuild, check both exports, run tests and update the row. Give the reviewer the new revision and a short list of what needs a second look.

**Final read**

> Check the changes since the reviewed revision and any adjacent passages affected by them. Verify the most important disputed claim independently. Confirm the intended base, changed files, outstanding dependencies and status of tests. Recommend publish, revise or seek a specific owner decision. Keep the game and art follow-ups visible. Leave the merge to the builder.

## When two readers disagree

Keep the contested passage, proposed wording and reason side by side. A numerical contradiction goes back to units and evidence. A historical conflict goes to canon and the owner if a change is wanted. A preference about voice goes to a short reading sample in context. A disagreement between fictional witnesses can remain if both accounts are attributed. Record the decision once so the next editor need not reopen it by accident.
