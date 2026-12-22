"""Damage/state tables. Keys: (side ±1 in car-local x, index). Local cab end = +y."""
def cfgA():
    # Car A is rotated 180° on export: local +x = game west (trench), local -x = game east platform. local y=+6 → game z=+6 (cab/south).
    d={(sd,i):(1,1) for sd in(1,-1) for i in range(4)}
    d[(1,0)]=(0,0); d[(1,3)]=(.5,1); d[(-1,1)]=(1,.22); d[(-1,3)]=(1,1); d[(1,2)]=(1,.82)
    w={(1,0):'intact',(1,1):'dirty',(1,2):'broken',(1,3):'cracked',(1,4):'dirty',(1,5):'intact',(-1,0):'cracked',(-1,1):'intact',(-1,2):'dirty',(-1,3):'broken',(-1,4):'intact',(-1,5):'cracked'}
    return dict(wreck=False,cabopen=False,ws='cracked',doors=d,wins=w,vent={(1,0):1.,(-1,1):.6,(-1,4):1.,(1,5):.3},bays={(1,1):'bench'},sdown={(1,0,1),(-1,2,-1),(1,2,-1)},poles={},rails={},bogies=(-4.8,4.8),
      lights={(1,0):'dead',(1,1):'lit',(1,2):'hang_dead',(1,3):'lit',(1,4):'dead',(1,5):'flicker',(1,6):'lit',(-1,0):'lit',(-1,1):'dead',(-1,2):'lit',(-1,3):'bare_dead',(-1,4):'bare_lit',(-1,5):'dead',(-1,6):'dead'},nogrille=(1,))
def cfgB():
    d={(sd,i):(1,1) for sd in(1,-1) for i in range(4)}; d[(1,1)]=(0,.18); d[(-1,2)]=(.12,0); d[(-1,1)]=(.55,1); d[(1,3)]=(0,0); d[(-1,3)]=(0,.05); d[(1,0)]=(1,.3)
    w={(sd,i):'broken' for sd in(1,-1) for i in range(6)}; w[(1,0)]='cracked'; w[(-1,1)]='cracked'; w[(1,3)]='shards'; w[(-1,4)]='shards'; w[(1,5)]='shards'; w[(1,2)]='shards'; w[(-1,2)]='dirty'; w[(-1,5)]='shards'
    return dict(wreck=True,L=.3,cabopen=True,cabside=1,ws='broken',doors=d,wins=w,bays={(-1,1):'bench',(1,2):'pair'},noseat={(1,2,1),(-1,2,-1),(-1,0,-1)},tilt={(1,1,1):(0,0,17,.05,.10,.0),(1,1,-1):(-14,6,-9,.0,-.04,.05),(-1,0,1):(28,0,14,-.04,.02,.10),(1,0,-1):(0,-2,-7,.05,0,.03),(-1,2,1):(-34,8,20,-.05,-.06,.13),(1,2,-1):(18,0,-13,.05,.06,.08)},sdown={(1,0,1)},poles={(1,1,1):False,(-1,2,-1):False,(1,2,-1):'bent',(-1,0,1):'bent',(1,0,1):'bent'},rails={(1,2):.16,(-1,2):.1},bogies=(-4.8,),
      lights={(1,0):'dead',(1,1):'hang_dead',(1,2):'gone',(1,3):'drop_bare',(1,4):'gone',(1,5):'hang_dead',(1,6):'gone',(-1,0):'hang_dead',(-1,1):'dead',(-1,2):'drop_bare',(-1,3):'gone',(-1,4):'hang_dead',(-1,5):'gone',(-1,6):'gone'},nogrille=(1,3,5,-1),nomap={(1,2):1,(1,3):1,(-1,3):1})
