# every people's own map: the true land, bent the way they have it wrong, on the stuff they would use
import json,zlib,sys,numpy as np,os
from math import radians as r,pi
from PIL import Image,ImageDraw,ImageFont,ImageFilter
from scipy.ndimage import gaussian_filter as G,zoom,map_coordinates,binary_dilation as BD
H=os.path.dirname(os.path.abspath(__file__)); Q=H+'/../globe/sim/out/f11/'
F=np.stack([np.asarray(Image.open(f'{Q}{i}.png').convert('L')) for i in range(6)]).astype('f4'); K=np.stack([np.asarray(Image.open(f'{Q}k{i}.png').convert('RGB'))[...,0]//12 for i in range(6)])
W=json.loads(open(H+'/../globe/wonders.js',encoding='utf8').read().split('=',1)[1]); sl=dict(json.load(open(H+'/../book/plan.json'))['order']); M=json.load(open(H+'/'+os.environ.get('MAPS','maps.json'),encoding='utf8')); A=np.abs
D=dict(N=0,NE=45,E=90,SE=135,S=180,SW=225,W=270,NW=315); hx=lambda s:np.array([int(s[i:i+2],16) for i in(1,3,5)],float)
STUFF=dict(hide='#c79a68',bark='#b98a5c',parchment='#e8d6ab',linen='#ded3bd',silk='#e6dcc0',reed='#d4b565',paper='#ece2c8',slate='#444c55',clay='#b8704c',copper='#b56f42',sealskin='#8f8574',palm='#c9b27a',salt='#ece9e4',wood='#a87747',bone='#e9e0cc',felt='#a9a08c')
FN='C:/Windows/Fonts/'; HAND=dict(neat='Gabriola.ttf',rough='Inkfree.ttf',carved='segoeprb.ttf',stitched='segoeprb.ttf',brush='segoescb.ttf')
def samp(F,la,lo,ax,ay,ang):
    n=F.shape[1]; t=np.clip(np.hypot(ax,ay)/3959,0,3.1); b=np.arctan2(ax,ay)+ang; la,lo=r(la),r(lo); c=np.array([np.cos(la)*np.sin(lo),np.sin(la),np.cos(la)*np.cos(lo)]); e=np.array([np.cos(lo),0,-np.sin(lo)]); u=np.cross(c,e)
    p=np.cos(t)[...,None]*c+np.sin(t)[...,None]*(np.cos(b)[...,None]*u+np.sin(b)[...,None]*e); X,Y,Z=p[...,0],p[...,1],p[...,2]
    f=np.where((A(X)>=A(Y))&(A(X)>=A(Z)),np.where(X>0,0,1),np.where(A(Y)>=A(Z),np.where(Y>0,2,3),np.where(Z>0,4,5))); m=np.choose(f,[A(X)]*2+[A(Y)]*2+[A(Z)]*2)
    q=lambda t:np.clip(((np.arctan(t/m)/(pi/4)+1)*.5*n),0,n-1).astype(int); return F[f,q(np.choose(f,[-Y,-Y,Z,-Z,-Y,-Y])),q(np.choose(f,[-Z,Z,X,X,X,-X]))]
def outline(s,R,S):  # the shape of the sheet, as a mask
    y,x=np.mgrid[:S,:S]/S*2-1.; th=np.arctan2(y,x); wob=lambda a,ks:sum(a/k**.7*np.sin(k*th+R.random()*7) for k in ks)
    if s in('hide','sealskin'): q=(A(x)/.93)**3.2+(A(y)/.9)**3.2; e=q**(1/3.2)+wob(.05,(2,3,5))-.09*np.exp(-((A(np.degrees(th))%90-45)/9)**2)+.02
    elif s in('slate','salt','clay','bone'): e=np.maximum(A(x)/.93,A(y)/.86)+wob(.035,(3,5,8,13)); e=np.maximum(e,(A(x)+A(y))/1.62+wob(.02,(4,7)))
    elif s in('bark','reed','palm','wood'): e=np.maximum(A(x)/.95,A(y)/.9+.025*np.sin(x*9+R.random()*6)+.02*np.sin(x*31))
    else: e=np.maximum(A(x)/.95,A(y)/.88)+.008*np.sin(x*23+R.random()*6)+.008*np.sin(y*19)+(.012*zoom(R.standard_normal((40,40)),S/40,order=1) if s in('parchment','paper') else 0)
    return np.clip((1-e)*S/3,0,1)
def grain(s,R,S):
    n=lambda a,b:G(R.standard_normal((S,S)),(a,b)); f=lambda q:q/q.std(); y,x=np.mgrid[:S,:S]; g=f(n(60,60))*.035
    if s in('bark','wood'): g+=f(n(1.2,60))*.07+f(n(4,90))*.05
    elif s in('reed','palm'): g+=((y%22<2)*-.22+np.sin(y/22*2*pi)*.05+f(n(1,40))*.04)
    elif s in('linen','silk','felt'): g+=(((x//2+y//2)%2)*.05-.025)*(1.6 if s=='linen' else .5)+f(n(1.2,1.2))*(.06 if s=='felt' else .015)
    elif s=='copper': g+=f(n(.7,30))*.05+f(n(18,18))*.07
    elif s in('slate','clay','salt','bone'): g+=f(n(1,1))*.03+f(n(6,14))*.03
    else: g+=f(n(1,1))*.02+f(n(12,12))*.03
    return g
from scipy.ndimage import distance_transform_edt as DT
import glob
SRC=max(glob.glob(H+'/../globe/sim/out/*.bin'),key=os.path.getsize); J=json.load(open(SRC[:-3]+'json')); N0=J['n']; DD=np.memmap(SRC,'<f4').reshape(len(J['keys']),6,N0,N0); ZZ,LK,AA=[DD[J['keys'].index(k)] for k in('z','lake','A')]
def view(la,lo,ax,ay,ang):
    t=np.clip(np.hypot(ax,ay)/3959,0,3.1); b=np.arctan2(ax,ay)+ang; la,lo=r(la),r(lo); c=np.array([np.cos(la)*np.sin(lo),np.sin(la),np.cos(la)*np.cos(lo)]); e=np.array([np.cos(lo),0,-np.sin(lo)]); u=np.cross(c,e)
    p=np.cos(t)[...,None]*c+np.sin(t)[...,None]*(np.cos(b)[...,None]*u+np.sin(b)[...,None]*e); X,Y,Z=p[...,0],p[...,1],p[...,2]
    f=np.where((A(X)>=A(Y))&(A(X)>=A(Z)),np.where(X>0,0,1),np.where(A(Y)>=A(Z),np.where(Y>0,2,3),np.where(Z>0,4,5))); m=np.choose(f,[A(X)]*2+[A(Y)]*2+[A(Z)]*2)
    q=lambda t:(np.arctan(t/m)/(pi/4)+1)*.5*N0-.5; R,C=q(np.choose(f,[-Y,-Y,Z,-Z,-Y,-Y])),q(np.choose(f,[-Z,Z,X,X,X,-X]))
    def get(F):
        o=np.zeros(f.shape,'f4')
        for i in np.unique(f):
            k=f==i; r0,c0=max(0,int(R[k].min())-3),max(0,int(C[k].min())-3); o[k]=map_coordinates(np.asarray(F[i][r0:int(R[k].max())+4,c0:int(C[k].max())+4]),[R[k]-r0,C[k]-c0],order=1,mode='nearest')
        return o
    return get,c,e,u
def rivers(c,e,u,ang,reach,put):
    v=(np.tan(((np.arange(N0)+.5)/N0*2-1)*pi/4)); cc,rr=np.meshgrid(v,v); o=np.ones_like(cc); out=[]; lim=np.cos(min(3,reach*1.35/3959))
    P=[(o,-rr,-cc),(-o,-rr,cc),(cc,o,rr),(cc,-o,-rr),(cc,-rr,o),(-cc,-rr,-o)]
    for i,(X,Y,Z) in enumerate(P):
        l=np.sqrt(X*X+Y*Y+Z*Z); q=np.stack([X/l,Y/l,Z/l],-1); d=q@c; see=d>lim
        if not see.any(): continue
        a=np.asarray(AA[i]); z=np.asarray(ZZ[i]); land=see&(z>0); 
        if land.sum()<20: continue
        th=np.quantile(a[land],.955); I=np.argwhere(land&(a>th)); pos={}
        def xy(k):
            if k not in pos: w=q[k]; t=np.arccos(np.clip(w@c,-1,1))*3959; b=np.arctan2(w@e,w@u)-ang; jx,jy=((k[0]*7919+k[1]*104729)%997/997-.5)*5.4,((k[0]*6101+k[1]*3571)%991/991-.5)*5.4; pos[k]=put(t*np.sin(b)+jx,t*np.cos(b)+jy)
            return pos[k]
        def down(k):
            y,x=k; b=None
            for dy in(-1,0,1):
                for dx in(-1,0,1):
                    n=(y+dy,x+dx)
                    if (dy or dx) and 0<=n[0]<N0 and 0<=n[1]<N0 and a[n]>a[k]*1.0001 and (b is None or z[n]<z[b]): b=n
            if b is None:
                for dy in(-1,0,1):
                    for dx in(-1,0,1):
                        n=(y+dy,x+dx)
                        if 0<=n[0]<N0 and 0<=n[1]<N0 and z[n]<=0: b=n
            return b
        for y,x in I:
            k=(y,x); j=down(k)
            if j is None: continue
            m=down(j) or j; A0,B0,C0=map(np.array,(xy(k),xy(j),xy(m))); s,f=(A0+B0)/2,(B0+C0)/2; W0=1+min(4.5,1.1*np.log(max(1,a[k]/th)))
            out.append(([tuple((1-t)**2*s+2*t*(1-t)*B0+t*t*f) for t in(0,.25,.5,.75,1)],W0))
    return out
def basin(ax,ay,h,k,R,nz):  # the Settling is too small for the globe's own heights: cliffs, hollows at every age, and Oram on its pillar
    d=np.hypot(ax,ay)*(1+nz(((5,.05),(11,.035),(26,.015)))); f=1/(1+np.exp(-(d-20)/.22)); ter=.5*f+.18/(1+np.exp(-(d-20.9)/.2))+.12/(1+np.exp(-(d-22)/.3)); global RIM; RIM=d; h2=.04+ter+.10*nz(((24,.5),(60,.3)))*(d>22)+.018*nz(((40,.5),(90,.4))); k2=np.where(d>21.8,11,np.where(d>20,8,12)); lk=np.zeros(d.shape,bool); P=[]
    for i in range(900):
        t,q=R.random()*2*pi,18.3*np.sqrt(R.random()); X,Y=q*np.sin(t),q*np.cos(t); rad=R.choice([.45,.7,1.0,1.35],p=[.4,.3,.2,.1])
        if any(np.hypot(X-a,Y-b)<rad+c+.35 for a,b,c in P) or np.hypot(X+0,Y+5)<2.6 or np.hypot(X,Y)<1.8: continue
        P.append((X,Y,rad)); u=np.hypot(ax-X,ay-Y)/rad*(1+nz(((9,.12),(20,.08)))); age=len(P)%4; h2=h2-[.16,.12,.05,.02][age]/(1+np.exp((u-1)/.09)); lk|=(u<.8)&(age==0); lk|=(u<.42)&(age==1); k2=np.where((u<.95)&(age==2),9,k2); k2=np.where((u<1.05)&(age==1)&(u>=.42),9,k2)
        if len(P)>66: break
    u=np.hypot(ax,ay+5)*(1+nz(((9,.1),(20,.08)))); lk=(lk&(u>2.2))|((u<1.9)&(u>.75)); h2=h2+.62/(1+np.exp((u-.55)/.05)); lk&=d<19.2; return h2,k2,lk
def draw(w,S=1200):
    s=sl[w[0]]; m=M[s]; R=np.random.default_rng(zlib.crc32(s.encode())); mat=m['stuff']; sty=m.get('style') or ['engraved','illuminated','portolan','contour'][zlib.crc32(s.encode())%4]; base=hx(STUFF[mat]); ink=hx(m['ink']); wash=hx(m['wash']); up=r(D[m['up']]); reach=m['reach']; dark=base.sum()<400; carve=sty=='relief'
    if A(ink-base).sum()<230: ink=np.array([240,230,208.]) if dark else np.array([46,28,20.])
    y,x=np.mgrid[:S,:S]/S*2-1.; y=-y; b=float(m['bend']); fr=.80; nz=lambda qs:sum(zoom(R.standard_normal((q,q)),S/q,order=3)[:S,:S]*a for q,a in qs)
    wx,wy=[nz(((4,.08),(8,.03)))*b for _ in'ab']; ax=(x+wx)/fr*reach; ay=(y+wy)/fr*reach; j=nz(((60,.35),(130,.2),(300,.1)))*min(5,reach/70); get,c0,e,u=view(w[2],w[3],ax+j,ay+np.roll(j,317,1),up)
    z=G(get(ZZ),2.2); lk=G(get(LK),1.5)>.02; k=samp(K,w[2],w[3],ax,ay,up); sea=G((z<0).astype(float),1.6)>.5; wet=sea|lk; h=np.where(sea,0,z.clip(0)); h=h+nz(((40,.1),(90,.06)))*(G(h,14)*.35).clip(0,.6)*~wet; 
    if s=='the-settling': h,k,lk=basin(ax,ay,h,k,R,nz); sea=np.zeros_like(sea); wet=lk
    gy,gx=np.gradient(G(h,1.6)); sl0=np.hypot(gx,gy); sc=max(np.quantile(sl0[~wet],.93) if (~wet).any() else 1e-4,1e-4*400/reach*3); shade=((-gx-gy)/sc*-.6).clip(-1,1)*(~wet); big=max(.6,np.quantile(h,.97)); hh=(h/big).clip(0,1)
    d=np.maximum(A(x),A(y)*1.0) if sty!='swell' else np.hypot(x,y); fade=((1-d/(fr*.99)+.12*nz(((5,.5),(14,.25))).clip(-1,1))/.10).clip(0,1); inside=(d<fr*.985); known=fade*inside
    im=np.ones((S,S,3))*base*(1+grain(mat,R,S))[...,None]; mix=lambda im,c,a:im*(1-np.asarray(a)[...,None])+np.asarray(c,float)*np.asarray(a)[...,None]; shore=DT(~wet); off=DT(wet)
    tint=np.array([[0]*3]*3+[[244,244,240],[186,180,150],[92,120,88],[122,144,84],[186,180,104],[178,160,124],[62,112,70],[196,172,94],[224,190,122],[190,132,92],[238,234,224],[104,122,92],[170,150,134],[0]*3,[176,164,110]],float)[k]; tint=np.stack([G(tint[...,i],5) for i in range(3)],-1)
    seaC=wash; line=(G(((off>0)&(off<=2.2)).astype(float),.7)*1.25).clip(0,.96)
    if sty in('illuminated','woven'):
        im=mix(im,tint*(.9+.1*base/255),.62*known*~wet); im=mix(im,seaC,.78*known*wet); im*=(1+shade*.30*known)[...,None]
        if sty=='illuminated': wv=(np.sin((-y*S/2+7*A(np.sin(x*S/2*.065)))*.33)>.86); im=mix(im,im*1.0+38,.55*wv*sea*known*(off>14))
    elif sty=='engraved':
        im=mix(im,seaC,.22*known*wet); ln=((np.arange(S)%6)<1.6)[:,None]*np.ones(S,bool); im=mix(im,ink,ln*wet*known*(.75*np.exp(-off/26)))
    elif sty=='portolan':
        im=mix(im,seaC,.30*known*wet); im=mix(im,tint,.55*known*~wet*np.exp(-shore/16)); im*=(1+shade*.12*known)[...,None]
    elif sty=='contour':
        st=np.floor(hh*8); im=mix(im,ink,known*~wet*st*.045); im=mix(im,seaC,known*wet*(.45+.35*np.floor((off/28).clip(0,4))/4)); q=G(hh,1.2)*16; q0=np.floor(q); ed=(q0!=np.roll(q0,1,0))|(q0!=np.roll(q0,1,1)); im=mix(im,ink,ed*known*~wet*np.where(np.maximum(q0,np.roll(q0,1,0))%4==0,.9,.5))
        q=np.floor(off/28); im=mix(im,ink,((q!=np.roll(q,1,0))|(q!=np.roll(q,1,1)))*wet*known*.3*(q<5))
    elif sty=='relief':
        t=G(np.where(wet,-.28,hh**.75+.05)*known,1.8); gy2,gx2=np.gradient(t); im*=(1+((gx2+gy2)*13).clip(-.5,.55))[...,None]; im=mix(im,im*.62+wash*.25,.75*known*wet); im*=(1+.22*(hh-.25)*known*~wet)[...,None]
    elif sty=='brushwork':
        im=mix(im,seaC,known*wet*(.5*np.exp(-off/60)+.10)); im=mix(im,tint*.8+ink*.2,known*~wet*.24)
    elif sty=='swell':
        im=mix(im,seaC,known*wet*.35); q=(off+8*np.sin(x*5+y*3))%26; im=mix(im,ink,(q<2.2)*wet*known*(.6*np.exp(-off/150)+.12)); im=mix(im,[243,233,212],known*~wet*.85); im*=(1+shade*.25*known)[...,None]
    im=mix(im,ink,line*known*(1 if sty!='relief' else .45))
    I=Image.fromarray(im.clip(0,255).astype('uint8')); g=ImageDraw.Draw(I); T3=lambda v:tuple(int(q) for q in np.clip(v,0,255)); C=T3(ink); soft=T3(ink*.6+base*.4); bg=T3(base); red=(166,34,24) if A(base-np.array([166,34,24])).sum()>250 else (252,224,140); gold=(196,146,44) if not dark else (232,190,92); c=S/2; F0=c*fr
    put=lambda X,Y:(c+(X/reach*fr)*c,c-(Y/reach*fr)*c); ok=lambda X,Y:0<X<S and 0<Y<S and known[int(Y),int(X)]>.5
    if sty in('portolan','swell'):
        nodes=[(c+F0*.93*np.sin(q*pi/8),c+F0*.93*np.cos(q*pi/8)) for q in range(16)]; O=I.copy(); go=ImageDraw.Draw(O)
        for i in range(16):
            go.line([(c,c),nodes[i]],fill=C if i%2==0 else red,width=1 if sty=='portolan' else 5)
            if sty=='portolan': [go.line([nodes[i],nodes[(i+q)%16]],fill=[C,red,(40,110,80)][q%3],width=1) for q in(3,5,6,7)]
            elif i%2: go.line([nodes[i],nodes[(i+6)%16]],fill=soft,width=4)
        I=Image.blend(I,O,.42); g=ImageDraw.Draw(I)
    rc=T3(wash*.75+ink*.25) if sty in('illuminated','woven','brushwork','portolan') else C
    if sty!='swell' and s!='the-settling':
        for pts,W0 in rivers(c0,e,u,up,reach,put):
            if all(ok(*p) for p in pts) and not sea[int(pts[0][1]),int(pts[0][0])]: g.line(pts,fill=rc,width=max(1,round(W0*(.8 if sty=='engraved' else 1.1))),joint='curve')
    font=lambda q:ImageFont.truetype(FN+HAND[m['hand'] if m['hand']!='rough' else 'neat'],int(q*(1.32 if m['hand'] in('neat','rough') else 1))); taken=[]
    lo_,hi_=S*(1-fr)/2+22,S*(1+fr)/2-22
    def spot(t,X,Y,f,W0=230,far=230):
        ls=['']
        for q in t.split():
            n=(ls[-1]+' '+q).strip(); ls=ls[:-1]+[n] if g.textlength(n,font=f)<=W0 or not ls[-1] else ls+[q]
        lh=f.size*.86; wd=max(g.textlength(l,font=f) for l in ls)
        for rr in range(0,far,12):
            for a in np.linspace(pi/2,2.5*pi,1 if rr==0 else 16,endpoint=False):
                cx,cy=X+rr*np.cos(a),Y+rr*np.sin(a); bx=(cx-wd/2-5,cy-lh*len(ls)/2-3,cx+wd/2+5,cy+lh*len(ls)/2+3)
                if bx[0]<lo_ or bx[2]>hi_ or bx[1]<lo_ or bx[3]>hi_ or any(bx[0]<q[2] and bx[2]>q[0] and bx[1]<q[3] and bx[3]>q[1] for q in taken): continue
                taken.append(bx); return (cx,cy),ls,lh
    # title piece, rose and names take their room first
    ft=font(46); T=m['title']
    while g.textlength(T,font=ft)>F0*1.25: ft=ImageFont.truetype(ft.path,ft.size-2)
    tw=g.textlength(T,font=ft)/2+34; ty=c-F0+52; taken+=[(c-tw,ty-40,c+tw,ty+40),(c-26,c-26,c+26,c+26)]; todo=[(spot(w[0],c,c+44,font(42),340),font(42),'home',c,c)]; px=lambda d,q:put(np.sin(r(D[d])-up)*q*reach*.95,np.cos(r(D[d])-up)*q*reach*.95); pl=[]
    for q in m['places']:
        a=(R.random()-.5)*.5; X,Y=px(q['d'],float(q['r'])); X,Y=c+(X-c)*np.cos(a)-(Y-c)*np.sin(a),c+(X-c)*np.sin(a)+(Y-c)*np.cos(a); mk=(X-15,Y-15,X+15,Y+15)
        if any(mk[0]<o[2] and mk[2]>o[0] and mk[1]<o[3] and mk[3]>o[1] for o in taken): X+=34*np.sign(X-c+.1); Y+=34
        taken.append((X-15,Y-15,X+15,Y+15)); pl.append((q,X,Y))
    for q,X,Y in pl: f=font(27); todo.append((spot(q['t'],X,Y+30,f),f,q['k'],X,Y))
    best=None; cr=70
    for X,Y in[(c-F0+105,c+F0-105),(c+F0-105,c+F0-105),(c+F0-105,c-F0+165),(c-F0+105,c-F0+165)]:
        n=sum(X-cr<o[2] and X+cr>o[0] and Y-cr<o[3] and Y+cr>o[1] for o in taken)
        if best is None or n<best[0]: best=(n,X,Y)
    _,RX,RY=best
    if best[0]==0: taken.append((RX-cr,RY-cr,RX+cr,RY+cr))
    f=font(25)
    for q in range(12):
        a=R.random()*7; ze=spot(m['edge'],c+np.cos(a)*F0*.86,c+np.sin(a)*F0*.86,f,300,130)
        if ze: todo.append((ze,f,'edge',0,0)); break
    free=lambda X,Y,q=8:not any(o[0]-q<X<o[2]+q and o[1]-q<Y<o[3]+q for o in taken); dry=lambda X,Y:ok(X,Y) and not wet[int(Y),int(X)]
    if sty=='engraved':  # hachures: every stroke runs downhill, heavier where it is steeper
        for X,Y in R.uniform(S*(1-fr)/2,S*(1+fr)/2,(26000,2)):
            v,h1=int(Y),int(X); q=sl0[v,h1]/sc
            if q<.22 or wet[v,h1] or known[v,h1]<.6 or not free(X,Y,2): continue
            L0=5+7*min(q,1.4); a,b2=gx[v,h1]/sl0[v,h1],gy[v,h1]/sl0[v,h1]; lit=(a+b2)>0; g.line([(X-a*L0,Y-b2*L0),(X+a*L0,Y+b2*L0)],fill=soft if lit else C,width=1 if lit or q<.8 else 2)
    if sty in('brushwork','illuminated','portolan','swell','engraved'):
        st=30 if sty=='brushwork' else 25
        for iy in range(int(S/st)):
            for ix in range(int(S/st)):
                X,Y=(ix+(iy%2)/2)*st+R.uniform(-8,8),iy*st+R.uniform(-7,7)
                if not dry(X,Y) or not free(X,Y): continue
                v,h1=int(Y),int(X); q=hh[v,h1]; zz=R.uniform(.8,1.25)
                if sty=='brushwork' and h[v,h1]>.9 and q>.3:
                    t=(26+44*q)*zz; w0=t*.62; pts=[(X-w0,Y+8),(X-w0*.55,Y-t*.42),(X-w0*.22,Y-t*.66),(X,Y-t),(X+w0*.2,Y-t*.6),(X+w0*.6,Y-t*.34),(X+w0,Y+8)]; g.polygon(pts,fill=T3(base*.9+ink*.1)); g.polygon([pts[3],pts[4],pts[5],pts[6],(X+w0*.1,Y-t*.1)],fill=T3(base*.62+ink*.38)); g.line(pts[:4],fill=C,width=2,joint='curve'); g.line(pts[3:],fill=C,width=4,joint='curve')
                elif sty in('illuminated','portolan') and h[v,h1]>1.1 and q>.38:
                    t=(12+20*q)*zz; g.polygon([(X-t*.7,Y+5),(X-t*.12,Y-t),(X+t*.12,Y-t*.9),(X+t*.7,Y+5)],fill=T3(tint[v,h1]*.75+30)); g.polygon([(X-t*.12,Y-t),(X+t*.12,Y-t*.9),(X+t*.7,Y+5),(X+t*.1,Y+5)],fill=T3(tint[v,h1]*.5)); g.line([(X-t*.7,Y+5),(X-t*.12,Y-t),(X+t*.12,Y-t*.9),(X+t*.7,Y+5)],fill=C,width=2,joint='curve')
                elif k[v,h1] in(5,6,9,14) and R.random()<.7 and sl0[v,h1]/sc<1:
                    if k[v,h1]==5: [g.line([(X-q2*zz,Y+q2),(X,Y+q2-6*zz),(X+q2*zz,Y+q2)],fill=C,width=2) for q2 in(2,6)]; g.line([(X,Y-5),(X,Y+9)],fill=C,width=1)
                    else: g.ellipse([X-6*zz,Y-7*zz,X+6*zz,Y+4*zz],fill=T3(tint[v,h1]*.72) if sty=='illuminated' else None,outline=C if sty!='brushwork' else soft,width=1); g.arc([X-6*zz,Y-7*zz,X+6*zz,Y+4*zz],-40,110,fill=C,width=3); g.line([(X,Y+4*zz),(X,Y+9*zz)],fill=C,width=2)
                elif k[v,h1] in(11,12,13) and R.random()<.55: [g.point((X+R.normal()*9,Y+R.normal()*5),fill=soft) for _ in range(9)]; g.arc([X-12*zz,Y-4,X+12*zz,Y+9],200,335,fill=soft,width=1)
                elif k[v,h1] in(7,10,17) and R.random()<.22: [g.line([(X+q2*2,Y+3),(X+q2*4,Y-5)],fill=soft,width=1) for q2 in(-1,0,1)]
    if s=='the-settling':  # the cliffs, in three banded steps
        gy2,gx2=np.gradient(G(RIM,3)); gl=np.hypot(gx2,gy2)+1e-9
        for lo2,hi2,w2 in((20,20.75,3),(20.85,21.4,2),(21.5,21.95,2)):
            for th in np.arange(0,2*pi,.0105)+R.uniform(-.003,.003,599):
                rr=np.arange(200,560,1.); xs,ys=c+rr*np.sin(th),c-rr*np.cos(th); q=(xs>0)&(xs<S-1)&(ys>0)&(ys<S-1); xs,ys=xs[q],ys[q]; v2=RIM[ys.astype(int),xs.astype(int)]; w3=np.nonzero((v2>=lo2)&(v2<=lo2+(hi2-lo2)*R.uniform(.6,1)))[0]
                if len(w3)<2: continue
                p0,p1=(xs[w3[0]],ys[w3[0]]),(xs[w3[-1]],ys[w3[-1]]); lit=np.sin(th)+np.cos(th)*-1>0
                if free(*p0,1) and free(*p1,1): g.line([p0,p1],fill=soft if lit else C,width=1 if lit else w2)
            e2=BD(np.abs(RIM-hi2)<.03); v,h1=np.nonzero(e2); [g.point((x2,y2),fill=C) for x2,y2 in zip(h1[::1],v[::1]) if free(x2,y2,0) and known[y2,x2]>.5]
    for q,X,Y in pl:
        if q['k'] in('road','people','food','holy'):
            n=int(np.hypot(X-c,Y-c)/11); f0=R.uniform(-.14,.14)
            for i in range(3,n-1):
                t=i/n; o=np.sin(t*pi)*f0+.02*np.sin(t*23); X1,Y1=c+(X-c)*t-(Y-c)*o,c+(Y-c)*t+(X-c)*o; free(X1,Y1,0) and g.ellipse([X1-2,Y1-2,X1+2,Y1+2],fill=red)
    if sty=='woven':  # every square is one stitch
        n=200; q=np.asarray(I.resize((n,n),Image.BOX)).astype(int); q=(q//22*22+11).clip(0,255); q=np.kron(q,np.ones((S//n,S//n,1))); st=S//n; yy,xx=np.mgrid[:S,:S]; t=((xx%st+yy%st)-(st-1))/st; q=q*(1.06-.22*A(t)-.16*((xx%st==0)|(yy%st==0)))[...,None]; I=Image.fromarray(q.clip(0,255).astype('uint8')); g=ImageDraw.Draw(I)
    # the border, measured off in days
    a,z1=c-F0,c+F0; paper=T3(base)
    if sty!='swell':
        for o,wd in((0,3),(17,2)): g.rectangle([a-o,a-o,z1+o,z1+o],outline=C,width=wd)
        n=24
        for i in range(n):
            p,q=a+(z1-a)*i/n,a+(z1-a)*(i+1)/n
            if i%2==0: fc=gold if sty=='illuminated' else C; [g.rectangle(bx,fill=fc) for bx in((p,a-13,q,a-5),(p,z1+5,q,z1+13),(a-13,p,a-5,q),(z1+5,p,z1+13,q))]
        if sty=='illuminated': g.rectangle([a-25,a-25,z1+25,z1+25],outline=gold,width=6); [g.ellipse([X-15,Y-15,X+15,Y+15],fill=T3(wash),outline=gold,width=4) for X in(a-9,z1+9) for Y in(a-9,z1+9)]
    else: [g.line(q,fill=T3(base*.45),width=11) for q in([(a,a),(z1,a+8)],[(a+5,z1),(z1,z1-6)],[(a,a),(a+6,z1)],[(z1,a),(z1-5,z1)])]; [g.line([(X-9,Y-9+o),(X+9,Y+9+o)],fill=(236,222,190),width=3) for X in(a,z1) for Y in(a,z1) for o in(-6,0,6)]
    if best[0]==0:
        for q in range(16):
            an=-up+q*pi/8; L0=62 if q%4==0 else 44 if q%2==0 else 28; p=(RX+np.sin(an)*L0,RY-np.cos(an)*L0); l,r2=[(RX+np.sin(an+o)*13,RY-np.cos(an+o)*13) for o in(-.4,.4)]; g.polygon([p,l,(RX,RY)],fill=red if q==0 else C); g.polygon([p,r2,(RX,RY)],fill=paper,outline=C)
        g.ellipse([RX-7,RY-7,RX+7,RY+7],fill=gold,outline=C,width=2)
    for zt,f,kd,X,Y in todo:
        if kd in('home','people'):
            q=1.5 if kd=='home' else .95; col=red if kd=='home' else paper
            for o,ht in((-9,11),(0,20),(9,13)): g.rectangle([X+(o-4)*q,Y-ht*q*.7,X+(o+4)*q,Y+9*q],fill=col,outline=C,width=2); g.polygon([(X+(o-5.5)*q,Y-ht*q*.7),(X+o*q,Y-(ht*.7+9)*q),(X+(o+5.5)*q,Y-ht*q*.7)],fill=C)
        elif kd=='danger': g.line([X-8,Y-8,X+8,Y+8],fill=red,width=4); g.line([X-8,Y+8,X+8,Y-8],fill=red,width=4)
        elif kd=='water': [g.arc([X-15+q*10,Y-5,X-3+q*10,Y+6],180,360,fill=C,width=3) for q in(0,1,2)]
        elif kd=='peak': g.polygon([(X-13,Y+9),(X-2,Y-16),(X+13,Y+9)],outline=C,fill=paper,width=2); g.polygon([(X-2,Y-16),(X+13,Y+9),(X+2,Y+9)],fill=C)
        elif kd=='food': g.ellipse([X-9,Y-6,X+9,Y+9],outline=C,fill=gold,width=2); g.line([(X,Y-6),(X+4,Y-13)],fill=C,width=3)
        elif kd=='holy': [g.line([(X-11*np.cos(q),Y-11*np.sin(q)),(X+11*np.cos(q),Y+11*np.sin(q))],fill=gold,width=4) for q in(0,pi/4,pi/2,3*pi/4)]
        elif kd=='beast': g.ellipse([X-11,Y-6,X+7,Y+4],fill=C); g.ellipse([X+4,Y-10,X+13,Y-2],fill=C); [g.line([(X+q,Y+1),(X+q,Y+10)],fill=C,width=2) for q in(-8,-4,2,5)]
        elif kd!='edge': g.ellipse([X-5,Y-5,X+5,Y+5],fill=red,outline=C,width=2)
        if not zt: print('no room',s,kd) if kd!='edge' else 0; continue
        (cx,cy),ls,lh=zt
        for i,l in enumerate(ls): q=(cx,cy-lh*(len(ls)-1)/2+i*lh); g.text(q,l,font=f,fill=C,anchor='mm',stroke_width=4,stroke_fill=bg); g.text(q,l,font=f,fill=red if kd=='home' else C,anchor='mm')
    g.polygon([(c-tw,ty-27),(c-tw-24,ty),(c-tw,ty+27),(c+tw,ty+27),(c+tw+24,ty),(c+tw,ty-27)],fill=paper,outline=C,width=3); g.polygon([(c-tw+6,ty-20),(c-tw-12,ty),(c-tw+6,ty+20),(c+tw-6,ty+20),(c+tw+12,ty),(c+tw-6,ty-20)],outline=gold,width=2); g.text((c,ty),T,font=ft,fill=C,anchor='mm')
    im=np.asarray(I).astype(float); al=outline(mat,R,S)
    if mat in('hide','sealskin','slate','clay','salt','bone'): al=np.maximum(al,np.clip((fr+.07-np.maximum(A(x),A(y)))*S/3,0,1))
    else: al=np.maximum(al,np.clip((.88-np.maximum(A(x),A(y)))*S/3,0,1))
    inn=G(al,12); im*=(.66+.34*np.clip(inn*1.7-.55,0,1))[...,None]
    if m['hand']=='carved' or mat in('slate','clay','copper','wood','bone','salt'): q=G(im.mean(-1),.8); im+=(np.roll(q,2,(0,1))-np.roll(q,-2,(0,1)))[...,None]*.25
    if mat in('silk','linen','felt','hide','sealskin'): im*=(1+.05*np.sin(x*3+R.random()*6)*np.cos(y*2.3+R.random()*6))[...,None]
    O=Image.fromarray(np.dstack([im.clip(0,255),al*255]).astype('uint8'),'RGBA'); O.save(f'{H}/site/m/{s}.webp',quality=80,method=4); O.resize((256,256),Image.LANCZOS).save(f'{H}/lo/{s}.png'); return s
if __name__=='__main__':
    os.makedirs(H+'/lo',exist_ok=True); only=sys.argv[1:]
    from multiprocessing import Pool
    J=[w for w in W if not only or sl[w[0]] in only]
    with Pool(min(6,len(J))) as p: print(len(p.map(draw,J,1)),'maps')
