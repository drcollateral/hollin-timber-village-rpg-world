# paint.py REFINED OUTFOLDER FACE_SIZE : colours the six faces (land cover from warmth and rain, relief light from the north-west)
import sys,json,os,numpy as np
from concurrent.futures import ThreadPoolExecutor
from scipy.ndimage import map_coordinates as mc,gaussian_filter as gf
from PIL import Image
src,out,S=sys.argv[1],sys.argv[2],int(sys.argv[3]); m=json.load(open(src+'.json')); n=m['n']; K=m['keys']
D=np.fromfile(src+'.bin','<f4').reshape(len(K),6,n,n); os.makedirs(out,exist_ok=True); H=12; Q=np.pi/4
def direction(f,u,v):
    a,b=np.tan(u*Q),np.tan(v*Q); o=np.ones_like(a); d=[(o,-b,-a),(-o,-b,a),(a,o,b),(a,-o,-b),(a,-b,o),(-a,-b,-o)][f]; l=np.sqrt(a*a+b*b+1); return np.stack(d)/l
def find(p):
    x,y,z=p; ax,ay,az=map(np.abs,p); f=np.where((ax>=ay)&(ax>=az),np.where(x>0,0,1),np.where(ay>=az,np.where(y>0,2,3),np.where(z>0,4,5)))
    M=np.choose(f,[ax,ax,ay,ay,az,az]); u=np.choose(f,[-z,z,x,x,x,-x])/M; v=np.choose(f,[-y,-y,z,-z,-y,-y])/M; return f,np.arctan(u)/Q,np.arctan(v)/Q
def padded(A,f):
    g=(np.arange(-H,n+H)+.5)/n*2-1; v,u=np.meshgrid(g,g,indexing='ij'); F,U,V=find(direction(f,u,v)); r=(V+1)*.5*n-.5; c=(U+1)*.5*n-.5; P=np.zeros(u.shape,'f4')
    for k in range(6):
        s=F==k
        if s.any(): P[s]=mc(A[k],[r[s],c[s]],order=1,mode='nearest')
    P[H:-H,H:-H]=A[f]; return P
rs=np.random.RandomState(5); vol=[rs.rand(64,64,64).astype('f4')*2-1 for _ in range(2)]
def noise(p,f,o=4,g=.55):
    s=0;a=1;t=0
    for i in range(o): s=s+a*mc(vol[i%2],[(q*f+7.3*i)%64 for q in p],order=1,mode='grid-wrap'); t+=a*a; a*=g; f*=2.03
    return s/np.sqrt(t)*1.6
Tx=[-14,-6,1,8,16,25]; Rx=[.08,.25,.5,1.,1.9]
B=np.array([ # cold to hot; dry to wet
 [(222,226,228)]*5,
 [(160,152,134),(150,146,122),(138,138,110),(128,132,104),(124,130,104)],
 [(158,142,112),(136,128,92),(94,104,70),(62,84,56),(52,76,52)],
 [(188,168,126),(164,152,100),(118,126,72),(72,102,54),(50,84,48)],
 [(214,186,136),(190,164,106),(142,140,78),(88,114,56),(52,92,46)],
 [(224,190,136),(204,170,108),(156,146,76),(82,112,46),(34,80,36)]],'f4')
def biome(T,R):
    t=np.interp(T,Tx,range(6)); r=np.interp(np.log(np.maximum(R,.01)),np.log(Rx),range(5)); return np.stack([mc(B[...,i],[t,r],order=1,mode='nearest') for i in range(3)],-1)
