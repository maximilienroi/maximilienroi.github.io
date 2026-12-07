# commons_search.py "term1" "term2" ... -> cands2.json (title, licence, artist, thumb url). Paced for Wikimedia rate limits.
import json,sys,urllib.request,urllib.parse,time,os
UA={'User-Agent':'video-research-script/0.1 (personal non-commercial use)'}
def q1(params):
    u='https://commons.wikimedia.org/w/api.php?'+urllib.parse.urlencode(params)
    return json.load(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30))
def q(p):
    for k in range(8):
        try: return q1(p)
        except Exception: time.sleep(30)
    return {}
res=json.load(open('cands2.json')) if os.path.exists('cands2.json') else {}
for term in sys.argv[1:]:
    d=q(dict(action='query',format='json',generator='search',gsrsearch=term+' filetype:bitmap',gsrnamespace=6,gsrlimit=30,prop='imageinfo',iiprop='url|extmetadata|size',iiurlwidth=1280))
    for p in d.get('query',{}).get('pages',{}).values():
        ii=p['imageinfo'][0];em=ii.get('extmetadata',{})
        res[p['title']]=dict(term=term,lic=em.get('LicenseShortName',{}).get('value',''),url=ii.get('thumburl'),w=ii['width'],h=ii['height'],artist=em.get('Artist',{}).get('value','')[:200],date=em.get('DateTimeOriginal',{}).get('value','')[:20])
    json.dump(res,open('cands2.json','w')); time.sleep(5)
print(len(res))
