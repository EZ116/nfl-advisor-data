#!/usr/bin/env bash
# Rebuilds the Battle Royale data from br/input/build.json (pasted projections, sit chances, logged ADP) and writes br/data.json + br/version.json.
set -euo pipefail
cd "$(dirname "$0")"; export BR_ROOT="$PWD"
cp ../data.json data.json
python3 - <<'PY'
import json
import sys;sys.path.insert(0,'.');import sheet_src
I=json.load(open('../input/build.json'))
with open('sheet.tsv','w') as f:
    f.write('Player\tPos\tTeam\tOpp\tDK Proj\tDK Ceiling\tSlate\n')
    if sheet_src.available():   # the one shared sheet (all slates) + player overrides; Sunday keeps the Main rows
        A={'LA':'LAR'};fx=lambda o:('@' if o.startswith('@') else '')+A.get(o.lstrip('@'),o.lstrip('@'))
        for x in sheet_src.rows():
            if x['sl']=='Main' and x['p'] in('QB','RB','WR','TE'):f.write('\t'.join([x['n'],x['p'],A.get(x['t'],x['t']),fx(x['o']),x['m'],x['ce']])+'\tMain\n')
    else:
        for r in I['sheet']:f.write('\t'.join(str(x) for x in r[:6])+'\tMain\n')
# ADP check: a paste made from another slate's room carries that slate's ADP. If under half of the logged players are in this
# build's DraftKings pool (data.json dkpool), use the saved Sunday log (input/adp_sunday.json) instead, so the Sunday field never
# drafts from another slate. A paste that passes and is at least as new as the saved log becomes the new saved log.
import os
AD=I['adp'];_pool={str(p[0]) for p in json.load(open('../data.json'))['dkpool']};_m=sum(1 for k in AD if k in _pool)
_sv=json.load(open('../input/adp_sunday.json')) if os.path.exists('../input/adp_sunday.json') else None
if AD and _m<0.5*len(AD):
    if _sv:AD=_sv['adp'];print('ADP log has %d of %d players in the Sunday pool (group %s): using the saved Sunday log instead'%(_m,len(I['adp']),I.get('group')))
elif AD and (not _sv or (I.get('adpAt') or 0)>=(_sv.get('adpAt') or 0)):
    json.dump(dict(group=I.get('group'),adpAt=I.get('adpAt'),adp=AD,note='Last Sunday ADP log that passed the check in run.sh; used when a paste is from another slate.'),open('../input/adp_sunday.json','w'),separators=(',',':'))
json.dump(I.get('calls',{}),open('calls.json','w'));json.dump(dict(adp=AD),open('adp.json','w'))
PY
VER="$(TZ=America/New_York date +%Y-%m-%dT%H%M)"; BUILT="$(TZ=America/New_York date '+%b %-d %-I:%M %p')"
(cd tools && python3 foundation2.py ../sheet.tsv ../calls.json ../adp.json)
# Field shapes: a standings target for 6-seat lobbies (br/input/shapes/seats6.json, from the extension or tools/standings_shapes.py) refits e once per target.
[ -f ../input/shapes/seats6.json ] && (cd wk && python3 ../tools/fitshapes.py ../../input/shapes/seats6.json ../obs/fit.json)
# Real opponents: finished opponent rosters from recorded Sunday rooms (br/input/realfield/sunday.json, sent by the extension) go into the field when they are this slate's.
python3 -c "import json,os;f='../input/realfield/sunday.json';d=json.load(open(f)) if os.path.exists(f) else None;g=json.load(open('../data.json')).get('group');ok=d and str(d.get('group'))==str(g);json.dump(d,open('wk/real.json','w')) if ok else (os.path.exists('wk/real.json') and os.remove('wk/real.json'));print('real opponent rosters:',len(d['rosters']) if ok else 0)"
(cd wk && python3 calib.py && python3 sim2.py > sim2.log && python3 prep.py && python3 merge.py data.json "$VER" "$BUILT")
cp out.json ../data.json; printf '{"version": "%s"}' "$VER" > ../version.json
echo "built $VER"