step=lambda a,b,x:(lambda q:q*q*(3-2*q))(np.clip((x-a)/(b-a),0,1))
MK=json.load(open('marks.json')) if os.path.exists('marks.json') else []
def marks(col,p,lit,noise,land):
    for kd,x,y,z,sz in MK:
        dot=p[0]*x+p[1]*y+p[2]*z; rr=np.radians(sz)*2.2; box=dot>np.cos(rr)
        if not box.any(): continue
        ys,xs=np.where(box); q=(slice(ys.min(),ys.max()+1),slice(xs.min(),xs.max()+1)); P=p[(slice(None),)+q]; L=np.clip(.55+.45*lit[q],.5,1.2)[...,None]; C=col[q]; hh=np.hypot(x,z)
        e=(P[0]*z-P[2]*x)/hh/np.radians(sz); n_=(P[1]-y*dot[q])/hh/np.radians(sz); r=np.hypot(e,n_); a=np.arctan2(n_,e); f=130/sz**.5
        n1=noise(P,f*.45,4); n2=noise(P,f*2,3); st=lambda u,v,t:step(u,v,t); c=lambda *v:np.array(v,'f4'); mx=lambda C,v,k:C*(1-k[...,None])+v*k[...,None]
        rag=r+.22*n1; ed=st(1.05,.86,rag)
        if kd=='salt': C=mx(C,mx(np.broadcast_to(c(242,241,236),C.shape),c(168,203,228),st(-.1,.5,n1+.35*n_))*(1+.035*n2[...,None]),ed)
        elif kd=='rings': b=np.cos((r+.05*n1)*2*np.pi*3.4); C=mx(C,mx(np.broadcast_to(c(226,196,146),C.shape),c(96,100,116),st(-.1,.7,b))*L,st(1.12,.95,r+.06*n1)*.92)
        elif kd=='acid': C=mx(C,mx(np.broadcast_to(c(222,196,64),C.shape),c(120,186,96),st(.0,.4,n2)),ed)
        elif kd=='pink': C=mx(mx(C,c(238,226,214),st(1.35,1.1,rag)),c(232,136,160)+10*n1[...,None],ed)
        elif kd=='delta': up=np.clip((n_+1)/2,0,1); fan=st(1.1,.8,np.hypot(e/(.35+.95*(1-up)),n_)+.18*n1); ch=np.abs(np.sin(e/(.25+.9*(1-up))*7+2.2*n1)); C=mx(C,c(62,116,58)*(1+.12*n2[...,None]),fan*.9); C=mx(C,c(36,86,108),fan*st(.30,.05,ch))
        elif kd=='lamp': C=mx(C,c(120,60,34),ed*.7); C=mx(C,c(255,150,40),st(.75,.25,r)); C=mx(C,c(255,236,150),st(.35,.0,r))
        elif kd=='hole': C=mx(C,c(92,190,186),st(2.1,1.2,rag)*.8); C=mx(C,c(205,214,170),st(1.12,1.02,r)*st(.8,.9,r)); C=mx(C,c(8,28,66),st(.95,.8,r))
        elif kd=='pools': C=mx(C,c(246,240,226),ed); C=mx(C,c(70,176,196),ed*st(.25,.5,np.sin(e*16+2*n1)*np.sin(n_*16+3*n2)))
        elif kd in('dots','spots'):
            k=11 if kd=='dots' else 6; g=np.cos(e*k+.8*n1)*np.cos(n_*k+.8*n2); 
            if kd=='dots': C=mx(C,c(214,152,96),ed*st(.35,.65,np.abs(g)))
            else: C=mx(C,c(226,218,190),ed); i=np.sin(np.round(e*k/np.pi)*12.9+np.round(n_*k/np.pi)*78.2); v=np.where((i>.3)[...,None],c(222,190,70),np.where((i<-.3)[...,None],c(74,142,104),c(80,128,166))); C=C*(1-(ed*st(.3,.5,np.abs(g)))[...,None])+v*(ed*st(.3,.5,np.abs(g)))[...,None]
        elif kd=='stripe': t=((n_*.8+e*.5+.55*n1)*3.2)%1*5; B_=np.array([(176,70,52),(232,204,160),(150,84,60),(104,142,140),(222,160,84),(176,70,52)],'f4'); C=mx(C,np.stack([np.interp(t,range(6),B_[:,i]) for i in range(3)],-1)*L,ed*.95)
        elif kd=='atoll': C=mx(C,c(96,196,190),st(1.35,1.0,rag)); C=mx(C,c(236,226,190),st(1.08,1.0,r+.06*n1)*st(.7,.78,r+.06*n1)); C=mx(C,c(58,124,58),st(1.02,.96,r+.06*n1)*st(.8,.86,r+.06*n1)*st(-.5,-.1,n1)); C=mx(C,c(86,206,200),st(.74,.66,r))
        elif kd=='lava': C=mx(C,c(38,34,36)*L*(1+.2*n2[...,None]),ed); C=mx(C,c(255,96,30),ed*st(.10,.02,np.abs(n1))*st(1,.2,r))
        elif kd=='crater': C=mx(C,c(160,146,124)*L*(1-.35*(e*.7-n_*.7)[...,None]/np.maximum(r,.2)[...,None]),st(1.25,1.0,r)*st(.6,.75,r)); C=mx(C,c(18,58,112),st(.78,.68,r))
        elif kd=='canyon': u=n_+.32*np.sin(e*3.1)+.28*n1; w_=.10+.05*n2; body=st(1.25,.9,np.abs(e)); s_=np.abs(noise(P,f*.8,3)); side=st(.16,.03,s_)*st(.75,.3,np.abs(u)); C=mx(C,c(196,122,82)*L,body*st(.55,.2,np.abs(u))*.8); C=mx(C,c(112,56,42),body*np.maximum(side,st(.17,.08,np.abs(u)))); C=mx(C,c(48,110,128),body*st(.045,.02,np.abs(u)))
        k=1 if kd in('hole','atoll','lava') else land[q][...,None]; col[q]=col[q]*(1-k)+C*k
    return col
