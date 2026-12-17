#!/usr/bin/env python3
"""Battle Royale early projections for the coming NFL week.

Reads:  br/early/etr/*.csv       ETR sheet history (one final sheet per week)
        br/early/sheets/*.tsv     archived copies of br/input/sheet.tsv (added by --archive)
        br/review/calls.csv       Eric's sit calls (week,player,team,sit_pct,share,note)
        br/review/lines.csv       optional line overrides (week,away,home,home_spread,total)
        nflverse stats, snap counts, play-by-play and schedule (downloaded)
Writes: br/review/wkNN.json and br/review/latest.json only. Never writes br/input/.
"""
import hashlib, argparse, io, json, os, re, shutil, subprocess, sys, unicodedata, urllib.request, warnings
from datetime import datetime, timezone, timedelta
import numpy as np, pandas as pd
warnings.filterwarnings('ignore')

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
EARLY = os.path.join(ROOT, 'br', 'early'); REVIEW = os.path.join(ROOT, 'br', 'review')
SEASON = 2026
NV = 'https://github.com/nflverse/nflverse-data/releases/download/'
URLS = {'stats': NV + f'stats_player/stats_player_week_{SEASON}.csv',
        'snaps': NV + f'snap_counts/snap_counts_{SEASON}.csv',
        'pbp': NV + f'pbp/play_by_play_{SEASON}.csv.gz',
        'games': 'https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv'}
PW = {'QB': .83, 'RB': .68, 'WR': .45, 'TE': .62}          # team-total power by position (BR build.py)
rat = lambda x: max(.7, min(1.3, x))
POS = ['QB', 'RB', 'WR', 'TE']
FEAT = {'QB': ['attempts', 'passing_air_yards', 'carries', 'rz_car', 'rz_tgt'],
        'RB': ['targets', 'receiving_air_yards', 'carries', 'rz_tgt', 'rz_car'],
        'WR': ['targets', 'receiving_air_yards', 'carries', 'rz_tgt', 'rz_car'],
        'TE': ['targets', 'receiving_air_yards', 'carries', 'rz_tgt', 'rz_car']}
fixt = lambda t: 'LAR' if t == 'LA' else t
ET = timezone(timedelta(hours=-5))


def norm(n):
    n = unicodedata.normalize('NFKD', str(n)).encode('ascii', 'ignore').decode().lower()
    n = re.sub(r"[\.\'\-’]", "", n); n = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", n)
    return re.sub(r"\s+", " ", n).strip()


def fetch(name, cache):
    path = os.path.join(cache, os.path.basename(URLS[name]))
    if not os.path.exists(path):
        req = urllib.request.Request(URLS[name], headers={'User-Agent': 'br-early'})
        with urllib.request.urlopen(req, timeout=180) as r, open(path, 'wb') as f: shutil.copyfileobj(r, f)
    return path


# ---------------------------------------------------------------- archive
def archive():
    """Copy br/input/sheet.tsv into br/early/sheets/<ET time of its last commit>.tsv if it is new."""
    src = os.path.join(ROOT, 'br', 'input', 'sheet.tsv')
    if not os.path.exists(src): return
    try:
        iso = subprocess.check_output(['git', '-C', ROOT, 'log', '-1', '--format=%cI', '--', 'br/input/sheet.tsv'], text=True).strip()
        when = datetime.fromisoformat(iso).astimezone(ET)
    except Exception:
        when = datetime.now(ET)
    d = os.path.join(EARLY, 'sheets'); os.makedirs(d, exist_ok=True)
    data = open(src, 'rb').read()
    st = os.path.join(ROOT, 'br', 'review', 'push', 'status.json')   # a sheet written by Push to BR is our own output, not an ETR sheet
    if os.path.exists(st) and json.load(open(st)).get('sheet_sha') == hashlib.sha256(data).hexdigest(): return
    old = sorted(os.listdir(d))
    if old and open(os.path.join(d, old[-1]), 'rb').read() == data: return
    out = os.path.join(d, when.strftime('%Y-%m-%dT%H%M') + '.tsv')
    open(out, 'wb').write(data); print('archived', os.path.relpath(out, ROOT))


