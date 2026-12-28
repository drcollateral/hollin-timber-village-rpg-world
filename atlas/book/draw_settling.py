# the woodcut for The Settling: noon after a fall. A fresh hole full of green water, tarred basket houses afloat, a line of red caps hauling one out, Oram on its pillar behind.
import random,math
R=random.Random(371); o=[]; a=o.append
def path(p,f,ex=''): a(f'<path d="M'+'L'.join(f'{x:.0f} {y:.0f}' for x,y in p)+f'Z" fill="{f}"{ex}/>')
def ridge(y,amp,n=26,x0=0,x1=900): 
    ph=R.random()*6; return [(x0+(x1-x0)*i/n,y+amp*math.sin(i*.7+ph)+R.uniform(-amp,amp)*.6) for i in range(n+1)]
a('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 600"><defs><linearGradient id="s" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2f8f94"/><stop offset="1" stop-color="#f1e3b4"/></linearGradient><linearGradient id="w" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0f4a55"/><stop offset="1" stop-color="#3fa39a"/></linearGradient></defs><rect width="900" height="260" fill="url(#s)"/>')
# cliffs in bands, stepped back, with gullies in shade
top=ridge(92,7,34); 
for i,(dy,c) in enumerate(((0,'#e7b07a'),(20,'#d08a5a'),(38,'#e2a26c'),(62,'#b96f4c'),(84,'#cf8c5e'))): path([(x,y+dy+R.uniform(-2,2)) for x,y in top]+[(900,260),(0,260)],c)
for _ in range(30):
    x=R.uniform(0,900); w=R.uniform(6,20); h=R.uniform(70,120); y=100+R.uniform(0,8); path([(x,y),(x+w*.5,y+h*.4),(x+w,y+h),(x-w*.3,y+h)],'#8e4f42',' opacity=".5"')
