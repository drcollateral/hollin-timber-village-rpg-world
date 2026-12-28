# wonders.py : finds fitting ground for each place near where it is wanted, writes ../wonders.js and marks.json (for paint.py)
import json,numpy as np
from PIL import Image
K=np.stack([np.asarray(Image.open(f'out/f11/k{i}.png').resize((512,512),0)) for i in range(6)]).astype(int); kind=np.round(K[...,0]/12).astype(int); high=K[...,1]/28*np.where(kind<3,-1,1); n=512; Q=np.pi/4
g=np.tan(((np.arange(n)+.5)/n*2-1)*Q); b,a=np.meshgrid(g,g,indexing='ij'); o=np.ones_like(a)
P=np.stack([np.stack(d,-1) for d in[(o,-b,-a),(-o,-b,a),(a,o,b),(a,-o,-b),(a,-b,o),(-a,-b,-o)]]); P/=np.linalg.norm(P,axis=-1)[...,None]
sea=kind<3; near=np.zeros_like(sea)
for f in range(6):
    s=sea[f]; q=s.copy()
    for _ in range(2): q[1:]|=q[:-1].copy(); q[:-1]|=q[1:].copy(); q[:,1:]|=q[:,:-1].copy(); q[:,:-1]|=q[:,1:].copy()
    near[f]=q&~s
