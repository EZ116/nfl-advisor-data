import sys,re,json,numpy as np
_FFsd=__import__('json').load(open('../obs/fit.json'));_SD0=float(_FFsd.get('sd0',1.5));_SD1=float(_FFsd.get('sd1',0.15))   # field pick noise sd = sd0 + sd1 x pick number (fitted to recorded rooms)
import json as _j;QB2=_j.load(open('../obs/fit.json')).get('g',8);QB2L=_j.load(open('../obs/fit.json')).get('h',0)   # picks later for a second QB: before the last round, and in the last round (fitted)
from scipy import stats
ADPF,PROJF=sys.argv[1],sys.argv[2]
# Per-slate settings (br/build/run_group.sh): room size and the contest's payout table. Absent = the Sunday main defaults (6 seats, the $200K tournament).
import os as _os
_CFG=json.load(open(_os.environ['BR_CFG'])) if _os.environ.get('BR_CFG') else {}
T=int(_CFG.get('seats') or 6);TOT=7*T
rng=np.random.default_rng(7)
def nm(n):
    n=n.lower();n=re.sub(r"[.'’]","",n);n=re.sub(r"\b(jr|sr|ii|iii|iv)\b","",n);return " ".join(n.split())
proj={}
for l in open(PROJF).read().splitlines()[1:]:
    r=l.split('\t')
    if len(r)<11 or r[1]=='DST':continue
    proj[nm(r[0])]=dict(pos=r[1],team=r[2],opp=r[3].replace('@',''),proj=float(r[5]),fl=float(r[9]),ce=float(r[10]))
PL=[];miss=[]
for l in open(ADPF).read().splitlines()[1:]:
    r=l.split('\t')
    if len(r)<6:continue
    k=nm(r[0])
    if k not in proj:miss.append(r[0]);continue
    p=proj[k];PL.append(dict(name=r[0],pos=p['pos'],team=p['team'],opp=p['opp'],adp=float(r[5]),proj=p['proj'],ce=p['ce'],fl=p['fl']))
print('pool',len(PL),'unmatched',miss)
P=len(PL);pos=np.array([p['pos'] for p in PL]);team=np.array([p['team'] for p in PL])
grp=np.array([0 if x=='QB' else 1 if x=='RB' else 2 for x in pos])
adp=np.array([p['adp'] for p in PL]);mu=np.array([p['proj'] for p in PL]);ce=np.array([p['ce'] for p in PL])
# gamma marginals: mean=proj, 90th pct=ceiling
lo=np.full(P,0.15);hi=np.full(P,80.0);r=ce/mu
for _ in range(50):
    mid=(lo+hi)/2;f=stats.gamma.ppf(.9,mid)/mid
    hi=np.where(f<r,mid,hi);lo=np.where(f<r,lo,mid)
kshape=(lo+hi)/2
CORR=np.array(json.load(open('corr.json')))
# slots per team: QB0 RB1 RB2 WR3 WR4 WR5 TE6 TE7
slot=np.zeros(P,int)
for t in set(team):
    for ps,sl in (('QB',[0]),('RB',[1,2]),('WR',[3,4,5]),('TE',[6,7])):
        ix=[i for i in range(P) if team[i]==t and pos[i]==ps];ix.sort(key=lambda i:-mu[i])
        for n,i in enumerate(ix):slot[i]=sl[min(n,len(sl)-1)]
N=10000;PTS=np.zeros((N,P),np.float32)
games={}
for i in range(P):games.setdefault(tuple(sorted([team[i],PL[i]['opp']])),[]).append(i)
for g,ix in games.items():
    n=len(ix);C=np.eye(n)
    for a in range(n):
        for b in range(a+1,n):
            i,j=ix[a],ix[b];si=slot[i]+(0 if team[i]==g[0] else 10);sj=slot[j]+(0 if team[j]==g[0] else 10)
            C[a,b]=C[b,a]=CORR[si][sj] if si!=sj else -0.02
    w,v=np.linalg.eigh(C);w=np.clip(w,1e-4,None);C=v@np.diag(w)@v.T;d=np.sqrt(np.diag(C));C=C/np.outer(d,d)
    L=np.linalg.cholesky(C);z=rng.standard_normal((N,n))@L.T;u=np.clip(stats.norm.cdf(z),1e-6,1-1e-6)
    for a,i in enumerate(ix):PTS[:,i]=stats.gamma.ppf(u[:,a],kshape[i],scale=mu[i]/kshape[i])
