"""sheet.py out.jpg cols cell file...  labelled contact sheet; label = basename"""
import sys,os,json
from PIL import Image,ImageDraw
out,cols,cell=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); F=sys.argv[4:]
rows=(len(F)+cols-1)//cols; im=Image.new('RGB',(cols*cell,rows*(cell+14))); d=ImageDraw.Draw(im)
for i,f in enumerate(F):
    x,y=(i%cols)*cell,(i//cols)*(cell+14); im.paste(Image.open(f).convert('RGB').resize((cell,cell)),(x,y)); d.text((x+2,y+cell+1),os.path.basename(f).rsplit('.',1)[0][:int(cell/6)],fill=(255,255,0))
im.save(out,quality=88)
