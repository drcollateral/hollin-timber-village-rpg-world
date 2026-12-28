# ordinary places, roads and borders for the board
import json,re
SL=lambda s:re.sub('[^a-z]+','-',s.lower()); o=[]
for n,k,kind,near,la,lo in json.load(open('book/plain.json',encoding='utf8')):
    j=json.load(open(f'book/plain/{SL(n)}.json',encoding='utf8')); o.append(dict(slug=SL(n),name=n,lat=la,lon=lo,maker=j['what'][:1].upper()+j['what'][1:].rstrip('.')+'.',wrong=j['text']))
for p in (x for x in json.load(open('book/site/places.json',encoding='utf8')) if x.get('part')=='power'): 
    if not any(abs(p['lat']-q['lat'])<.4 and abs(p['lon']-q['lon'])<.4 for q in o): o.append(dict(slug=p['slug'],name=p['name'],lat=p['lat'],lon=p['lon'],maker=p['what'].rstrip('.')+'. '+p['sub']+'.',wrong=p['place'],power=1))
json.dump(o,open('board/site/plain.json','w',encoding='utf8'),ensure_ascii=False); open('board/site/lines.json','w',encoding='utf8').write(open('book/history/lines.json',encoding='utf8').read()); print(len(o))
