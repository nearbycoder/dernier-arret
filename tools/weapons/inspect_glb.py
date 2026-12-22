import sys,json,struct
for f in sys.argv[1:]:
    b=open(f,'rb').read(); jl=struct.unpack_from('<I',b,12)[0]; j=json.loads(b[20:20+jl])
    print('=====',f.split('/')[-1],len(b)//1000,'KB nodes',len(j['nodes']),'skins',[len(s['joints']) for s in j.get('skins',[])])
    for m in j['meshes']: print('  mesh',m['name'],[(p.get('material'),j['accessors'][p['attributes']['POSITION']]['count'],j['accessors'][p['indices']]['count']//3) for p in m['primitives']])
    for i,m in enumerate(j['materials']): print('  mat',i,m['name'],{k:v for k,v in m.items() if k!='name'})
    print('  images',[(i.get('name'),i.get('mimeType')) for i in j.get('images',[])])
    for a in j['animations']:
        mx=max(j['accessors'][s['input']]['max'][0] for s in a['samplers']); print('  anim',a['name'],len(a['channels']),'dur',mx,'frames@30',mx*30,'@24',mx*24)
