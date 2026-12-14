#!/usr/bin/env bash
# Per-slate build: bash br/build/run_group.sh <draft group>. Reads br/input/groups/<group>.json (saved from a DraftKings room by the extension)
# and writes br/g/<group>/data.json + version.json. The Sunday main build (run.sh, br/data.json) is untouched.
set -euo pipefail
G="$1"; cd "$(dirname "$0")"; BR="$(cd .. && pwd)"; W="$(mktemp -d)"
cp -r tools wk obs "$W"/
python3 group_input.py "$BR/input/groups/$G.json" "$BR/data.json" "$BR/input/build.json" "$W"
export BR_ROOT="$W" BR_CFG="$W/cfg.json"
VER="$(TZ=America/New_York date +%Y-%m-%dT%H%M)"; BUILT="$(TZ=America/New_York date '+%b %-d %-I:%M %p')"
(cd "$W/tools" && python3 foundation2.py ../sheet.tsv ../calls.json ../adp.json)
# Field shapes by lobby size: br/input/shapes/seats<N>.json refits e for every slate with N seats; the fitted value is kept in br/g/<group>/fitshapes.json.
S="$(python3 -c "import json;print(json.load(open('$BR/input/groups/$G.json')).get('seats') or 6)")"; TG="$BR/input/shapes/seats$S.json"; KF="$BR/g/$G/fitshapes.json"
if [ -f "$TG" ]; then
  [ -f "$KF" ] && python3 -c "import json;f=json.load(open('$W/obs/fit.json'));f.update(json.load(open('$KF')));json.dump(f,open('$W/obs/fit.json','w'))"
  (cd "$W/wk" && python3 ../tools/fitshapes.py "$TG" ../obs/fit.json)
  mkdir -p "$BR/g/$G"; python3 -c "import json;f=json.load(open('$W/obs/fit.json'));json.dump({k:f[k] for k in ('e','shp_at','shp_err','shp_n') if k in f},open('$KF','w'))"
fi
# Real opponents for this slate (br/input/realfield/<group>.json, sent by the extension) go into the field.
[ -f "$BR/input/realfield/$G.json" ] && cp "$BR/input/realfield/$G.json" "$W/wk/real.json"
(cd "$W/wk" && python3 calib.py && python3 sim2.py > sim2.log && python3 prep.py && python3 merge.py data.json "$VER" "$BUILT")
mkdir -p "$BR/g/$G"; cp "$W/out.json" "$BR/g/$G/data.json"; printf '{"version": "%s"}' "$VER" > "$BR/g/$G/version.json"
echo "built group $G $VER"