print('games',len(games),'mean chk',np.abs(PTS.mean(0)-mu).max().round(2))
# DraftKings tournament 3521DA87... (NFL Battle Royale $200K, $20 entry, 11,760 entries, 2,766 paid), read from api.draftkings.com/tournaments/v1/<key>
tiers=[(1,50000),(2,20000),(3,10000),(4,7000),(5,4000),(7,2000),(9,1000),(11,750),(13,500),(15,400),(18,300),(21,200),(26,150),(36,100),(56,75),(96,60),(171,50),(371,45),(766,40),(1566,35),(2766,30)]
E=11760
if _CFG.get('tiers'):tiers=[(int(b),float(v)) for a_,b,v in _CFG['tiers']];E=int(_CFG.get('entries') or tiers[-1][0])
pay=np.zeros(E+1);a=1
for b,v in tiers:pay[a:b+1]=v;a=b+1
PAID=int((pay>0).sum())
print('pool $',pay.sum(),'entries',E,'paid',PAID,'seats',T)
def draft(hero=None,tpl=None,bonus=0,repl=None):
    avail=np.ones(P,bool);cnt=np.zeros((T,3),int);ros=[[] for _ in range(T)];pk=[[] for _ in range(T)]
    for k in range(TOT):
        rd=k//T;i=k%T;s=i if rd%2==0 else T-1-i;left=7-rd;c=cnt[s]
        need=np.array([max(0,1-c[0]),max(0,1-c[1]),max(0,2-c[2])])
        ok=avail.copy()
        if c[0]>=2:ok&=grp!=0
        if need.sum()>=left:ok&=need[grp]>0
        if s==hero:
            rem=np.array(tpl)-c;ok2=avail&(rem[grp]>0)
            val=mu-repl[grp]
            if bonus:
                mine=ros[s]
                for j in mine:
                    if grp[j]==0:val=val+bonus*((team==team[j])&(grp==2))
                    elif grp[j]==2:val=val+bonus*((team==team[j])&(grp==0))
            j=int(np.argmax(np.where(ok2,val,-1e9)))
        else:
            sc=adp+(_SD0+_SD1*k)*rng.standard_normal(P)
            if c[0]>=1:sc=sc+(QB2 if rd<6 else QB2L)*(grp==0)
            j=int(np.argmin(np.where(ok,sc,1e9)))
        avail[j]=False;cnt[s,grp[j]]+=1;ros[s].append(j);pk[s].append(k)
    return ros,pk,avail
def score(R):
    R=np.asarray(R);G=grp[R];nq=(G==0).sum(1);nr=(G==1).sum(1);nw=(G==2).sum(1)
    dm=((G==1)&(nr>=2)[:,None])|((G==2)&(nw>=3)[:,None]);dm&=(nq==1)[:,None]
    out=np.zeros((N,len(R)),np.float32)
    for a in range(0,len(R),300):
        V=PTS[:,R[a:a+300]];q=G[a:a+300]==0
        qb=np.where(q,V,-1).max(2);sk=np.where(q,0,V).sum(2)
        dr=np.where(dm[a:a+300],V,1e9).min(2);dr=np.where(dr>1e8,0,dr)
        out[:,a:a+300]=qb+sk-dr
    return out
ROOMS=1000;FR=[];FP=[];und=np.zeros(3);
for _ in range(ROOMS):
    ros,pk,av=draft();FR+=ros;FP+=pk
    for g in range(3):und[g]+=mu[av&(grp==g)].max()
