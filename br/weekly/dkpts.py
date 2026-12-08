# DraftKings points per player-week from nflverse box scores (no export needed).
import csv,re,json,collections
nz=lambda n:" ".join(re.sub(r"\b(jr|sr|ii|iii|iv|v)\b","",re.sub(r"[.'’]","",n.lower())).split())
TF={'LA':'LAR','WSH':'WAS','JAC':'JAX'};f=lambda r,k:float(r.get(k) or 0)
def dk(r):
    py,ry,cy=f(r,'passing_yards'),f(r,'rushing_yards'),f(r,'receiving_yards')
    fl=f(r,'fumbles_lost_total') if r.get('fumbles_lost_total') not in(None,'') else f(r,'sack_fumbles_lost')+f(r,'rushing_fumbles_lost')+f(r,'receiving_fumbles_lost')
    return (0.04*py+4*f(r,'passing_tds')-f(r,'passing_interceptions')+(3 if py>=300 else 0)+0.1*ry+6*f(r,'rushing_tds')+(3 if ry>=100 else 0)
            +f(r,'receptions')+0.1*cy+6*f(r,'receiving_tds')+(3 if cy>=100 else 0)+6*(f(r,'special_teams_tds')+f(r,'fumble_recovery_tds'))
            -fl+2*(f(r,'passing_2pt_conversions')+f(r,'rushing_2pt_conversions')+f(r,'receiving_2pt_conversions')))
G=collections.defaultdict(dict)
for r in csv.DictReader(open('raw/stats_player_week_2026.csv')):
    if r['season_type']=='REG' and r['position'] in('QB','RB','WR','TE'):G[(nz(r['player_display_name']),r['position'])][int(r['week'])]=(round(dk(r),2),TF.get(r['team'],r['team']))
S={}
for (n,p),w in G.items():
    ws=sorted(w);v=[w[x][0] for x in ws];S[n+'|'+p]={'team':w[ws[-1]][1],'g':len(v),'avg':round(sum(v)/len(v),2),'l3':round(sum(v[-3:])/len(v[-3:]),2),'last':v[-1],'lastWk':ws[-1],'wk':{x:w[x][0] for x in ws}}
json.dump(S,open('dk_season.json','w'));print('players',len(S),'weeks',sorted({x for w in G.values() for x in w}))
if __name__=='__main__':
    # check against DraftKings' own season average from last week's file (through Week 12)
    try:
        d=json.load(open('/mnt/user-data/uploads/ae9917b7-dk_br_calls.json'));X=[v for u,v in d['calls'].items() if 'draftgroups/157654/draftables' in u][0]['draftables'];PM={1:'QB',2:'RB',3:'WR',4:'TE'};e=[];seen=set()
        for x in X:
            st={s['id']:s for s in x['draftStatAttributes']};k=nz(x['displayName'])+'|'+x['position']
            if k in seen or k not in S:continue
            seen.add(k)
            try:fp=float(st[90]['value'])
            except:continue
            v=[p for w,p in S[k]['wk'].items() if int(w)<=12]
            if len(v)>=4 and fp>=5:e.append((abs(sum(v)/len(v)-fp),x['displayName'],round(sum(v)/len(v),1),fp,len(v)))
        e.sort();import statistics as st_
        print('checked',len(e),'| median gap %.2f | within 0.5: %d%% | within 1.0: %d%%'%(st_.median(a[0] for a in e),100*sum(a[0]<=.5 for a in e)/len(e),100*sum(a[0]<=1 for a in e)/len(e)));print('worst',e[-5:])
    except Exception as ex:print('check skipped',ex)
