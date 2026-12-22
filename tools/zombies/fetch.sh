#!/bin/bash
# fetch third-party sources in parallel
cd "$(dirname "$0")/../.."; S=work/zombies/src
U='https://zenodo.org/records/8127870/files/100STYLE.zip?download=1'
get(){ python3 tools/zombies/zipget.py "$U" get "$1" $S/style > work/zombies/cache/z_$2.log 2>&1; }
get '^100STYLE/(Zombie)/' a & get '^100STYLE/(DragLeftLeg|DragRightLeg|Drunk)/.*_(FW|FR|ID|TR1|TR2|TR3).bvh' b &
get '^100STYLE/(LimpLeft|LimpRight|OnToesCrouched|Heavyset)/.*_(FW|FR|ID|TR1).bvh' c &
get '^100STYLE/(WhirlArms|BentForward|OnToesBentForward|Lunge|WildArms|Rushed|Dinosaur|Old|Stiff|Depressed|LeanLeft|Swat|Roadrunner|Angry|InTheDark)/.*_(FW|FR|ID).bvh' d &
get '^100STYLE/(Dataset_List|Frame_Cuts).csv' e &
B=https://files2.makehumancommunity.org/asset_packs
for p in "$@"; do ( z=$S/mh/$p.zip; [ -s $z ] || curl -sL -m 1500 -o $z "$B/$p/${p}_cc0.zip"; echo $p $(stat -f %z $z) ) & done
[ -d $S/mpfb/repo ] || git clone -q --depth 1 https://github.com/makehumancommunity/mpfb2 $S/mpfb/repo &
wait; echo done
