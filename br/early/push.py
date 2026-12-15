# Push to BR: writes the reviewed early projections into Battle Royale's inputs.
# Input: the newest br/review/push/wkNN-<time>.json, committed by Eric from the review page's "Push to BR" button.
#   It holds only his edits ({week, made, edits:[{team, player, proj?, sit_pct?}]}); everything else comes from br/review/wkNN.json.
# Output (only when both guards pass): br/input/sheet.tsv (every slate) and build.json calls.sit, plus br/review/push/status.json.
# Guards: (1) BR's loaded Sunday draft pool (br/data.json dkpool) must be week NN's Sunday main slate, so week NN numbers never
#         land on last week's pool; (2) a sheet pasted after the push file was committed wins, so a real ETR sheet is never overwritten.
import glob, hashlib, json, os, subprocess, sys
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
REV = os.path.join(ROOT, 'br', 'review'); PUSH = os.path.join(REV, 'push'); INP = os.path.join(ROOT, 'br', 'input')
STATUS = os.path.join(PUSH, 'status.json')
fx = lambda t: 'LAR' if t == 'LA' else t
out_code = lambda t: 'LA' if t == 'LAR' else t          # the pasted sheets write the Rams as LA


def commit_time(path):
    r = subprocess.run(['git', '-C', ROOT, 'log', '-1', '--format=%ct', '--', os.path.relpath(path, ROOT)], capture_output=True, text=True)
    return int(r.stdout.strip() or 0)


def status(**kw):
    kw['checked'] = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    old = json.load(open(STATUS)) if os.path.exists(STATUS) else {}
    if {k: v for k, v in old.items() if k != 'checked'} == {k: v for k, v in kw.items() if k != 'checked'}:
        print('status unchanged:', kw.get('state')); return False
    json.dump(kw, open(STATUS, 'w'), indent=1); print('status:', kw); return True


def main():
    files = sorted(glob.glob(os.path.join(PUSH, 'wk*-*.json')), key=lambda f: (commit_time(f), f))
    if not files: print('no push file'); return
    f = files[-1]; name = os.path.basename(f)
    P = json.load(open(f)); T = int(P['week'])
    old = json.load(open(STATUS)) if os.path.exists(STATUS) else {}
    if old.get('file') == name and old.get('state') in ('live', 'skipped'): print('already handled', name); return
    D = json.load(open(os.path.join(REV, f'wk{T}.json')))

    # guard 1: the loaded Sunday pool must be week T's Sunday main slate
    main_teams, slate = set(), {}
    for g in D['games']:
        day, tm = g['kick'].split(' ')[0], g['kick'].split(' ', 1)[1]
        h = int(tm.split(':')[0]) % 12 + (12 if tm.endswith('PM') else 0)
        sl = {'Thursday': 'Thursday', 'Saturday': 'Saturday', 'Monday': 'Monday'}.get(day, 'Sunday' if h >= 20 else 'Main')
        for t in (g['away'], g['home']): slate[t] = sl
        if sl == 'Main': main_teams |= {fx(g['away']), fx(g['home'])}
    pool = {fx(p[3]) for p in json.load(open(os.path.join(ROOT, 'br', 'data.json')))['dkpool']}
    if pool != main_teams:
        status(file=name, week=T, state='waiting',
               note=f'Waiting for the Week {T} Sunday draft pool. Battle Royale still has a different pool loaded '
                    f'({len(pool)} teams, {len(pool & main_teams)} of them on the Week {T} Sunday slate). It goes in on the first check after that pool loads.')
        return
    # guard 2: a sheet pasted after this push wins
    if commit_time(os.path.join(INP, 'sheet.tsv')) > commit_time(f) and old.get('sheet_sha') != sha(os.path.join(INP, 'sheet.tsv')):
        status(file=name, week=T, state='skipped', note='A sheet was pasted after this push, so the pasted sheet stays.'); return

    E = {(e['team'], e['player']): e for e in P.get('edits', [])}
    opp = {}
    for g in D['games']: opp[g['away']] = '@' + out_code(g['home']); opp[g['home']] = out_code(g['away'])
    rows, sit, n_edit = [], {}, 0
    for g in D['games']:
        for t in g['teams']:
            for p in t['players']:
                e = E.get((t['team'], p['name']), {})
                pj = float(e['proj']) if e.get('proj') is not None else p['proj']
                st = float(e['sit_pct']) / 100 if e.get('sit_pct') is not None else p['sit']
                n_edit += bool(e)
                ce = (p['ceil'] or pj * 1.8) * (pj / p['proj'] if p['proj'] else 1)
                rows.append([p['name'], p['pos'], out_code(t['team']), opp[t['team']], f'{pj:.1f}', f'{ce:.1f}', slate[t['team']]])
                if st > 0: sit[p['name']] = round(min(st, 1), 2)
            for n in t['out']: sit[n] = 1
    rows.sort(key=lambda r: -float(r[4]))
    sp = os.path.join(INP, 'sheet.tsv')
    with open(sp, 'w') as fh:
        fh.write('Player\tPos\tTeam\tOpp\tDK Proj\tDK Ceiling\tSlate\n'); fh.writelines('\t'.join(r) + '\n' for r in rows)
    bp = os.path.join(INP, 'build.json'); B = json.load(open(bp))
    B.setdefault('calls', {})['sit'] = sit
    json.dump(B, open(bp, 'w'), separators=(',', ':'))
    status(file=name, week=T, state='live', sheet_sha=sha(sp), players=len(rows), edits=n_edit, sits=len(sit),
           note=f'Week {T} pushed to Battle Royale: {len(rows)} players, {n_edit} of your edits, {len(sit)} sit calls.')
    open(os.path.join(ROOT, '.br-push-wrote'), 'w').write('1')


def sha(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()


if __name__ == '__main__':
    main()
