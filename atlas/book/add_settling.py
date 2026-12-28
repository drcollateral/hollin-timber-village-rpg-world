# adds The Settling (the Veshti), the 65th people. Safe to run again.
import json,re
e=dict(
people="Their forebears washed salt for the Karavel emperors, who in 371 turned a river into the bed beneath the town of Oram because it was cheaper than digging. The ground has been going down ever since. Pay stopped in 598. About 3,100 stayed, in 24 villages. Their name for themselves, Veshti, means the let-down.",
land="The floor sinks two feet a year, never evenly. A hollow sags for decades, breaks in a morning, floods, fills with silt and is green for perhaps fifteen harvests. They plant the green ones and live beside them.",
homes="Round baskets of coiled palm rope, tarred black, half buried, fourteen feet across, with three tons of stones under the floor. When the ground goes the house goes with it, rolls upright and floats. Every shelf has a lip.",
food="Millet porridge, dates and salted pond fish, eaten out of bowls hung on cords. Most days hold nothing worse than fetching water, tarring a seam and arguing over whose turn it is to boil the pot.",
feast="Landing cake, baked only after a fall in which nobody died: dates, sesame and goose fat, pressed flat in the lid of the fire bowl. Crumbs of the last cake go into the next.",
hunting="Ducks find a new pond within the week. The hunter wades in to the chin under a floating basket with two eyeholes, drifts among them, and draws them under by the feet, one at a time.",
weapons="A nine-foot hauling hook, made for dragging houses, takes a rider out of the saddle very well and is hopeless indoors. Against larger parties they use courtesy: raiders are allowed to choose their own camp site.",
resource="Black tar. After a big fall it comes up through the new water in blocks, some as large as a cow. It seals hulls, roofs and cisterns, and shipwrights who have never seen a desert pay for it.",
trade="Tar and coarse salt go up the cliff stair. Planks, iron and seed come down, planks above all, since nothing here lives long enough to be timber. Buyers must lift a thing before they may price it.",
craft="Hull coiling: one mile of rope to a house, laid in a single unbroken spiral. Ketta of the ninth village proves hers by having them sunk in a pond overnight, with herself inside and a lamp.",
clothes="Short belted robes, with a rope loop sewn between the shoulders for lifting the wearer out of things. Caps are red so they show against mud. Visitors are lent both, and most feel foolish until the second day.",
travel="Walking is done in single file, twenty paces apart. Strangers always close up in order to chat. The stair down the cliffs has 2,250 steps, and three more are needed every year, at the bottom.",
beasts="Geese sleep in a ring round the village and wake at the first groan of the ground, and also at moths. No ox will go near a fresh edge, which is why people do the hauling.",
wild="Pale fish with no eyes come up in new pools, out of the buried river. They live about a month, until the herons hear of it. Children keep them in jars and give them grand names.",
plant="Rope palm goes in the first spring a hollow holds silt, and takes nine years to give a leaf worth twisting. Planting one is a bet on the ground, and people come to watch.",
medicine="For the shakes that follow a fall, the patient sleeps three nights in a net slung between poles, because a bed that moves on purpose is a comfort. It cures most. The rest are given goose fat.",
rule="Whoever can pull has a voice, one for each pair of hands on the rope, so big families win and widows complain. In 1088 Sarrac's clerks listed eleven villages by position, and came back to find none of them there. Now they wait at the head of the stair and take one block of tar in six.",
law="Each village hires a Listener, who lies with an ear to a buried jar and says when to move. Listeners must pledge their own floor planks. If the ground fails unwarned, or a village leaves and the old site still stands ten years on, the planks are shared out. Four Listeners in the basin now sleep on sand. One of them was right, but early.",
greeting="On parting, \"Walk lightly.\" The answer is \"While there's floor.\" On meeting they only nod, and look at your boots to see how heavy you are.",
saying="\"She is building in stone.\" Said of anyone who believes that a general misfortune will make an exception for her: a gambler, a bride, a person carrying one more jar.",
belief="Half of them hold that the dead stand under the floor with their arms up, and that a groan means they are tired. The other half say it is only the emperor's river, still working. Families split over it, and argue at burials.",
taboo="Nobody points at Oram. The paymasters' town still stands in the middle of the basin on the one pillar its owners took care not to wash out. Children who ask who lives there are told: nobody who came down to help.",
tale="Ruvo hated hauling, so he put twice the stones under his floor to stop his house going anywhere. The ground went. Every house rolled up and floated but Ruvo's, which sank like an anvil. The village waited, out of politeness. On the third day he came walking down the cliff stair, quite dry, and asked for his supper. He had gone clean through, he said. It was the same down there, except that the ground kept coming up, and everybody complained about that.",
music="Hauling songs, one verse for every place the village has lived. The oldest village needs most of a night to get through its own. Two songs claim the same hollow, and those villages are never seated together.",
game="Each player floats a palm-sized basket and drops pebbles into the other's, one a turn. Whoever tips it wins. Good players know that the first six pebbles only make it steadier, and give them freely.",
child="At seven, children are shut in an old hull with an aunt and rolled down a bank until they can say which way is up. A fifteen-year-old who has never been in a real fall is stared at, kindly.",
wedding="Each family brings half a floor. The planks are older than anyone present and never match in length, so the couple spend the wedding day with a saw between them. Parting is permitted, and takes the same saw.",
death="The body is let down on ropes into the nearest open sink, standing, with a stone at the feet. The rope is kept and used for hauling again. Mourners from both opinions agree on that.",
calendar="Age is counted in steps, three to a year, so a woman of sixty is a hundred and eighty. On Step Day every village walks to the cliff to cut the new ones, and a year's quarrels are had at once.",
danger="A deep drop without warning, a hole that closes over, or a neighbour's house arriving on top. Villages with a Listener fall about every thirty years and villages without about every twenty, which is worth paying for and is not safety.",
neighbours="Downbright, 350 miles north, buys their tar and regards falling as bad workmanship. They regard digging down on purpose as an illness. Camel Ford sells them lentils on the road there. Hardest to forgive are the Rimmers, sixty cousins who climbed out in 1094, live in stone houses at the top of the stair, and claim not to know them.",
unsolved="Since last spring four villages in the middle have heard nothing: no groan, no tick, not a goose awake. Their Listeners are accused of going deaf. A family there has started a wall, knee high so far, and nobody has told them to stop.")
P=json.load(open('book/plan.json'))
assert list(e)==P['fields']
json.dump(e,open('book/entries/the-settling.json','w',encoding='utf8'),ensure_ascii=False,indent=1)
if ['The Settling','the-settling'] not in P['order']: P['order'].append(['The Settling','the-settling']); json.dump(P,open('book/plan.json','w'))
text="A desert bowl forty miles across whose floor sinks two feet a year. The houses are round tarred baskets, weighted with stones. They fall with the ground, roll upright and float, until the neighbours come with ropes."
s=open('globe/wonders.js',encoding='utf8').read(); h,b=s.split('=',1); end=';' if b.rstrip().endswith(';') else ''; w=json.loads(b.rstrip().rstrip(';'))
w=[q for q in w if q[0]!='The Settling']+[["The Settling","wonder",25.2,177.3,2.1,text,"Falling villages · like the sinkholes of the Dead Sea"]]
open('globe/wonders.js','w',encoding='utf8').write(h+'='+json.dumps(w,ensure_ascii=False)+end)
s=open('globe/sim/wonders.py',encoding='utf8').read()
if 'The Settling' not in s:
    i=s.index('("Downbright"'); s=s[:i]+'("The Settling","Falling villages","the sinkholes of the Dead Sea",25.2,177.3,DES,"",0,"'+text+'"),\n'+s[i:]; open('globe/sim/wonders.py','w',encoding='utf8').write(s)
