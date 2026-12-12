import json,numpy as np
_FFsd=__import__('json').load(open('../obs/fit.json'));_SD0=float(_FFsd.get('sd0',1.5));_SD1=float(_FFsd.get('sd1',0.15))   # field pick noise sd = sd0 + sd1 x pick number (fitted to recorded rooms)
import os as _os
_CFG=json.load(open(_os.environ['BR_CFG'])) if _os.environ.get('BR_CFG') else {}
T=int(_CFG.get('seats') or 6);TOT=7*T   # room size (per-slate builds set it)
import json as _j;QB2=_j.load(open('../obs/fit.json')).get('g',8);QB2L=_j.load(open('../obs/fit.json')).get('h',0)   # picks later for a second QB: before the last round, and in the last round (fitted)
S=json.load(open('../tools/slate.json'));P=len(S);rng=np.random.default_rng(3)
grp=np.array([{'QB':0,'RB':1,'WR':2,'TE':3}[x['pos']] for x in S]);MIN=np.array([1,1,2,1])
tgt=np.clip(np.array([x['dp']/100 for x in S]),.003,.997);fixed=np.array([bool(x['dkadp']) and x['dp']>=93 for x in S])
# Players with no logged ADP: the log only lists players taken in about half the rooms or more, so the picks it leaves out are
# spread over everyone else. Per position, the missing picks are the room's count (obs/roompos.json: picks per roster by position
# in recorded rooms, times the seats) minus the logged draft rates. Unlogged players keep DraftKings' default rank as their order,
# shifted by one offset per position (UB, in picks) that calib fits until they fill those picks; no unlogged player may pass the
# least-drafted logged player's rate (UCAP).
logd=np.array([bool(x['dkadp']) for x in S]);ul=~logd
import os as _os2
_RP=json.load(open('../obs/roompos.json'))['per_roster'] if _os2.path.exists('../obs/roompos.json') and not _os2.environ.get('BR_CFG') else None   # recorded position mix is from Sunday main rooms only
_rp=np.array(_RP,float)*7/np.sum(_RP)*T if _RP else None
RESp=np.array([max(0.0,(_rp[g] if _rp is not None else 0)-float(tgt[logd&(grp==g)].sum())) for g in range(4)])
RES=max(0.0,TOT-float(tgt[logd].sum()))
if _rp is None:RESp=None
URK=np.array([min(x['rank'],TOT*3) for x in S],float);UB=np.zeros(4);PEN=np.zeros(P)
UCAP=float(tgt[logd].min()) if logd.any() else .5
eff=np.array([x['dkadp'] if f else (x['dkadp'] or TOT-2)+ (0 if x['dp']>50 else 4) for x,f in zip(S,fixed)],float)
if ul.any() and RES>0:eff[ul]=URK[ul]
print('logged',int(logd.sum()),'players carry',round(float(tgt[logd].sum()),2),'picks a room; unlogged carry the other',round(RES,2))
team=np.array([x['team'] for x in S]);oppt=np.array([x['opp'].replace('@','') for x in S])
# Field pick adjustments (in picks), fitted to opponents' rosters in recorded rooms (obs/fit.json): correlated plays go earlier, a third RB and a second TE later.
FF=json.load(open('../obs/fit.json'))
# Stack amount per team (stk.json): a multiplier on that team's pulls (a, b) and swap chances, tuned in calib.py until each QB's rosters hold the target number of his catchers.
# Target = share x (his catchers drafted per room), share = k0 + k1 x (1 - QB draft rate) from obs/kshare.json; where rooms or an outside table exist for a QB, the share is shrunk toward what they show.
SMv=np.ones(P)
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
QBZ=FF.get('z',0);_TCM=np.array([(grp[i]>=2) and _DPM.get(x['name'],0)>=25 for i,x in enumerate(S)])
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
dk=np.array([x['dkadp'] or 0 for x in S],float)
KS=json.load(open('../obs/kshare.json'));_dpc=np.minimum(1,np.array([x['dp']/100 for x in S]));KT={};STK={}
for _t,_q in _QBT.items():
    _S=float(_dpc[(team==_t)&(grp>=2)&(_dpc>=.03)].sum())
    if _S<0.3 or _dpc[_q]<0.02:continue
    _sh=KS['k0']+KS['k1']*(1-_dpc[_q]);_o=KS.get('obs',{}).get(S[_q]['name'])
    if _o:_sh=(_o[1]*_o[0]+KS.get('n0',20)*_sh)/(_o[1]+KS.get('n0',20))
    KT[_t]=(_q,min(_sh,0.95)*_S);STK[_t]=1.0
KN={};KK={};SHP={}
def rooms(n):
    cnt=np.zeros(P);sp=np.zeros(P);KN.clear();KK.clear();SHP.clear()
    for _ in range(n):
        avail=np.ones(P,bool);c=np.zeros((T,4),int);ros=[[] for _ in range(T)]
        for k in range(TOT):
            rd=k//T;i=k%T;s=i if rd%2==0 else T-1-i;need=np.maximum(0,MIN-c[s]);ok=avail.copy()
            if c[s,0]>=2:ok&=grp!=0
            if need.sum()>=7-rd:ok&=need[grp]>0
            sc=eff+(_SD0+_SD1*k)*rng.standard_normal(P)+fadj(ros[s],c[s])
            if c[s,0]>=1:sc=sc+(QB2 if rd<6 else QB2L)*(grp==0)
            j=int(np.argmin(np.where(ok,sc,1e9)));j0=j;j=idswap(j,sc,ok,ros[s],c[s]);j=dblswap(j,sc,ok,ros[s],avail) if j==j0 else j;j=nostack(j,sc,ok,avail,ros[s],c[s],rd);avail[j]=False;c[s,grp[j]]+=1;ros[s].append(j);cnt[j]+=1;sp[j]+=k+1
        for s_ in range(T):_k='-'.join(map(str,c[s_]));SHP[_k]=SHP.get(_k,0)+1
        for _t,(_q,_) in KT.items():
            for r_ in ros:
                if _q in r_:KN[_t]=KN.get(_t,0)+1;KK[_t]=KK.get(_t,0)+sum(1 for x in r_ if grp[x]>=2 and team[x]==_t)
    return cnt/n,sp/np.maximum(cnt,1)
