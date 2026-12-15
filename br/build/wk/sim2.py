import sys,json
_FFsd=__import__('json').load(open('../obs/fit.json'));_SD0=float(_FFsd.get('sd0',1.5));_SD1=float(_FFsd.get('sd1',0.15))   # field pick noise sd = sd0 + sd1 x pick number (fitted to recorded rooms)
import json as _j;QB2=_j.load(open('../obs/fit.json')).get('g',8);QB2L=_j.load(open('../obs/fit.json')).get('h',0)   # picks later for a second QB: before the last round, and in the last round (fitted)
sys.argv=['x','adp.tsv','proj.tsv']
exec(open('sim.py').read().split("def draft(")[0])
import os
_r=np.random.default_rng(2024)
# (2) projection error: in every slate each player's level is off by a draw (sd 2.2 points, less for small projections)
PTS=np.where(PTS>0,np.maximum(PTS+_r.standard_normal(PTS.shape).astype(np.float32)*(2.2*np.minimum(1,mu/10)).astype(np.float32),0),PTS).astype(np.float32)
# (1) play-or-sit calls: per slate each uncertain player either plays (his full level) or sits (zero), and the teammates tied to him move with him
if os.path.exists('scen.json'):
    _ix={p['name']:i for i,p in enumerate(PL)};_SC=json.load(open('scen.json'))
    for _X,_d in _SC.items():
        _st=_r.random(N)<_d['p']
        for _n,(_mi,_mo) in _d['aff'].items():
            if _n in _ix:PTS[:,_ix[_n]]*=np.where(_st,_mi,_mo).astype(np.float32)
    print('play-or-sit players',len(_SC),'mean drift',float(np.abs(PTS.mean(0)-mu).max().round(2)))
grp=np.array([{'QB':0,'RB':1,'WR':2,'TE':3}[x] for x in pos]);MIN=np.array([1,1,2,1])
# replacement: 6 QB; skill = 6 TE + 6 RB + 12 WR reserved, then best 12 of the rest
def byp(g):ix=np.where(grp==g)[0];return list(ix[np.argsort(-mu[ix])])
O={g:byp(g) for g in range(4)};taken=set(O[0][:T]+O[1][:T]+O[2][:2*T]+O[3][:T])
rest=sorted([i for i in range(P) if grp[i]>0 and i not in taken],key=lambda i:-mu[i])[:12];taken|=set(rest)
REP={g:[i for i in O[g] if i not in taken][:3] for g in range(4)}
REP={g:(v if len(v)>=2 else list(O[g][-3:])) for g,v in REP.items()}   # small slates (e.g. 4 starting QBs for 6 seats): the field takes every one, so replacement = the last few at that position
fx=sorted(REP[1]+REP[2],key=lambda i:-mu[i])[:3];REP[1]=fx;REP[2]=fx
repl=np.array([mu[REP[g]].mean() for g in range(4)])
print('repl',repl.round(2),{g:[PL[i]['name'] for i in REP[g]] for g in REP},'drafted by pos',[sum(1 for i in taken if grp[i]==g) for g in range(4)])
oppt=np.array([p['opp'] for p in PL])
# Field pick adjustments (in picks), fitted to opponents' rosters in recorded rooms (obs/fit.json): correlated plays go earlier, a third RB and a second TE later.
FF=json.load(open('../obs/fit.json'))
# Stack amount per team (stk.json): a multiplier on that team's pulls (a, b) and swap chances, tuned in calib.py until each QB's rosters hold the target number of his catchers.
# Target = share x (his catchers drafted per room), share = k0 + k1 x (1 - QB draft rate) from obs/kshare.json; where rooms or an outside table exist for a QB, the share is shrunk toward what they show.
import os as _os
_STK=json.load(open('stk.json')) if _os.path.exists('stk.json') else {}
SMv=np.array([_STK.get(t,1.0) for t in team])
# Stack identity (x, y, p, w): the pick's timing and position stay with ADP, which player it is does not. Both are swaps inside the same pick, never a reach of more than w picks.
# x = the pick is the seat's first QB and it holds a pass catcher whose QB is still there: chance it takes that QB instead.
# y = the pick is a WR/TE and the seat holds a QB with none of his catchers: chance it takes one of his catchers instead.
# p = QBs drafted in only part of the rooms are stacked more: each chance becomes 1-(1-chance)*(QB's draft rate)^p.
_DPM={x['name']:x['dp'] for x in json.load(open('../tools/slate.json'))}
QBX=FF.get('x',0);QBY=FF.get('y',0);QBP=FF.get('p',0);QBW_=FF.get('w',12)
QBD_=np.minimum(1,np.array([_DPM.get(x['name'],100)/100 for x in PL],float))**QBP if QBP else np.ones(P)
def idswap(j,sc,ok,ros_s,c):
    if not(QBX or QBY or QBP) or not ros_s:return j
    R=np.array(ros_s);g=grp[R];t=team[R];pT=set(t[g>=2])
    if grp[j]==0:
        if c[0]>0 or not pT:return j
        m=ok&(grp==0)&np.isin(team,list(pT))
        if not m.any():return j
        jm=int(np.argmin(np.where(m,sc,1e9)));two=bool(QBR and QBV and int(((t==team[jm])&(g>=2)).sum())>=2)
        if jm!=j and sc[jm]-sc[j]<(QBU_ if two else QBW_) and rng.random()<(1-(1-QBX)*QBD_[j]*(QBD_[jm] if two else 1))*SMv[jm]:return jm
    elif grp[j]>=2:
        nq={team[q]:q for q in R[g==0] if team[q] not in pT}
        if not nq or team[j] in nq:return j
        m=ok&(grp>=2)&np.isin(team,list(nq))
        if not m.any():return j
        jm=int(np.argmin(np.where(m,sc,1e9)))
        if sc[jm]-sc[j]<QBW_ and rng.random()<(1-(1-QBY)*QBD_[nq[team[jm]]])*SMv[jm]:return jm
    return j
