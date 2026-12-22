"""Encode work/audio/out/<bank>/*.wav -> opus/flac and pack one .pak per bank + manifest.json. Also writes credits/audio.json from the sources each bank really used."""
import sys,os,json,struct,subprocess,hashlib,glob,re
from concurrent.futures import ThreadPoolExecutor
R=os.path.abspath(os.path.join(os.path.dirname(__file__),'../..')); O=R+'/work/audio/out'; P=R+'/public/assets/audio'; FF=R+'/tools/ffmpeg'; C=R+'/work/audio/cache/enc'; os.makedirs(P,exist_ok=True); os.makedirs(C,exist_ok=True)
def enc(p,codec,kbps):
    b=open(p,'rb').read(); h=hashlib.md5(b+f'{codec}{kbps}'.encode()).hexdigest(); f=f'{C}/{h}.{"flac" if codec=="flac" else "ogg"}'
    if not os.path.exists(f):
        a=['-c:a','flac','-sample_fmt','s16','-compression_level','8'] if codec=='flac' else ['-c:a','libopus','-b:a',f'{kbps}k','-vbr','on','-application','audio','-frame_duration','20']
        subprocess.run([FF,'-v','error','-y','-i',p,'-map_metadata','-1',*a,f+'.tmp.'+f[-4:].strip('.')],check=True); os.replace(f+'.tmp.'+f[-4:].strip('.'),f)
    return open(f,'rb').read()
CORE={'guns','foley','ui','ir'}; banks=[]; used={}
def pack(name,groups,d):
    fs=[(k,f) for k,g in groups.items() for f in g['files']]
    with ThreadPoolExecutor(3) as ex: data=list(ex.map(lambda kf:enc(f'{d}/{kf[1]}',groups[kf[0]]['codec'],groups[kf[0]]['kbps']),fs))
    blob=b'';j={}
    for (k,f),b in zip(fs,data):
        g=groups[k]; e=j.setdefault(k,dict(lu=g['lu'],ch=g['ch'],clips=[],**({'loop':1} if g.get('loop') else {}))); e['clips'].append([len(blob),len(b),g['dur'][len(e['clips'])]]); blob+=b
    h=json.dumps(j,separators=(',',':')).encode(); h+=b' '*(-len(h)%4); out=b'DAPK'+struct.pack('<I',len(h))+h+blob; open(f'{P}/{name}.pak','wb').write(out); banks.append(dict(name=name,url=name+'.pak',bytes=len(out),**({'core':1} if name in CORE else {}))); print(f'{name}: {len(j)} groups {len(fs)} clips {len(out)/1e6:.2f} MB')
for n in ('guns','foley','ui','zombies','world','music'):
    f=f'{O}/{n}/bank.json'
    if not os.path.exists(f): print('missing',n); continue
    b=json.load(open(f)); [b['groups'].pop(k,None) for k in ('alarm_pulse',)]; pack(n,b['groups'],f'{O}/{n}')
    for s in b['sources']: used.setdefault(s,set()).add(n)
info=json.load(open(O+'/ir/info.json')); pack('ir',{'ir_'+z:dict(files=[z+'.wav'],lu=0,kbps=0,codec='flac',ch=2,dur=[v['seconds']]) for z,v in info.items()},O+'/ir')
m=json.load(open(O+'/music/meta.json')) if os.path.exists(O+'/music/meta.json') else dict(eighth=7280,bar=87360,bars=16)
v=hashlib.md5(b''.join(open(f'{P}/{b["url"]}','rb').read() for b in banks)).hexdigest()[:10]
json.dump(dict(version=v,banks=banks,music={k:m[k] for k in ('eighth','bar','bars')}),open(P+'/manifest.json','w'),indent=1)
USE=dict(guns='weapon shots (layered)',foley='reload/casing/impact/gore/footstep foley',ui='interface, reward and player-body sounds',zombies='zombie voices (heavily processed)',world='station ambience, explosions',music='score percussion/texture layers')
cr=[]
for s in sorted(used):
    f=f'{R}/work/audio/raw/{s}.json'
    if os.path.exists(f): d=json.load(open(f)); assert d['licence'] in ('CC0 1.0','CC-BY 3.0','CC-BY 4.0'),d; cr.append(dict(title=d['title'],author=d['author'],licence=d['licence'],source=d['source'],usedFor='; '.join(USE[b] for b in sorted(used[s]))+' - edited, layered and processed'))
cr.append(dict(title='SIWIS French speech synthesis database (voice "siwis" for Piper)',author='P.-E. Honnet, A. Lazaridis, P. N. Garner, J. Yamagishi',licence='CC-BY 4.0',source='https://datashare.ed.ac.uk/handle/10283/2353',usedFor='station announcements (synthesised with Piper, then degraded to a broken loudspeaker)'))
os.makedirs(R+'/credits',exist_ok=True); json.dump(cr,open(R+'/credits/audio.json','w'),indent=1,ensure_ascii=False); print(len(cr),'credited sources',f'total {sum(b["bytes"] for b in banks)/1e6:.1f} MB')
