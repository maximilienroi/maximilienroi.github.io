# commons_download.py -> downloads cands2.json thumbs (no NC/ND licences) round-robin per term into img2/, writes meta2.json (licence + author for credits).
import json,urllib.request,time,os,hashlib
UA={'User-Agent':'video-research-script/0.1 (personal non-commercial use)'}
done=set()
for rnd in range(40):
    c=json.load(open('cands2.json'))
    allt=[(t,v) for t,v in c.items() if t not in done and v['url'] and ('NC' not in v['lic']) and ('ND' not in v['lic']) and v['lic'] and not os.path.exists('img2/'+hashlib.md5(t.encode()).hexdigest()[:8]+'.jpg')]
    from collections import defaultdict
    by=defaultdict(list)
    for t,v in allt: by[v['term']].append((t,v))
    todo=[]
    for i in range(30):
        for k in by:
            if i<len(by[k]): todo.append(by[k][i])
    for t,v in todo:
        fn='img2/'+hashlib.md5(t.encode()).hexdigest()[:8]+'.jpg'
        if not os.path.exists(fn):
            for k in range(4):
                try:
                    open(fn,'wb').write(urllib.request.urlopen(urllib.request.Request(v['url'],headers=UA),timeout=30).read()); break
                except Exception: time.sleep(20)
            time.sleep(1.5)
        done.add(t)
        m=json.load(open('meta2.json')) if os.path.exists('meta2.json') else {}
        m[fn]=dict(title=t,lic=v['lic'],artist=v['artist'],term=v['term']); json.dump(m,open('meta2.json','w'))
    time.sleep(30)
