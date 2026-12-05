import json,numpy as np
import json as _j;QB2=_j.load(open('../obs/fit.json')).get('g',8);QB2L=_j.load(open('../obs/fit.json')).get('h',0)   # picks later for a second QB: before the last round, and in the last round (fitted)
S=json.load(open('../tools/slate.json'));P=len(S);rng=np.random.default_rng(3)
grp=np.array([{'QB':0,'RB':1,'WR':2,'TE':3}[x['pos']] for x in S]);MIN=np.array([1,1,2,1])
tgt=np.clip(np.array([x['dp']/100 for x in S]),.003,.997);fixed=np.array([bool(x['dkadp']) and x['dp']>=85 for x in S])
eff=np.array([x['dkadp'] if f else (x['dkadp'] or 40)+ (0 if x['dp']>50 else 4) for x,f in zip(S,fixed)],float)
team=np.array([x['team'] for x in S]);oppt=np.array([x['opp'].replace('@','') for x in S])
# Field pick adjustments (in picks), fitted to opponents' rosters in recorded rooms (obs/fit.json): correlated plays go earlier, a third RB and a second TE later.
FF=json.load(open('../obs/fit.json'))
# Stack identity (x, y, p, w): the pick's timing and position stay with ADP, which player it is does not. Both are swaps inside the same pick, never a reach of more than w picks.
# x = the pick is the seat's first QB and it holds a pass catcher whose QB is still there: chance it takes that QB instead.
# y = the pick is a WR/TE and the seat holds a QB with none of his catchers: chance it takes one of his catchers instead.
# p = QBs drafted in only part of the rooms are stacked more: each chance becomes 1-(1-chance)*(QB's draft rate)^p.
_DPM={x['name']:x['dp'] for x in json.load(open('../tools/slate.json'))}
QBX=FF.get('x',0);QBY=FF.get('y',0);QBP=FF.get('p',0);QBW_=FF.get('w',12)
QBD_=np.minimum(1,np.array([_DPM.get(x['name'],100)/100 for x in S],float))**QBP if QBP else np.ones(P)
def idswap(j,sc,ok,ros_s,c):
    if not(QBX or QBY or QBP) or not ros_s:return j
    R=np.array(ros_s);g=grp[R];t=team[R];pT=set(t[g>=2])
    if grp[j]==0:
        if c[0]>0 or not pT:return j
        m=ok&(grp==0)&np.isin(team,list(pT))
        if not m.any():return j
        jm=int(np.argmin(np.where(m,sc,1e9)))
        if jm!=j and sc[jm]-sc[j]<QBW_ and rng.random()<1-(1-QBX)*QBD_[j]:return jm
    elif grp[j]>=2:
        nq={team[q]:q for q in R[g==0] if team[q] not in pT}
        if not nq or team[j] in nq:return j
        m=ok&(grp>=2)&np.isin(team,list(nq))
        if not m.any():return j
        jm=int(np.argmin(np.where(m,sc,1e9)))
        if sc[jm]-sc[j]<QBW_ and rng.random()<1-(1-QBY)*QBD_[nq[team[jm]]]:return jm
    return j
def fadj(ros_s,c):
    adj=np.zeros(P)
    if ros_s:
        g=grp[ros_s];t=team[ros_s];qT=set(t[g==0]);pT=set(t[g>=2])
        if qT:
            inq=np.isin(team,list(qT));adj-=FF['a']*(inq&(grp>=2))+FF['d']*(inq&(grp==1))
            bT=[oppt[j] for j in ros_s if grp[j]==0 and team[j] in pT]
            if bT:adj-=FF['c']*(np.isin(team,bT)&(grp!=0))
        if pT and c[0]==0:adj-=FF['b']*(np.isin(team,list(pT))&(grp==0))
    if c[1]>=2:adj+=FF['e']*(grp==1)
    if c[3]>=1:adj+=FF['f']*(grp==3)
    return adj
dk=np.array([x['dkadp'] or 0 for x in S],float)
def rooms(n):
    cnt=np.zeros(P);sp=np.zeros(P)
    for _ in range(n):
        avail=np.ones(P,bool);c=np.zeros((6,4),int);ros=[[] for _ in range(6)]
        for k in range(42):
            rd=k//6;i=k%6;s=i if rd%2==0 else 5-i;need=np.maximum(0,MIN-c[s]);ok=avail.copy()
            if c[s,0]>=2:ok&=grp!=0
            if need.sum()>=7-rd:ok&=need[grp]>0
            sc=eff+(1.5+0.15*k)*rng.standard_normal(P)+fadj(ros[s],c[s])
            if c[s,0]>=1:sc=sc+(QB2 if rd<6 else QB2L)*(grp==0)
            j=int(np.argmin(np.where(ok,sc,1e9)));j=idswap(j,sc,ok,ros[s],c[s]);avail[j]=False;c[s,grp[j]]+=1;ros[s].append(j);cnt[j]+=1;sp[j]+=k+1
    return cnt/n,sp/np.maximum(cnt,1)
lg=lambda p:np.log(p/(1-p))
for it in range(9):
    p,a=rooms(400);p=np.clip(p,.003,.997);err=np.abs(p-tgt)[~fixed].mean()
    eff[~fixed]+=np.clip(2.2*(lg(p)-lg(tgt))[~fixed],-4,4);eff[fixed]+=np.clip(0.7*(dk-a)[fixed],-3,3);   # with stacking in the pick rule, also pull the heavily drafted players' simulated ADP back onto DK's
    print(it,'mean abs draft% error',round(100*err,1))
p,a=rooms(1500)
print('final err all',round(100*np.abs(p-tgt).mean(),1),'ADP err (fixed)',round(np.abs(a-np.array([x['dkadp'] or 0 for x in S]))[fixed].mean(),2))
by=np.bincount(grp,weights=p,minlength=4);print('drafted per room by pos: sim',by.round(1),'DK',np.bincount(grp,weights=[x['dp']/100 for x in S],minlength=4).round(1))
for x,e in zip(S,eff):x['eff']=round(float(e),2)
json.dump(S,open('slate_eff.json','w'))
with open('adp.tsv','w') as f:
    f.write('Player\tPos\tTeam\tOpp\tRank\tADP\n')
    for x in S:f.write(f"{x['name']}\t{x['pos']}\t{x['team']}\t{x['opp']}\t{x['rank']}\t{x['eff']}\n")
with open('proj.tsv','w') as f:
    f.write('Player\tDK Pos\tTeam\tOpp\tDK Salary\tDK Proj\tDK Value\tSmall Field\tLarge Field\tDK Floor\tDK Ceiling\tid\n')
    for x in S:f.write(f"{x['name']}\t{x['pos']}\t{x['team']}\t{'' if x['home'] else '@'}{x['opp']}\t$0\t{x['proj']}\t0\t0%\t0%\t{round(.4*x['proj'],1)}\t{x['ce']}\t{x['id']}\n")
