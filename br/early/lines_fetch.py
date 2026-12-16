"""Refresh br/review/lines.csv for one week from ESPN's public scoreboard odds.
Usage: python br/early/lines_fetch.py [week]   (default: week in br/review/latest.json)
Rows for other weeks are kept. A game with no posted odds keeps its old row."""
import csv, json, os, sys, urllib.request, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REV = os.path.join(ROOT, 'br', 'review')
FIX = {'WSH': 'WAS'}
wk = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1] else json.load(open(os.path.join(REV, 'latest.json')))['week']
yr = datetime.date.today().year if datetime.date.today().month > 2 else datetime.date.today().year - 1
url = f'https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?seasontype=2&week={wk}&dates={yr}'
d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30))
stamp = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-5))).strftime('%b %d %-I:%M %p ET')
new = {}
for ev in d.get('events', []):
    c = ev['competitions'][0]
    side = {x['homeAway']: FIX.get(x['team']['abbreviation'], x['team']['abbreviation']) for x in c['competitors']}
    od = (c.get('odds') or [{}])[0]
    tot, det = od.get('overUnder'), (od.get('details') or '').strip()
    if tot is None or not det: continue
    if det.upper() in ('EVEN', 'PK', 'PICK'): hs = 0.0
    else:
        fav, num = det.rsplit(' ', 1); fav = FIX.get(fav, fav); num = abs(float(num))
        if fav == side['home']: hs = -num
        elif fav == side['away']: hs = num
        else: continue
    new[(side['away'], side['home'])] = [str(wk), side['away'], side['home'], f'{hs:g}', f'{float(tot):g}', f'ESPN {stamp}']
p = os.path.join(REV, 'lines.csv')
rows = list(csv.reader(open(p))) if os.path.exists(p) else [['week', 'away', 'home', 'home_spread', 'total', 'note']]
head, body = rows[0], rows[1:]
out, seen = [], set()
for r in body:
    k = (r[1], r[2])
    if r[0] == str(wk) and k in new: out.append(new[k]); seen.add(k)
    else: out.append(r)
out += [v for k, v in new.items() if k not in seen]
csv.writer(open(p, 'w', newline=''), lineterminator='\n').writerows([head] + out)
print(f'Week {wk}: {len(new)} games with odds, {len(seen)} updated, {len(new) - len(seen)} added')
for v in new.values(): print(' ', ','.join(v[1:5]))
