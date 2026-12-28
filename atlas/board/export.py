# the board for ChatGPT or Gemini: one picture, and a PDF with a page for every map
import json,re,subprocess,html,os,math
from PIL import Image,ImageDraw,ImageFont
H=os.path.dirname(os.path.abspath(__file__)).replace('\\','/'); t=open(H+'/site/index.html',encoding='utf8').read()
f=t[t.index('function place(){'):t.index('function cork(){')]; hd=re.search(r'let seed=7;.*?by=la=>[^\n]*',t,re.S).group(0)
Q=json.load(open(H+'/site/maps.json',encoding='utf8')); notes=[dict(slug='clev',name='Clev, last seen',lat=-27.5,lon=-153.2,know=[],note=1,reach=0),dict(slug='hollin',name='Hollin',lat=47.4,lon=61,know=[],note=1,reach=0)]
PL=json.load(open(H+'/site/plain.json',encoding='utf8')); LN=json.load(open(H+'/site/lines.json',encoding='utf8')); notes+=[dict(q,know=[],note=1,reach=0,plain=0 if q.get('power') else 1) for q in PL]
open(H+'/x.js','w',encoding='utf8').write('const clamp=(v,a,b)=>Math.min(b,Math.max(a,v));'+hd+'\nlet L='+json.dumps(Q+notes)+';\n'+f+'\nplace();console.log(JSON.stringify(L))')
L=json.loads(subprocess.run(['node',H+'/x.js'],capture_output=True,text=True,encoding='utf8',check=True).stdout); os.remove(H+'/x.js')
P=72; BW,BH=110,55; W0,H0=BW*P,BH*P; B=Image.effect_noise((W0//3,H0//3),60).resize((W0,H0)).convert('L'); B=Image.merge('RGB',[B.point(lambda v,c=c:int(c*(.86+v/128*.14))) for c in(186,136,84)]); g=ImageDraw.Draw(B)
X=lambda x:(x+BW/2)*P; Y=lambda y:(BH/2-y)*P; ft=lambda s:ImageFont.truetype('C:/Windows/Fonts/courbd.ttf',s)
for la in range(-60,61,30): g.line([0,Y(la/180*BH),W0,Y(la/180*BH)],fill=(236,214,172),width=3 if la else 7); g.text((12,Y(la/180*BH)-44),f'{abs(la)} {"north" if la>0 else "south"}' if la else 'Equator',font=ft(36),fill=(255,244,214))
for lo in range(-90,241,30): x=X((lo-65)/360*BW); g.line([x,0,x,H0],fill=(236,214,172),width=3); v=lo if lo<=180 else lo-360; g.text((x+8,H0-48),f'{abs(v)} {"east" if v>=0 else "west"}',font=ft(32),fill=(255,244,214))
by={q['slug']:q for q in L}
for q in sorted(L,key=lambda q:q['z']):
    if not q.get('note'):
        s=int(q['S']*P); m=Image.open(f"{H}/site/m/{q['slug']}.webp").convert('RGBA').resize((s,s),Image.LANCZOS).rotate(math.degrees(q['rot']),expand=True,resample=Image.BICUBIC); a=(int(X(q['x'])-m.width/2),int(Y(q['y'])-m.height/2)); B.paste((60,34,16),(a[0]+9,a[1]+12),m.split()[3].point(lambda v:v*.45)); B.paste(m,a,m)
LX=lambda b:X(((b-65+540)%360-180)/360*BW)
for kd,cl,wd in(('roads',(255,246,223),10),('borders',(36,86,166),9)):
    for l in LN[kd]:
        pp=[(LX(b),Y(a/180*BH)) for a,b in l['points']]
        for u,v in zip(pp,pp[1:]):
            if abs(u[0]-v[0])<W0/2: g.line([u,v],fill=cl,width=wd)
        m=pp[len(pp)//2]; f0=ft(40); w=g.textlength(l['name'],font=f0)/2+14; g.rectangle([m[0]-w,m[1]-74,m[0]+w,m[1]-20],fill=(74,44,26) if kd=='roads' else (223,233,247)); g.text((m[0],m[1]-47),l['name'],font=f0,fill=(255,246,223) if kd=='roads' else (23,49,95),anchor='mm')
done=set()
for q in L:
    for s in q['know']:
        o=by[s]; k=tuple(sorted((q['slug'],s)))
        if k in done: continue
        done.add(k); a,b=(X(q['px']),Y(q['py'])),(X(o['px']),Y(o['py'])); sag=.05*math.dist(a,b); g.line([(a[0]+(b[0]-a[0])*i/40,a[1]+(b[1]-a[1])*i/40+4*sag*(i/40)*(1-i/40)/2) for i in range(41)],fill=(190,30,24),width=6)
for q in L:
    f1=ft(24 if q.get('plain') else 34); w=g.textlength(q['name'],font=f1)/2+12; x,y=X(q['x']),Y(q['y'])+(36 if q.get('plain') or q.get('power') else 0 if q.get('note') else q['S']*P*(.47 if q['o'][1]>-.2 else -.47)); g.rectangle([x-w,y-24,x+w,y+24],fill=(232,240,220) if q.get('plain') else (185,207,230) if q.get('power') else (255,226,122) if q.get('note') else (233,217,180) if q.get('wild') else (255,250,240),outline=(40,24,14),width=2); g.text((x,y),q['name'],font=f1,fill=(40,24,14),anchor='mm'); a,b=X(q['px']),Y(q['py']); g.ellipse([a-12,b-12,a+12,b+12],fill=(200,36,36),outline=(90,10,10),width=2)
B.save(H+'/../The Board.jpg',quality=84); B.resize((3300,1650),Image.LANCZOS).save(H+'/x.jpg',quality=84)
os.makedirs(H+'/xp',exist_ok=True); e=html.escape; pos=lambda q:f"{abs(q['lat']):.1f} {'north' if q['lat']>=0 else 'south'}, {abs(q['lon']):.1f} {'east' if q['lon']>=0 else 'west'}"; pages=''
for q in Q:
    I=Image.open(f"{H}/site/m/{q['slug']}.webp").convert('RGBA'); c=Image.new('RGBA',I.size,'white'); c.alpha_composite(I); c.convert('RGB').resize((1000,1000),Image.LANCZOS).save(f"{H}/xp/{q['slug']}.jpg",quality=80)
    pages+=f"<section><h2>{e(q['name'])}</h2><p>{e(q['what'])}. Pinned at {pos(q)}."+(f" They know the country for about {q['reach']} miles around." if q['reach'] else ' Nobody lives here.')+f"</p><img src='xp/{q['slug']}.jpg'><p><b>{e(q['title'])}.</b> {e(q['maker'])} {e(q['wrong'])}</p>"+(f"<p>They speak of: {e(', '.join(by[s]['name'] for s in q['know']))}.</p>" if q['know'] else '')+'</section>'
rows2=''.join(f"<tr><td>{e(q['name'])}<td>{e(q['maker'])}<td>{pos(q)}" for q in sorted(PL,key=lambda q:q['name']))
rows=''.join(f"<tr><td>{e(q['name'])}<td>{e(q['what'])}<td>{pos(q)}" for q in sorted(Q,key=lambda q:q['name']))
open(H+'/x.html','w',encoding='utf8').write(f"""<!DOCTYPE html><meta charset=utf-8><title>The world as they know it</title><style>@page{{size:A4;margin:14mm}}@page w{{size:A3 landscape;margin:10mm}}body{{font:12pt Georgia,serif;color:#2b1a10}}section{{break-after:page}}.w{{page:w}}.w img{{width:100%}}section>img{{width:100%}}h2{{margin:0;font-size:22pt}}p{{margin:6pt 0}}td{{padding:1pt 12pt 1pt 0;font-size:9.5pt}}</style>
<section class=w><h2>The world as they know it</h2><p>A flat map of an invented world, made of the maps its peoples drew themselves. Each red pin marks a people's true position. Up is north, and one step is the same number of degrees everywhere. The grid is 30 degrees. The planet is as big as Earth. Pale charts are explorers' maps of places where nobody lives, blank where they turned back. Each map has its own idea of which way is up: the red or yellow point of its star shows north.</p><img src=x.jpg></section>{pages}<h2>Every place and its position</h2><table>{rows}</table><h2>Ordinary places and seats of power</h2><table>{rows2}</table>""")
