import json,re,sys
d=json.load(open('work/obja.json')); OK={'by','cc0','by-sa'}
for a in sys.argv[1:]:
    p=a.split('::'); pat=re.compile(p[0],re.I); mn=int(p[1]) if len(p)>1 else 300; lim=int(p[2]) if len(p)>2 else 10; usr=p[3] if len(p)>3 else None
    r=[(o['k'] or 0,u,o) for u,o in d.items() if o['l'] in OK and (o['f'] or 0)>=mn and pat.search(o['n'] or '') and (not usr or re.search(usr,o['u'] or '',re.I))]
    r.sort(key=lambda x:-x[0]); print('===',a)
    for k,u,o in r[:lim]: print(u,k,o['f'],o['n'][:45],'|',o['u'][:18],'|',o['d'][:60].replace('\n',' '))