def put(f,k,add,key='f'):
    j=json.load(open(f,encoding='utf8'))
    if isinstance(k,str):
        if add not in j[k]: j[k]=j[k].rstrip()+' '+add
    elif add not in j['f'][k]: j['f'][k]=j['f'][k].rstrip()+' '+add
    json.dump(j,open(f,'w',encoding='utf8'),ensure_ascii=False,indent=1)
put('book/entries/downbright.json','neighbours',"Roof tar comes up from the Settling, where whole villages fall into the ground on a regular basis and are proud of how they land.")
put('book/plain/camel-ford.json',6,"Tar carriers from the eastern basin pass twice a year. They walk well apart, buy lentils, and look hard at the ground before they sit on it.")
put('book/history/the-long-road.json',3,"When silver ran short the garrisons were paid in salt from Oram, in the far eastern desert, where a river had been turned underground to wash it out. The town was still sinking when the last wage was missed, in 598.")
put('book/history/the-long-road.json',8,"In the Settling, which was Oram, they say the diggers were theirs, borrowed because they could hear water through the ground, and never sent home.")
put('book/powers/the-karavel-remnant.json',2,"It has never claimed the Settling. Asked about the salt works there, the archive finds that the file is out.")
c=open('book/canon.md',encoding='utf8').read()
if 'The Settling' not in c: open('book/canon.md','a',encoding='utf8').write("\n## Added 2026-12-27 at the user's wish: The Settling (25.2, 177.3), the Veshti, 65th people\nKaravel salt works at Oram: river turned into the salt bed in 371, pay stopped 598. Two feet a year, cliffs now 1,500 feet. The Long Road's well diggers were Veshti. Left over by the empire, work brought them. Law: the Listener's pledge. Sarrac takes one block of tar in six at the cliff stair. The Rimmers, cousins, left in 1094. The middle has gone quiet since last spring: is it stopping? Reworked from a mock-up on GitHub (branch claude/loving-clarke-wjqbnv, worlds/).\n")
for k,v in e.items():
    n=len(v.split())
    if n>(95 if k=='tale' else 40): print(k,n)
F=[v.split()[0] for v in e.values()]; print('same openings',{x for x in F if F.count(x)>1})
