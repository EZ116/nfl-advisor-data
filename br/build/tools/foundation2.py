# Build the slate from a projection sheet in the source's own layout:
#   Player, Pos, Team, Opp, DK Proj, ..., DK Ceiling, ..., Slate      (tab separated; only rows with Slate == Main and Pos QB/RB/WR/TE are used)
# plus calls: FIX = {player: (proj, ceiling)}, SIT = {player: sit chance}. Players are matched to DraftKings' pool by name, position and team.
import json,csv,sys,re
F=sys.argv[1];CALLS=json.load(open(sys.argv[2])) if len(sys.argv)>2 else {};FIX=CALLS.get('fix',{});SIT=dict(CALLS.get('sit',{}));BACK=CALLS.get('backup',{});FLOOR=4.0
# BACK = {backup: starter}: the backup plays only in the slates where the starter sits, so his sit chance is 1 - the starter's and the two never play together.
for _b,_s in BACK.items():SIT[_b]=1-float(SIT.get(_s,0))
nz=lambda n:re.sub(r'[^a-z]','',re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?",'',n.lower()))
R=[r for r in csv.DictReader(open(F),delimiter='\t') if r.get('Slate','Main').strip()=='Main' and r['Pos'] in('QB','RB','WR','TE') and r.get('DK Proj')]
D=json.load(open('../data.json'));pool=D['dkpool'];old=json.load(open('slate_ours.json'));oid={x['id']:x for x in old};tm={}
for x in old:tm.setdefault(x['team'],x)
byk={};byl={}
for i,name,pos,team in [p[:4] for p in pool]:
    byk.setdefault((nz(name),pos,team),[]).append(i);byl.setdefault((nz(name.split()[0])[:1]+nz(' '.join(name.split()[1:])),pos,team),[]).append(i)
A={int(k):(v[0],v[1]) for k,v in json.load(open(sys.argv[3]))['adp'].items()}
_mx=max((v[1] for v in A.values()),default=100)   # DraftKings counts unfinished rooms, so the most-drafted player can read under 100%: scale everyone so he is 100%
if 50<=_mx<99.5:A={k:(v[0],min(100.0,v[1]*100/_mx)) for k,v in A.items()}   # DraftKings ADP and % drafted, as last logged by the extension
pname={p[0]:p[1] for p in pool};S=[];miss=[];seen=set();fixn={nz(k):v for k,v in FIX.items()};sitn={nz(k):float(v) for k,v in SIT.items()};used=set()
for r in R:
    m=float(r['DK Proj']);c=float(r['DK Ceiling']);k=(nz(r['Player']),r['Pos'],r['Team']);c1=byk.get(k) or byl.get((nz(r['Player'].split()[0])[:1]+nz(' '.join(r['Player'].split()[1:])),r['Pos'],r['Team']))
    if not c1 or len(c1)>1:
        if m>=FLOOR:miss.append((r['Player'],r['Pos'],r['Team'],m))
        continue
    i=c1[0]
    if i in seen or (m<FLOOR and i not in A) or r['Team'] not in tm:continue
    seen.add(i);t=tm[r['Team']];o=oid.get(i);n=nz(r['Player']);note=''
    if m<0.1:m,c,note=0.1,max(c,0.3),'projected out'   # in the sheet at zero but the field has drafted him: kept so those rosters are modelled, at a level that never matters
    if n in fixn:m,c=fixn[n];used.add(n);note='your projection'
    p=1.0
    if n in sitn:p=1-sitn[n];used.add(n)
    if p<=0:continue
    S.append(dict(name=pname[i],pos=r['Pos'],team=r['Team'],opp=t['opp'],home=t['home'],status=(o or {}).get('status','None'),rank=(o or {}).get('rank',999),id=i,dkadp=round(A[i][0],2) if i in A else None,dp=round(min(A[i][1],100),1) if i in A else 0.0,src='source sheet',note=(note+(' · ' if note and p<1 else '')+('plays %d%% of the time'%round(100*p) if p<1 else '')),proj=round(m*p,2),ce=round(max(c,m*1.2)*p,1),_p=p))
for k,(m,c) in FIX.items():   # a player you gave numbers for who is not in the sheet
    if nz(k) in used:continue
    c1=[p for p in pool if nz(p[1])==nz(k) and p[3] in tm]
    if len(c1)!=1:continue
    i,name,pos,team=c1[0][:4];t=tm[team];o=oid.get(i);p=1-sitn.get(nz(k),0.0);used.add(nz(k))
    if p>0:S.append(dict(name=name,pos=pos,team=team,opp=t['opp'],home=t['home'],status=(o or {}).get('status','None'),rank=(o or {}).get('rank',999),id=i,dkadp=round(A[i][0],2) if i in A else None,dp=round(min(A[i][1],100),1) if i in A else 0.0,src='your projection',note='your projection'+(' · plays %d%% of the time'%round(100*p) if p<1 else ''),proj=round(m*p,2),ce=round(c*p,1),_p=p));seen.add(i)
# A player the field has drafted (in 5% of rooms or more) who is not in the sheet and has no projection of yours is treated as out: he stays in the model at a
# negligible level, so the field still takes him where it does and those rosters carry the dead spot.
for i in list(A):
    if i in seen or A[i][1]<5:continue
    c1=[p for p in pool if p[0]==i and p[2] in('QB','RB','WR','TE') and p[3] in tm]
    if not c1:continue
    _,name,pos,team=c1[0][:4];t=tm[team];o=oid.get(i)
    S.append(dict(name=name,pos=pos,team=team,opp=t['opp'],home=t['home'],status=(o or {}).get('status','None'),rank=(o or {}).get('rank',999),id=i,dkadp=round(A[i][0],2),dp=round(min(A[i][1],100),1),src='not in the sheet',note='not in the sheet: treated as out',proj=0.1,ce=0.3,_p=1));seen.add(i)
SC0=json.load(open('../wk/scen.blend1202.json'));SC={};names={x['name'] for x in S};bk={nz(b):nz(s) for b,s in BACK.items()};byn={nz(x['name']):x for x in S};P0={nz(x['name']):x['_p'] for x in S};tied=[]
for x in S:
    p=x.pop('_p')
    if p>=1:continue
    if bk.get(nz(x['name'])) in byn and P0[bk[nz(x['name'])]]<1:   # a backup: no draw of his own, he follows his starter (added below)
        x['bsit']=round(1-p,4);x['note']=x['note'].replace('plays','plays only when '+byn[bk[nz(x['name'])]]['name']+' sits,');tied.append((x['name'],byn[bk[nz(x['name'])]]['name'],p));continue
    aff={a:mm for a,mm in SC0.get(x['name'],{}).get('aff',{}).items() if a in names and a!=x['name']};aff[x['name']]=[round(1/p,4),0.0];SC[x['name']]=dict(p=p,aff=aff)
for b,s,p in tied:SC[s]['aff'][b]=[0.0,round(1/p,4)]   # starter plays: backup scores 0; starter sits: backup at his full level
json.dump(S,open('slate.json','w'));json.dump(SC,open('../wk/scen.json','w'))
print(len(S),'players | not matched to the DraftKings pool:',miss)
print('calls with no player in the sheet:',[k for k in list(FIX)+list(SIT) if nz(k) not in used])
print('sit:',{k:(v['p'],len(v['aff'])-1) for k,v in SC.items()})
print('drafted (ADP log) but not in the sheet:',[(pname[i],round(A[i][0],1),round(A[i][1])) for i in A if i not in seen and i in pname and A[i][1]>=5])
