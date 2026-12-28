# bake.py SEED : packs the painted faces and the plate edges into scripts the page can load
import sys,json,base64,io,numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates as mc,gaussian_filter as gf,distance_transform_edt as edt
s=sys.argv[1]
def uri(im,**k): b=io.BytesIO(); im.save(b,'WEBP',method=6,**k); return 'data:image/webp;base64,'+base64.b64encode(b.getvalue()).decode()
F=[Image.open(f'out/f{s}/{i}.png') for i in range(6)]
open('../low.js','w').write('window.LOW='+json.dumps([uri(f.resize((768,768),Image.LANCZOS),quality=82) for f in F]))
open('../high.js','w').write('window.HIGH='+json.dumps([uri(f,quality=86) for f in F]))
K=[Image.open(f'out/f{s}/k{i}.png') for i in range(6)]
open('../kinds.js','w').write('window.KIND='+json.dumps([uri(k.resize((512,512),0),lossless=True) for k in K]))
m=json.load(open(f'out/p{s}.json')); n=m['n']; D=np.fromfile(f'out/p{s}.bin','<f4').reshape(len(m['keys']),6,n,n); own=D[m['keys'].index('own')]; div=D[m['keys'].index('div')]; S=768; Q=np.pi/4; H=10; K=S//n+1
def direction(f,u,v):
    a,b=np.tan(u*Q),np.tan(v*Q); o=np.ones_like(a); d=[(o,-b,-a),(-o,-b,a),(a,o,b),(a,-o,-b),(a,-b,o),(-a,-b,-o)][f]; return np.stack(d)/np.sqrt(a*a+b*b+1)
def idx(p):
    x,y,z=p; ax,ay,az=map(np.abs,p); f=np.where((ax>=ay)&(ax>=az),np.where(x>0,0,1),np.where(ay>=az,np.where(y>0,2,3),np.where(z>0,4,5))); M=np.choose(f,[ax,ax,ay,ay,az,az]); c=lambda t:np.clip(((np.arctan(t/M)/Q+1)*.5*n).astype(int),0,n-1)
    return f,c(np.choose(f,[-y,-y,z,-z,-y,-y])),c(np.choose(f,[-z,z,x,x,x,-x]))
out=[]
for f in range(6):
    g=(np.arange(-H,n+H)+.5)/n*2-1; v,u=np.meshgrid(g,g,indexing='ij'); I=idx(direction(f,u,v)); o=own[I]; d=div[I]
    r=(np.arange(-24,S+24)+.5)/S*n-.5+H; r=np.stack(np.meshgrid(r,r,indexing='ij')); best=np.full(r[0].shape,-1.); who=np.zeros(r[0].shape,int)
    for k in np.unique(o): q=mc(gf((o==k).astype('f4'),1.6),r,order=1); b=q>best; who[b]=k; best=np.maximum(best,q)
    e=np.zeros(who.shape,bool); e[:-1]|=who[:-1]!=who[1:]; e[:,:-1]|=who[:,:-1]!=who[:,1:]; t=np.clip(2.6-edt(~e),0,1)
    w=gf(np.where(d!=0,1.,0),3); a=gf(np.clip(d,-60,60),3)/np.maximum(w,1e-6); a=mc(a,r,order=1); z=slice(24,-24); rgb=np.stack([np.clip(t*(a<-9),0,1),np.clip(t*(a>9),0,1),np.clip(t*(np.abs(a)<=9),0,1)],-1)[z,z]; out.append(uri(Image.fromarray((rgb*255).astype('uint8')),lossless=True))
open('../plates.js','w').write('window.EDGE='+json.dumps(out))
