import sys,json,struct,io
from PIL import Image
def base(f):
    b=open(f,'rb').read(); l=struct.unpack_from('<I',b,12)[0]; j=json.loads(b[20:20+l]); B=b[28+l:]; m=j['materials'][0]['pbrMetallicRoughness']['baseColorTexture']['index']; im=j['images'][j['textures'][m]['source']]; v=j['bufferViews'][im['bufferView']]; o=v.get('byteOffset',0); return Image.open(io.BytesIO(B[o:o+v['byteLength']])).convert('RGB')
if __name__=='__main__':
    ns=sys.argv[2:]; im=Image.new('RGB',(480*len(ns),480))
    for i,n in enumerate(ns): im.paste(base(f'work/props/out/{n}.glb').resize((480,480)),(480*i,0))
    im.save(sys.argv[1],quality=90)
