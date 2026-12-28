import numpy as np,sys
from PIL import Image,ImageDraw
F=np.stack([np.asarray(Image.open(f'out/f11/{i}.png')) for i in range(6)]);n=F.shape[1];W=1800
la,lo=np.meshgrid(np.pi/2-(np.arange(W//2)+.5)/(W//2)*np.pi,(np.arange(W)+.5)/W*2*np.pi-np.pi,indexing='ij');X,Y,Z=np.cos(la)*np.sin(lo),np.sin(la),np.cos(la)*np.cos(lo);A=np.abs
f=np.where((A(X)>=A(Y))&(A(X)>=A(Z)),np.where(X>0,0,1),np.where(A(Y)>=A(Z),np.where(Y>0,2,3),np.where(Z>0,4,5)));M=np.choose(f,[A(X)]*2+[A(Y)]*2+[A(Z)]*2)
q=lambda t:np.clip(((np.arctan(t/M)/(np.pi/4)+1)*.5*n).astype(int),0,n-1);im=Image.fromarray(F[f,q(np.choose(f,[-Y,-Y,Z,-Z,-Y,-Y])),q(np.choose(f,[-Z,Z,X,X,X,-X]))]);d=ImageDraw.Draw(im)
for g in range(-180,180,20):x=(g+180)*5;d.line([x,0,x,900],fill=(255,255,255));d.text((x+2,440),str(g),fill=(255,255,0))
for g in range(-80,90,20):y=(90-g)*5;d.line([0,y,1800,y],fill=(255,255,255));d.text((2,y+1),str(g),fill=(255,255,0));d.text((902,y+1),str(g),fill=(255,255,0))
im.save('out/grid.png')
