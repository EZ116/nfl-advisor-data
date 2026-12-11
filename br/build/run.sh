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
# ADP check: a paste made from another slate's room carries that slate's ADP. If under half of the logged players are in the
# last Sunday pool, use the saved Sunday log (input/adp_sunday.json) instead, so the Sunday field never drafts from another slate.
AD=I['adp'];_pool={str(x['id']) for x in json.load(open('../data.json'))['players']};_m=sum(1 for k in AD if k in _pool)
if AD and _m<0.5*len(AD):
    import os
    if os.path.exists('../input/adp_sunday.json'):
        AD=json.load(open('../input/adp_sunday.json'))['adp'];print('ADP log has %d of %d players on the Sunday slate (group %s): using the saved Sunday log instead'%(_m,len(I['adp']),I.get('group')))
json.dump(I.get('calls',{}),open('calls.json','w'));json.dump(dict(adp=AD),open('adp.json','w'))
PY
VER="$(TZ=America/New_York date +%Y-%m-%dT%H%M)"; BUILT="$(TZ=America/New_York date '+%b %-d %-I:%M %p')"
(cd tools && python3 foundation2.py ../sheet.tsv ../calls.json ../adp.json)
(cd wk && python3 calib.py && python3 sim2.py > sim2.log && python3 prep.py && python3 merge.py data.json "$VER" "$BUILT")
cp out.json ../data.json; printf '{"version": "%s"}' "$VER" > ../version.json
echo "built $VER"