# ---------------------------------------------------------------- data
def load(cache):
    g = pd.read_csv(fetch('games', cache)); g = g[(g.season == SEASON) & (g.game_type == 'REG')].copy()
    g['home_team'] = g.home_team.map(fixt); g['away_team'] = g.away_team.map(fixt)
    s = pd.read_csv(fetch('stats', cache), low_memory=False); s = s[s.season_type == 'REG'].copy()
    f = lambda c: s[c].fillna(0)
    s['dk'] = (f('passing_yards') * .04 + f('passing_tds') * 4 - f('passing_interceptions') + 3 * (f('passing_yards') >= 300)
               + f('rushing_yards') * .1 + f('rushing_tds') * 6 + 3 * (f('rushing_yards') >= 100)
               + f('receptions') + f('receiving_yards') * .1 + f('receiving_tds') * 6 + 3 * (f('receiving_yards') >= 100)
               - f('rushing_fumbles_lost') - f('receiving_fumbles_lost') - f('sack_fumbles_lost')
               + 2 * (f('passing_2pt_conversions') + f('rushing_2pt_conversions') + f('receiving_2pt_conversions')) + 6 * f('special_teams_tds'))
    s['team'] = s.team.map(fixt); s['key'] = s.player_display_name.map(norm)
    p = pd.read_csv(fetch('pbp', cache), low_memory=False,
                    usecols=['week', 'season_type', 'yardline_100', 'pass_attempt', 'rush_attempt', 'receiver_player_id', 'rusher_player_id', 'two_point_attempt'])
    p = p[(p.season_type == 'REG') & (p.yardline_100 <= 10) & (p.two_point_attempt != 1)]
    t = p[(p.pass_attempt == 1) & p.receiver_player_id.notna()].groupby(['week', 'receiver_player_id']).size().rename('rz_tgt')
    c = p[(p.rush_attempt == 1) & p.rusher_player_id.notna()].groupby(['week', 'rusher_player_id']).size().rename('rz_car')
    rz = pd.concat([t, c], axis=1).fillna(0); rz.index.names = ['week', 'player_id']
    s = s.merge(rz.reset_index(), on=['week', 'player_id'], how='left')
    for col in ['rz_tgt', 'rz_car', 'targets', 'receiving_air_yards', 'carries', 'attempts', 'passing_air_yards']: s[col] = s[col].fillna(0)
    s['pos'] = s.position.where(s.position.isin(POS)); s = s.dropna(subset=['pos'])
    sn = pd.read_csv(fetch('snaps', cache), low_memory=False); sn = sn[(sn.season == SEASON) & (sn.game_type == 'REG')].copy()
    sn['team'] = sn.team.map(fixt); sn['key'] = sn.player.map(norm)
    return g, s, sn


def week_of(day, g):
    """NFL week a sheet saved on `day` (ET date) belongs to: first week whose last game is on/after it."""
    last = g.groupby('week').gameday.max()
    for w, d in last.items():
        if str(day) <= d: return int(w)
    return int(last.index.max())


def sheets(g):
    """One ETR sheet per week: br/early/etr/<date>.csv first, else the last archived sheet.tsv of that week."""
    E = {}
    d = os.path.join(EARLY, 'etr')
    for fn in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if not fn.endswith('.csv'): continue
        e = pd.read_csv(os.path.join(d, fn)); w = week_of(fn[:10], g)
        E[w] = e[['name', 'pos', 'team', 'proj']].assign(ceil=np.nan, src='etr/' + fn)
    d = os.path.join(EARLY, 'sheets'); ceil = None
    for fn in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if not fn.endswith('.tsv'): continue
        x = pd.read_csv(os.path.join(d, fn), sep='\t')
        x = x.rename(columns={'Player': 'name', 'Pos': 'pos', 'Team': 'team', 'DK Proj': 'proj', 'DK Ceiling': 'ceil'})
        order = {'Main': 0, 'Sunday': 1, 'Thursday': 2, 'Saturday': 3, 'Monday': 4}
        x['o'] = x.get('Slate', pd.Series('Main', index=x.index)).map(order).fillna(9)
        x = x[pd.to_numeric(x.proj, errors='coerce').notna()].copy(); x['proj'] = x.proj.astype(float)
        x['ceil'] = pd.to_numeric(x.ceil, errors='coerce')
        x = x.sort_values('o').drop_duplicates('name')[['name', 'pos', 'team', 'proj', 'ceil']].assign(src='sheets/' + fn)
        ceil = x
        w = week_of(fn[:10], g)
        if w not in E or E[w].src.iloc[0].startswith('sheets/'): E[w] = x
    out = []
    for w, e in E.items():
        e = e[(e.proj >= 1.0) & e.pos.isin(POS)].copy(); e['week'] = w; e['team'] = e.team.map(fixt); out.append(e)
    E = pd.concat(out, ignore_index=True); E['key'] = E.name.map(norm)
    return E.drop_duplicates(['key', 'week']), ceil


