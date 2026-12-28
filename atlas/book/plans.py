# pictures for the plain part of the world, drawn by rule: village plans from above, coats of arms, and maps of old roads and borders
import json,sys,os,zlib,math,random,numpy as np
H=os.path.dirname(os.path.abspath(__file__)); INK='#3a2718'
def wob(R,pts,a=2.5): return 'M'+'L'.join(f'{x+R.uniform(-a,a):.0f} {y+R.uniform(-a,a):.0f}' for x,y in pts)
def plan(slug,kind,land='wheat'):
    R=random.Random(zlib.crc32(slug.encode())); W,Hh=900,600; o=[]; a=o.append
    port=kind=='port'; n=dict(village=26,country=16,town=70,port=60,city=190).get(kind,30); cx,cy=450+R.uniform(-70,70),310+R.uniform(-30,30); th=R.uniform(-.5,.5)
    a(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 600"><rect width="900" height="600" fill="#e9dcb6"/>')
    # fields: furlongs of strips, each lying its own way
    cell=150; G=['#d9c988','#c9c98a','#cfb878','#b9c08a','#dccf9f','#c2b27a']
    for iy in range(-1,5):
        for ix in range(-1,7):
            x,y=ix*cell+R.uniform(-22,22)+(iy%2)*60,iy*cell+R.uniform(-18,18); q=[(x+R.uniform(-12,12),y+R.uniform(-12,12)),(x+cell-8+R.uniform(-12,12),y+R.uniform(-12,12)),(x+cell-8+R.uniform(-12,12),y+cell-8+R.uniform(-12,12)),(x+R.uniform(-12,12),y+cell-8+R.uniform(-12,12))]
            a(f'<path d="{wob(R,q,0)}Z" fill="{R.choice(G)}" stroke="{INK}" stroke-width="1.6"/>'); m=R.randint(6,11); d=''
            v=R.random()<.5
            for i in range(1,m):
                t=i/m; l=lambda p,r:(p[0]+(r[0]-p[0])*t,p[1]+(r[1]-p[1])*t); s,e=(l(q[0],q[1]),l(q[3],q[2])) if v else (l(q[0],q[3]),l(q[1],q[2])); d+=f'M{s[0]:.0f} {s[1]:.0f}L{e[0]:.0f} {e[1]:.0f}'
            a(f'<path d="{d}" stroke="{INK}" stroke-width=".7" opacity=".55" fill="none"/>')
            if R.random()<.16: a(''.join(f'<circle cx="{x+R.uniform(12,cell-20):.0f}" cy="{y+R.uniform(12,cell-20):.0f}" r="{R.uniform(6,11):.0f}" fill="#7d9560" stroke="{INK}" stroke-width="1.3"/>' for _ in range(16)))
    ph=R.random()*6
    if port: sx=[(i*50,455+22*math.sin(i*.5+ph)+R.uniform(-5,5)) for i in range(19)]; cy=360; a(f'<path d="{wob(R,sx,1)}L900 600L0 600Z" fill="#a9bfbd" stroke="{INK}" stroke-width="3"/>'); [a(f'<path d="{wob(R,[(x,y+k*13) for x,y in sx],1)}" fill="none" stroke="{INK}" stroke-width=".8" opacity="{.6-k*.12}"/>') for k in(1,2,3,4)]
    else:
        off=R.choice((-1,1))*R.uniform(95,140); rv=[(i*50,cy+off+45*math.sin(i*.42+ph)+(i-9)*50*math.tan(th*.4)) for i in range(-1,20)]
        if kind!='country' or R.random()<.7: a(f'<path d="{wob(R,rv,1)}" fill="none" stroke="{INK}" stroke-width="21" stroke-linejoin="round"/><path d="{wob(R,rv,0)}" fill="none" stroke="#a9bfbd" stroke-width="16" stroke-linejoin="round"/>')
    # roads, then houses along them
    roads=[]
    for k in range({'village':2,'country':1,'town':3,'port':3,'city':5}.get(kind,2)):
        t=th+k*math.pi/{'village':2,'country':1,'town':3,'port':3,'city':5}.get(kind,2); L=[(cx+math.cos(t)*r+math.sin(t)*18*math.sin(r*.012+k),cy+math.sin(t)*r*(.35 if port else 1)+math.cos(t)*18*math.sin(r*.012+k)) for r in range(-900,901,60)]; roads.append((t,L))
        L2=[p for p in L if not port or p[1]<440]; a(f'<path d="{wob(R,L2,0)}" fill="none" stroke="{INK}" stroke-width="15"/><path d="{wob(R,L2,0)}" fill="none" stroke="#efe4c6" stroke-width="11"/>')
    if kind in('town','city','port'): z=52 if kind!='city' else 78; a(f'<path d="{wob(R,[(cx-z,cy-z*.6),(cx+z,cy-z*.6),(cx+z,cy+z*.6),(cx-z,cy+z*.6)],5)}Z" fill="#efe4c6" stroke="{INK}" stroke-width="2"/>')
    if kind=='city': wl=[(cx+math.cos(i/14*6.283)*330,cy+math.sin(i/14*6.283)*215) for i in range(15)]; a(f'<path d="{wob(R,wl[:-1],6)}Z" fill="none" stroke="{INK}" stroke-width="9"/>'+''.join(f'<rect x="{x-9:.0f}" y="{y-9:.0f}" width="18" height="18" fill="#b9a27c" stroke="{INK}" stroke-width="2"/>' for x,y in wl[:-1]))
    used=[]; RF=['#a65a3c','#b77a4e','#8f6a46','#9a4f38']; c=0
    for _ in range(9000):
        if c>=n: break
        t,L=R.choice(roads); r=abs(R.gauss(0,1))*{'village':120,'country':330,'town':150,'port':190,'city':200}.get(kind,120)*R.choice((-1,1)); sd=R.choice((-1,1)); dp=R.choice((26,26,58,90) if kind in('city','town','port') else (28,28,34)); x=cx+math.cos(t)*r-math.sin(t)*sd*dp; y=cy+math.sin(t)*r*(.35 if port else 1)+math.cos(t)*sd*dp
        if not(25<x<875 and 25<y<(430 if port else 575)) or any(abs(x-u)<24 and abs(y-v)<20 for u,v in used) or (kind in('town','city','port') and abs(x-cx)<z+6 and abs(y-cy)<z*.6+8) or (abs(x-cx)<46 and abs(y-cy+70)<36): continue
        if not port and min(math.hypot(x-p,y-q) for p,q in rv)<30: continue
        used.append((x,y)); c+=1; w,h=R.uniform(15,22),R.uniform(10,14); dg=math.degrees(t)*(.35 if port else 1)+R.choice((0,0,90)); f=R.choice(RF); a(f'<g transform="translate({x:.0f} {y:.0f})rotate({dg:.0f})"><rect x="{-w/2:.0f}" y="{-h/2:.0f}" width="{w:.0f}" height="{h:.0f}" fill="{f}" stroke="{INK}" stroke-width="1.6"/><path d="M{-w/2:.0f} 0H{w/2:.0f}" stroke="{INK}"/></g>')
    if kind!='country': k=1.6 if kind=='city' else 1; X,Y=cx,cy-70*(1 if kind!='city' else 1.3); a(f'<g transform="translate({X:.0f} {Y:.0f})scale({k})" stroke="{INK}" stroke-width="2"><ellipse rx="42" ry="28" fill="#a9b57e"/><rect x="-24" y="-7" width="40" height="14" fill="#8c8f92"/><path d="M-6-15H4V15H-6Z" fill="#8c8f92"/><rect x="14" y="-9" width="14" height="18" fill="#b8babb"/></g>')
    else: a(f'<g transform="translate({cx:.0f} {cy-60:.0f})" fill="#8c6a46" stroke="{INK}" stroke-width="2"><path d="M-30-22H30V22H14V-6H-14V22H-30Z"/></g>')
    if port: [a(f'<path d="M{x:.0f} 440V{e:.0f}" stroke="{INK}" stroke-width="9"/><path d="M{x:.0f} 442V{e-2:.0f}" stroke="#b08a5c" stroke-width="5"/><path d="M{x+14:.0f} {e-52:.0f}q12 20 0 44q-12-24 0-44Z" fill="#8c6a46" stroke="{INK}" stroke-width="2"/>') for x,e in((cx-150,530),(cx+10,548),(cx+170,522))]
    a('<path d="M8 8H892V592H8Z" fill="none" stroke="#3a2718" stroke-width="3"/></svg>'); return ''.join(o)
SY=dict(crown='<path d="M-70 40L-80-40L-40 0L0-60L40 0L80-40L70 40Z"/>',ship='<path d="M-80 20H80L55 55H-55Z M-6 10V-75H6V10Z M12-68Q70-40 60 5H12Z"/>',sun='<circle r="34"/>'+''.join(f'<path transform="rotate({i*30})" d="M-9-44H9L0-82Z"/>' for i in range(12)),horse='<path d="M-60 60V-5Q-40-35 5-28L25-70L42-62L62-28L50-14L38-22L30 10V60H14V18Q-15 26-40 14V60Z"/>',tree='<path d="M-8 70V10H8V70Z"/><circle cy="-22" r="48"/><circle cx="-34" cy="4" r="26"/><circle cx="34" cy="4" r="26"/>',regalia='<path d="M-72-72H-6V-6H-72Z M6-72H72V-6H6Z M-72 6H-6V72H-72Z M6 6H72V72H6Z"/>',wheat=''.join(f'<path transform="rotate({r})" d="M-4 80V-30H4V80Z M0-30Q-18-50 0-80Q18-50 0-30Z M-4-5Q-28-14-26-38Q-4-30-4-5Z M4-5Q28-14 26-38Q4-30 4-5Z"/>' for r in(-26,0,26)),river='<path d="M-85-45Q-42-80 0-45T85-45V-20Q42 10 0-20T-85-20Z M-85 20Q-42-15 0 20T85 20V45Q42 75 0 45T-85 45Z"/>',lamp='<path d="M-50 25H50L30 55H-30Z M-9 20Q-40-20 0-78Q40-20 9 20Z"/>',hand='<circle r="62"/><circle r="40" fill="#efe4c6"/>',book='<path d="M-78-40Q-38-60-4-38V52Q-38 30-78 50Z M78-40Q38-60 4-38V52Q38 30 78 50Z"/>',canoe='<path d="M-85 0Q0 45 85 0Q0 25-85 0Z M-85 32Q0 77 85 32Q0 57-85 32Z M-5 10V-75H5V10Z M10-70L55-5H10Z"/>',key='<path fill-rule="evenodd" d="M-8-10H8V75H-8Z M8 45H36V60H8Z M8 20H28V32H8Z M0-78A35 35 0 1 1-.1-78Z M0-60A17 17 0 1 0 .1-60Z"/>')
def arms(slug,sym,f1,f2,ch):
    k=zlib.crc32(slug.encode())%4; s='M-170-190H170V20Q170 170 0 240Q-170 170-170 20Z'; div=['','<path d="M0-190H170V20Q170 170 0 240Z" fill="{f}"/>','<path d="M-170-190H170V-60H-170Z" fill="{f}"/>','<path d="M-170-190L170 90V20V-190Z" fill="{f}"/>'][k].replace('{f}',f2)
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 600"><rect width="900" height="600" fill="#efe2c4"/><g transform="translate(450 285)"><g opacity=".9" fill="none" stroke="{INK}" stroke-width="2">'+''.join(f'<path d="M{x*190} {-150+i*40}q{x*70} -30 {x*150} {10+i*6}q{-x*50} 40 {-x*150} 20Z" fill="{f1 if i%2 else f2}" fill-opacity=".45"/>' for x in(-1,1) for i in range(7))+f'</g><clipPath id="c{slug}"><path d="{s}"/></clipPath><g clip-path="url(#c{slug})"><path d="{s}" fill="{f1}"/>{div}</g><path d="{s}" fill="none" stroke="{INK}" stroke-width="9"/><path d="{s}" fill="none" stroke="#c4922c" stroke-width="4"/><g transform="translate(0 5)scale(1.45)" fill="{ch}" stroke="{INK}" stroke-width="3" stroke-linejoin="round">{SY[sym]}</g></g></svg>'
