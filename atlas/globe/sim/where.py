# finds Hollin (cool rainy woods) and the new start (open, dry, rocky) the right distance apart, and lists peaks and lakes
import json,numpy as np
from scipy.ndimage import label
m=json.load(open('out/r11.json'));n=m['n'];D=np.fromfile('out/r11.bin','<f4').reshape(len(m['keys']),-1);z,lake,A,T,R=D;Q=np.pi/4
g=np.tan(((np.arange(n)+.5)/n*2-1)*Q);b,a=np.meshgrid(g,g,indexing='ij');o=np.ones_like(a);P=np.concatenate([np.stack(d,-1).reshape(-1,3) for d in[(o,-b,-a),(-o,-b,a),(a,o,b),(a,-o,-b),(a,-b,o),(-a,-b,-o)]]);P/=np.linalg.norm(P,axis=1)[:,None]
la=np.degrees(np.arcsin(P[:,1]));lo=np.degrees(np.arctan2(P[:,0],P[:,2]));f=lambda i:(round(float(la[i]),1),round(float(lo[i]),1),'z%.2f T%.0f R%.2f'%(z[i],T[i],R[i]))
rs=np.random.RandomState(1);land=(z>.03)&(lake==0)
H=np.flatnonzero(land&(T>4)&(T<11)&(R>.7)&(z<1.2)&(la>40)&(la<54)&(lo>58)&(lo<80));S=np.flatnonzero(land&(z<2)&(la<0)&(la>-32)&((lo<-140)|(lo>170))&(R<.8))
print(len(H),len(S));H=rs.permutation(H)[:1500];S=rs.permutation(S)[:6000];ang=np.degrees(np.arccos(P[H]@P[S].T));i,j=np.where(abs(ang-146.86)<.15);print(len(i))
for k in rs.permutation(len(i))[:14]:print(f(H[i[k]]),f(S[j[k]]))
w=z.copy();print('peaks')
for _ in range(16):
    i=int(w.argmax());print(f(i));w[P@P[i]>np.cos(np.radians(8))]=-9
print('lakes');c=(np.round(la/2)*1000+np.round(lo/2)).astype(int)
u,ct=np.unique(c[lake>0],return_counts=True)
for q in np.argsort(-ct)[:16]:
    s=(c==u[q])&(lake>0);print(ct[q],round(float(la[s].mean()),1),round(float(lo[s].mean()),1))
