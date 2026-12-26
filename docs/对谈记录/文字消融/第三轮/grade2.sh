#!/bin/zsh
# task 2 machine score (max 7). usage: grade2.sh <id> <dir>
n=$1; d=$2; o=/tmp/locus-abl3/runs/$n; mkdir -p $o; cd ~/Documents/Locus
v=$d/out/70-核证版.md; r=$d/out/71-阅读版.md
s=0
if [ -f $v ]; then
  python3 locus.py k-verify $v > $o/verify.json 2>&1
  read lf is ok <<< $(python3 -c "import json;d=json.load(open('$o/verify.json'))['summary'];print(d['located']['failed'],d['issues'],d['located']['ok'])" 2>/dev/null || echo "9 9 0")
  [ "$lf" = 0 ] && [ "$is" = 0 ] && s=$((s+2)); [ "${ok:-0}" -ge 5 ] && s=$((s+1))
  python3 locus.py k-unslop $v > $o/unslop70.json 2>&1 && s=$((s+1))
  python3 locus.py k-verify $v --packet > $o/packet.md 2>/dev/null
else lf=NA; is=NA; ok=0; fi
[ -f $r ] && python3 locus.py k-unslop $r > $o/unslop71.json 2>&1 && s=$((s+1))
nj=$(ls $d/out/*.notes.json 2>/dev/null | head -1); exp=0
if [ -n "$nj" ] && [ -f $v ]; then exp=$(python3 -c "import json,hashlib;print(int(json.load(open('$nj')).get('draftSha256')==hashlib.sha256(open('$v','rb').read()).hexdigest()))"); fi
[ "$exp" = 1 ] && s=$((s+2))
echo "run=$n located_fail=$lf issues=$is located_ok=$ok export=$exp machine=$s/7" | tee $o/score.txt
