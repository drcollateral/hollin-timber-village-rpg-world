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
