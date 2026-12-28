# peek.py NAME... : contact sheet of flat maps, for my own eyes
import sys,json,numpy as np
from PIL import Image
def look(name,key='e',W=900):
    m=json.load(open(name+'.json')); n=m['n']; a=np.fromfile(name+'.bin','<f4').reshape(len(m['keys']),-1)[m['keys'].index(key)]
    la,lo=np.meshgrid(np.pi/2-(np.arange(W//2)+.5)/(W//2)*np.pi,(np.arange(W)+.5)/W*2*np.pi-np.pi,indexing='ij')
    x,y,z=np.cos(la)*np.sin(lo),np.sin(la),np.cos(la)*np.cos(lo); A=np.abs
    f=np.where((A(x)>=A(y))&(A(x)>=A(z)),np.where(x>0,0,1),np.where(A(y)>=A(z),np.where(y>0,2,3),np.where(z>0,4,5)))
    m_=np.choose(f,[A(x)]*2+[A(y)]*2+[A(z)]*2); u=np.choose(f,[-z,z,x,x,x,-x])/m_; v=np.choose(f,[-y,-y,z,-z,-y,-y])/m_
    c=np.clip(((np.arctan(u)/(np.pi/4)+1)*.5*n).astype(int),0,n-1); r=np.clip(((np.arctan(v)/(np.pi/4)+1)*.5*n).astype(int),0,n-1)
    return a[(f*n+r)*n+c]
def tint(e):
    s=[(-9,(10,20,60)),(-5,(20,50,110)),(-3,(50,100,160)),(-.2,(130,190,215)),(0,(170,215,225)),(.001,(70,120,60)),(.5,(130,150,80)),(1.5,(170,140,90)),(3,(130,95,70)),(5,(230,230,230)),(9,(255,255,255))]
    return np.stack([np.interp(e,[q[0] for q in s],[q[1][i] for q in s]) for i in range(3)],-1).astype('uint8')
if __name__=='__main__':
    ims=[tint(look(n)) for n in sys.argv[2:]]
    c=2 if len(ims)>1 else 1; rows=[np.hstack((ims[i:i+c]+[np.zeros_like(ims[0])]*c)[:c]) for i in range(0,len(ims),c)]
    Image.fromarray(np.vstack(rows)).save(sys.argv[1])
