# One-off pickups

A villager can agree to have one item ready for collection later. A maker can also agree to use a recipe they can teach, even if the player has never learned it. The player can supply missing material by handing it over before the agreement. There is no automatic refund for a gift.

The villager's private scene lists eligible references. Use the existing take_order deed with deed_ref set to `promise REF HOURS` and deed_copper set to the balance on collection. For example, `promise i42 3` holds a particular item for pickup in three hours. `promise r:cup 6` asks the maker to make a cup. IDs here are illustrative. The player speaks normally. Plain-name orders and best orders keep their old rules.

* Times round up to the hour. The earliest pickup is one hour away and the latest is 720 hours away. One maker can have one recipe in progress. An awake hourly check counts as an hour of work if the maker still carries the tools and materials. Missing supplies delay the job. This model does not reschedule the villager's other activities.
* The final hour consumes the recipe's material quantities, rolls ordinary NPC quality and puts the result in the maker's inventory. It uses the existing part and tool output rules. No fitting orders, full containers, fixtures or stacks for pickup.
* When due and awake the villager opens an offer. Collect it with the ordinary buy action in their presence. An unpaid balance requires funds. Zero means a gift or an already settled price. Existing transfer rules still apply. Promises do not lock inventory against other deeds. If an item changes ownership before pickup the pending order lapses at the next check.
* The order list belongs to the current life. No save conversion is required. Existing promises recorded only in conversation are not imported. Loans, recurring work and chains of subcontractors remain manual.

## Review

Run `python -m pytest -q tests/test_promises.py` and the full suite. Try a conversation with a villager who carries an item, agree on pickup tomorrow, save, return early and then return on time. Verify the agreed price and that the same item can only be collected once. Test on a copy of the save.

## Shop stock and local trades

A seller can set aside one unit of available non-service stock with `promise p:ID HOURS`. It becomes a physical item in the seller's pack immediately. The player collects that exact item. Water sold by measure follows the separate water system. An absent traveller's unfinished orders pause until that same NPC returns. They cannot work while away. A permanent departure has no automatic replacement or refund.

A goggle carver can take `m:goggles` or `m:glue`, and a maker of llama foot rafts can take `m:rafts`, even without a teaching recipe. These double as examples for extending game/workshops.py. These orders can be placed before materials arrive. Only awake checks with the complete inputs count. The glue rule uses three pairs of feet and assumes the maker has a workshop pot and heat. A knife is required for the two wood jobs. The new hours and difficulties are balance assumptions.

The tests use temporary copies of turn 106 and skip the historical examples if the shipped story advances.

## Standing agreements

New conversations support a loan of one carried tool, container or garment, a meeting back here, and a daily paid refill. The private instructions use the existing take_order deed with zero copper and the following references.

* `promise lend i42 24` transfers possession immediately. The lender keeps ownership. Returning the same item clears the reminder. Due dates do not impose an automatic fine or confiscation.
* `promise meet 12` arranges one hour at the current place, starting 12 hours after the next hour boundary. An awake local person can attend, subject to other commitments.
* `promise daily p:ID` starts tomorrow. Both parties must be awake and together at an hourly check, with an empty personal jar, stock and money. The standing order authorizes one paid measure a day. Use `promise stop daily` to end it.

## Replaying the historical agreements

From the repository root run this on the turn 106 snapshot only, using a new destination in a dedicated test folder. The command refuses to overwrite an existing file.

```sh
mkdir -p /tmp/juna-trial
python tools/juna_agreements.py saves/juna/world.db /tmp/juna-trial/world.db
```

The new database is for testing. Do not point the game at the repository's original save. This optional import uses the participants and terms already described in HOW-IT-IS-PLAYED. It does not read private conversations or infer promises for other characters.

* Quiteria uses the deposited feet. The glue is due at 6 pm tomorrow. The jar and lamp retain their lenders and return conditions. A condition such as finding the pot carrier is a reminder, not an automatic encounter detector.
* The fitting has an 8–10 am window. It opens when both workers, a set of rafts from the maker's stock and sufficient funds are available. Finishing the labour triggers the stock transfer and payment, a fitted-set record and a free top-up if the borrowed jar and water are available. The sling can move a hand-held jar to an empty back slot. The simulation has no separate llama locomotion model and does not police spoken silence.
* Maite's evening visit checks at hourly boundaries from 8 pm while Juna is home, awake and has a lit stove. One seeded 2d10 roll per eligible evening, requiring 16 or 13 after a rest day.
* Water costs three copper, one for 24 hours after heavy liquid rain and five after seven dry days. These durations are proposed defaults. The rate uses a configured labour benchmark of five copper an hour, not a live town wage survey. The refill agreement starts tomorrow and applies to an owned empty jar only.

The fitting, tariff and evening visit are imported examples. New free-form negotiations cannot yet create those three complex arrangements. There is no general barter engine, automated loan enforcement or remote access change in this branch.