lg=lambda p:np.log(p/(1-p))
for it in range(18):
    p,a=rooms(400);p=np.clip(p,.003,.997);err=np.abs(p-tgt)[~fixed].mean()
    fl=~fixed&logd;eff[fl]+=np.clip(2.2*(lg(p)-lg(tgt))[fl],-4,4);eff[fixed]+=np.clip(0.7*(dk-a)[fixed],-3,3);
    if ul.any() and RES>0:
        _stp=1.2*(0.85**it)   # smaller steps as the loop settles, so the offsets stop swinging
        if RESp is not None:
            for g in range(4):
                m=ul&(grp==g);su=float(p[m].sum());r=RESp[g]
                if m.any() and r>0.02:UB[g]+=float(np.clip(_stp*(lg(min(su/T,.99))-lg(min(r/T,.99)))*T,-3,3))
        else:   # no recorded position mix (per-slate builds): one shared offset for all unlogged players
            su=float(p[ul].sum());UB+=float(np.clip(_stp*(lg(min(su/T,.99))-lg(min(RES/T,.99)))*T,-3,3))
        PEN[ul]=np.maximum(0,PEN[ul]+np.clip(1.5*(lg(p)-lg(UCAP))[ul],-1,3));eff[ul]=URK[ul]+UB[grp[ul]]+PEN[ul]
    else:eff[ul]+=np.clip(2.2*(lg(p)-lg(tgt))[ul],-4,4)   # with stacking in the pick rule, also pull the heavily drafted players' simulated ADP back onto DK's
    for _t,(_q,_k) in KT.items():
        if KN.get(_t,0)>=20:STK[_t]=float(np.clip(STK[_t]*np.clip((_k/max(KK[_t]/KN[_t],.05))**0.8,.6,1.7),0,6))
    SMv=np.array([STK.get(t,1.0) for t in team])
    mid=logd&(tgt>.1)&(tgt<.9)&~fixed
    print(it,'mean abs draft% error',round(100*err,1),'| logged 10-90%%: %.1f'%(100*np.abs(p-tgt)[mid].mean() if mid.any() else 0),'| unlogged picks %.2f of %.2f'%(float(p[ul].sum()),RES),'by pos',np.round(np.bincount(grp[ul],weights=p[ul],minlength=4),2),'target',None if RESp is None else np.round(RESp,2))
p,a=rooms(1500)
mid=logd&(tgt>.1)&(tgt<.9);print('final err logged 10-90%%: %.1f'%(100*np.abs(p-tgt)[mid].mean() if mid.any() else 0),'| unlogged picks a room %.2f (target %.2f) | max unlogged %.0f%%'%(float(p[ul].sum()),RES,100*float(p[ul].max()) if ul.any() else 0));print('final err all',round(100*np.abs(p-tgt).mean(),1),'ADP err (fixed)',round(np.abs(a-np.array([x['dkadp'] or 0 for x in S]))[fixed].mean(),2))
by=np.bincount(grp,weights=p,minlength=4);print('drafted per room by pos: sim',by.round(1),'DK',np.bincount(grp,weights=[x['dp']/100 for x in S],minlength=4).round(1))
print('catchers per QB roster (target, sim, strength):',' | '.join('%s %.2f %.2f x%.2f'%(S[q]['name'].split()[-1],k,KK.get(t,0)/max(KN.get(t,0),1),STK[t]) for t,(q,k) in sorted(KT.items(),key=lambda z:-_dpc[z[1][0]])))
_n=sum(SHP.values());print('field shapes:',' '.join('%s %.0f%%'%(k,100*v/_n) for k,v in sorted(SHP.items(),key=lambda z:-z[1])[:8]),'| 2 QB %.0f%%'%(100*sum(v for k,v in SHP.items() if k[0]=='2')/_n))
json.dump({k:v/_n for k,v in SHP.items()},open('shapes_out.json','w'))   # read by tools/fitshapes.py
json.dump({t:round(v,3) for t,v in STK.items()},open('stk.json','w'))
for x,e in zip(S,eff):x['eff']=round(float(e),2)
json.dump(S,open('slate_eff.json','w'))
with open('adp.tsv','w') as f:
    f.write('Player\tPos\tTeam\tOpp\tRank\tADP\n')
    for x in S:f.write(f"{x['name']}\t{x['pos']}\t{x['team']}\t{x['opp']}\t{x['rank']}\t{x['eff']}\n")
with open('proj.tsv','w') as f:
    f.write('Player\tDK Pos\tTeam\tOpp\tDK Salary\tDK Proj\tDK Value\tSmall Field\tLarge Field\tDK Floor\tDK Ceiling\tid\n')
    for x in S:f.write(f"{x['name']}\t{x['pos']}\t{x['team']}\t{'' if x['home'] else '@'}{x['opp']}\t$0\t{x['proj']}\t0\t0%\t0%\t{round(.4*x['proj'],1)}\t{x['ce']}\t{x['id']}\n")