# v = the pick is a WR/TE and the seat holds a QB with exactly one of his catchers: chance (same draft-rate scaling) it takes a second one instead, within u picks. Off when v is 0.
QBV=FF.get('v',0);QBU_=FF.get('u',0) or QBW_
QBR=FF.get('r',0);_DPR=QBD_**(1.0/QBP) if QBP else np.ones(P);_QBT={}
for _i in range(P):
    if grp[_i]==0 and (team[_i] not in _QBT or _DPR[_i]>_DPR[_QBT[team[_i]]]):_QBT[team[_i]]=_i
def dblswap(j,sc,ok,ros_s,avail=None):
    if not QBV or grp[j]<2 or not ros_s:return j
    R=np.array(ros_s);g=grp[R];t=team[R]
    n1={team[q]:q for q in R[g==0] if int(((t==team[q])&(g>=2)).sum())==1};pre=set()
    # r on: the same before the QB. A seat with no QB holding exactly one catcher whose QB (his team's most-drafted) is still on the board may pair the second catcher first;
    # that chance is also multiplied by the QB's draft rate.
    if QBR and avail is not None and not (g==0).any():
        for tt in set(t[g>=2]):
            q=_QBT.get(tt)
            if q is not None and avail[q] and int(((t==tt)&(g>=2)).sum())==1:n1[tt]=q;pre.add(tt)
    if not n1 or team[j] in n1:return j
    m=ok&(grp>=2)&np.isin(team,list(n1))
    if not m.any():return j
    jm=int(np.argmin(np.where(m,sc,1e9)));q=n1[team[jm]]
    if sc[jm]-sc[j]<QBU_ and rng.random()<(1-(1-QBV)*QBD_[q])*(_DPR[q] if team[jm] in pre else 1)*SMv[jm]:return jm
    return j
