# pack.py : checks every finished entry and packs the book's data into book/site
import json,re,base64,pathlib,xml.dom.minidom as X
B=pathlib.Path(__file__).parent; P=json.loads((B/'plan.json').read_text()); by={w[0]:w for w in json.loads((B/'../globe/wonders.js').read_text(encoding='utf8').split('=',1)[1])}
LAND={'Averne':(44,68),'Ostrey':(38,152),'Karrem':(7,93),'Morvane':(-13,43),'Tarrow':(33,-32),'Hesk':(2,-68),'Sellin':(-11,-169),'Quill':(-34,154)}
WHERE={'Red Falls':'White End','Whale Door':'White End',"The Sea's Well":'The Quiet Sea','Hoop':'The Quiet Sea','Cupwater':'The Quiet Sea','Blackglass':'The Quiet Sea','Breathhold':'The Quiet Sea','Umbrel':'The Saffron Sea','Hotsand':'Sellin','Whitestairs':'Karrem','Netting':'Tarrow','Stormlight':'Tarrow'}
from math import radians as r,sin,cos,acos
def land(n,la,lo): return WHERE.get(n) or min(LAND,key=lambda k:acos(max(-1,min(1,sin(r(la))*sin(r(LAND[k][0]))+cos(r(la))*cos(r(LAND[k][0]))*cos(r(lo-LAND[k][1]))))))
BAD=re.compile(r"whisper|ancient|tapestry|testament|echo(es)?\b|it is said|some say|legend has it|—|–|\bnot just\b",re.I); out=[];art={};mp={}
for n,s in P['order']:
    e,a=B/f'entries/{s}.json',B/f'art/{s}.svg'
    if not e.exists(): continue
    d=json.loads(e.read_text(encoding='utf8')); miss=[k for k in P['fields'] if not isinstance(d.get(k),str) or len(d[k])<15]; bad={m.group(0) for v in d.values() for m in BAD.finditer(v)}; long=[k for k,v in d.items() if len(v.split())>(110 if k=='tale' else 55)]
    if miss or bad: print(n,'missing',miss,'words',bad,'long',long)
    w=by[n]; out.append(dict(name=n,slug=s,what=w[6].split(' · ')[0],like=w[6].split('like ',1)[1],land=land(n,w[2],w[3]),place=w[5],f=[d.get(k,'') for k in P['fields']]))
    if a.exists():
        t=a.read_text(encoding='utf8'); X.parseString(t.encode()); assert not re.search(r'<(script|image|filter|foreignObject|text)\b',t),n
        if ' width=' not in t[:t.index('>')]: t=t.replace('<svg','<svg width="1200" height="800"',1)
        art[s]=re.sub(r'>\s+<','><',re.sub(r'<!--.*?-->','',t,flags=re.S))
    else: print(n,'no picture')
    mp[s]=base64.b64encode((B/f'map/{s}.webp').read_bytes()).decode()
L=['Ostrey','Karrem','Averne','Morvane','Tarrow','Hesk','Sellin','Quill','The Saffron Sea','The Quiet Sea','White End']; out.sort(key=lambda q:L.index(q['land']))
WP=json.loads((B/'wild.json').read_text(encoding='utf8'))
for n,s,what,la,lo,text in WP['order']:
    e,a=B/f'wild/{s}.json',B/f'wildart/{s}.svg'
    if not e.exists(): continue
    d=json.loads(e.read_text(encoding='utf8')); miss=[k for k in WP['fields'] if not isinstance(d.get(k),str)]; bad={m.group(0) for v in d.values() for m in BAD.finditer(v)}; long=[(k,len(v.split())) for k,v in d.items() if len(v.split())>(130 if k=='account' else 58)]
    if miss or bad: print(n,'missing',miss,'words',bad,'long',long)
    out.append(dict(name=n,slug=s,what=what,land='The empty places',place=text,wild=1,part='wild',f=[d.get(k,'') for k in WP['fields']]))
    if a.exists():
        t=a.read_text(encoding='utf8'); X.parseString(t.encode()); assert not re.search(r'<(script|image|filter|foreignObject|text)\b',t),n
        if ' width=' not in t[:t.index('>')]: t=t.replace('<svg','<svg width="1200" height="800"',1)
        art[s]=re.sub(r'>\s+<','><',re.sub(r'<!--.*?-->','',t,flags=re.S))
    else: print(n,'no picture')
    mp[s]=base64.b64encode((B/f'wildmap/{s}.webp').read_bytes()).decode()