def face(f):
    P=[padded(D[i],f) for i in range(len(K))]; Hs=int(H*S/n)-2
    g=(np.arange(-Hs,S+Hs)+.5)/S*2-1; v,u=np.meshgrid(g,g,indexing='ij'); p=direction(f,u,v); r=(v+1)*.5*n-.5+H; c=(u+1)*.5*n-.5+H
    z=mc(P[0],[r,c],order=3,mode='nearest'); lake=mc(P[1],[r,c],order=1); T=mc(P[3],[r,c],order=1); R=mc(P[4],[r,c],order=1)
    la=mc(np.log10(np.maximum(P[2],1)),[r,c],order=1); land=step(-.012,.006,z+.006*noise(p,300,2)); up=np.maximum(z,0)
    rough=np.minimum(1,gf(np.abs(z-gf(z,4*S/n)),3*S/n)*4); zz=z+rough*.16*noise(p,170,4)*(z>0)
    zz=np.where(z>0,zz,z*.6)
    def shade(h):
        k=1/(np.pi/2/S); hu,hv=np.gradient(h,axis=1)*k,np.gradient(h,axis=0)*k; pu=np.gradient(p,axis=2)*k; pv=np.gradient(p,axis=1)*k
        E,Fm,G=(pu*pu).sum(0),(pu*pv).sum(0),(pv*pv).sum(0); d=E*G-Fm*Fm; gr=((G*hu-Fm*hv)*pu+(E*hv-Fm*hu)*pv)/d
        hx=np.sqrt(p[0]**2+p[2]**2)+1e-6; ea=np.stack([p[2]/hx,0*hx,-p[0]/hx]); no=np.stack([-p[1]*p[0]/hx,hx,-p[1]*p[2]/hx]); return (gr*ea).sum(0)/6371,(gr*no).sum(0)/6371
    e1,n1=shade(zz); e2,n2=shade(gf(z,3.5*S/n)); X=13; gx,gy=(e1*.75+e2*.9)*X,(n1*.75+n2*.9)*X; L=(.72+(.5*gx-.5*gy)*-1*-1)
    lit=(.70+.52*gx-.52*gy)/np.sqrt(1+gx*gx+gy*gy)/.70; lit=np.clip(lit,.36,1.5)
    occ=np.clip(1+(z-gf(z,5*S/n))*.22,.78,1.14)
    nz=noise(p,24,5); fine=noise(p,130,3); T2=T+2.2*nz; R2=R*np.exp(.33*nz+.1*fine); col=biome(T2,R2)
    # kinds of country, laid over the plain warmth-and-rain colours
    mix=lambda c,a,k:c*(1-k[...,None])+np.asarray(a,'f4')*k[...,None]; flat=1-step(.06,.22,np.hypot(gx,gy)); bas=z-gf(z,7*S/n); m1=noise(p,9,4); m2=noise(p,14,4)+.0; spk=noise(p,330,2)
    arid=step(.46,.26,R2)*step(9,15,T2); redrock=arid*step(.15,.55,m1); col=mix(col,(182,116,78),redrock*.75); erg=arid*flat*step(-.25,.15,m2)*(1-redrock); col=mix(col,(222,172,102),erg*.85)
    wv=noise(p,20,3); dune=np.sin((p[1]*np.cos(m1)+p[0]*np.sin(m1)*.6+p[2]*.5)*620+2.6*wv); col=col*(1+erg*.11*dune)[...,None]
    salt=step(.45,.28,R2)*step(.0,-.035,bas)*flat*step(.1,.5,noise(p,40,3))*step(2,8,T2); col=mix(col,(232,226,212),salt*.9)
    jung=step(.95,1.5,R2)*step(18.5,22,T2); col=mix(col,(22,68,34),jung*.75); col=col*(1+jung*.16*spk)[...,None]
    sav=step(.2,.38,R2)*step(1.05,.7,R2)*step(17,21,T2); col=mix(col,(172,158,78),sav*.5); col=mix(col,(84,104,46),sav*step(.35,.8,spk)*.55)
    swamp=step(.8,1.3,R2)*step(13,18,T2)*flat*step(.09,.03,z)*step(-.1,.35,noise(p,30,3)); col=mix(col,(58,88,66),swamp*.8); col=mix(col,(34,74,84),swamp*step(.3,.7,spk)*.6)
    tund=step(.5,-3,T2)*step(.2,.5,R2); col=mix(col,(40,84,100),tund*flat*step(.75,1.05,spk)*.8); taiga=step(-1.5,1.5,T2)*step(8.5,5.5,T2)*step(.45,.75,R2); col=mix(col,(38,66,52),taiga*.6); col=col*(1+taiga*.1*spk)[...,None]
    green=np.clip(gf(np.clip(la-4.9,0,1.2),1.6*S/n)*1.6,0,1)*step(.5,.2,R2)*step(8,14,T2); col=mix(col,(70,116,54),green*.85) # green strips where a river crosses dry land
    rock=np.array((128,112,96),'f4')+16*fine[...,None]; hard=step(1.5,3.6,z+.35*nz)*.8; hard=np.maximum(hard,step(.55,1.3,np.hypot(gx,gy))*.45*step(.5,1.6,z)); col=col*(1-hard[...,None])+rock*hard[...,None]
    snow=step(-3.5,-8.5,T+1.6*fine+1.3*nz+3.5*np.minimum(np.hypot(gx,gy),1)-1.5)
    col=col*(1+.05*fine[...,None]); wide=np.clip((la-4.15)/2.2,0,1)*step(.05,.2,R2)*(1-snow); riv=np.array((44,86,104),'f4'); col=col*(1-.8*wide[...,None])+riv*.8*wide[...,None]
    col=col*(lit*occ)[...,None]; s=np.array((244,248,252),'f4')*np.clip(.60+.42*lit,.62,1.06)[...,None]; col=col*(1-snow[...,None])+s*snow[...,None]
    dz=np.array([-7,-5,-3.5,-2,-.5,-.14,-.03,0]); W=np.array([(9,26,54),(13,38,74),(19,54,94),(23,66,106),(32,86,122),(40,102,134),(54,122,146),(84,150,160)],'f4')
    sea=np.stack([np.interp(z,dz,W[:,i]) for i in range(3)],-1)*np.clip(.55+.45*lit,.75,1.22)[...,None]
    ice=step(-9,-13,T+2.5*nz); sea=sea*(1-ice[...,None])+np.array((226,236,242),'f4')*ice[...,None]
    lk=step(.004,.02,lake)[...,None]*(1-snow[...,None]*.8); col=col*(1-lk)+np.array((36,84,108),'f4')*lk
    snowy=snow>.5; dry=R2/(.35+.03*np.maximum(T2,0)); K_=np.select([(land<.5)&(ice>.5),(land<.5)&(z<-.2),land<.5,lk[...,0]>.5,snowy,z>2.6,salt>.4,swamp>.4,T2<-1,(T2<7)&(R2>.45),T2<7,erg>.4,arid>.5,jung>.5,(T2>18)&(R2>.38),(T2>18),R2>.62,R2>.25],[2,0,1,16,3,15,13,14,4,5,8,11,12,9,10,17,6,7],17)
    q=max(1,S//512); h0=slice(Hs+q//2,S+Hs,q); ft=np.clip(np.maximum(z,-z*.6)*28,0,255); Image.fromarray(np.stack([K_[h0,h0]*12,ft[h0,h0],0*ft[h0,h0]],-1).astype('uint8')).save(f'{out}/k{f}.png')
    col=sea*(1-land[...,None])+col*land[...,None]; col=marks(col,p,lit,noise,land); h=slice(Hs,-Hs); im=Image.fromarray(np.clip(col[h,h],0,255).astype('uint8')); im.save(f'{out}/{f}.png',compress_level=1); return f
with ThreadPoolExecutor(6) as e: print(list(e.map(face,range(6))))
