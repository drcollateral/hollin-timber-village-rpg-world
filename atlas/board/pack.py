# packs the board: list of what hangs on it, one sheet of small pictures, and the explorers' charts cut to paper
import json,re,sys,os,numpy as np,zlib
from PIL import Image
sys.argv=['x']; H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H)
import draw2 as draw
from draw2 import W,sl,M,outline,G
WP=json.load(open(H+'/../book/wild.json',encoding='utf8'))['order']; out=[]; names=[w[0] for w in W]
for w in W:
    s=sl[w[0]]; m=M[s]; e=json.load(open(f'{H}/../book/entries/{s}.json',encoding='utf8')); t=e['neighbours']
    know=[sl[n] for n in names if n!=w[0] and re.search(r'\b'+re.escape(n.replace('The ',''))+r'\b(?! Church)',t)]
    out.append(dict(slug=s,name=w[0],what=w[6].split(' · ')[0],lat=round(w[2],2),lon=round(w[3],2),title=m['title'],maker=m['maker'],wrong=m['marvel']+' '+m['wrong'],reach=m['reach'],know=know))
for n,s,what,la,lo,text in WP:
    p=f'{H}/../book/wildmap/{s}.webp'; I=Image.open(p).convert('RGB').resize((640,640),Image.LANCZOS); a=outline('parchment',np.random.default_rng(zlib.crc32(s.encode())),640); im=np.asarray(I).astype(float)*(.7+.3*np.clip(G(a,6)*1.7-.5,0,1))[...,None]
    O=Image.fromarray(np.dstack([im.clip(0,255),a*255]).astype('uint8'),'RGBA'); O.save(f'{H}/site/m/{s}.webp',quality=80); O.resize((256,256),Image.LANCZOS).save(f'{H}/lo/{s}.png')
    out.append(dict(slug=s,name=n,what=what,lat=la,lon=lo,title=n,maker='From the explorers\' own charts.',wrong=text+' Bare paper is where they stopped.',reach=0,know=[],wild=1))
A=Image.new('RGBA',(2560,2304))
for i,q in enumerate(out): A.paste(Image.open(f"{H}/lo/{q['slug']}.png"),(i%10*256,i//10*256))
A.save(H+'/site/small.webp',quality=78,method=5); open(H+'/site/maps.json','w',encoding='utf8').write('[\n'+',\n'.join(json.dumps(q,ensure_ascii=False) for q in out)+'\n]')
print(len(out),'on the board',sum(len(q['know']) for q in out),'threads')

# afterwards maps.json gets 'b' (group) and site/g/0..11.json hold the full maps, 7 neighbours each: see NOTES.md
