import json,re,runpy,io,contextlib,numpy as np
with contextlib.redirect_stdout(io.StringIO()):g=runpy.run_path('trend.py')
U,SH,nz,rows=g['U'],g['SH'],g['nz'],g['rows']
def fit(sub,feats):
    S=[r for r in rows if r['pos'] in sub];X=np.c_[np.array([[r[f] for f in feats] for r in S]),np.ones(len(S))];return np.linalg.lstsq(X,np.array([r['res'] for r in S]),rcond=None)[0]
cw=fit(('WR','TE'),['dopp','dfp']);cr=fit(('RB',),['dfp']);print('WR/TE coef',cw.round(3),'RB coef',cr.round(3))
O=json.load(open('../wk14/proj_wk14_v1.json'));ov={nz(k) for k in json.load(open('../wk14/overrides.json'))};out=[]
for r in O:
    k=(nz(r['n']),r['t']);u=U.get(k);s=SH['1206'].get(k)
    if not u or 13 not in u or not s or r['p']=='QB' or r['m']<7:continue
    prior=[u[x] for x in u if x<13]
    if len(prior)<3:continue
    dopp=u[13]['opp']-np.mean([p['opp'] for p in prior]);dfp=u[13]['fp']-s[0]
    adj=(cw[0]*dopp+cw[1]*dfp+cw[2]) if r['p'] in('WR','TE') else (cr[0]*dfp+cr[1])
    out.append((float(adj),r['n'],r['p'],r['t'],r['m'],u[13]['fp'],s[0],float(dopp),nz(r['n']) in ov))
out.sort();json.dump(out,open('adj14.json','w'))
f=lambda a:'| %s | %s %s | %.1f | %.1f vs %.1f | %+.1f | %+.1f |%s'%(a[1],a[2],a[3],a[4],a[5],a[6],a[7],a[0],' (you set)' if a[8] else '')
print('UP');[print(f(a)) for a in out[::-1][:8]];print('DOWN');[print(f(a)) for a in out[:8]]
print('n',len(out),'| abs adj mean %.2f, over 1.0: %d'%(np.mean([abs(a[0]) for a in out]),sum(abs(a[0])>=1 for a in out)))