SHORE='shore'; LAND=set(range(3,18))-{16}; DES={11,12,13,17,8}; JUN={9}; SAV={10}; MT={15}; WOOD={6}; PINE={5}; GR={7}; TUN={4}; ICE={3}; SW={14}; SHAL={1}
W=[ # name, what, like, near lat, lon, ground, mark, size in degrees, text
("Skyfloor","Raft town","Uyuni, Bolivia",31,150,DES,"salt",2.3,"Two hundred log rafts, roped together on a salt flat as wide as a kingdom. In the dry months they sit on hard white salt. Then the rain comes, a hand's depth of water turns the whole flat into a mirror, and the town floats on the sky. Children learn the ropes before they learn to walk."),
("Ringstead","Ring city","the Eye of the Sahara, Mauritania",24,168,DES,"rings",.95,"Stone rings inside stone rings, thirty miles across. Each ring has its own families, its own well and its own accent. Marrying inward is a step up."),
("Brimwell","Sulphur camp","Danakil, Ethiopia",26,-25,DES,"acid",.45,"Yellow and green pools that would strip a boot. The diggers work by night, because by day the ground cooks, and everything they own smells of eggs."),
("Underchimney","Carved town","Cappadocia, Turkey",26,99,LAND,"",0,"Cones of soft rock, hollowed into houses, with eleven floors of streets below. When raiders come, the town rolls a stone across each stair and carries on with supper."),
("Umbrel","Island of odd trees","Socotra, Yemen",-8,81,{1}|LAND,"",0,"Trees like open umbrellas that bleed red when cut. The sap dyes cloth and seals wounds, and one tree is cut only when somebody is born."),
("Highposts","Pillar villages","Zhangjiajie, China",14,133,LAND,"",0,"Stone pillars a thousand feet tall with a farm on top of each. Neighbours meet by rope bridge. Goats go across in baskets, complaining."),
("Rootspan","Living bridges","Meghalaya, India",3,33,JUN,"",0,"The bridges here are grown. Fig roots are led across the river on bamboo, and forty years later they carry carts. Nobody crosses a bridge their own family planted without touching it."),
("The Knives","Stone forest","Tsingy, Madagascar",-11,60,LAND,"",0,"Miles of limestone blades, sharp enough to open a boot. The people walk on it in shoes of folded bark and have never once been invaded."),
("Whitestairs","Bath town","Pamukkale, Turkey",33,111,LAND,"",0,"Warm water runs down a hill of white stone basins, one below another. The old sit in the top pools, the young in the bottom ones, and moving up is a birthday present."),
("Rosewater","Salt boats on a pink lake","Lake Retba, Senegal",16,-46,LAND,"pink",.42,"The lake is the pink of a cat's tongue. Salt cutters stand in it to the chest all day, rubbed with nut butter so that their skin lasts."),
("Lostwater","Delta that ends in sand","the Okavango, Botswana",-27,47,SAV|DES|{7},"delta",1.7,"A great river comes down from the jungle, spreads into a thousand channels, and sinks into the sand without reaching any sea. Everything with legs walks here in the dry season."),
("The Lamp","Burning pit","Darvaza, Turkmenistan",36,166,DES|{7},"lamp",.3,"A hole in the desert that has been on fire for longer than anybody has kept count. The bakers have the best places round the rim."),
("Glasshall","Crystal mine","Naica, Mexico",18,-38,LAND,"",0,"Under the mine is a cave of clear crystals as long as ships. It is hot enough to kill in ten minutes, so miners go in with ice sewn into their coats."),
("Undersky","Jungle inside a cave","Son Doong, Vietnam",11,143,LAND,"",0,"The cave is so big that it has its own clouds. Part of the roof fell in long ago, and a jungle grew on the floor. The village inside sees the sun for two hours a day."),
("The Sea's Well","Blue hole","the Great Blue Hole, Belize",-1,-83,SHAL,"hole",.33,"A round, dark hole in a shallow green sea, with no bottom that a rope has found. Divers bring up stone teeth from its ledges: it was a dry cave once."),
("Stormlight","Lightning town","Catatumbo, Venezuela",7,-52,LAND,"",0,"There is a thunderstorm here three nights in four, always over the same bay. Nobody owns a candle. Sailors steer by it from two hundred miles out."),
("Thousand Stairs","Canyon city","the Grand Canyon, USA",38,-108,LAND,"",0,""),
("Loom Bay","Floating market","Ha Long Bay, Vietnam",10,152,SHAL,"",0,"Three thousand steep green islands standing in flat water. The market is all boats and is never in the same place twice. You ask the birds, or a grandmother."),
("Reedhome","Woven islands","the Uros islands, Peru",14.7,-40.4,LAND,"",0,"The islands on this lake are made by hand from reeds, and a new layer goes on top every month. After a bad quarrel, you saw your half off and move away."),
("Summerpools","Lakes between dunes","Lençóis Maranhenses, Brazil",28,-79,LAND,"pools",.8,"White dunes, and for four months of the year a clear blue pool in every hollow. There are fish in them. Nobody can say where the fish spend the other eight."),
("Rosecut","City in a cliff","Petra, Jordan",28,70,DES,"",0,"You walk a mile down a crack in the rock, just wide enough for a camel, and then a city front opens over you, cut from one pink cliff. The water runs in channels no wider than a finger."),
("Tabletop","Lands above the clouds","the tepuis, Venezuela",-12.5,-60,JUN|WOOD,"",0,"Flat-topped mountains with sides too sheer to climb. Each summit has flowers and frogs found nowhere else, and one of them has cooking smoke."),
("The Smoke","Great waterfall","Victoria Falls, Zambezi",-17,33,LAND,"",0,"A river a mile wide drops into a crack. The spray stands over it like the smoke of a burning town, and on a full moon there is a rainbow at midnight."),
("Red Falls","Bleeding ice","Blood Falls, Antarctica",77,30,ICE,"",0,"A dark red stream runs out of the clean white ice. It is only iron and very old salt water. Knowing that doesn't help much when you see it."),
("Bluefire","Volcano that burns blue","Kawah Ijen, Java",-9,-164,LAND,"",0,"At night, burning gas pours down the mountain like blue water. The carriers go up at midnight for the yellow stone and are home before the wind changes."),
("Kettle","Steam city","the geyser fields, Iceland",55,72,LAND,"",0,"Snow to the eaves, and nobody has ever lit a stove. Bread bakes in the ground, streets are warm underfoot, and the great spout goes up every ninety minutes. They ring a bell first."),
("Fatwood","Houses in trees","the baobabs, Madagascar",-21,56,SAV|{17,6,7},"",0,"Trees so thick that each holds a family, a cow, and water for the dry season. The oldest one is the court house."),
("The Rings","Bare circles","the fairy circles, Namibia",-24,142,LAND,"dots",1.1,"The grass grows round thousands of bare circles, all the same size, all the same distance apart. People here lay out their villages the same way and won't say who had the idea first."),
("The Settling","Falling villages","the sinkholes of the Dead Sea",25.2,177.3,DES,"",0,"A desert bowl forty miles across whose floor sinks two feet a year. The houses are round tarred baskets, weighted with stones. They fall with the ground, roll upright and float, until the neighbours come with ropes."),
("Downbright","Town underground","Coober Pedy, Australia",30,175,DES|{17},"",0,"From above there are only chimneys and doors. Below are cool white halls, and now and then somebody adding a cupboard finds an opal and becomes rich."),
("The Perches","Monasteries on pillars","Meteora, Greece",31,86,LAND,"",0,"Six stone houses on six bare towers of rock. Visitors go up in a net. The rope is replaced, the monks say, whenever it breaks."),
("Cupwater","Village inside a volcano","Aogashima, Japan",52.5,-122,LAND|SHAL,"",0,"An island that is a crater, with a smaller crater in the middle and a village between the two. They cook on the steam and are very polite to the mountain."),
("The Palette","Spotted lake","Spotted Lake, Canada",41,-37,LAND,"spots",.42,"In summer the lake dries into hundreds of round pools, each a different green, yellow or white. Healers own one pool each and leave it to a daughter."),
("The Paintbox","Striped hills","Zhangye Danxia, China",40,137,LAND,"stripe",1.1,"Hills in bands of red, cream, rust and blue-green, as if poured. Potters come from three countries for the clay, and fight about which stripe is best."),
("Sparkwater","Glowing bay","Mosquito Bay, Puerto Rico",18,-13,LAND,"",0,"Touch the bay after dark and it lights up. Lovers write names in it, smugglers hate it, and the ferry leaves a green road behind it all the way home."),
("Twice-an-Island","Tide town","Mont-Saint-Michel, France",46,59,SHORE,"",0,"A town on a rock that is an island twice a day. The sand road is good for four hours. There is a bell, and there is a wall of hats belonging to people who didn't listen for it."),
("Highhang","Town on tall legs","the Bay of Fundy, Canada",39,-17,SHORE,"",0,"The tide here climbs fifty feet. Houses stand on legs, boats hang from their own front doors at low water, and shopping is done on the sea bed."),
("Ribtown","Houses of ships and whales","the Skeleton Coast, Namibia",29,63,SHORE,"",0,"Fog, cold current, desert to the water's edge. Every roof beam was once a ship or a whale. They light a good lighthouse, too, which strangers find surprising."),
("The Walking Stones","Rocks that move","Racetrack Playa, USA",43,140,DES|{7},"salt",.5,"Boulders cross this dry lake by themselves and leave long tracks. Nobody has seen one go. Bets are taken every spring, and one stone has a small following."),
("The Slump","Ivory diggers","Batagaika Crater, Siberia",53.5,71,LAND,"",0,"The frozen ground is melting into a pit a mile long, and out of its walls come tusks, seeds and whole animals with the fur still on. The diggers' dogs won't go down."),
("The Ringing Ice","Winter market","Lake Baikal, Siberia",45.3,-35.8,LAND,"",0,"When the lake freezes, clear as a window, a market moves out onto it for ten weeks. The ice sings all night as it shifts. When it stops singing, everybody packs."),
("Hoop","Ring island","the atolls of the Pacific",-7,-82,SHAL|LAND,"atoll",.55,"A thin ring of land round a calm green pool, nowhere higher than a man. The sailors carry maps made of sticks and shells, and what the maps show is the waves."),
("Backmask","Village of masks","the Sundarbans, Bengal",-3,-14,SHORE,"",0,"Mangroves, brown water, tigers. A tiger comes from behind, so everybody here wears a painted face on the back of the head. It works, mostly."),
("Thumbprint","Pool in the dunes","Huacachina, Peru",26,153,DES,"",0,"One small green lake with palms round it, and sand hills five hundred feet high on every side. There are nineteen houses. The caravans have booked them for years ahead."),
("Mudspire","Tower town","Shibam, Yemen",36,72,LAND,"",0,"Five hundred mud houses, eight floors tall, packed so close that you can pass salt across the street. After every rain the whole town turns out to plaster."),
("Skysteps","Mountain of fields","the Banaue terraces, Philippines",-3,57,LAND,"",0,"The whole mountain is cut into steps, and each step is a rice field with a mud wall. Laid end to end the walls would go halfway round the world. Somebody checked."),
("The Orange Weeks","Butterfly forest","the monarch forests, Mexico",30,84,LAND,"",0,"For five weeks each winter the trees turn orange and bend under the weight of butterflies. No axe is lifted in that time, and talking is done in whispers."),
("Netting","Village that drinks fog","the Atacama, Chile",24,-49,SHORE,"",0,"It has not rained in living memory. Tall nets stand along the ridge and comb water out of the sea fog, a bucket a night from each. Stealing a net is worse than stealing a horse."),
("Tidewood","Drowned jungle","the Amazon's flooded forest",-3,-33,JUN|SW,"",0,"For half the year the river stands forty feet up the trees. Fish eat the fruit, dolphins swim between the branches, and people tie their boats to their own chimneys."),
("The Choir","Singing dunes","the booming sands, Gobi",33,162,DES,"",0,"When the wind is right the dunes hum one deep note that can be felt in the teeth. The tent people tune their fiddles to it, so their music is never in tune with anyone else's."),
("Hundred Wells","Round pools","the cenotes, Yucatán",11,-32,JUN,"",0,"No rivers at all, only round holes in the forest floor with blue water far below. They all join up in the dark. Things dropped into one have come up in another, years later."),
("Blackglass","Lava coast","the Kīlauea flows, Hawaii",44,-146,LAND|SHAL,"lava",.42,"New land arrives here every few years, hissing. The islanders let it cool, wait a season, and then hold a race to plant the first tree."),
("Starwell","Crater lake","Pingualuit Crater, Canada",48,-42,LAND,"crater",.42,"A star fell here and left a perfectly round lake. No stream runs in or out, and the water is so clear that boats seem to hang above the bottom."),
("Longsong","Walkers by song","the songlines, Australia",-38,159,LAND,"",0,"Flat country with nothing to steer by, so the people sing it. Each verse is a mile, each song is a road, and a child who hums the wrong tune ends up at the wrong water."),
("Glowroof","Town in glow-worm caves","Waitomo, New Zealand",-19,156,LAND,"",0,"Caves whose ceilings are covered in blue living lights. The people below keep quiet, because a shout puts the stars out for an hour."),
("Hotsand","Egg diggers of the warm beaches","the megapode grounds, New Britain",-5,-174,SHORE,"",0,"The mountain heats the beach, and big-footed birds bury their eggs in it by the thousand. The town digs one egg in three. The birds seem to have agreed to this."),
("Breathhold","People of the open sea","the Bajau, Celebes Sea",-6,-142,SHAL,"",0,"They are born, married and buried on boats, and feel ill on land. A good diver can walk about on the sea bed until an egg could have been boiled twice."),
("Ashgarden","Vineyards in black pits","La Geria, Lanzarote",-19,-158,LAND,"",0,"Black ash to the horizon, and in it ten thousand round pits, each with a half wall of stones and one green vine. The ash drinks the dew, and the vine drinks the ash."),
("Skywell","Upside-down town","the stepwells, Rajasthan",-13,-68,LAND,"",0,"The town is built downward: thirteen floors of steps round a square of water. In the dry months everybody lives near the bottom, and moves up ahead of the rain."),
("Parrot Wall","Clay cliff","the macaw licks of Tambopata, Peru",1,-62,JUN,"",0,"Every dawn ten thousand parrots come to eat the cliff. The people eat it too, in small amounts, and are the only ones who can safely eat the berries here."),
("Whale Door","Hunters at the ice edge","the polynyas, Greenland",73,34,ICE,"",0,"One stretch of sea that never freezes, in the middle of the ice. Everything that breathes has to come up here, and the people wait beside it."),
("Kelproof","Seaweed houses","Læsø, Denmark",50,117,SHORE,"",0,"There are no trees left on this shore, so the roofs are seaweed, a yard thick and two hundred years old. They don't burn, they don't leak, and in spring they flower."),
("Grassrope","Bridge remade each year","Q'eswachaka, Peru",19,-33,LAND,"",0,"The gorge bridge is plaited from grass. Every summer the villages on both sides cut down the old one and weave a new one in three days, whether or not they are speaking."),
("Saltcellar","Town cut in salt","Wieliczka, Poland",39,88,LAND,"",0,"A mine so old that it has streets, stables and a hall with salt lamps, all carved from the grey salt. People come down for their lungs and stay for the dancing."),
("Driftfold","Lake town that moves","Tonlé Sap, Cambodia",7,104,LAND,"",0,"The lake is five times bigger in the rains than in the dry. The whole town, school, pigs and all, is on rafts, and is towed after the water twice a year."),
]
# the canyon has no dry land at its first spot: it goes in Hesk's dry north
W=[w if w[0]!="Thousand Stairs" else ("Thousand Stairs","Canyon city","the Grand Canyon, USA",25,-71.5,LAND,"canyon",1.1,"A river has cut a mile down through striped rock, and the city goes down with it. The rich live at the bottom, by the water. The mail goes by mule and takes a day.") for w in W]
out=[];marks=[];used=[]
for nm,what,like,la,lo,gr,mk,sz,tx in W:
    la0,lo0=np.radians([la,lo]); v=np.array([np.cos(la0)*np.sin(lo0),np.sin(la0),np.cos(la0)*np.cos(lo0)]); d=P@v; ok=near.copy() if gr==SHORE else np.isin(kind,list(gr))
    if gr!=SHORE and not (gr&{1}): ok&=~near
    if mk and mk not in("hole","atoll","lava"): ok&=(high<1.6)
    for u in used: ok&=(P@u)<np.cos(np.radians(2.3))
    s=np.where(ok,d,-9); i=np.unravel_index(s.argmax(),s.shape); p=P[i]; used.append(p); A=round(float(np.degrees(np.arcsin(p[1]))),2); O=round(float(np.degrees(np.arctan2(p[0],p[2]))),2); off=float(np.degrees(np.arccos(min(1,d[i]))))
    print(f'{nm:20s} {A:7.1f} {O:7.1f} off {off:4.1f} kind {kind[i]}')
    out.append([nm,"wonder",A,O,2.1 if mk else 2.5,tx,f'{what} · like {like}']); 
    if mk: marks.append([mk,*map(float,p),sz])
open('../wonders.js','w',encoding='utf8').write('window.WONDERS='+json.dumps(out,ensure_ascii=False)); json.dump(marks,open('marks.json','w')); print(len(out))
