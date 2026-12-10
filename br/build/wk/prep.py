import base64
exec(open('sim2.py').read().split("builds=[]")[0])
NS=10000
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
# Isolated contribution: for every field roster holding him, swap him for a replacement-level player at his position and
# re-score the roster in every slate. t1a = average drop in that roster's top-1% rate (percentage points). His teammates are
# identical in both versions, so whoever he tends to be drafted with (the seat that got Gibbs, etc.) cancels out.
_thr=FS[:,int(.99*RN)][:,None];_base=(F>=_thr).mean(0);t1a=np.zeros(P);_na=np.zeros(P)
for k in range(FR.shape[1]):
    R2=FR.copy()
    for i in range(len(FR)):
        j=FR[i,k];alts=[r for r in REP[grp[j]] if r not in FR[i]];R2[i,k]=alts[min(1,len(alts)-1)] if alts else j
    d=_base-(score(R2)>=_thr).mean(0)
    for i in range(len(FR)):t1a[FR[i,k]]+=d[i];_na[FR[i,k]]+=1
# Prize added: the same swap, measured in expected prize ($ per entry) on the real payout table instead of the top 1% line. Split by odd/even slates to see how repeatable it is.
def _prz(X):
    e=np.zeros((2,X.shape[1]))
    for s in range(N):e[s&1]+=PAYM[RN-np.searchsorted(FS[s],X[s],side='right')]
    return e/(N/2)
_pb=_prz(F);pa2=np.zeros((2,P))
for k in range(FR.shape[1]):
    R2=FR.copy()
    for i in range(len(FR)):
        j=FR[i,k];alts=[r for r in REP[grp[j]] if r not in FR[i]];R2[i,k]=alts[min(1,len(alts)-1)] if alts else j
    d=_pb-_prz(score(R2))
    for i in range(len(FR)):pa2[:,FR[i,k]]+=d[:,i]
pa2=pa2/np.maximum(_na,1);pa=pa2.mean(0);_okp=_na>=60
print('prize added: odd vs even slates corr',round(float(np.corrcoef(pa2[0][_okp],pa2[1][_okp])[0,1]),3),'players',int(_okp.sum()))
t1a=np.where(_na>0,100*t1a/np.maximum(_na,1),np.nan)
# Ranking value: prize added where the field drafts him often enough to measure it; for the rest, the straight-line fit of prize added on Upside among the measured players.
_fit=np.polyfit(uv[_okp],pa[_okp],1);pv=np.where(_okp,pa,np.polyval(_fit,uv));print('prize added ~ %.2f + %.2f x upside (r %.2f)'%(_fit[1],_fit[0],np.corrcoef(uv[_okp],pa[_okp])[0,1]))
pl=[dict(n=PL[j]['name'],p=str(pos[j]),t=str(team[j]),o=PL[j]['opp'],adp=float(adp[j]),proj=float(mu[j]),ce=float(ce[j]),vorp=round(float(vorp[j]),1),uv=round(float(uv[j]),2),t1a=(None if (np.isnan(t1a[j]) or _na[j]<60) else round(float(t1a[j]),2)),pa=(None if _na[j]<60 else round(float(pa[j]),2)),pv=round(float(pv[j]),2),opt=round(float(100*opt[j]),1),t1=round(float(100*t1[j]/n[j]),2) if n[j]>=100 else None,dr=round(float(100*n[j]/ROOMS),0)) for j in range(P)]
enc=lambda a:base64.b64encode(np.ascontiguousarray(a).astype('<u2').tobytes()).decode()
pts=np.clip(np.round(PTS[:NS].T*10),0,65535)            # [player][sim]
q=lambda f:np.clip(np.round(FS[:NS,int(f*RN)]*10),0,65535)
M=json.load(open('meta.json'))
D=dict(ns=NS,players=pl,pts=enc(pts),thr1=enc(q(.99)),thr10=enc(q(.90)),cash=enc(q(1-PAID/E)),rep=[int(REP[0][1]),int(REP[1][1]),int(REP[1][1]),int(REP[3][1])],repl=[float(x) for x in repl],builds=M['builds'],field=M['field'],stack=M['stack'],fieldPts=float(F[:NS].mean()))
# Payout lines: the score needed in each slate to have fewer than g sampled field rosters above you, for a ladder of g. Between two lines the
# prize is the average of PAYM over that band (PAYM already turns 'beat all but m of 6,000' into an expected prize among 11,760 entries).
GL=[g for g in [1,2,3,4,6,9,13,20,30,45,70,110,170,260,400,600,900,1200,1500,1900] if g<_M]+[_M];LO=[0]+GL[:-1]
D['payg']=dict(g=GL,lines=enc(np.stack([np.clip(np.round(FS[:NS,RN-g]*10),0,65535) for g in GL])),pay=[round(float(PAYM[a:b].mean()),3) for a,b in zip(LO,GL)],win=[round(float(WINM[a:b].mean()),6) for a,b in zip(LO,GL)],top5=[round(float(TOP5M[a:b].mean()),6) for a,b in zip(LO,GL)])
D['payg']['payA']=[[round(float(PAYA[_a,a:b].mean()),3) for a,b in zip(LO,GL)] for _a in range(AMAX+2)]   # prize in each band when _a of your own rosters finish above you
D['fieldfit']=FF
import os as _os
if _os.path.exists('stk.json'):D['stk']=json.load(open('stk.json'))   # per-team stack strength from calib.py
D['assume']=dict(fee=float(_CFG.get('fee') or 20),entries=E,first=float(pay[1]),pool=float(pay.sum()),paid=int((pay>0).sum()),tiers=[[a,b,v] for a,b,v in zip([1]+[t[0]+1 for t in tiers[:-1]],[t[0] for t in tiers],[t[1] for t in tiers])],src=_CFG.get('src') or 'DraftKings tournament 3521DA87ED0111F18E5C12FFDDCD4169')
print('payg',D['payg']['pay'][:6],D['payg']['win'][:4],'chk field EV via bands',round(float(np.mean([PAYM[RN-np.searchsorted(FS[s],F[s],side='right')].mean() for s in range(0,NS,40)])),2))
json.dump(D,open('data.json','w'),separators=(',',':'));print(len(json.dumps(D))//1024,'KB','field avg pts',D['fieldPts'])
