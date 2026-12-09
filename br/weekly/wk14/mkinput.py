# Week 14 build input: reviewed projections + DraftKings pool for draft group 157982 + stand-in ADP from DraftKings' default rank.
import json,re,sys,time
REPO='/home/claude/nfl-advisor-data/br'
nz=lambda n:re.sub(r'[^a-z]','',re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?",'',n.lower()))
P=json.load(open('pool/pool.json'))['playerPool']['draftablePlayers'];PO={1:'QB',2:'RB',3:'WR',4:'TE'}
A=json.load(open('proj_final.json' if __import__('os').path.exists('proj_final.json') else 'proj_wk14_v1.json'));T=json.load(open('teamctx.json'))['team'];C=json.load(open('calls.json'))
by={}
for r in A:by[(nz(r['n']),r['p'])]=r
from collections import Counter,defaultdict
tm=defaultdict(Counter)
for p in P:
    r=by.get((nz(p['displayName']),PO[p['draftableRosterPositions'][0]['teamPositionId']]))
    if r:tm[p['teamId']][r['t']]+=1
TID={k:v.most_common(1)[0][0] for k,v in tm.items()};assert len(set(TID.values()))==24,TID
pool=[[p['playerId'],p['displayName'],PO[p['draftableRosterPositions'][0]['teamPositionId']],TID[p['teamId']]] for p in P]
rank={p['playerId']:p['rank'] for p in P};pid={(nz(x[1]),x[2],x[3]):x[0] for x in pool}
# stand-in ADP: DraftKings' default rank k takes last week's k-th logged (ADP, % drafted)
old=json.load(open(REPO+'/input/build.json'));L=sorted(old['adp'].values(),key=lambda v:v[0])
OUT={nz(k) for k,v in C['sit'].items() if v>=1}   # players called out are not given a stand-in ADP: the field will not be drafting them once that is known
order=sorted([x for x in pool if nz(x[1]) not in OUT],key=lambda x:rank[x[0]]);adp={str(x[0]):[round(L[i][0],2),round(L[i][1],2)] for i,x in enumerate(order[:len(L)])}
sheet=[];miss=[]
for r in sorted(A,key=lambda r:-r['m']):
    k=(nz(r['n']),r['p'],r['t'])
    if k not in pid:
        if r['m']>=4:miss.append((r['n'],r['p'],r['t'],r['m']))
        continue
    sheet.append([r['n'],r['p'],r['t'],r['o'],r['m'],r['c']])
calls={'sit':{k:v for k,v in C['sit'].items() if v>0},'backup':{'Marcus Mariota':'Jayden Daniels'},'fix':{}}
json.dump({'at':int(time.time()*1000),'by':'claude wk14','group':157982,'sheet':sheet,'calls':calls,'adpAt':int(time.time()*1000),'adp':adp,'adpNote':'stand-in from DraftKings default rank'},open('build_wk14.json','w'))
so=[{'name':x[1],'pos':x[2],'team':x[3],'opp':T[x[3]]['opp'].lstrip('@'),'home':not T[x[3]]['opp'].startswith('@'),'status':'None','rank':rank[x[0]],'id':x[0]} for x in pool]
json.dump(so,open('slate_ours_wk14.json','w'));json.dump(pool,open('dkpool_wk14.json','w'))
print('sheet',len(sheet),'| adp',len(adp),'| not in DK pool:',miss)