def read_csv_opt(path):
    if not os.path.exists(path): return pd.DataFrame()
    return pd.read_csv(path, comment='#', skipinitialspace=True, dtype=str).fillna('')


# ---------------------------------------------------------------- model
def build(T=None, cache='/tmp/br-early-cache', dry=False):
    os.makedirs(cache, exist_ok=True)
    g, s, sn = load(cache)
    nd = g.groupby('week').home_score.apply(lambda x: x.notna().all())
    done = [int(w) for w, v in nd.items() if v]
    if T is None:
        T = (max(done) if done else 0) + 1
    if T > g.week.max(): print('season over'); return None
    if T - 1 not in done or s.week.max() < T - 1:
        print(f'Week {T - 1} not final in nflverse yet (stats through week {s.week.max()}); nothing written'); return None
    s = s[s.week < T].copy()

    # team totals: nflverse lines, then br/review/lines.csv overrides
    TT, SRC = {}, {}
    for r in g.itertuples():
        if pd.notna(r.total_line) and pd.notna(r.spread_line):
            TT[(r.home_team, r.week)] = (r.total_line + r.spread_line) / 2; TT[(r.away_team, r.week)] = (r.total_line - r.spread_line) / 2
            SRC[(r.away_team, r.home_team, r.week)] = 'nflverse'
    LO = read_csv_opt(os.path.join(REVIEW, 'lines.csv'))
    for r in LO.itertuples():
        try: w, sp, tot = int(r.week), float(r.home_spread), float(r.total)
        except Exception: continue
        a, h = r.away.strip().upper(), r.home.strip().upper()
        TT[(h, w)] = (tot - sp) / 2; TT[(a, w)] = (tot + sp) / 2; SRC[(a, h, w)] = 'your line'

    E, lastsheet = sheets(g)
    E = E[E.week < T].copy()
    # team guard 1: a sheet row's team must match the team the player actually played for that week (box score or snaps)
    NT = {}
    for k, w, tm in zip(s.key, s.week, s.team): NT[(k, w)] = tm
    for k, w, tm, o in zip(sn.key, sn.week, sn.team, sn.offense_snaps.fillna(0)):
        if o > 0: NT.setdefault((k, w), tm)
    TEAMFIX = []
    for i, k, w, tm, nm in zip(E.index, E.key, E.week, E.team, E.name):
        nt = NT.get((k, w))
        if nt and nt != tm:
            TEAMFIX.append(dict(name=nm, week=int(w), sheet=tm, played_for=nt)); E.at[i, 'team'] = nt
    if TEAMFIX: print('team fixes (sheet vs box score):', [(f['name'], f['week'], f['sheet'], f['played_for']) for f in TEAMFIX])
    ew = sorted(E.week.unique())
    P = E.groupby(['key', 'week']).proj.first().to_dict(); TM = E.groupby(['key', 'week']).team.first().to_dict()
    PS = E.groupby('key').pos.last().to_dict(); NM = E.groupby('key').name.last().to_dict()

    # expected fantasy points (opportunity) per player-week
    C = {}
    for pos, fs in FEAT.items():
        d = s[s.pos == pos]; C[pos] = np.linalg.lstsq(np.c_[d[fs].values, np.ones(len(d))], d.dk.values, rcond=None)[0]
    s['xfp'] = [float(np.dot(np.r_[r[FEAT[r.pos]].values.astype(float), 1], C[r.pos])) for _, r in s.iterrows()]
    XF = s.groupby(['key', 'week']).xfp.sum().to_dict()
    real = s[(s.pos != 'QB') | (s.attempts >= 15)]                     # QB season avg: games with 15+ attempts
    grp = lambda p: 'RB' if p == 'RB' else ('PC' if p in ('WR', 'TE') else 'QB')
    design = lambda d, fs: np.c_[d[fs].values, np.ones(len(d))]

    def ytd(k, t):
        x = real[(real.key == k) & (real.week < t)].dk
        return x.mean() if len(x) else np.nan

    # training rows: each sheet week t predicted from earlier sheets
    S_t = {w: set(k for (k, ww) in P if ww == w) for w in ew}
    rows = []
    for (k, t), y in P.items():
        pr = [w for w in ew if w < t][::-1][:2]
        if not pr: continue
        team, pos = TM[(k, t)], PS[k]
        parts = [(a, P[(k, w)] * rat(TT[(team, t)] / TT[(TM[(k, w)], w)]) ** PW[pos])
                 for a, w in zip((.81, .19), pr) if (k, w) in P and (TM[(k, w)], w) in TT and (team, t) in TT]
        if not parts: continue
        br = sum(a * b for a, b in parts) / sum(a for a, _ in parts)
        ls = pr[0]; gp = grp(pos); vac = 0.0
        if gp != 'QB' and (k, ls) in P:
            mates = [(kk, P[(kk, ls)]) for (kk, ww) in P if ww == ls and TM[(kk, ww)] == team and grp(PS[kk]) == gp]
            gone = sum(v for kk, v in mates if kk not in S_t[t] and v >= 3)
            tot = sum(v for kk, v in mates if kk in S_t[t])
            back = sum(P[(kk, t)] for (kk, ww) in P if ww == t and TM[(kk, ww)] == team and grp(PS[kk]) == gp
                       and (kk, ls) not in P and P[(kk, t)] >= 3 and (team, ls) in TT)
            vac = (gone - back) * P[(k, ls)] / tot if tot > 0 else 0.0
        rows.append(dict(key=k, pos=pos, week=t, etr=y, br=br, x1=XF.get((k, t - 1), np.nan), vac=vac, ytd=ytd(k, t)))
    M = pd.DataFrame(rows); M['x1f'] = M.x1.fillna(M.br); M['ytdf'] = M.ytd.fillna(M.br)
    FS = ['br', 'x1f', 'vac', 'ytdf']
    CB = {p: np.linalg.lstsq(design(M[M.pos == p], FS), M[M.pos == p].etr.values, rcond=None)[0] for p in POS}
    F = M[M.x1.notna()]
    FB = {p: np.linalg.lstsq(design(F[F.pos == p], ['x1', 'ytdf']), F[F.pos == p].etr.values, rcond=None)[0] for p in POS}
    # leave-one-week-out check
    pred = pd.Series(index=M.index, dtype=float)
    for t in M.week.unique():
        for p in POS:
            a, b = M[(M.week != t) & (M.pos == p)], M[(M.week == t) & (M.pos == p)]
            if len(b) and len(a) > 10: pred[b.index] = design(b, FS) @ np.linalg.lstsq(design(a, FS), a.etr.values, rcond=None)[0]
    miss = float((pred - M.etr).abs().mean()); n_train = len(M)

    # ---- week T
    gT = g[g.week == T].sort_values(['gameday', 'gametime'])
    teams = set(gT.home_team) | set(gT.away_team)
    for t in teams:
        if (t, T) not in TT: print('no line yet for', t); return None
    calls = read_csv_opt(os.path.join(REVIEW, 'calls.csv'))
    calls = calls[calls.get('week', pd.Series(dtype=str)).astype(str).str.strip() == str(T)] if len(calls) else calls
    CALL = {}
    for r in calls.itertuples():
        k = norm(r.player)
        sit = float(r.sit_pct) / 100 if str(r.sit_pct).strip() else 0.0
        share = float(r.share) / 100 if str(getattr(r, 'share', '')).strip() else None
        CALL[k] = dict(team=r.team.strip().upper(), sit=min(max(sit, 0), 1), share=share, note=getattr(r, 'note', ''))

    prevw = T - 1
    played_prev = set(s[s.week == prevw].team) | set(sn[sn.week == prevw].team)
    SNP = sn[sn.week == prevw].assign(o=lambda d: d.offense_snaps.fillna(0)).groupby(['key', 'team']).o.sum().to_dict()
    DKp = s[s.week == prevw].groupby('key').dk.sum().to_dict()
    def played(k, team): return SNP.get((k, team), 0) > 0 or k in DKp

    TL = {}
    for (k, w), tm in TM.items(): TL[tm] = max(TL.get(tm, 0), w)
    out = []
    for k in {k for (k, w) in P if w >= T - 6}:
        ws = sorted([w for (kk, w) in P if kk == k and w >= T - 6], reverse=True); team = TM[(k, ws[0])]; pos = PS[k]
        if team not in teams or ws[0] != TL.get(team): continue
        tw = sorted({w for (kk, w), tm in TM.items() if tm == team and w >= T - 6}, reverse=True)[:2]
        parts = [(a, P[(k, w)] * rat(TT[(team, T)] / TT[(team, w)]) ** PW[pos]) for a, w in zip((.81, .19), tw)
                 if (k, w) in P and TM[(k, w)] == team and (team, w) in TT]
        if not parts: continue
        old = sum(a * b for a, b in parts) / sum(a for a, _ in parts)
        raw = [(a, P[(k, w)]) for a, w in zip((.81, .19), tw) if (k, w) in P and TM[(k, w)] == team and (team, w) in TT]
        old_raw = sum(a * b for a, b in raw) / sum(a for a, _ in raw)
        xl = XF.get((k, prevw), XF.get((k, prevw - 1), np.nan))
        c = CALL.get(k, {})
        sit = c.get('sit', 0.0)
        auto_out = (team in played_prev) and not played(k, team) and k not in CALL
        if auto_out: sit = 1.0
        out.append(dict(key=k, name=NM[k], pos=pos, team=team, old=old, old_raw=old_raw, x=xl, sit=sit, ret=False, fb=False, auto_out=auto_out))
    have = {r['key'] for r in out}
    # called back: on the calls file, not on the team's latest sheet
    for k, c in CALL.items():
        if k in have or c['sit'] >= 1: continue
        ws = sorted([w for (kk, w), tm in TM.items() if kk == k and tm == c['team'] and (c['team'], w) in TT], reverse=True)[:3]
        if not ws or c['team'] not in teams: print('call not matched:', k, c['team']); continue
        pos = PS[k]; v = [P[(k, w)] * rat(TT[(c['team'], T)] / TT[(c['team'], w)]) ** PW[pos] for w in ws]
        out.append(dict(key=k, name=NM[k], pos=pos, team=c['team'], old=float(np.mean(v)), old_raw=float(np.mean([P[(k, w)] for w in ws])), x=np.nan, sit=c['sit'], ret=True, fb=False, auto_out=False))
        have.add(k)
    # no sheet: real work in the team's last game
    lastg = s.groupby('team').week.max().to_dict()
    for _, x in s[s.apply(lambda r: r.week == lastg.get(r.team), axis=1)].iterrows():
        if x.team not in teams or x.key in have: continue
        if (x.pos == 'QB' and x.attempts >= 15) or (x.pos != 'QB' and x.xfp >= 6):
            y = ytd(x.key, T); y = x.xfp if y != y else y
            c = CALL.get(x.key, {})
            out.append(dict(key=x.key, name=x.player_display_name, pos=x.pos, team=x.team, old=float(np.dot([x.xfp, y, 1], FB[x.pos])), old_raw=np.nan,
                            x=x.xfp, sit=c.get('sit', 0.0), ret=False, fb=True, auto_out=False)); have.add(x.key)
    W = pd.DataFrame(out)
    # team guard 2: drop anyone whose latest game was for another team after the sheet that placed him
    LT = {}
    for (k, w), tm in NT.items():
        if w < T and (k not in LT or w > LT[k][0]): LT[k] = (w, tm)
    SW = {}
    for (k, w), tm in TM.items():
        if w < T and (k not in SW or w > SW[k][0]): SW[k] = (w, tm)
    TEAMFLAG, drop = [], []
    for i, x in W.iterrows():
        lt = LT.get(x.key)
        if not lt or lt[1] == x.team: continue
        sw = SW.get(x.key, (0, None))[0]
        if x.fb or lt[0] >= sw:
            drop.append(i); TEAMFLAG.append(dict(name=x['name'], pos=x.pos, listed=x.team, played_for=lt[1], week=int(lt[0]), action='removed'))
        else:
            TEAMFLAG.append(dict(name=x['name'], pos=x.pos, listed=x.team, played_for=lt[1], week=int(lt[0]), action='kept: newer sheet lists him here'))
    W = W.drop(index=drop)
    if TEAMFLAG: print('team flags:', TEAMFLAG)
    W['ytd'] = [ytd(k, T) for k in W.key]
    W['g'] = W.pos.map(grp); W['vac'] = 0.0
    for (tm, gp), d in W.groupby(['team', 'g']):
        if gp == 'QB': continue
        gone = lambda i: sum(r.sit * r.old for j, r in d.iterrows() if j != i and r.sit > 0)
        back = lambda i: sum(r.old for j, r in d.iterrows() if j != i and (r.ret or r.fb))
        stay = d[(d.sit < 1) & (~d.ret) & (~d.fb)].old.sum()
        for i, r in d.iterrows():
            if not r.ret and not r.fb and r.sit < 1 and stay > 0: W.loc[i, 'vac'] = (gone(i) - back(i)) * r.old / stay
    W['xf'] = W.x.fillna(W.old); W['yf'] = W.ytd.fillna(W.old)
    W['proj'] = [r.old if r.fb else max(0.0, float(np.dot([r.old, r.xf, r.vac, r.yf, 1], CB[r.pos]))) for _, r in W.iterrows()]
    W['proj0'] = W.proj
    OUT = W[W.sit >= 1]; W = W[W.sit < 1].copy()
    for k, c in CALL.items():                                         # share of the position group
        if c['share'] is None or k not in set(W.key): continue
        i = W.index[W.key == k][0]; grp_ = W[(W.team == W.at[i, 'team']) & (W.g == W.at[i, 'g'])]
        tot = grp_.proj.sum(); oth = grp_.drop(i)
        W.at[i, 'proj'] = c['share'] * tot
        if len(oth) and oth.proj.sum() > 0: W.loc[oth.index, 'proj'] = oth.proj * (1 - c['share']) * tot / oth.proj.sum()
    # players added by hand at a set number (br/review/adds.csv: week,player,pos,team,proj,note)
    adds = read_csv_opt(os.path.join(REVIEW, 'adds.csv'))
    if len(adds): adds = adds[adds.week.astype(str).str.strip() == str(T)]
    W['added'] = False; ADD = []
    for r in adds.itertuples():
        k = norm(r.player); tm = str(r.team).strip().upper(); tm = 'LAR' if tm == 'LA' else tm
        if k in set(W.key) or k in set(OUT.key) or tm not in teams: continue
        c = CALL.get(k, {}); pj = float(r.proj); sit = c.get('sit', 0.0)
        if sit >= 1: continue
        ADD.append(dict(key=k, name=r.player.strip(), pos=r.pos.strip(), team=tm, old=pj, old_raw=pj, x=np.nan, ytd=ytd(k, T), sit=sit,
                        ret=False, fb=True, vac=0.0, g=grp(r.pos.strip()), xf=pj, yf=pj, proj=pj, proj0=pj, added=True))
    if ADD: W = pd.concat([W, pd.DataFrame(ADD)], ignore_index=True); print('added by hand:', len(ADD))
    # ceiling ratio from the newest archived sheet
    CR, POSR = {}, {}
    if lastsheet is not None and lastsheet.ceil.notna().any():
        ls = lastsheet.assign(r=lastsheet.ceil / lastsheet.proj.replace(0, np.nan))
        CR = dict(zip(ls.name.map(norm), ls.r)); POSR = ls.groupby('pos').r.median().to_dict()
    W['ceil'] = [p * (CR.get(k) if CR.get(k) == CR.get(k) and CR.get(k) else POSR.get(pos, np.nan)) for k, p, pos in zip(W.key, W.proj, W.pos)]
    for a_ in ADD:                                                    # hand-added players keep their own ceiling
        cl = adds[adds.player.map(norm) == a_['key']].get('ceil')
        if cl is not None and len(cl) and cl.iloc[0] == cl.iloc[0]: W.loc[W.key == a_['key'], 'ceil'] = float(cl.iloc[0])

    # ---- review json
    sc = g[(g.week < T) & g.home_score.notna()]
    pts = pd.concat([sc[['home_team', 'home_score']].set_axis(['t', 'p'], axis=1), sc[['away_team', 'away_score']].set_axis(['t', 'p'], axis=1)])
    PPG = pts.groupby('t').p.mean().to_dict()
    cols = ew[::-1][:3]
    EP = E.groupby(['key', 'week']).proj.first().to_dict()
    num = lambda v: None if v is None or v != v else round(float(v), 1)
    def actual(k, team):
        if team not in played_prev: return 'bye'
        if k in DKp: return round(float(DKp[k]), 1)
        return 0.0 if SNP.get((k, team), 0) > 0 else 'DNP'
    def kick(r):
        h, m = map(int, r.gametime.split(':')); return f"{r.weekday} {(h - 1) % 12 + 1}:{m:02d} {'PM' if h >= 12 else 'AM'}"
    # missed last week: season regulars who didn't play prevw and aren't in the table
    sa = real.groupby(['key', 'team']).agg(ppg=('dk', 'mean'), gp=('dk', 'size'), last=('week', 'max'), name=('player_display_name', 'last'), pos=('pos', 'last')).reset_index()
    lastw = cols[0]
    def why(x):
        lp = EP.get((x.key, lastw))
        if getattr(x, 'added', False) is True: return dict(kind='added')
        if x.fb: return dict(kind='nosheet')
        cb = CB[x.pos]; xf = x.x if x.x == x.x else x.old; yf = x.ytd if x.ytd == x.ytd else x.old
        d = dict(tt=(cb[0] + cb[1] + cb[3]) * (x.old - x.old_raw), opp=cb[1] * (xf - x.old), vac=cb[2] * x.vac, season=cb[3] * (yf - x.old),
                 call=x.proj - x.proj0)
        base = x.old_raw if lp is None or lp != lp else lp
        d['sheets'] = x.proj - base - sum(d.values())          # sheet blend vs last sheet, plus the fit's own shrink
        d = {k: round(float(v), 1) for k, v in d.items()}
        d.update(kind='back' if x.ret else 'sheet', base=round(float(base), 1), vs=int(lastw) if lp == lp and lp is not None else None)
        return d
    LBL = dict(tt='team total', opp="last week's opportunity", vac='vacated work', season='season average', call='your call', sheets=f'Wk{int(cols[1]) if len(cols) > 1 else int(lastw)} sheet blend')
    SUF = {'jr', 'jr.', 'sr', 'sr.', 'ii', 'iii', 'iv', 'v'}
    def short(n):
        w = [x for x in n.split(' ') if x.lower() not in SUF]
        return w[-1] if len(w) > 1 else n
    def team_note(t, d, ttd):
        lines = []
        if ttd is not None and abs(ttd) >= 0.5:
            lines.append(f"Implied {TT[(t, prevw)]:.1f} → {TT[(t, T)]:.1f} ({ttd:+.1f}) moves the group {'up' if ttd > 0 else 'down'}.")
        mv = []
        for x in d.head(8).itertuples():
            w = x.why
            if w.get('kind') != 'sheet' or w.get('vs') is None: continue
            tot = x.proj - w['base']
            if abs(tot) < 1: continue
            k = max(('opp', 'vac', 'season', 'call', 'tt', 'sheets'), key=lambda c: w[c] * (1 if tot > 0 else -1))
            lb = ('teammates back' if w[k] < 0 else 'vacated work') if k == 'vac' else LBL[k]
            mv.append((abs(tot), f"{short(x.name)} {tot:+.1f} ({lb} {w[k]:+.1f})"))
        if mv: lines.append('Biggest moves: ' + ', '.join(m for _, m in sorted(mv, reverse=True)[:3]) + '.')
        bk = [x.name for x in d.itertuples() if x.ret]
        if bk: lines.append('Back: ' + ', '.join(bk) + ' (no Wk' + str(int(lastw)) + ' sheet; uses his older sheets).')
        return ' '.join(lines)
    W['why'] = [why(x) for x in W.itertuples()]
    games = []; stale = 0
    for r in gT.itertuples():
        a, h = r.away_team, r.home_team; tot = TT[(a, T)] + TT[(h, T)]; sp = TT[(a, T)] - TT[(h, T)]   # >0: away favored
        src = SRC.get((a, h, T), 'nflverse'); stale += src == 'nflverse'
        gm = dict(away=a, home=h, kick=kick(r), total=round(tot, 1), fav=a if sp > 0 else h, spread=round(abs(sp), 1), line_src=src, teams=[])
        for t in (a, h):
            d = W[W.team == t].sort_values('proj', ascending=False)
            outn = sorted(OUT[OUT.team == t].name)
            inn = set(d.key) | set(OUT[OUT.team == t].key)
            ms = sa[(sa.team == t) & (sa.last < prevw) & (sa.last >= prevw - 2) & (sa.gp >= 2) & (sa.ppg >= 5) & ~sa.key.isin(inn) & ~sa.key.isin(CALL)]
            if t not in played_prev: ms = ms.iloc[0:0]
            miss_ = [dict(name=m.name, pos=m.pos, ppg=round(m.ppg, 1), last=int(m.last)) for m in ms.sort_values('ppg', ascending=False).itertuples()]
            pl = [dict(name=x.name, pos=x.pos, proj=num(x.proj), ceil=num(x.ceil), sit=round(float(x.sit), 2), back=bool(x.ret), nosheet=bool(x.fb) and not x.added, added=bool(x.added),
                       season=num(x.ytd), last=actual(x.key, t), etr=[num(EP.get((x.key, w))) for w in cols], why=x.why) for x in d.itertuples()]
            gm['teams'].append(dict(team=t, spread=round(TT[(a if t == h else h, T)] - TT[(t, T)], 1),
                                    implied=round(TT[(t, T)], 1), implied_prev=num(TT.get((t, prevw))) if t in played_prev else None,
                                    season=num(PPG.get(t)), out=outn, missed=miss_, players=pl,
                                    why=team_note(t, d, (TT[(t, T)] - TT[(t, prevw)]) if t in played_prev and (t, prevw) in TT else None)))
        games.append(gm)
    miss12 = [w for w in range(min(ew), T) if w not in ew]
    meta = dict(week=T, prev=prevw, built=datetime.now(ET).strftime('%Y-%m-%d %H:%M ET'), status='draft for review',
                lines=('All lines from nflverse; they can lag FanDuel, so check them.' if stale == len(games) else
                       f'{len(games) - stale} games from your lines.csv; {stale} from nflverse, which can lag FanDuel.' if stale else 'All lines from your lines.csv.'),
                stale_lines=stale,
                method=(f"Last 2 ETR sheets scaled by team total change, blended with last week's opportunity, vacated work and season average. "
                        f"Fit per position on {n_train} player-weeks (Weeks {min(M.week)}-{max(M.week)}); miss vs the later ETR sheet {miss:.2f} pts, leave-one-week-out."),
                etr_cols=[int(w) for w in cols],
                note=(f"No ETR sheet on file for Week {', '.join(map(str, miss12))}. " if miss12 else '') + f"Sit calls from calls.csv: {len(CALL)}.",
                sheets={int(w): E[E.week == w].src.iloc[0] for w in cols},
                team_fixes=TEAMFIX, team_flags=TEAMFLAG)
    res = dict(meta=meta, games=games)
    path = os.path.join(REVIEW, f'wk{T}.json')
    if os.path.exists(path):
        try:
            prev = json.load(open(path)); cur = json.loads(json.dumps(res))
            same = dict(prev, meta=dict(prev['meta'], built=None)) == dict(cur, meta=dict(cur['meta'], built=None))
        except Exception: same = False
        if same: print(f'Week {T}: no change'); dry = True
    if not dry:
        os.makedirs(REVIEW, exist_ok=True)
        json.dump(res, open(path, 'w'), indent=1)
        json.dump(dict(week=T, file=f'wk{T}.json', built=meta['built']), open(os.path.join(REVIEW, 'latest.json'), 'w'))
    print(f'Week {T}: {len(games)} games, {sum(len(t["players"]) for g_ in games for t in g_["teams"])} players, train {n_train}, LOWO miss {miss:.3f}, stale lines {stale}')
    return res, W, CB


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--week', type=int); ap.add_argument('--archive', action='store_true'); ap.add_argument('--dry', action='store_true')
    ap.add_argument('--cache', default='/tmp/br-early-cache')
    a = ap.parse_args()
    if a.archive: archive()
    build(a.week, a.cache, a.dry)
