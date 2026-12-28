# explorers' maps: brown ink on paper, drawn only as far as anybody came back from; the rest is bare paper
import json,numpy as np,zlib
from PIL import Image,ImageDraw
from scipy.ndimage import gaussian_filter as G,zoom,binary_dilation
from math import radians as r
F=np.stack([np.asarray(Image.open(f'out/f11/{i}.png').convert('RGB')) for i in range(6)]).astype('f4'); K=np.stack([np.asarray(Image.open(f'out/f11/k{i}.png').convert('RGB'))[...,0] for i in range(6)]); W=640; A=np.abs
def look(F,la,lo,half):
    n=F.shape[1]; s=np.sin(r(half)); la,lo=r(la),r(lo); y,x=np.meshgrid(s-(np.arange(W)+.5)/W*2*s,(np.arange(W)+.5)/W*2*s-s,indexing='ij'); z=np.sqrt(1-x*x-y*y)
    c=np.array([np.cos(la)*np.sin(lo),np.sin(la),np.cos(la)*np.cos(lo)]); e=np.array([np.cos(lo),0,-np.sin(lo)]); u=np.cross(c,e); p=x[...,None]*e+y[...,None]*u+z[...,None]*c; X,Y,Z=p[...,0],p[...,1],p[...,2]
    f=np.where((A(X)>=A(Y))&(A(X)>=A(Z)),np.where(X>0,0,1),np.where(A(Y)>=A(Z),np.where(Y>0,2,3),np.where(Z>0,4,5))); M=np.choose(f,[A(X)]*2+[A(Y)]*2+[A(Z)]*2)
    q=lambda t:np.clip(((np.arctan(t/M)/(np.pi/4)+1)*.5*n),0,n-1).astype(int); return F[f,q(np.choose(f,[-Y,-Y,Z,-Z,-Y,-Y])),q(np.choose(f,[-Z,Z,X,X,X,-X]))]
P=json.load(open('../../book/wild.json',encoding='utf8'))['order']; WD=json.loads(open('../wonders.js',encoding='utf8').read().split('=',1)[1])
HALF={'white-end':17,'smoke-island':7,'halfway-isle':7,'the-quiet-sea':34,'the-long-water':24,'the-hem':34,'the-bottom':24,'the-empty-quarter':12}
BLANK={'smoke-island':.1,'halfway-isle':.0,'the-quiet-sea':.42,'the-long-water':.4,'the-hem':.45,'the-bottom':.55,'white-end':.5}
ink=np.array([72,46,28.]); paper=np.array([239,226,196.])
yy,xx=np.mgrid[:W,:W]/W*2-1.; print(np.unique(K)[:3],K.max())
for name,s,what,la,lo,_ in P:
    R=np.random.default_rng(zlib.crc32(s.encode())); half=HALF.get(s,11); col=look(F,la,lo,half); k=look(K,la,lo,half)//12; sea=G((k<=1).astype(float),1.6)>.5; ice=(k==2)|(k==3)
    lum=col.mean(-1); d=lum-G(lum,9); relief=np.clip(-d/22,0,1)*(~sea)
    noise=sum(zoom(R.standard_normal((m,m)),W/m,order=3)[:W,:W]*a for m,a in((5,.16),(11,.08),(28,.03)))
    ang=R.random()*6.28; ox,oy=.12*np.cos(ang),.12*np.sin(ang); dist=np.hypot(xx-ox,yy-oy)+noise; b=BLANK.get(s,.46); known=np.clip((dist-b)/.17,0,1)
    im=np.ones((W,W,3))*paper*(1+G(R.standard_normal((W,W)),14)[...,None]*.5); wash=np.where(sea[...,None],[186,196,186.],np.where(ice[...,None],[240,234,216.],[222,196,146.])); a=.55*known[...,None]; im=im*(1-a)+wash*a
    hatch=((xx*.5+yy)*W/7%1<.34); im=im*(1-(relief*known*.75*hatch)[...,None])+ink*(relief*known*.75*hatch)[...,None]
    edge=binary_dilation(sea,iterations=1)&~sea; edge=G(edge.astype(float),.6)*1.5*known; edge=edge.clip(0,.95)[...,None]; im=im*(1-edge)+ink*edge
    for q in (5,10,15):  # lines along the shore
        e=binary_dilation(~sea,iterations=q)&sea; e&=~binary_dilation(~sea,iterations=q-1); f=(e*known*(.42-q*.02))[...,None]; im=im*(1-f)+ink*f
    I=Image.fromarray(im.clip(0,255).astype('uint8')); D=ImageDraw.Draw(I); red=(150,42,24)
    for j in range(2 if b>.3 else 1):  # the ways in, and how far they got
        th=ang+2.2+j*2.3+R.random()*.8; stop=max(.08,b-.02-.12*R.random()); pts=[]
        for t in np.linspace(1.08,stop,60): w=th+.16*np.sin(t*7+j)+.05*np.sin(t*17); pts.append(((ox+t*np.cos(w)+1)*W/2,(oy+t*np.sin(w)+1)*W/2))
        for i in range(0,58,2): D.line([pts[i],pts[i+1]],fill=red,width=4)
        x,y=pts[-1]; D.line([x-9,y-9,x+9,y+9],fill=red,width=5); D.line([x-9,y+9,x+9,y-9],fill=red,width=5)
    I.resize((420,420),Image.LANCZOS).save(f'../../book/wildmap/{s}.webp',quality=82,method=6)
ims=[Image.open(f'../../book/wildmap/{p[1]}.webp').resize((250,250)) for p in P]; S=Image.new('RGB',(1500,750))
for i,m in enumerate(ims): S.paste(m,(i%6*250,i//6*250))
