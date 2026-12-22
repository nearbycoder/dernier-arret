"""texdump.py in.glb out.png — contact sheet of embedded images"""
import sys,json,struct,io
from PIL import Image
b=open(sys.argv[1],'rb').read(); n=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+n]); d=b[28+n:]; I=[]
for i in j['images']: v=j['bufferViews'][i['bufferView']]; I.append(Image.open(io.BytesIO(d[v['byteOffset']:v['byteOffset']+v['byteLength']])).convert('RGB').resize((640,640)))
c=4; S=Image.new('RGB',(640*c,640*((len(I)+c-1)//c))); [S.paste(x,(k%c*640,k//c*640)) for k,x in enumerate(I)]; S.save(sys.argv[2])