import plans; SL=lambda s:re.sub('[^a-z]+','-',s.lower())
SYM=[('Averne','crown','#8f2a22','#e8d3a0','#e0b040'),('Seven','ship','#20506e','#20506e','#efe4c6'),('Karavel','sun','#5c2a4a','#c4922c','#efe4c6'),('Sarrac','horse','#d2a13a','#3a2718','#efe4c6'),('Orchard','tree','#efe4c6','#a9b57e','#8f2a22'),('Anhu','regalia','#2c2018','#8f2a22','#e0b040'),('Tarrow','wheat','#2f5a3a','#e8d3a0','#e0b040'),('Hesk','river','#2f5a3a','#20506e','#efe4c6'),('Lamp','lamp','#efe4c6','#e0b040','#8f2a22'),('Still','hand','#8c8f92','#8c8f92','#3a2718'),('Reckoning','book','#20506e','#efe4c6','#c4922c')]
im=lambda s:base64.b64encode((B/f'oldmap/{s}.webp').read_bytes()).decode() if (B/f'oldmap/{s}.webp').exists() else print('no map',s) or ''
for part,d,land,n in(('power','powers','The powers',14),('past','history','The past',9)):
    ORD=['averne','seven','karavel','sarrac','orchard','anhu','tarrow','hesk'] if part=='power' else ['sill','drowning','scattering','long-road','sisters','orrance','decade','pilgrim','canoe','anhu','rowers','resettle']
    J=[json.loads(x.read_text(encoding='utf8')) for x in (B/d).glob('*.json') if x.name!='lines.json']; J.sort(key=lambda j:next((i for i,o in enumerate(ORD) if o in SL(j['name'])),50+(('church' in j['name'].lower())+2*('Reckoning' in j['name']))))
    for i,j in enumerate(J):
        s=SL(j['name']); tx=json.dumps(j,ensure_ascii=False); bad={m.group(0) for m in BAD.finditer(tx)}
        if len(j['f'])!=n or bad: print(j['name'],len(j['f']),bad)
        out.append(dict(name=j['name'],slug=s,what=j['what'],land=land,place=j['text'],part=part,lat=j['lat'],lon=j['lon'],seat=j.get('seat',''),sub=('Seat: '+j['seat']) if j.get('seat') else 'It centred on '+j['land'],f=j['f'])); mp[s]=im(s)
        if part=='power': y=next((y for y in SYM if y[0] in j['name']),('','canoe' if abs(j['lon'])>100 or j['lon']<-75 else 'key','#20506e','#efe4c6','#c4922c')); art[s]=plans.arms(s,*y[1:])
        elif (B/f'pastart/{s}.svg').exists(): art[s]=re.sub(r'>\s+<','><',(B/f'pastart/{s}.svg').read_text(encoding='utf8'))
        else: print('no picture',s)
KN=dict(city='Cities',country='Countrysides',town='Market towns',port='Ports',village='Villages')
for name,k,kind,near,la,lo in sorted(json.loads((B/'plain.json').read_text(encoding='utf8')),key=lambda q:(list(KN).index(q[1]),q[0])):
    s=SL(name); x=B/f'plain/{s}.json'
    if not x.exists(): print('not written',name); continue
    j=json.loads(x.read_text(encoding='utf8')); bad={m.group(0) for m in BAD.finditer(json.dumps(j,ensure_ascii=False))}
    if len(j['f'])!=10 or bad: print(name,len(j['f']),bad)
    out.append(dict(name=name,slug=s,what=(j['what'][:1].upper()+j['what'][1:]).rstrip('.'),land=KN[k],place=j['text'],part='plain',kind=k,lat=la,lon=lo,sub='Not far from '+near.replace('The ','the ') if k!='country' else 'Good land, thickly settled',f=j['f'])); art[s]=plans.plan(s,k); mp[s]=im(s)