# z = no stack available: the QB that came up has none of his catchers on this seat and none of his drafted-level catchers (25%+ of rooms) left on the board, or this is the seat's last pick.
# The seat then passes on him with chance 1-(1-z)*(his draft rate)^p and takes, within w picks: a QB matching a catcher it holds, else a QB whose catchers are still there, else (second QB only) its best non-QB.
QBZ=FF.get('z',0);_TCM=np.array([(grp[i]>=2) and _DPM.get(x['name'],0)>=25 for i,x in enumerate(PL)])
def nostack(j,sc,ok,avail,ros_s,c,rd):
    if not QBZ or grp[j]!=0:return j
    R=np.array(ros_s,int);held=set(team[R][grp[R]>=2]) if len(R) else set()
    lv=set(team[avail&_TCM]) if rd<6 else set()
    t0=team[j]
    if t0 in held or t0 in lv or rng.random()>=1-(1-QBZ)*QBD_[j]:return j
    q=ok&(grp==0)&(sc-sc[j]<QBW_);q[j]=False
    for T in (held,lv):
        m=q&np.isin(team,list(T)) if T else None
        if m is not None and m.any():return int(np.argmin(np.where(m,sc,1e9)))
    if c[0]>=1:
        m=ok&(grp!=0)
        if m.any():return int(np.argmin(np.where(m,sc,1e9)))
    return j
def fadj(ros_s,c):
    adj=np.zeros(P)
    if ros_s:
        g=grp[ros_s];t=team[ros_s];qT=set(t[g==0]);pT=set(t[g>=2])
        if qT:
            inq=np.isin(team,list(qT));adj-=FF['a']*SMv*(inq&(grp>=2))+FF['d']*(inq&(grp==1))
            bT=[oppt[j] for j in ros_s if grp[j]==0 and team[j] in pT]
            if bT:adj-=FF['c']*(np.isin(team,bT)&(grp!=0))
        if pT and c[0]==0:adj-=FF['b']*SMv*(np.isin(team,list(pT))&(grp==0))
    if c[1]>=2:adj+=FF['e']*(grp==1)
    elif c[1]==1:adj-=FF.get('o',0)*(grp==1)   # o: a seat holding exactly one RB takes its second a little earlier
    if c[3]>=1:adj+=FF['f']*(grp==3)
    return adj
def draft(hero=None,tpl=None,bonus=0):
    avail=np.ones(P,bool);cnt=np.zeros((T,4),int);ros=[[] for _ in range(T)];pk=[[] for _ in range(T)]
    for k in range(TOT):
        rd=k//T;i=k%T;s=i if rd%2==0 else T-1-i;left=7-rd;c=cnt[s]
        need=np.maximum(0,MIN-c);ok=avail.copy()
        if c[0]>=2:ok&=grp!=0
        if need.sum()>=left:ok&=need[grp]>0
        if s==hero:
            rem=np.array(tpl)-c;val=mu-repl[grp]
            if bonus:
                for j in ros[s]:
                    if grp[j]==0:val=val+bonus*((team==team[j])&(grp>=2))
                    elif grp[j]>=2:val=val+bonus*((team==team[j])&(grp==0))
            j=int(np.argmax(np.where(avail&(rem[grp]>0),val,-1e9)))
        else:
            sc=adp+(_SD0+_SD1*k)*rng.standard_normal(P)+fadj(ros[s],c)
            if c[0]>=1:sc=sc+(QB2 if rd<6 else QB2L)*(grp==0)
            j=int(np.argmin(np.where(ok,sc,1e9)));j0=j;j=idswap(j,sc,ok,ros[s],c);j=dblswap(j,sc,ok,ros[s],avail) if j==j0 else j;j=nostack(j,sc,ok,avail,ros[s],c,rd)
        avail[j]=False;cnt[s,grp[j]]+=1;ros[s].append(j);pk[s].append(k)
    return ros,pk
def score(R):
    # Slots: QB, RB, WR, WR, TE, FLEX (RB/WR/TE), bench. An empty slot scores 0 (a roster with no QB does not play a 6th skill player).
    R=np.asarray(R);G=grp[R];out=np.zeros((N,len(R)),np.float32)
    for a in range(0,len(R),150):
        V=PTS[:,R[a:a+150]];g=G[a:a+150][None]
        top=lambda m,k:-np.sort(-np.where(g==m,V,0),axis=2)[:,:,:k]
        q=top(0,1)[...,0];r=top(1,2);w=top(2,3);t=top(3,2)
        out[:,a:a+150]=q+r[...,0]+w[...,0]+w[...,1]+t[...,0]+np.maximum(np.maximum(r[...,1],w[...,2]),t[...,1])
    return out
