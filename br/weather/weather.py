# Stadium weather for this week's Battle Royale games. Reads br/input/games.json and br/weather/stadiums.json,
# asks Open-Meteo (free, no key) for the three hours from kickoff, writes br/weather.json keyed by team.
import json,urllib.request,urllib.parse,datetime,os,sys
H=os.path.dirname(os.path.abspath(__file__));S=json.load(open(os.path.join(H,'stadiums.json')))
# Which games: the teams in the published slate (br/data.json). Kickoff and over/under come from the public nflverse schedule file,
# so a new week needs nothing done by hand. br/input/games.json is the fallback, and its lines win when it is marked "lock": true.
import csv,io
try:from zoneinfo import ZoneInfo
except Exception:ZoneInfo=None
TF={'LA':'LAR','WSH':'WAS','JAC':'JAX','OAK':'LV','SD':'LAC','STL':'LAR'}
def manual():
    try:return json.load(open(os.path.join(H,'..','input','games.json')))
    except Exception:return {'games':[]}
def schedule_rows():
    with urllib.request.urlopen('https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv',timeout=60) as r:return list(csv.DictReader(io.StringIO(r.read().decode('utf-8'))))
def auto_games(rows,teams,today,man):
    """One game per slate team: its first game on or after today. Kickoff is Eastern time in the file."""
    mg={(g['away'],g['home']):g for g in man.get('games',[])};out=[];seen=set()
    up=sorted([r for r in rows if r.get('gameday','')>=today],key=lambda r:(r['gameday'],r.get('gametime') or ''))
    for r in up:
        h,a=TF.get(r['home_team'],r['home_team']),TF.get(r['away_team'],r['away_team'])
        if h in seen or a in seen:continue          # a later game for a team already placed
        if h not in teams and a not in teams:
            continue
        seen.update((h,a))
        if not (h in teams and a in teams):continue  # this team's next game is not on the slate (should not happen)
        hh,mm=(r.get('gametime') or '13:00').split(':')[:2];loc=datetime.datetime.strptime(r['gameday'],'%Y-%m-%d').replace(hour=int(hh),minute=int(mm))
        if ZoneInfo:k=loc.replace(tzinfo=ZoneInfo('America/New_York')).astimezone(datetime.timezone.utc)
        else:k=loc+datetime.timedelta(hours=5)
        m=mg.get((a,h));ou=None
        try:ou=float(r.get('total_line') or '')
        except Exception:ou=None
        if m and (man.get('lock') or ou is None):ou=m.get('ou')
        out.append({'home':h,'away':a,'kick':k.strftime('%Y-%m-%dT%H:%M:%SZ'),'ou':ou,'week':r.get('week')})
    return out
man=manual();G=dict(man)
try:
    D=json.load(open(os.path.join(H,'..','data.json')));teams={p['t'] for p in D['players'] if p.get('t') and not p.get('dummy')};GRPS=[D.get('group')]
    import glob   # per-slate builds (br/g/<group>/data.json): their teams get weather too
    for f in sorted(glob.glob(os.path.join(H,'..','g','*','data.json'))):
        try:Dg=json.load(open(f));teams|={p['t'] for p in Dg['players'] if p.get('t') and not p.get('dummy')};GRPS.append(Dg.get('group'))
        except Exception as e:print('skipped',f,str(e)[:80])
    today=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d') if not os.environ.get('WX_TODAY') else os.environ['WX_TODAY']
    rows=schedule_rows() if not os.environ.get('WX_SCHEDULE') else list(csv.DictReader(open(os.environ['WX_SCHEDULE'])))
    ag=auto_games(rows,teams,today,man)
    if len(ag)*2>=len(teams)-2 and ag:G={'games':ag,'week':ag[0].get('week'),'group':D.get('group'),'groups':[g for g in GRPS if g],'linesAt':'nflverse schedule file','source':'auto'}
    else:print('schedule file gave',len(ag),'games for',len(teams),'teams; using br/input/games.json')
except Exception as e:print('automatic schedule not used:',str(e)[:160])
def fetch(lat,lon,day):
    q=urllib.parse.urlencode(dict(latitude=lat,longitude=lon,hourly='temperature_2m,precipitation_probability,precipitation,snowfall,wind_speed_10m,wind_gusts_10m,weather_code',temperature_unit='fahrenheit',wind_speed_unit='mph',precipitation_unit='inch',timezone='UTC',start_date=day,end_date=day))
    with urllib.request.urlopen('https://api.open-meteo.com/v1/forecast?'+q,timeout=30) as r:return json.load(r)['hourly']
def icon(w):
    c=w.get('code') or 0
    if (w.get('snow') or 0)>0 or c in(71,73,75,77,85,86):return 'snow'
    if (w.get('rate') or 0)>=0.01:return 'rain'          # a rain icon only when measurable rain is forecast for the game window
    if (w.get('wind') or 0)>=15:return 'wind'
    return 'cloud' if c>=3 else 'sun'
out={'at':datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'),'week':G.get('week'),'group':G.get('group'),'groups':G.get('groups') or [G.get('group')],'linesAt':G.get('linesAt'),'source':G.get('source','manual'),'teams':{}}
for g in G['games']:
    st=S[g['home']];k=datetime.datetime.strptime(g['kick'],'%Y-%m-%dT%H:%M:%SZ');w={'roof':st['roof'],'stadium':st['name']}
    if st['roof']=='dome':w['icon']='dome'
    else:
        try:
            h=fetch(st['lat'],st['lon'],k.strftime('%Y-%m-%d'));i0=min(k.hour,len(h['time'])-3);ix=[i0,i0+1,i0+2];av=lambda key:sum((h[key][i] or 0) for i in ix)/3;mx=lambda key:max((h[key][i] or 0) for i in ix)
            w.update(temp=round(av('temperature_2m')),wind=round(av('wind_speed_10m')),gust=round(mx('wind_gusts_10m')),pop=round(mx('precipitation_probability')),precip=round(sum((h['precipitation'][i] or 0) for i in ix),2),rate=round(sum((h['precipitation'][i] or 0) for i in ix)/3,3),snow=round(sum((h['snowfall'][i] or 0) for i in ix),1),code=int(h['weather_code'][ix[1]] or 0))
            w['icon']='dome' if st['roof']=='retractable' else icon(w);w['flag']=bool(st['roof']=='open' and (w['wind']>=15 or w['gust']>=30 or w['rate']>0.08 or w['snow']>0 or w['temp']<=20))
        except Exception as e:
            w['icon']='dome' if st['roof']=='retractable' else 'na';w['error']=str(e)[:120]
    base=dict(w,kick=g['kick'],ou=g.get('ou'))
    out['teams'][g['home']]=dict(base,opp=g['away'],home=True)
    out['teams'][g['away']]=dict(base,opp=g['home'],home=False)
json.dump(out,open(os.path.join(H,'..','weather.json'),'w'),separators=(',',':'));print('weather for',len(out['teams']),'teams;',sum(1 for v in out['teams'].values() if 'error' in v),'errors')
