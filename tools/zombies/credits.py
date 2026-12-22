"""credits.py — writes credits/zombies.json from the licence headers of the MakeHuman packs actually used"""
import zipfile,glob,json,re,os
R=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
USE={'mindfront_male_trousers_1':'runner/burnt trousers','mindfront_male_trousers_2':'brute trousers','punkduck_male_classic_jeans':'teen/crawler jeans','punkduck_female_tight_jeans':'coat jeans','elvs_male_shirt_untucked_bd1':'medic tunic base','elvs_hooded_sweat_jacket1':'teen hoodie','elvs_male_athletic_tank1':'burnt/crawler tank top','mindfront_cardigan_long_open_front':'coat (woman in coat)','mindfront_knitted_sweater_01':'coat sweater','toigo_camisole_dress_with_full_skirt':'screamer dress','elvs_crude_t-shirt_male':'brute T-shirt','toigo_wool_pants':'medic trousers','punkduck_comfortable_sneakers':'medic shoes','punkduck_tennis_shoes':'teen shoes','mindfront_shoes_oxford_female':'coat shoes','mindfront_shoes_biker_boots_male':'worker/brute boots','jartur69_middleage_slavic_male_with_genitals_and_beard':'runner skin detail source','mindfront_skin_male_african_middleage':'worker skin detail source'}
L=[dict(title='100STYLE motion capture dataset',author='Ian Mason, Sebastian Starke, Taku Komura',licence='CC-BY-4.0',source='https://zenodo.org/records/8127870',usedFor='shamble/walk/run/idle/turn clips (retargeted, retimed, posture-modified, looped)'),
 dict(title='CMU Graphics Lab Motion Capture Database',author='Carnegie Mellon University (NSF EIA-0196217)',licence='Free to use and modify, incl. in commercial products; the data itself may not be resold',source='http://mocap.cs.cmu.edu (BVH conversion: https://github.com/una-dinosauria/cmu-mocap)',usedFor='getup, fall, crawl, attack and reaction clip sources (retargeted, edited, blended)'),
 dict(title='MakeHuman base mesh, morph targets and system assets',author='MakeHuman team / makehumancommunity.org',licence='CC0-1.0',source='http://www.makehumancommunity.org',usedFor='body mesh and morphs, skin detail sources, eyes, teeth, tongue, eyebrows, suit, work suit, dress shoes, hair coverage regions (all re-sculpted, re-atlased and repainted)')]
for z in sorted(glob.glob(R+'/work/zombies/src/mh/*.zip')):
    Z=zipfile.ZipFile(z)
    for n in Z.namelist():
        if n.startswith('packs/') and n.endswith('.json'):
            for k,v in json.loads(Z.read(n)).items():
                if k in USE and isinstance(v,dict):
                    lic=v.get('license',''); h=[m for m in Z.namelist() if '/'+k+'/' in m and m.endswith('.mhclo')]; hl=''
                    if h: m=re.search(r'licen[cs]e\s+(.+)',Z.read(h[0]).decode('utf8','ignore')); hl=m.group(1).strip() if m else ''
                    ver=re.search(r'[34]\.0',hl); assert 'NC' not in (lic+hl).upper(),(k,lic,hl)
                    L.append(dict(title=k.split('_with_')[0] if 'jartur' in k else k,author=v['author']+(f" (original: {v['original_author']})" if v.get('original_author') else ''),licence=('CC0-1.0' if 'CC0' in lic.upper() else lic+('-'+ver.group(0) if ver else '')),source=v.get('source',''),usedFor=USE.pop(k)+' (modified: refitted, decimated, torn, repainted)')); print(k,'|',lic,'|',hl,'|',v.get('source'))
print('MISSING',list(USE)); json.dump(L,open(R+'/credits/zombies.json','w'),indent=1,ensure_ascii=False)