L+=['The powers','The past','The empty places']+list(KN.values())
PO=['power','past','','plain','wild']; out.sort(key=lambda q:PO.index(q.get('part','')))
BM=json.loads((B.parent/'board/maps.json').read_text(encoding='utf8'))
for q in out:  # each people's own map, small, on paper
    m=BM.get(q['slug'])
    if m and not q.get('wild'):
        from PIL import Image; import io
        I=Image.open(B.parent/f"board/site/m/{q['slug']}.webp").convert('RGBA').resize((560,560),Image.LANCZOS); o=io.BytesIO(); I.save(o,'WEBP',quality=74,method=5); mp[q['slug']]=base64.b64encode(o.getvalue()).decode(); q['map']=[m['title'],m['maker'],m['marvel'],m['wrong']]
h=(B/'site/index.html').read_text(encoding='utf8'); HE=json.loads(re.search(r'const HEADS=(\[.*?\]);',h,re.S).group(1)); WH=json.loads(re.search(r'const WHEADS=(\[.*?\]);',h,re.S).group(1))
HX={'power':'PWHEADS','past':'PAHEADS','plain':'PLHEADS','wild':'WHEADS','':'HEADS'}
HX={k:json.loads(re.search(r'const '+v+r'=(\[.*?\]);',h,re.S).group(1)) for k,v in HX.items()}
def md(part):
    x=[]; land=''
    for q in out:
        if q.get('part','')!=part: continue
        if q['land']!=land: land=q['land']; x.append(f'\n# {land}\n')
        x.append(f"\n## {q['name']}\n{q['what']}. {q['place']}\n"); 
        if q.get('map'): x.append(f"**Their own map, \"{q['map'][0]}\".** "+' '.join(q['map'][1:])+'\n')
        x+= [f'**{a}.** {b}\n' for a,b in zip(HX[part],q['f'])]
    return '\n'.join(x)
for u in (B/'art_user').glob('*.png'):  # pictures the user brought: they take the place of the drawn ones
    from PIL import Image; import io
    I=Image.open(u).convert('RGB').copy(); k9=1200/max(I.size); w9,h9=round(I.width*k9),round(I.height*k9); I=I.resize((w9,h9),Image.LANCZOS); o=io.BytesIO(); I.save(o,'WEBP',quality=84,method=6); art[u.stem]='<svg xmlns="http://www.w3.org/2000/svg" width="'+str(w9)+'" height="'+str(h9)+'" viewBox="0 0 '+str(w9)+' '+str(h9)+'"><image width="'+str(w9)+'" height="'+str(h9)+'" href="data:image/webp;base64,'+base64.b64encode(o.getvalue()).decode()+'"/></svg>'; print('user picture',u.stem,len(art[u.stem]))
S=B/'site'; intro="# The Traveller's Encyclopedia\n\nAn invented world, about as advanced as our 1400 to 1700. No guns, engines or working magic. Five parts: the powers, the past, 65 peoples, ordinary places, and the empty places where nobody lives, told only through explorers who contradict each other: treat those claims as what somebody said, not as fact.\n"
S.joinpath('encyclopedia.md').write_text(intro+''.join(f'\n# PART {i+1}: {n}\n'+md(k) for i,(k,n) in enumerate(zip(PO,('THE POWERS','THE PAST','THE PEOPLES','ORDINARY PLACES','THE EMPTY PLACES')))),encoding='utf8')
print('export words',len(S.joinpath('encyclopedia.md').read_text(encoding='utf8').split()))
S.joinpath('places.json').write_text('[\n'+',\n'.join(json.dumps(q,ensure_ascii=False) for q in out)+'\n]',encoding='utf8'); S.joinpath('art.json').write_text(json.dumps(art,ensure_ascii=False),encoding='utf8'); S.joinpath('maps.json').write_text(json.dumps(mp)); print(len(out),'places',len(art),'pictures',{l:sum(q['land']==l for q in out) for l in L})