ROOMS=6000//T;FR=[];FP=[]   # 6,000 field rosters whatever the room size
for _ in range(ROOMS):
    r,p=draft();FR+=r;FP+=p
FR=np.array(FR);FP=np.array(FP)
# Real opponents (real.json, from br/input/realfield/): finished opponent rosters from the user's recorded rooms on this slate. Each stands for one
# contest entry, and the sample's RN rosters stand for E entries, so round(n*RN/E) drafted rosters are swapped for that many real ones (picked at random,
# at least 1). A real pick not in this build's pool (ruled out after the draft) becomes the lowest-projected player at that position: a near-dead slot.
REALN=0
if os.path.exists('real.json'):
    _ix={nm(p['name']):i for i,p in enumerate(PL)};_low={g:int(np.where(grp==g)[0][np.argmin(mu[grp==g])]) for g in range(4)};_gp={'QB':0,'RB':1,'WR':2,'TE':3};_RR=[]
    for _r in json.load(open('real.json')).get('rosters',[]):
        _x=[_ix.get(nm(n)) if nm(n) in _ix else _low.get(_gp.get(ps)) for n,ps in _r]
        if len(_x)==7 and None not in _x:_RR.append(_x)
    REALN=min(len(_RR),max(1,round(len(_RR)*len(FR)/E))) if _RR else 0
    if REALN:
        _rr=np.random.default_rng(5)
        for _a,_b in zip(_rr.choice(len(_RR),REALN,replace=False),_rr.choice(len(FR),REALN,replace=False)):FR[_b]=_RR[_a]
    print('real opponent rosters',len(_RR),'in the field',REALN)
F=score(FR);FS=np.sort(F,1);RN=FS.shape[1]
# The field sample (RN rosters) is smaller than the contest (E). Beating all but m of the sample does not pin the finishing place:
# the share of the real field above you is Beta(m+1, RN-m+1) and the count above you is Binomial(E-1, share). PAYM[m] = expected prize, WINM[m] = chance of 1st.
_rg=np.random.default_rng(11);_M=min(RN,int(RN*PAID/E*1.6));PAYM=np.zeros(RN+1);WINM=np.zeros(RN+1);TOP5M=np.zeros(RN+1);AMAX=8;PAYA=np.zeros((AMAX+2,RN+1))
for _m in range(_M):
    _k=_rg.binomial(E-1,_rg.beta(_m+1,RN-_m+1,4000));PAYM[_m]=pay[np.minimum(_k+1,E)].mean();PAYA[:,_m]=[pay[np.minimum(_k+1+_a,E)].mean() for _a in range(AMAX+2)];WINM[_m]=(_k==0).mean();TOP5M[_m]=(_k<5).mean()
_BW=0.05;_NB=int(FS.max()/_BW)+2   # per-slate count table on a 0.05-point grid: field rosters scoring at or below each grid point
_CT=np.zeros((N,_NB),np.uint16)
for _s in range(N):_CT[_s]=np.searchsorted(FS[_s],np.arange(_NB)*_BW,side='right')
_KT=64;_TOP=FS[:,RN-_KT:]   # top 64 field scores per slate: counts there are done exactly, since the big prizes sit there
def _cnt(X):
    ix=np.minimum((X/_BW).astype(np.int64),_NB-1);c=_CT[np.arange(X.shape[0])[:,None],ix].astype(np.int64)
    s,j=np.nonzero(X>=_TOP[:,:1])
    if len(s):c[s,j]=RN-(_TOP[s]>X[s,j][:,None]).sum(1)
    return c
