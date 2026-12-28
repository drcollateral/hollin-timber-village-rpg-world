# sepia maps for the powers, the past and the ordinary places, with old roads (dots) and borders (dashes)
import json,glob,os
src=open('wild_maps.py',encoding='utf8').read(); exec(src[:src.index('P=json.load')])
B='../../book/'; os.makedirs(B+'oldmap',exist_ok=True); L=json.load(open(B+'history/lines.json',encoding='utf8')); ink=np.array([72,46,28.]); paper=np.array([239,226,196.])
from PIL import ImageFont
import re
sl=lambda s:re.sub('[^a-z]+','-',s.lower())
WD=json.loads(open('../wonders.js',encoding='utf8').read().split('=',1)[1]); NAMES=[(w[0],w[2],w[3],1) for w in WD]+[(q[0],q[4],q[5],0) for q in json.load(open(B+'plain.json',encoding='utf8')) if q[1]!='country']
def mk(s,la,lo,half,lines=1,px=400):
    n=np.random.default_rng(zlib.crc32(s.encode())); col=look(F,la,lo,half); k=look(K,la,lo,half)//12; sea=G((k<=1).astype(float),1.6)>.5; lum=col.mean(-1); d=lum-G(lum,9); rel=np.clip(-d/22,0,1)*~sea; yy,xx=np.mgrid[:W,:W]
    wash=np.where(sea[...,None],[176,192,186.],np.where(((k==2)|(k==3))[...,None],[240,234,216.],np.where(np.isin(k,(5,6,9,14))[...,None],[196,196,140.],np.where(np.isin(k,(11,12,13))[...,None],[232,208,154.],[218,202,144.])))); wash=np.stack([G(wash[...,i],3) for i in range(3)],-1)
    im=np.ones((W,W,3))*paper*(1+G(n.standard_normal((W,W)),14)[...,None]*.5); im=im*.4+wash*.6; h=((xx*.5+yy)%7<2.4)*rel*.75; im=im*(1-h[...,None])+ink*h[...,None]; e=(G((binary_dilation(sea,iterations=1)&~sea).astype(float),.6)*1.5).clip(0,.95)[...,None]; im=im*(1-e)+ink*e
    for q in(5,10,15): e=(binary_dilation(~sea,iterations=q)&sea&~binary_dilation(~sea,iterations=q-1))[...,None]*(.42-q*.02); im=im*(1-e)+ink*e
    I=Image.fromarray(im.clip(0,255).astype('uint8')); D=ImageDraw.Draw(I); a,b=r(la),r(lo); c=np.array([np.cos(a)*np.sin(b),np.sin(a),np.cos(a)*np.cos(b)]); ee=np.array([np.cos(b),0,-np.sin(b)]); u=np.cross(c,ee); sn=np.sin(r(half))
    def pj(q):
        a,b=r(q[0]),r(q[1]); v=np.array([np.cos(a)*np.sin(b),np.sin(a),np.cos(a)*np.cos(b)]); return ((v@ee/sn+1)*W/2,(1-v@u/sn)*W/2) if v@c>.2 else None
    def dense(P):
        P=np.array(P,float); t=np.linspace(0,len(P)-1,(len(P)-1)*500); lo2=np.rad2deg(np.unwrap(np.deg2rad(P[:,1]))); return [pj((np.interp(x,range(len(P)),P[:,0])+.25*np.sin(x*9),np.interp(x,range(len(P)),lo2)+.25*np.cos(x*7))) for x in t]
    if lines:
        for kind,cl,w in(('borders',(150,42,24),5),('roads',(60,38,22),4)):
            for l in L.get(kind,[]):
                p=dense(l['points']); acc=0
                for i in range(len(p)-1):
                    if p[i] and p[i+1]:
                        g=np.hypot(p[i+1][0]-p[i][0],p[i+1][1]-p[i][1]); acc+=g
                        if acc%(22 if kind=='borders' else 11)<(14 if kind=='borders' else 5): D.line([p[i],p[i+1]],fill=cl,width=w)
    # who lives there, as far as there is room
    f=ImageFont.truetype('C:/Windows/Fonts/Gabriola.ttf',36); used=[(W/2-26,W/2-26,W/2+26,W/2+26)]
    for nm,a1,o1,big in NAMES:
        if big==0 and half>8: continue
        q=pj((a1,o1))
        if not q or not(20<q[0]<W-20 and 20<q[1]<W-20): continue
        me=sl(nm)==s; tw=D.textlength(nm,font=f)
        for dx,dy in((0,24),(0,-24),(tw/2+14,0),(-tw/2-14,0)):
            x,y=q[0]+dx,q[1]+dy; bx=(x-tw/2,y-14,x+tw/2,y+14)
            if bx[0]<48 or bx[2]>W-48 or any(bx[0]<u[2] and bx[2]>u[0] and bx[1]<u[3] and bx[3]>u[1] for u in used): continue
            used.append(bx); 
            if not me: D.ellipse([q[0]-5,q[1]-5,q[0]+5,q[1]+5],fill=(150,42,24) if big else (60,38,22))
            D.text((x,y),nm,font=f,fill=(60,38,22),anchor='mm',stroke_width=3,stroke_fill=(226,212,164)); break
    I.resize((px,px),Image.LANCZOS).save(f'{B}oldmap/{s}.webp',quality=76,method=5)
if __name__=='__main__':
    import re
    sl=lambda s:re.sub('[^a-z]+','-',s.lower())
    for d,h in(('powers',15),('history',22)):
        for f in glob.glob(B+d+'/*.json'):
            j=json.load(open(f,encoding='utf8'))
            if 'f' in j: mk(sl(j['name']),j['lat'],j['lon'],h)
    for q in json.load(open(B+'plain.json',encoding='utf8')): mk(sl(q[0]),q[4],q[5],14 if q[1]=='country' else 7,1,300)
    print(len(glob.glob(B+'oldmap/*')))
