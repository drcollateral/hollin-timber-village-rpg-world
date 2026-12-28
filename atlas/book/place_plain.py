# puts the ordinary places on dry ground near the people who speak of them
import json,re,sys,os,math,numpy as np
sys.path.insert(0,'board'); os.environ.setdefault('MAPS','maps.json'); import draw2 as D
W={w[0]:w for w in D.W}; dirs={d:i*22.5 for i,d in enumerate('north northnortheast northeast eastnortheast east eastsoutheast southeast southsoutheast south southsouthwest southwest westsouthwest west westnorthwest northwest northnorthwest'.split())}
def go(la,lo,b,m):
    d=m/3959; b,la,lo=map(math.radians,(b,la,lo)); y=math.asin(math.sin(la)*math.cos(d)+math.cos(la)*math.sin(d)*math.cos(b)); x=lo+math.atan2(math.sin(b)*math.sin(d)*math.cos(la),math.cos(d)-math.sin(la)*math.sin(y)); return math.degrees(y),(math.degrees(x)+540)%360-180
def ground(la,lo): # is it land, is water within 40 miles
    g=np.array([[0,0],[25,0],[-25,0],[0,25],[0,-25],[18,18],[-18,18],[18,-18],[-18,-18]],float).reshape(3,3,2); get,*_=D.view(la,lo,g[...,0],g[...,1],0); z=get(D.ZZ).ravel(); return (z[0] if (z[1:]>0).sum()>=3 else -1),(z[1:]<0).any()
SL={re.sub('[^a-z]+','-',n.lower()):n for n in W}; out=[]; seen={}
for g in range(1,5):
    for r in json.load(open(f'book/revise/places{g}.json',encoding='utf8')):
        if isinstance(r,dict): r=list(r.values())
        name,kind,near,where=[str(x) for x in r[:4]]
        if len(r)>4: where+=' '+' '.join(map(str,r[4:]))
        near=SL.get(re.sub('[^a-z]+','-',near.lower()),near)
        if name in seen or near not in W or name in W: print('skip',name,near); continue
        m=re.search(r'\d+',where); b=re.sub('[^a-z]','',re.sub(r'\d+|miles|of|about','',where.lower())); mi=float(m.group()) if m else 120; port='port' in kind or 'fish' in kind or 'harbour' in kind; w=W[near]; best=None
        if b not in dirs: print('dir',name,where)
        for k in range(400):
            f=k/400; q=go(w[2],w[3],dirs.get(b,90)+((-1)**k)*f*170,mi*(1+((k*7)%11-3)/11*f*(2.2 if near!='Umbrel' else 7))); z,sea=ground(*q)
            if z>0 and z<2.6 and (sea if port and 'river' not in kind else not sea): best=q; break
        if not best: print('no ground',name,near,where); continue
        t='city' if 'city' in kind else 'port' if port else 'town' if 'town' in kind or 'market' in kind else 'village'; seen[name]=1; out.append([name,t,kind,near,round(best[0],1),round(best[1],1)])
for r in [["Sarrac","city","capital city","The Choir",24.0,157.0],["Orrance","city","capital city","Mudspire",41.2,66.4],["Portmain","city","port city","Netting",29.8,-48.6],["Pell Anhu","city","half empty capital","Skysteps",-8.4,52.3],
 ["The Averne Wheat Plain","country","wheat country","Mudspire",44,66],["The Cattle Levels","country","cattle and tied tenants","Reedhome",30,-30],["The Barley Steppe","country","barley and horses","Ringstead",38,155],["The Orchard Shore","country","fruit country","Driftfold",9,110],["The Yam Hills","country","yams and small villages","Skysteps",-6,52],["The Maize Bottoms","country","river maize","Parrot Wall",8,-66]]:
    la,lo=r[4:]; 
    for k in range(200):
        q=go(la,lo,k*137.5,k*3); z,sea=ground(*q)
        if .0<z<2.6: break
    out.append(r[:4]+[round(q[0],1),round(q[1],1)])
for r in out:
    if r[0]=='Cask Haven':  # on the mainland, says the chapter
        for m in range(200,1500,15):
            q=go(-5,-83,85,m); g=np.array([[0,0],[25,0],[0,25],[60,0],[90,0]],float).reshape(5,1,2); get,*_=D.view(q[0],q[1],g[...,0],g[...,1],0); z=get(D.ZZ).ravel()
            if (z>0).all(): r[4:]=[round(q[0],1),round(q[1],1)]; print('Cask Haven',m,r[4:]); break
json.dump(out,open('book/plain.json','w',encoding='utf8'),ensure_ascii=False,indent=0); import collections; print(len(out),collections.Counter(r[1] for r in out)); print('; '.join(f'{r[0]} {r[4]},{r[5]}' for r in out[-10:]))
