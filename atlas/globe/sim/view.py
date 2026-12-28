# view.py OUT.png FACES lat lon halfwidth_degrees [lat lon hw ...] : balls as seen from space, side by side
import sys,numpy as np
from PIL import Image
o,d,*a=sys.argv[1:]; F=np.stack([np.asarray(Image.open(f'{d}/{i}.png')) for i in range(6)]); n=F.shape[1]; W=760; ims=[]
for i in range(0,len(a),3):
    la,lo,h=map(float,a[i:i+3]); la,lo=np.radians([la,lo]); s=np.sin(np.radians(min(h,90)))*1.02; y,x=np.meshgrid(-(np.arange(W)+.5)/W*2*s+s,(np.arange(W)+.5)/W*2*s-s,indexing='ij'); r=x*x+y*y; z=np.sqrt(np.maximum(0,1-r))
    c=np.array([np.cos(la)*np.sin(lo),np.sin(la),np.cos(la)*np.cos(lo)]); e=np.array([np.cos(lo),0,-np.sin(lo)]); u=np.cross(c,e); p=x[...,None]*e+y[...,None]*u+z[...,None]*c; X,Y,Z=p[...,0],p[...,1],p[...,2]; A=np.abs
    f=np.where((A(X)>=A(Y))&(A(X)>=A(Z)),np.where(X>0,0,1),np.where(A(Y)>=A(Z),np.where(Y>0,2,3),np.where(Z>0,4,5))); M=np.choose(f,[A(X)]*2+[A(Y)]*2+[A(Z)]*2)
    q=lambda t:np.clip(((np.arctan(t/M)/(np.pi/4)+1)*.5*n).astype(int),0,n-1); im=F[f,q(np.choose(f,[-Y,-Y,Z,-Z,-Y,-Y])),q(np.choose(f,[-Z,Z,X,X,X,-X]))]; im=np.where((r<1)[...,None],im,12); ims.append(im.astype('uint8'))
c=min(3,len(ims)); ims+= [np.zeros_like(ims[0])]*(-len(ims)%c); Image.fromarray(np.vstack([np.hstack(ims[i:i+c]) for i in range(0,len(ims),c)])).save(o)
