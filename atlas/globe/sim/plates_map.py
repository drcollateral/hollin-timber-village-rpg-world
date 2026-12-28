# a round map plate for every place, cut from the painted planet, for the book
import json,numpy as np
from PIL import Image
F=np.stack([np.asarray(Image.open(f'out/f11/{i}.png')) for i in range(6)]).astype('f4'); n=F.shape[1]; W=420; A=np.abs
plan=json.load(open('../../book/plan.json')); by={w[0]:w for w in json.loads(open('../wonders.js',encoding='utf8').read().split('=',1)[1])}
import os; os.makedirs('../../book/map',exist_ok=True)
for name,slug in plan['order']:
    la,lo=np.radians(by[name][2:4]); s=np.sin(np.radians(9)); y,x=np.meshgrid(s-(np.arange(W)+.5)/W*2*s,(np.arange(W)+.5)/W*2*s-s,indexing='ij'); z=np.sqrt(1-x*x-y*y)
    c=np.array([np.cos(la)*np.sin(lo),np.sin(la),np.cos(la)*np.cos(lo)]); e=np.array([np.cos(lo),0,-np.sin(lo)]); u=np.cross(c,e); p=x[...,None]*e+y[...,None]*u+z[...,None]*c; X,Y,Z=p[...,0],p[...,1],p[...,2]
    f=np.where((A(X)>=A(Y))&(A(X)>=A(Z)),np.where(X>0,0,1),np.where(A(Y)>=A(Z),np.where(Y>0,2,3),np.where(Z>0,4,5))); M=np.choose(f,[A(X)]*2+[A(Y)]*2+[A(Z)]*2)
    q=lambda t:np.clip((np.arctan(t/M)/(np.pi/4)+1)*.5*n-.5,0,n-1.001); r=q(np.choose(f,[-Y,-Y,Z,-Z,-Y,-Y])); k=q(np.choose(f,[-Z,Z,X,X,X,-X])); a,b=r.astype(int),k.astype(int); t,v=(r-a)[...,None],(k-b)[...,None]
    im=(F[f,a,b]*(1-v)+F[f,a,b+1]*v)*(1-t)+(F[f,a+1,b]*(1-v)+F[f,a+1,b+1]*v)*t; Image.fromarray(im.clip(0,255).astype('uint8')).save(f'../../book/map/{slug}.webp',quality=80,method=6)