def ev(X,extra=False):
    m=RN-_cnt(X);rank=1+m*(E-1)/RN
    e=PAYM[m].mean(0);t=(rank<=E*0.01).mean(0);c=(rank<=PAID).mean(0);w=WINM[m].mean(0);f=TOP5M[m].mean(0)
    return (e,t,c,w,f) if extra else (e,t,c)
fe,ft,fc=ev(F);print('field EV',fe.mean().round(2))
G=grp[FR];C=np.stack([(G==g).sum(1) for g in range(4)],1)
field=[]
for key in sorted(set(map(tuple,C))):
    m=(C==key).all(1)
    if m.sum()>=60:field.append(['-'.join(map(str,key)),int(m.sum()),round(float(fe[m].mean()),2),round(float(100*ft[m].mean()),2)])
stk=np.zeros(len(FR),int)
for i,R in enumerate(FR):
    for j in R:
        if grp[j]==0:stk[i]=max(stk[i],sum(1 for x in R if grp[x]>=2 and team[x]==team[j]))
stack=[[n,int((stk==n).sum()),round(float(fe[stk==n].mean()),2),round(float(100*ft[stk==n].mean()),2)] for n in range(3) if (stk==n).sum()>=60]
print(field,stack)
builds=[]
for tpl in [(1,1,2,3),(1,1,3,2),(1,1,4,1),(1,2,2,2),(1,2,3,1),(1,3,2,1),(2,1,2,2),(2,1,3,1),(2,2,2,1)]:
    row=['-'.join(map(str,tpl))]
    for bonus in (0,2):
        H=np.array([draft(hero=s,tpl=tpl,bonus=bonus)[0][s] for s in range(T) for _ in range(70)]);e,t,c,w,f=ev(score(H),True);print('WIN',tpl,bonus,round(float(1e4*w.mean()),2),round(float(1e4*f.mean()),2),'share of EV from top5',round(float((f.mean()*0+1)),2))
        row+=[round(float(e.mean()),1),round(float(100*t.mean()),2),round(float(100*c.mean()),1)]
    builds.append(row);print(row)
vorp=mu-repl[grp]
def U(j,rp):return np.mean([np.maximum(PTS[:,j]-PTS[:,r],0).mean() for r in rp if r!=j])
base={g:np.mean([U(j,REP[g]) for j in REP[g]]) for g in range(4)}
uv=np.array([U(j,REP[grp[j]])-base[grp[j]] for j in range(P)])
opt=np.zeros(P);sk=np.where(grp>0)[0]
for s in range(N):
    x=PTS[s];ch=[O[0][int(np.argmax(x[O[0]]))],O[1][int(np.argmax(x[O[1]]))],O[3][int(np.argmax(x[O[3]]))]]
    w=np.array(O[2]);ch+=list(w[np.argsort(-x[w])[:2]]);ch.append(next(i for i in sk[np.argsort(-x[sk])[:6]] if i not in ch));opt[ch]+=1
opt/=N;t1=np.zeros(P);n=np.zeros(P)
for i in range(len(FR)):
    for j in FR[i]:t1[j]+=ft[i];n[j]+=1
out=[dict(n=PL[j]['name'],p=str(pos[j]),t=str(team[j]),o=PL[j]['opp'],adp=float(adp[j]),proj=float(mu[j]),ce=float(ce[j]),vorp=round(float(vorp[j]),1),uv=round(float(uv[j]),2),opt=round(float(100*opt[j]),1),t1=round(float(100*t1[j]/n[j]),2) if n[j]>=100 else None) for j in range(P)]
json.dump(out,open('rank.json','w'));json.dump(dict(repl=[float(x) for x in repl],builds=builds,field=field,stack=stack,fev=float(fe.mean())),open('meta.json','w'))
a=sorted(out,key=lambda r:r['adp']);ar={r['n']:i+1 for i,r in enumerate(a)}
for i,r in enumerate(sorted(out,key=lambda r:-r['uv'])[:42]):print(i+1,r['n'],r['p'],r['adp'],ar[r['n']]-(i+1) if r['adp']<35 else '',r['vorp'],r['uv'],r['opt'],r['t1'])
