# The Traveller's Encyclopedia: how to write your entries

You are writing part of an encyclopedia of an invented planet for one grown-up reader who loves odd, true-feeling places. Each entry is one people and the strange landscape they live in. Each place is modelled on a real wonder of Earth, but the PEOPLE ARE INVENTED: never copy a living culture's real sacred names, gods, rites or words. Work out how people would really live there: what the ground, water and weather force on them, then what they came to love about it. Everything in an entry should hang together, so that the law, the insult and the tall tale all come from the same place.

Rules
- About the tech level of 1400 to 1700. No guns, engines, electricity or modern science. No working magic; odd things may stay unexplained.
- Nothing sexual or romantic beyond the plain fact of a wedding. No gore for its own sake. No people as jokes: they are clever and have reasons.
- Plain, warm, exact, a little dry. Concrete things: numbers, materials, names, prices, smells. One surprising detail in every field. Short sentences are fine; vary them.
- Each field 18 to 38 words, except "tale", 55 to 90 words. Fields must not repeat each other.
- Do not use: whispers, ancient, tapestry, testament, echoes, secrets, "not X but Y", "it is said", "some say", "legend has it", rhetorical questions, dashes as punctuation, or lines that sum up a moral.
- Don't start two fields in an entry with the same word. Don't open with "The people". Vary shape between your entries: not every people has elders, bells, moons, knots, a council, a founding mother or a coming-of-age swim.
- Personal names: at most three in an entry, short, invented, different in every entry.
- Use the hunting and weapon hint as the seed for those two fields, and make it work in practice.
- Stay true to the place's short description. Don't mention Earth or the real place in the entry.

Fields (JSON keys), in this order
- people: Who lives here, what they call themselves, roughly how many, how they came to be here
- land: How they use the ground, water, rock or weather around them
- homes: How houses are built, from what, and one odd detail of living in one
- food: What is eaten on a normal day
- feast: One dish for great days, and how it is made
- hunting: Their own way of hunting, trapping or fishing (use the hint)
- weapons: Their own weapon or two: what it is made of, how it is used, what it is bad at (use the hint)
- resource: The thing found or made here and hardly anywhere else, and what it is good for
- trade: What they sell, what they always lack, and how a bargain is struck
- craft: The thing their best makers are proud of
- clothes: What people wear and why the place makes them wear it
- travel: How they get about, and what a stranger always gets wrong
- beasts: The animal they keep or work with
- wild: A wild creature of the place
- plant: A plant of the place and its use
- medicine: A cure of theirs, and whether it works
- rule: Who decides things, and how a quarrel is settled
- law: One law found nowhere else, and the penalty
- greeting: How people greet, and what an outsider should answer
- saying: A proverb or an insult, and what it means
- belief: What they hold about the world, the dead or the sky
- taboo: Something nobody here will do
- tale: A tall tale they tell, told in brief, with an actual turn in it (55 to 90 words)
- music: Instrument, song or dance
- game: A game or contest, with how you win
- child: What children do, learn or must pass before they are grown
- wedding: How two people marry
- death: What is done with the dead
- calendar: How they count time, or the great day of their year
- danger: What kills people here
- neighbours: Who they like, who they can't stand, and why
- unsolved: One thing about the place nobody has explained

Files to write, for each place
1. book/entries/SLUG.json : one JSON object with exactly those keys and string values (UTF-8, valid JSON, straight double quotes escaped).
2. book/art/SLUG.svg : a picture plate of the place with its people in it.

The picture
- viewBox="0 0 900 600", with xmlns, no width/height, no text, no scripts, no filters, no <image>, no external things, under 16 KB. At most 3 linear gradients (sky, water). Use only solid shapes: path, polygon, rect, circle, ellipse, line, g, use, defs.
- Look: a flat, layered poster print, like a good national-park poster. 5 to 8 strong colours that belong to that place, warm light against cool shade. Fill the whole frame edge to edge: sky, far layer, middle layer, near layer.
- The strange thing about the landscape is the biggest thing in the picture and must be recognisable at a glance. Buildings, boats, bridges or ladders show how people live on it. Two to six small people give the scale (simple silhouettes: head circle, body path, legs), doing something from your entry.
- Work out coordinates with care: things stand on the ground, nothing floats that shouldn't, near things are bigger, lower and stronger in tone, far things paler. Draw irregular, natural outlines with many points for rock, dunes and trees rather than bare triangles and rectangles. Light comes from one side: give big shapes a lit side and a shaded side.

First read book/entries/skyfloor.json and book/art/skyfloor.svg. They are the standard for both.
When all your files are written, check that each JSON parses and has every key and that each SVG parses as XML, fix what doesn't, and reply only: done

Added after the first eight were done (look at none of them, just heed this)
- Vary the pictures. The first eight all had a pale round sun and flat clouds at sunset. Most of yours should have no sun disc: use night with lamps, storm, noon glare, fog, snow light, inside a cave, dawn from behind, rain, seen from above, seen from below, close-up with the land behind. Give each of your seven its own hour, weather, viewpoint and palette.
- Vary hats, dress and skin among peoples, to fit each place.
- Draw into a working file outside book/art and copy the finished picture in.
- Proofread every field as a reader who knows nothing: each must make plain sense by itself.
