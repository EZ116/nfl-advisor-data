# Does last week's box-score usage vs season baseline predict next week's projection sheet, beyond the 80/19/1 blend?
import csv,re,json,collections,numpy as np
nz=lambda n:" ".join(re.sub(r"\b(jr|sr|ii|iii|iv|v)\b","",re.sub(r"[.'’]","",n.lower())).split())
TF={'LA':'LAR','WSH':'WAS','JAC':'JAX'}
R=list(csv.DictReader(open('raw/stats_player_week_2026.csv')));f=lambda r,k:float(r.get(k) or 0)
print('extra cols',[k for k in R[0] if k in('target_share','air_yards_share','wopr','fantasy_points','fantasy_points_ppr')])
U=collections.defaultdict(dict);TT=collections.Counter();TC=collections.Counter()
for r in R:
    t=TF.get(r['team'],r['team']);w=int(r['week']);TT[(t,w)]+=f(r,'targets');TC[(t,w)]+=f(r,'carries')
for r in R:
    if r['position'] not in('QB','RB','WR','TE'):continue
    t=TF.get(r['team'],r['team']);w=int(r['week'])
    opp=f(r,'carries')*0.6+f(r,'targets')*1.5 if r['position']!='QB' else f(r,'attempts')*0.45+f(r,'carries')*0.6
    U[(nz(r['player_display_name']),t)][w]={'opp':opp,'ts':f(r,'targets')/max(TT[(t,w)],1),'cs':f(r,'carries')/max(TC[(t,w)],1),'fp':f(r,'fantasy_points_ppr'),'pos':r['position']}
# sheets
SH=collections.defaultdict(dict)
for l in open('../tools/weeks2.tsv').read().splitlines():
    r=l.split('\t')
    try:SH[r[0]][(nz(r[1]),TF.get(r[3],r[3]))]=(float(r[5]),r[2])
    except:pass
for fn,d,c in(('../tools/etr1129full.tsv','1129',5),('../in/final_proj_1206.tsv','1206',4)):
    for l in open(fn).read().splitlines()[1:]:
        r=l.split('\t')
        try:SH[d][(nz(r[0]),TF.get(r[2],r[2]))]=(float(r[c]),r[1])
        except:pass
WK={'1101':8,'1108':9,'1115':10,'1122':11,'1129':12,'1206':13};DS=sorted(WK)
print('sheet sizes',{d:len(SH[d]) for d in DS},'| usage players',len(U))
def blend(k,d):
    i=DS.index(d);v=[(w,SH[x].get(k)) for w,x in zip((.8,.19,.01),DS[i::-1][:3])];v=[(a,b[0]) for a,b in v if b]
    return sum(a*b for a,b in v)/sum(a for a,b in v) if v and SH[d].get(k) else None
rows=[]
for d,dn in zip(DS[:-1],DS[1:]):
    w=WK[d]
    for k,(y,pos) in SH[dn].items():
        b=blend(k,d);u=U.get(k)
        if b is None or not u or w not in u or max(b,y)<6:continue
        prior=[u[x] for x in u if x<w]
        if len(prior)<3:continue
        m=lambda key:float(np.mean([p[key] for p in prior]))
        rows.append({'d':dn,'k':k,'pos':pos,'y':y,'b':b,'res':y-b,'dopp':u[w]['opp']-m('opp'),'dts':u[w]['ts']-m('ts'),'dcs':u[w]['cs']-m('cs'),'dfp':u[w]['fp']-SH[d][k][0],'lw':SH[d][k][0]})
print('pairs',collections.Counter(r['d'] for r in rows),'by pos',collections.Counter(r['pos'] for r in rows))
json.dump([{**r,'k':list(r['k'])} for r in rows],open('rows.json','w'))
def test(feats,label,sub=None):
    S=[r for r in rows if (sub is None or r['pos'] in sub)];ds=sorted(set(r['d'] for r in S));e0=[];e1=[];cf=[]
    for h in ds:
        tr=[r for r in S if r['d']!=h];te=[r for r in S if r['d']==h]
        if len(tr)<30 or len(te)<10:continue
        X=np.array([[r[f] for f in feats] for r in tr]);Y=np.array([r['res'] for r in tr]);c=np.linalg.lstsq(np.c_[X,np.ones(len(X))],Y,rcond=None)[0];cf.append(c[:-1])
        P=np.c_[np.array([[r[f] for f in feats] for r in te]),np.ones(len(te))]@c
        e0+= [abs(r['res']) for r in te];e1+=[abs(r['res']-p) for r,p in zip(te,P)]
    if e0:print('  %-26s %-9s n=%3d  miss %.3f -> %.3f (%+.1f%%)  coef %s'%(label,'/'.join(sub) if sub else 'all',len(e0),np.mean(e0),np.mean(e1),100*(np.mean(e1)/np.mean(e0)-1),np.round(np.mean(cf,0),2).tolist()))
print('held-out week test: baseline = 80/19/1 blend; target = next sheet')
for feats,label in((['dopp'],'usage vs season'),(['dts','dcs'],'target+carry share'),(['dfp'],'actual pts minus proj'),(['dopp','dfp'],'usage + actual-vs-proj')):
    test(feats,label)
    for sub in(('RB',),('WR','TE'),('QB',)):test(feats,label,sub)
# correlation summary
for f_ in('dopp','dts','dcs','dfp'):print(' corr',f_,{p:round(float(np.corrcoef([r[f_] for r in rows if r['pos']==p],[r['res'] for r in rows if r['pos']==p])[0,1]),2) for p in('QB','RB','WR','TE')})
