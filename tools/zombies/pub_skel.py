"""writes public/assets/zombies/skeleton.json"""
import sys; sys.path.insert(0,__file__.rsplit('/',1)[0]); from zcore import *
P,E=shared(); r={'hips':.15,'spine':.14,'spine1':.145,'spine2':.155,'neck':.06,'head':.095,'arm':.052,'forearm':.042,'hand':.04,'upleg':.08,'leg':.056,'foot':.042,'toe':.035,'shoulder':.06}
z={'head':'head','jaw':'head','neck':'head','hips':'gut','spine':'gut','spine1':'chest','spine2':'chest','shoulder':'chest','arm':'arm','forearm':'arm','hand':'arm','upleg':'leg','leg':'leg','foot':'leg','toe':'leg'}
o=[]
for i,n in enumerate(J):
    k=n[2:] if n[:2] in('l_','r_') else n; o.append({'name':n,'parent':PAR[n],'pos':[round(float(x),5) for x in P[i]],'tail':[round(float(x),5) for x in E[i]],**({'radius':r[k]} if k in r else {})})
json.dump({'height':1.78,'facing':'+Z','up':'+Y','joints':o},open(R+'/public/assets/zombies/skeleton.json','w'),indent=0)