repl=und/ROOMS;print('replacement QB/RB/WT',repl.round(1))
FR=np.array(FR);FP=np.array(FP);F=score(FR);FS=np.sort(F,1);RN=FS.shape[1]
def ev(X):
    evs=np.zeros(X.shape[1]);t1=np.zeros(X.shape[1]);cash=np.zeros(X.shape[1])
    rk=np.arange(E+1)
    for s in range(N):
        ab=RN-np.searchsorted(FS[s],X[s],side='right');rank=1+ab*(E-1)/RN
        evs+=np.interp(rank,rk[1:],pay[1:]);t1+=rank<=29.4;cash+=rank<=700
    return evs/N,t1/N,cash/N
fe,ft,fc=ev(F);print('field mean EV',fe.mean().round(2),'top1%',ft.mean().round(4),'cash',fc.mean().round(3))
G=grp[FR];nq=(G==0).sum(1);nr=(G==1).sum(1);nte=(pos[FR]=='TE').sum(1)
print('\nFIELD rosters by QB-RB count: n, EV$, top1%, cash%, avg proj sum')
for a in (1,2):
    for b in range(1,5):
        m=(nq==a)&(nr==b)
        if m.sum()>30:print(a,b,m.sum(),fe[m].mean().round(2),(100*ft[m].mean()).round(2),(100*fc[m].mean()).round(1),mu[FR[m]].sum(1).mean().round(1))
print('by TE count');[print(t,(nte==t).sum(),fe[nte==t].mean().round(2)) for t in range(4) if (nte==t).sum()>30]
# stacks
stk=np.zeros(len(FR),int);bb=np.zeros(len(FR),bool)
opp=np.array([p['opp'] for p in PL])
for i,R in enumerate(FR):
    for j in R:
        if grp[j]==0:
            n=sum(1 for x in R if grp[x]==2 and team[x]==team[j]);stk[i]=max(stk[i],n)
            if n and any(team[x]==opp[j] and grp[x]!=0 for x in R):bb[i]=True
print('QB stack size (pass catchers with own QB): n, EV, top1%')
for n in range(4):
    m=stk==n
    if m.sum()>30:print(n,m.sum(),fe[m].mean().round(2),(100*ft[m].mean()).round(2))
print('stack+bringback',bb.sum(),fe[bb].mean().round(2),(100*ft[bb].mean()).round(2))
# player lift vs pick cost
base=np.zeros(TOT);cn=np.zeros(TOT)
for i in range(len(FR)):
    for k in FP[i]:base[k]+=fe[i];cn[k]+=1
base/=cn
lift=np.zeros(P);ln=np.zeros(P);pks=np.zeros(P)
for i in range(len(FR)):
    for j,k in zip(FR[i],FP[i]):lift[j]+=fe[i]-base[k];ln[j]+=1;pks[j]+=k+1
rows=[(lift[j]/ln[j],PL[j]['name'],pos[j],team[j],adp[j],pks[j]/ln[j],ln[j]/ROOMS,mu[j],ce[j]) for j in range(P) if ln[j]>=50]
rows.sort(reverse=True)
print('\nPLAYER lift $ (roster EV minus avg EV for that pick slot): lift,name,pos,team,adp,avgpick,draft%,proj,ceil')
for r in rows:print(f"{r[0]:+6.2f} {r[1]:24s} {r[2]:2s} {r[3]:3s} {r[4]:5.1f} {r[5]:5.1f} {100*r[6]:4.0f}% {r[7]:5.1f} {r[8]:5.1f}")
# hero templates
print('\nHERO template test (proj-greedy within build): QB-RB-WR/TE, stackbonus: EV$, top1%, cash%, proj sum')
res={}
for tq,tr in [(1,1),(1,2),(1,3),(1,4),(2,1),(2,2),(2,3)]:
    for bonus in (0,2):
        H=[]
        for seat in range(T):
            for _ in range(70):
                ros,pk,av=draft(hero=seat,tpl=(tq,tr,7-tq-tr),bonus=bonus,repl=repl);H.append(ros[seat])
        H=np.array(H);e,t,c=ev(score(H))
        print(tq,tr,7-tq-tr,'stack' if bonus else 'none ',e.mean().round(2),(100*t.mean()).round(2),(100*c.mean()).round(1),mu[H].sum(1).mean().round(1),' by seat',[round(float(e[s*70:(s+1)*70].mean()),1) for s in range(6)])
