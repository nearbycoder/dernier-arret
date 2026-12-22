"""Atlas layout shared by geometry and texture painter. name -> (atlas, x px, y px from top, width m, height m, px per m). All atlases ≤ 2048².
Side walls / floor / ceiling repeat a 4 m bay module (door at u=2, windows at u=.64/3.36) in two variants; unique graffiti + blood live in `dec` (alpha-masked overlays)."""
import os
SIZE={'ext':2048,'ext2':2048,'int':2048,'floor':2048,'seat':2048,'trim':2048,'glass':2048,'dec':2048,'nose':2048,'nosef':2048}
R={
 'nose0':('nose',8,40,1.86,3.60,540),'nose1':('nose',1032,40,1.86,3.60,540),'nosef':('nosef',40,8,2.42,2.70,750), # car B crush zone: unrolled half shells (u along the car, v = perimeter from the sill), front plate
 'side0':('ext',6,8,4.,2.22,456),'side1':('ext',6,1030,4.,2.22,456),
 'front':('ext2',8,8,2.42,2.70,400),'end':('ext2',1000,8,2.42,2.70,400),
 **{f'door{i}':('ext2',8+i*324,1098,.65,1.98,474) for i in range(4)}, **{f'doorin{i}':('ext2',1304+i*324,1098,.65,1.98,474) for i in range(2)},
 'wall0':('int',8,8,4.,1.98,506),'wall1':('int',8,1034,4.,1.98,506),
 'floor0':('floor',8,8,4.,2.24,506),'ceil':('floor',8,1156,4.,1.2,506),
 **{f'cush{i}':('seat',8+i*508,8,.5,.5,1000) for i in range(4)}, **{f'back{i}':('seat',8+i*508,520,.5,.5,1000) for i in range(4)},
 'shell':('seat',8,1032,1.,1.,1000),'vinyl':('seat',1016,1032,1.,1.,1000),
 'map0':('trim',8,8,1.3,.21,1550),'map1':('trim',8,342,1.3,.21,1550),
 'console':('trim',8,676,1.0,.36,1000),'panelbox':('trim',1016,676,.42,.9,900),
 'dest':('trim',8,1044,.62,.16,1500),
 'sticker0':('trim',1420,676,.16,.16,1500),'sticker1':('trim',1670,676,.16,.16,1500),'sticker2':('trim',1420,926,.30,.10,1500),'sticker3':('trim',1420,1086,.30,.10,1500),
 'num':('trim',1420,1246,.36,.10,1500),'alarm':('trim',1420,1406,.14,.20,1500),'grille':('trim',8,1300,.6,.3,1200),'grille2':('trim',740,1300,.5,.3,1200),
 'poster0':('trim',8,1672,.36,.24,1500),'poster1':('trim',560,1672,.36,.24,1500),'news':('trim',1112,1672,.38,.28,1200),'panelsq':('trim',1650,1640,.3,.3,1200),
 **{f'pane{i}':('glass',8+(i%2)*1020,8+(i//2)*820,1.2,.96,840) for i in range(4)}, 'pside':('glass',8,1648,.6,.45,840),
 'drag0':('dec',8,8,5.0,.72,404),'drag1':('dec',8,308,5.0,.72,404),'pool0':('dec',8,610,1.2,.95,420),'pool1':('dec',524,610,1.2,.95,420),'hand0':('dec',1040,610,.60,.44,900),'hand1':('dec',1590,610,.49,.44,900),
 'graf0':('dec',8,1020,2.15,.82,470),'graf1':('dec',1030,1020,2.1,.82,470),'graf2':('dec',8,1420,1.4,.62,470),'graf3':('dec',680,1420,1.2,.62,470),'roundel':('dec',1262,1420,.24,.24,900),'cnum':('dec',1490,1420,.40,.13,900),'splat0':('dec',1262,1650,.42,.42,900),'splat1':('dec',1654,1650,.42,.42,900),
}
def uv(name,u,v,flipu=False):
    """u right, v UP in metres inside the region → blender UV"""
    a,x,y,w,h,p=R[name]; S=SIZE[a]
    if flipu: u=w-u
    return (x+u*p)/S,1-(y+(h-v)*p)/S
def bay(y,sd,inside=False):
    """car-local y on side sd → (variant, u) of the 4 m module, never mirrored for the viewer. y must lie in one segment"""
    import numpy as np
    Y=np.asarray(y)*sd; k=int(np.clip(np.floor((np.mean(Y)+8)/4),0,3)); u=Y+8-4*k; return k%2,(4-u if inside else u)
SEG=[(-8,-4),(-4,0),(0,4),(4,8)]
