"""Freesound helper (no login): search | get | verify.
  fs.py search 'query' ['query2' ...]      -> CC0 + CC-BY hits, most downloaded first
  fs.py get id id ...                      -> HQ ogg preview into work/audio/raw/<id>.ogg + meta json (licence read from its own page)
Only CC0 and CC-BY are accepted; anything else is refused at download time."""
import sys, re, json, html, urllib.parse, urllib.request, os, time
from concurrent.futures import ThreadPoolExecutor
R=os.path.abspath(os.path.join(os.path.dirname(__file__),'../..')); RAW=R+'/work/audio/raw'; os.makedirs(RAW,exist_ok=True)
def fetch(u,tries=4):
    for i in range(tries):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=40).read()
        except Exception as e:
            if i==tries-1: raise
            time.sleep(1.5*(i+1))
def search(q,n=15):
    f='license:("Creative Commons 0" OR "Attribution")'
    mx=None
    if '|' in q: q,mx=q.split('|'); f+=f' duration:[{mx}]'
    u='https://freesound.org/search/?'+urllib.parse.urlencode({'q':q,'f':f,'s':'Downloads (most first)'})
    try: h=fetch(u).decode('utf8','replace')
    except Exception as e: return q,[('ERR',str(e))]
    out=[]
    for b in re.split(r'(?=data-sound-id=")',h)[1:]:
        g=lambda k:(re.search(k+r'="([^"]*)"',b) or [0,''])[1]
        i=g('data-sound-id'); 
        if not i or any(o[0]==i for o in out): continue
        user=(re.search(r'/people/([^/"]+)/',b) or [0,'?'])[1]
        out.append((i,html.unescape(g('data-title')),round(float(g('data-duration') or 0),1),user))
    return q,out[:n]
def get(i):
    mp=f'{RAW}/{i}.json'; ap=f'{RAW}/{i}.ogg'
    if os.path.exists(mp) and os.path.exists(ap): return json.load(open(mp))
    # resolves to canonical page
    h=fetch(f'https://freesound.org/s/{i}/').decode('utf8','replace')
    lic=re.findall(r'https?://creativecommons\.org/(licenses/[a-z\-]+/[\d.]+|publicdomain/zero/[\d.]+)',h)
    lic=lic[0] if lic else '?'
    name={'publicdomain/zero/1.0':'CC0 1.0','licenses/by/4.0':'CC-BY 4.0','licenses/by/3.0':'CC-BY 3.0'}.get(lic)
    t=html.unescape((re.search(r'data-title="([^"]*)"',h) or [0,''])[1]); m=re.search(r'data-mp3="([^"]*)"',h)
    user=(re.search(r'/people/([^/"]+)/sounds/'+str(i),h) or [0,'?'])[1]
    if not name: return {'id':i,'title':t,'REFUSED':lic}
    u=m[1].replace('-lq.mp3','-hq.ogg'); open(ap,'wb').write(fetch(u))
    d={'id':str(i),'title':t,'author':urllib.parse.unquote(user),'licence':name,'source':f'https://freesound.org/people/{user}/sounds/{i}/','duration':float((re.search(r'data-duration="([^"]*)"',h) or [0,0])[1])}
    json.dump(d,open(mp,'w')); return d
if __name__=='__main__':
    c,a=sys.argv[1],sys.argv[2:]
    with ThreadPoolExecutor(5) as ex:
        if c=='search':
            for q,o in ex.map(search,a):
                print('##',q); print(' ; '.join(f'{x[0]} {x[1][:46]} {x[2]}s @{x[3]}' if len(x)>2 else str(x) for x in o))
        else:
            for d in ex.map(get,a): print(d['id'],d.get('licence') or 'REFUSED '+d['REFUSED'],d.get('duration'),d['title'],'@',d.get('author'))
