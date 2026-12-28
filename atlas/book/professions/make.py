"""Builds professions.json from list.txt + more*.txt (jobs of one place), common.txt (ordinary trades, by what the land has) and land.txt.
A letter is a point of skill. '*' = starts out knowing the local plants, '~' = the local beasts and fish."""
import json,re,sys,glob,os
K=dict(W='woodwork',B='bonework',E='leatherwork',D='needlework',Y='clay and stone',M='metalwork',K='cooking',T='timber',C='fieldcraft',L='labour',N='notice',F='footing',G='fighting',S='shooting',H='healing')
D='book/professions/'; names={s:n for n,s in json.load(open('book/plan.json',encoding='utf8'))['order']}
read=lambda f:[l for l in open(D+f,encoding='utf-8-sig').read().replace('\r','').split('\n') if l.strip() and l[0]!='#']
def kit(k):
    w=k.lower()
    if w=='arrows': return dict(name='arrow',kind='tool',tags=[],qty=6)
    kind='remedy' if re.search(r'salve|balm|nut butter|bandage|poultice|ointment',w) else 'container' if re.search(r'(bag|gourd|sack|satchel|basket|pouch(es)?|pack|jar|bottle|pail|bucket)$',w) and w!='narrow gourd' else 'material' if re.search(r'(^|of )(rope|cord|twine|linen|thread)$|sinew|bird lime|lump',w) else 'tool'
    tags=['salve'] if re.search('salve|balm|nut butter|ointment|poultice',w) else ['rope'] if re.search('rope|cord|twine',w) and 'hook' not in w and kind=='material' else ['cut','carve'] if 'knife' in w else ['cut'] if re.search(r'saw|adze|sickle|axe|shears|cleaver',w) else ['sew'] if re.search('needle|awl',w) else []
    return dict(name=k,kind=kind,tags=tags,qty=1)
bad=[]
def job(n,q,k,where):
    knows='plants' if n[0]=='*' else 'beasts' if n[0]=='~' else ''; n=n.strip('*~ ').lower(); sk={}
    for c in q:
        if c in K: sk[K[c]]=sk.get(K[c],0)+1
    if len(q)!=6 or any(c not in K for c in q) or max(sk.values())>4 or not re.fullmatch(r"[a-z' -]{3,34}",n) or not k.strip(): bad.append((where,n,q,k))
    return dict(name=n,skills=sk,kit=[kit(x.strip()) for x in k.split(',') if x.strip()],knows=knows)
common=[(job(*l.split(':')[:3],'common'),l.split(':')[3]) for l in read('common.txt')]
for j,_ in common:
    if j['name'] in('forager','mushroom gatherer','leech gatherer','midwife'): j['knows']='plants'
    if j['name'] in('trapper','hunter','poacher','fisher','fowler','eel catcher'): j['knows']='beasts'
land=dict(x.split() for x in open(D+'land.txt').read().strip().split('|')); here={s:[] for s in names}
for f in ['list.txt']+sorted(os.path.basename(x) for x in glob.glob(D+'more*.txt')):
    for l in read(f):
        s,*T=l.strip().strip(';').split(';')
        if s.strip() not in here: bad.append((f,l[:50])); continue
        for t in T:
            p=t.strip().split(':')
            if len(p)!=3: bad.append((s,t)); continue
            j=job(*p,s.strip())
            if j['name'] in {x['name'] for x in here[s.strip()]}: bad.append((s,'twice',j['name'])); continue
            here[s.strip()].append(j)
out=dict(common=[dict(j,needs=n if n!='-' else '') for j,n in common],land={names[s]:land[s] for s in names},local={names[s]:here[s] for s in names})
if __name__=='__main__':
    c=[len(v)+sum(n=='-' or bool(set(n)&set(land[s])) for _,n in common) for s,v in here.items()]
    print('own jobs',min(map(len,here.values())),'to',max(map(len,here.values())),'| choices at a place',min(c),'to',max(c),'| different jobs',len({x['name'] for v in here.values() for x in v}|{j['name'] for j,_ in common}),'| bad',len(bad),bad[:12])
    json.dump(out,open(D+'professions.json','w',encoding='utf8',newline='\n'),ensure_ascii=False,indent=1)