# the stair, zigzag down the cliff on the left
z=[(96,94)]; 
for i in range(9): z.append((96+(34 if i%2==0 else 0)+R.uniform(-2,2),94+(i+1)*13))
a('<path d="M'+'L'.join(f'{x:.0f} {y:.0f}' for x,y in z)+'" fill="none" stroke="#fbe6bd" stroke-width="4" stroke-linejoin="round"/>')
path(ridge(212,3)+[(900,420),(0,420)],'#e9b96f'); path(ridge(238,4)+[(900,420),(0,420)],'#dda257')
# old hollows gone green
for x,y,w in((250,232,54),(420,226,34),(842,240,44)): a(f'<ellipse cx="{x}" cy="{y}" rx="{w}" ry="{w*.16:.0f}" fill="#5e8f56"/>'); [a(f'<path d="M{x+d} {y}v-13M{x+d-7} {y-10}q7-8 14 0M{x+d-6} {y-14}q6-5 12 0" stroke="#2e5a43" stroke-width="2.5" fill="none"/>') for d in(-w*.5//1,-w*.1//1,w*.4//1)]
# Oram on its pillar
L=[(585,262),(596,214),(590,176),(602,140),(597,108),(606,84)]; Q=[(690,84),(697,112),(688,146),(702,180),(700,220),(718,262)]
path(L+Q,'#f0d9b0'); path([(650,84)]+Q+[(664,262),(655,210),(664,170),(652,130)],'#a86a55')
for y in(112,150,186,226): a(f'<path d="M{598-(y-100)*.05:.0f} {y}q46 9 {100+(y-100)*.1:.0f} -2" stroke="#c98a62" stroke-width="5" fill="none"/>')
for x,w,h in((608,14,20),(622,12,34),(634,18,24),(652,11,46),(663,16,26),(678,11,17)): a(f'<rect x="{x}" y="{86-h}" width="{w}" height="{h}" fill="#f8ecd0"/><rect x="{x+w*.6:.0f}" y="{86-h}" width="{w*.4:.0f}" height="{h}" fill="#7d4c46"/><rect x="{x+2}" y="{86-h+5}" width="3" height="5" fill="#3a2230"/>')
path([(603,87),(603,77),(692,77),(692,87)],'#d9bd92')
a('<ellipse cx="650" cy="263" rx="98" ry="8" fill="#3b8f92"/>')
def house(x,y,s,tilt=0,water=0,floor=1):  # round tarred basket, woven lid, vent hat
    a(f'<g transform="translate({x} {y})rotate({tilt})scale({s})"><path d="M-50 0Q-48 40 0 46Q48 40 50 0Z" fill="#2a1c22"/><path d="M10 45Q48 38 50 0H30Q30 32 10 45Z" fill="#160f16"/><path d="M-50 2Q-46-34 0-40Q46-34 50 2Q0 14-50 2Z" fill="#d79a4e"/><path d="M16-39Q46-32 50 2Q34 7 22 8Q36-18 16-39Z" fill="#9c5f35"/>'
      +''.join(f'<path d="M{-50+k*3.5:.0f} {-3-k*8}Q0 {9-k*9} {50-k*3.5:.0f} {-3-k*8}" stroke="#7c4527" stroke-width="2" fill="none"/>' for k in range(4))+'<path d="M-52 3Q0 17 52 3" stroke="#f0d08a" stroke-width="5" fill="none"/><path d="M-20-24q8-9 20-6l-2 14q-12 2-18-8Z" fill="#2a1c22"/><path d="M-5-40V-50H7V-40Z" fill="#4a2a24"/><path d="M-17-48Q1-66 19-48Z" fill="#c23b2c"/></g>')
def man(x,y,s,robe,lean=0,arms=''):
    a(f'<g transform="translate({x} {y})rotate({lean})scale({s})"><path d="M-5 0L-3-14H4L7 0H3L1-9L-1 0Z" fill="#5a3426"/><path d="M-7-10L-5-30Q0-34 5-30L8-10Z" fill="{robe}"/><path d="M-6-18H7" stroke="#f0d08a" stroke-width="2"/>{arms}<circle cy="-36" r="5" fill="#7a4630"/><path d="M-6-37Q0-48 6-37Z" fill="#d23a2a"/></g>')
# the village that did not fall, right side, half buried
for x,y,s in((760,292,.42),(826,300,.5),(700,286,.36),(880,322,.56)): house(x,y,s); a(f'<path d="M{x-64*s:.0f} {y+14*s:.0f}Q{x} {y+2*s:.0f} {x+64*s:.0f} {y+14*s:.0f}L{x+72*s:.0f} {y+52*s:.0f}H{x-72*s:.0f}Z" fill="#dda257"/>')
# the hole: broken lip, layers of ground, water
lip=[(0,334),(60,322),(98,330),(150,312),(214,318),(262,304),(330,310),(392,298),(450,306),(520,300),(574,314),(622,310),(668,332),(716,340),(742,366),(738,398),(770,424),(764,470),(800,512),(792,600),(0,600)]
path(lip,'#f3d08c'); 
for dy,c in((10,'#b5673f'),(26,'#8d4536'),(44,'#efe3cc'),(58,'#6d3536')): path([(x-(dy*.55 if x>600 else 0),y+dy+R.uniform(-3,3)) for x,y in lip[:-2]]+[(790-dy,600),(0,600)],c)
wat=[(0,424),(80,412),(170,404),(270,396),(380,390),(480,392),(566,398),(620,416),(660,444),(668,486),(700,530),(690,600),(0,600)]; path(wat,'url(#w)')
for _ in range(34): x=R.uniform(10,640); y=R.uniform(420,590); w=R.uniform(16,60); a(f'<path d="M{x:.0f} {y:.0f}q{w/2:.0f} -5 {w:.0f} 0" stroke="#9fd8c8" stroke-width="{1.5+(y-400)/90:.1f}" fill="none" opacity=".7"/>')
# slabs fallen from the edge, and tar coming up
for x,y in((40,400),(320,384),(556,392)): path([(x,y+20),(x+14,y-14),(x+46,y-20),(x+70,y+2),(x+74,y+22)],'#c67c4c'); path([(x+46,y-20),(x+70,y+2),(x+74,y+22),(x+44,y+22)],'#7d3f38')
for x,y,w in((292,470,22),(338,492,15),(250,500,12)): a(f'<path d="M{x-w} {y}q{w*.4:.0f} {-w} {w} {-w*.8:.0f}q{w} 2 {w} {w*.8:.0f}Z" fill="#171019"/><path d="M{x-w*.5:.0f} {y-w*.5:.0f}q{w*.4:.0f} -5 {w*.8:.0f} -2" stroke="#7f8f9c" stroke-width="2.5" fill="none"/>')
# houses afloat
def afloat(x,y,s,t): house(x,y,s,t); a(f'<path d="M{x-66*s:.0f} {y+24*s:.0f}q{33*s:.0f} {-9*s:.0f} {66*s:.0f} 0t{66*s:.0f} 0Q{x+44*s:.0f} {y+62*s:.0f} {x} {y+64*s:.0f}Q{x-44*s:.0f} {y+62*s:.0f} {x-66*s:.0f} {y+24*s:.0f}Z" fill="{'#17616a' if y<480 else '#2a8283'}"/><path d="M{x-70*s:.0f} {y+25*s:.0f}q{35*s:.0f} {-10*s:.0f} {70*s:.0f} 0t{70*s:.0f} 0" stroke="#c9efe0" stroke-width="{4*s:.1f}" fill="none"/>')
afloat(440,424,.52,-7); afloat(118,446,.72,20); man(84,398,.8,'#e6d7a6',0,'<path d="M5-26L16-42" stroke="#7a4630" stroke-width="3"/>')
# the one being hauled up the bank on the right, line of people on the rope
path([(480,600),(520,548),(586,520),(640,470),(690,424),(752,402),(900,372),(900,600)],'#e8b062'); path([(560,600),(612,560),(690,510),(770,470),(900,430),(900,600)],'#cc8a45')
afloat(400,520,1.32,-13); 
pts=[(566+i*47,556-i*19.5) for i in range(8)]
a(f'<path d="M462 526Q520 548 {pts[0][0]} {pts[0][1]-18}L{pts[-1][0]+12} {pts[-1][1]-24}" stroke="#4a2a1c" stroke-width="5" fill="none"/>')
for i,(x,y) in enumerate(pts): man(x,y+8,1.34-.03*i,('#7b2f4b','#f0e2b8','#1f6a70','#c9772f')[i%4],18+R.uniform(-4,4),'<path d="M-1-25L-13-19M3-26L14-21" stroke="#7a4630" stroke-width="4"/>')
# geese, who told them
for x,y,f in((838,536,1),(872,556,1),(806,566,-1)): a(f'<g transform="translate({x} {y})scale({f} 1)"><path d="M-3 10v10M5 10v10" stroke="#e08a2e" stroke-width="2.5"/><path d="M-20-3Q-8-14 8-9Q18-4 12 6Q0 16-14 8Z" fill="#fbf4e2"/><path d="M-20-3Q-10 6 8 4Q2 14-14 8Z" fill="#c9b9a6"/><path d="M8-2Q18-12 13-30" stroke="#fbf4e2" stroke-width="6" fill="none" stroke-linecap="round"/><circle cx="14" cy="-31" r="4.5" fill="#fbf4e2"/><path d="M17-33L27-29L17-28Z" fill="#e08a2e"/></g>')
a('</svg>'); t=''.join(o); open('book/art/the-settling.svg','w',encoding='utf8').write(t); print(len(t))
