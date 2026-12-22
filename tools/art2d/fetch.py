"""Downloads CC0 sources (ambientCG, Poly Haven) and OFL/Apache fonts (google/fonts). Data only."""
import os,sys,io,zipfile,urllib.request,urllib.parse,json
from concurrent.futures import ThreadPoolExecutor
R=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D=f'{R}/work/art2d/dl'; F=f'{R}/work/art2d/fonts'
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'asset-fetch/1.0'}),timeout=120).read()
ACG='GraffitiSet001 ChewingGum001 ChewingGum002 LeafSet005 LeafSet010 LeafSet024 LeafSet026 AsphaltDamageSet001 Leaking001 Leaking003 Leaking005 Leaking006 Leaking007 Leaking008 Leaking009 Leaking010A Leaking011B Leaking012A Leaking013B Leaking014A Leaking015B Leaking016C Leaking017A Leaking018B Leaking019C Tape002 TireTracks001 Smear001 Smear003 Smear005 Smear007 SurfaceImperfections003 SurfaceImperfections014 SurfaceImperfections016 Scratches003 Paper005 Rust004 Rust009 PaintedMetal006 Concrete034 Paper001 Paper003'.split()
PH='long_white_tiles square_tiles_02 concrete_floor_worn_001 damaged_plaster rusty_metal_02 cracked_concrete_wall concrete_wall_007 burned_ground_01 decrepit_wallpaper rough_plaster_broken plywood blue_metal_plate'.split()
FONTS='''ofl/cabin ofl/cabincondensed ofl/overpass ofl/firasans ofl/firasanscondensed ofl/hind ofl/anton ofl/bebasneue ofl/limelight ofl/abrilfatface ofl/playfairdisplay ofl/righteous ofl/monoton ofl/shrikhand ofl/oswald ofl/archivoblack ofl/archivonarrow ofl/alfaslabone ofl/bowlbyone ofl/courierprime apache/specialelite ofl/librebaskerville ofl/poiretone ofl/gravitasone ofl/titanone ofl/syncopate ofl/michroma ofl/barlowcondensed ofl/dmserifdisplay ofl/yesevaone ofl/chango ofl/caprasimo ofl/bagelfatone apache/ultra ofl/leaguegothic ofl/staatliches ofl/blackopsone ofl/stardosstencil ofl/sairastencilone ofl/allertastencil ofl/bigshouldersstencil apache/permanentmarker apache/rocksalt ofl/sedgwickavedisplay ofl/sedgwickave ofl/coveredbyyourgrace ofl/reeniebeanie ofl/nothingyoucoulddo ofl/homemadeapple ofl/caveatbrush ofl/knewave ofl/mansalva ofl/zeyada ofl/kolkerbrush ofl/eastseadokdo ofl/dokdo ofl/lacquer ofl/protestrevolution ofl/rubikspraypaint ofl/worksans ofl/spacegrotesk ofl/josefinsans ofl/italiana ofl/parisienne ofl/pinyonscript ofl/cormorantgaramond ofl/vt323 ofl/dseg ofl/climatecrisis ofl/rammettoone ofl/lilitaone ofl/fugazone ofl/racingsansone ofl/kaushanscript ofl/lobstertwo ofl/passionone'''.split()
def acg(a):
    d=f'{D}/{a}'
    if os.path.isdir(d) and os.listdir(d): return a,'ok'
    for r in('2K','1K'):
        try:
            z=zipfile.ZipFile(io.BytesIO(get(f'https://ambientcg.com/get?file={a}_{r}-JPG.zip'))); os.makedirs(d,exist_ok=True)
            for n in z.namelist():
                b=os.path.basename(n)
                if b.lower().endswith(('.jpg','.png')) : open(f'{d}/{b}','wb').write(z.read(n))
            return a,r
        except Exception as e: err=str(e)
    return a,'FAIL '+err
def ph(a):
    j=json.loads(get(f'https://api.polyhaven.com/files/{a}')); d=f'{D}/{a}'; os.makedirs(d,exist_ok=True)
    for k in('Diffuse','nor_gl','arm','Displacement'):
        if k in j and '2k' in j[k]:
            f=j[k]['2k'].get('jpg') or j[k]['2k']['png']; p=f'{d}/{k}.'+f['url'].split('.')[-1]
            if not os.path.exists(p): open(p,'wb').write(get(f['url']))
    return a,'ph'
def font(a):
    try:
        md=get(f'https://raw.githubusercontent.com/google/fonts/main/{a}/METADATA.pb').decode()
        import re
        out=[]
        for fn in re.findall(r'filename: "([^"]+)"',md):
            if 'Italic' in fn and 'playfair' not in a and 'cormorant' not in a: continue
            p=f'{F}/{fn}'; 
            if not os.path.exists(p): open(p,'wb').write(get(f'https://raw.githubusercontent.com/google/fonts/main/{a}/'+urllib.parse.quote(fn)))
            out.append(fn)
        return a,len(out)
    except Exception as e: return a,'FAIL '+str(e)
os.makedirs(D,exist_ok=True); os.makedirs(F,exist_ok=True)
with ThreadPoolExecutor(12) as ex:
    fs=[ex.submit(acg,a) for a in ACG]+[ex.submit(ph,a) for a in PH]+[ex.submit(font,a) for a in FONTS]
    for f in fs:
        try: print(*f.result(),end=' | ')
        except Exception as e: print('ERR',e)
