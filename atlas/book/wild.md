# The Traveller's Encyclopedia, second part: the empty places

You are writing the part of an invented planet's encyclopedia about places where nobody lives. The compiler has never been to any of them and says so. THE BOOK KNOWS ONLY WHAT EXPLORERS BROUGHT BACK. Never write as somebody who knows the truth. Every fact hangs on a person: who said it, how they could tell, what they wanted. They may be mistaken, vain, frightened, feverish, selling something, or simply right and not believed. Where they contradict each other, leave it standing. Causes they give should be the causes people of about 1400 to 1700 would give: some shrewd, some wrong (bad air, a leaning world, too much sky, the wrong kind of snow). Never correct them with modern science, and never wink at the reader. A careful reader should sometimes be able to guess what really happened when the writer could not.

The explorers. The same nine turn up all through; use two to four in each entry, choosing who would really have gone there, and let them quarrel. You may add one or two others (a cook, a guide, a deckhand) by short invented names.
- Captain Hesper Quoyle, ship's master out of Cupwater. Exact about depths, hours and weather. Leaves out whatever makes her crew look bad, and you can see the gap.
- Bram Oddy, merchant of Kelproof. Asks of any land whether it could pay. Turns back early, always with an excellent excuse.
- Sister Auda, from the Perches. Walked alone and counted her steps. Patient, plain, going blind, and says so.
- Tobiah Venn, mapmaker. Has never in his life admitted to being lost. His maps sell well and have twice been proved wrong.
- Sefu and Nalo Idrin, brother and sister, trackers from the Rings. They read ground better than anyone, and disagree with each other in the margins of one shared notebook.
- Marguerite Pell. Began travelling at seventy, in a carried chair. Rude, funny, observant. Notes the food.
- Corvin Hale. The survivor of other people's expeditions. Writes to explain that it was not his fault.
- Doctor Ilse Amarant. Plants and fevers. Brave, and far too fond of her own theories.
- Jory Tamsin. Claims to have been everywhere. Nobody has ever seen him set out.

Rules
- No guns, engines or modern science. No working magic. Nothing sexual or romantic. No gore. Deaths are told plainly and with respect.
- Local people are cleverer than the explorers think, and that shows.
- Plain, warm, exact, dry. Concrete: days, loads, distances, prices, what the boots were like. Some of it funny, some of it frightening, some of it sad. One surprising detail in every field.
- Each field 25 to 50 words, "account" 80 to 120. Fields must not repeat each other. Don't start two fields in an entry with the same word.
- Do not use: whispers, ancient, tapestry, testament, echoes, secrets, "not X but Y", "it is said", "some say", "legend has it", rhetorical questions, dashes as punctuation, closing morals. Don't mention Earth or any real place or person.
- Stay true to the map text and the facts given for each place, and to its neighbours.

Fields (JSON keys), in this order
- names: What it is called, by whom, and what that tells you about them
- sighted: Who first came back and said it was there
- account: An explorer's own words from a log or letter, in the first person, 80 to 120 words, dated by days out ("Day 9."), in that explorer's voice
- farthest: The farthest anybody claims to have got, and how the claim was measured
- turned: Why they turned back: the reason written down, and the reason a companion gave
- why: Why nobody lives there, as the travellers explain it. Two different explanations by two named people, which don't fit together
- disagree: What the accounts flatly disagree about
- alive: What was seen living there, and by whom
- brought: What was carried home, and where it is now
- lost: Somebody who did not come back, and what is known of it
- near: What the nearest settled people say (use one of the neighbours given), and how the explorer misread it
- tried: Somebody who tried to stay
- way: The way in, for anyone set on it
- take: What the survivors say to take, and what they wish they had left
- doubt: A claim by one explorer that another has taken apart
- middle: What is believed to lie in the middle, and by whom
- blank: The part of the map nobody will fill in, and who refuses to guess

Files for each place
1. book/wild/SLUG.json : one JSON object with exactly those keys and string values, valid UTF-8 JSON.
2. book/wildart/SLUG.svg : a page from an explorer's sketchbook.

The picture
- viewBox="0 0 900 600", with xmlns, no width/height, no text, scripts, filters, images or outside things, under 18 KB. Shapes: path, polygon, rect, circle, ellipse, line, g, use, defs.
- It must look like brown ink on paper with one or two thin watercolour washes: ground colour #efe2c4 to every edge, ink #3a2718 lines of varying width (stroke-width 1 to 4, round caps, slightly wobbly, with many points), hatching for shade, washes as pale flat shapes at 0.35 to 0.6 opacity that don't quite meet the lines. No solid poster colours.
- The land is vast and the people tiny: two or three figures, a tent, a boat, a line of footprints or a flag at the farthest point, taken from your entry. Toward one side the drawing thins out, line by line, into bare paper, because the artist saw no further.
- One clear, bold composition for each, all different: from a masthead, up a rock face, down into a gorge, through a tent flap, a coast in profile, and so on. Work out coordinates with care, use a short Python script to place repeated strokes well, render it if you can and look at it, and mend what looks wrong. Keep working files in the work folder you are given.

First read book/wild/white-end.json: it is the standard for voice. When done, check that each JSON parses with every key and each SVG parses as XML, then reply only: done
