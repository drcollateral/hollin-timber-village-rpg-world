# The peoples' own maps

On a cork board hang 64 maps. Each is the best and fullest map one people ever made of the country they know: made by them, with their materials, their mistakes and their opinions. You decide what is on each. A script then draws the coast, hills and woods from your settings, bent and faded as you say.

Read board/digest.md (64 places: who they are, what lies round them, who is near). Write board/maps.json: one JSON object, keys = the slug in brackets, each value an object with exactly these keys:

- "title": what they call the map, in their words (2 to 7 words). All 64 differ in kind, not "Map of X" each time.
- "maker": who made it and how, one short sentence (under 16 words).
- "stuff": what it is made on. One of: hide, bark, parchment, linen, silk, reed, paper, slate, clay, copper, sealskin, palm, salt, wood, bone, felt. Fit the place. Spread them out.
- "ink": a hex colour for the lines, readable on that stuff (pale on slate, silk may be dark blue, and so on).
- "wash": a hex colour for their water or their emptiness.
- "hand": one of: neat, rough, carved, stitched, brush.
- "reach": how many miles out from home they really know, 40 to 1800. Cave towns and valley people know little, herders and caravan people more, sailors most. Make it follow from their life.
- "up": which way is up on their map: N, NE, E, SE, S, SW, W or NW. Most peoples don't put north on top. Choose what matters to them: upstream, the sunrise, the sea.
- "bend": 0 to 1, how badly the shape of the land is wrong.
- "places": 4 to 7 labels, each {"t": text of 1 to 5 words, "d": compass direction from home (true direction, as in the digest), "r": distance from home as a share of reach from 0.15 to 0.9, "k": one of peak, water, danger, people, food, holy, road, beast, note}. In their own words, with opinions: what they call the sea, the hills, the neighbours (their own name for them, fair or not), where the good eating is, where not to go. Fit the ground in the digest: no sea label on a mountain. Another people from the digest may only appear if it lies inside the reach, at its true direction and distance. Spread the labels round different directions.
- "edge": what they write where their knowledge stops (2 to 8 words). Every one different, and rarely about monsters.
- "wrong": the thing this map gets wrong or leaves out, as a visitor would notice it, one or two sentences (under 32 words).

Plain, dry, warm, sometimes funny. No sexual content, no magic taken as true, no real place names, no "here be dragons", no dashes as punctuation. Don't use north, south, east or west words if this people would say it another way.

Write it in a few parts with a script or several files if you like, then join them. Check: valid JSON, 64 keys, all fields, allowed words only. Reply only: done
