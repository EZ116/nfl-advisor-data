import json,sys,re
nz=lambda n:" ".join(re.sub(r"\b(jr|sr|ii|iii|iv|v)\b","",re.sub(r"[.'’]","",n.lower())).split())
O=json.load(open('proj_wk14_v1.json'));C=json.load(open('teamctx.json'));T=C['team']
Y={nz(r[1]):r[5] for r in json.load(open('ytdvar_all.json'))} if __import__('os').path.exists('ytdvar_all.json') else {}
try:
    d=json.load(open('/mnt/user-data/uploads/ae9917b7-dk_br_calls.json'))
    for u,v in d['calls'].items():
        if 'draftgroups/157654/draftables' in u:
            for x in v['draftables']:
                st={s['id']:s for s in x['draftStatAttributes']}
                try:Y.setdefault(nz(x['displayName']),float(st[90]['value']))
                except:pass
except Exception as e:pass
# last-3-sheet weighted average (50/30/20 on the team's three most recent sheets, raw numbers)
from collections import defaultdict
TF={'LA':'LAR','WSH':'WAS','JAC':'JAX'};SH=defaultdict(dict);TD=defaultdict(set)
def add(d,n,t,v):
    t=TF.get(t,t);SH[d][(nz(n),t)]=v;TD[t].add(d)
for l in open('../tools/weeks2.tsv').read().splitlines():
    r=l.split('\t')
    try:add(r[0],r[1],r[3],float(r[5]))
    except:pass
for f,d,c in(('../tools/etr1129full.tsv','1129',5),('../in/final_proj_1206.tsv','1206',4)):
    for l in open(f).read().splitlines()[1:]:
        r=l.split('\t')
        try:add(d,r[0],r[2],float(r[c]))
        except:pass
def l3(n,t):
    ds=sorted(TD[t],reverse=True)[:3];w=[.8,.19,.01];v=[(w[i],SH[d].get((nz(n),t))) for i,d in enumerate(ds)]
    v=[(a,b) for a,b in v if b is not None]
    lw=SH[ds[0]].get((nz(n),t)) if ds else None
    return (sum(a*b for a,b in v)/sum(a for a,b in v),len(v),lw) if v else (None,0,lw)
G=[]
for t,v in T.items():
    o=v['opp'].lstrip('@')
    if v['opp'].startswith('@'):G.append((t,o,T[t]['tot']+T[o]['tot']))
G.sort(key=lambda g:-g[2])
if __name__=='__main__':
    for i in [int(a) for a in sys.argv[1:]] or range(len(G)):
        a,h,tt=G[i];print('GAME %d of %d: %s @ %s, total %.1f'%(i+1,len(G),a,h,tt))
        for t in (a,h):
            v=T[t];print(' sheets used',sorted(TD[t],reverse=True)[:3]);print(' %s: total %.1f, season avg %.1f, opp allows %.1f'%(t,v['tot'],v['ppg'],v['oa']))
            for r in sorted([r for r in O if r['t']==t],key=lambda r:-r['m'])[:6]:
                y=Y.get(nz(r['n']));L=l3(r['n'],t);print('   | %s | %s | %.1f | %s | %s | %s | %s | %s |'%(r['n'],r['p'],r['m'],('%.1f'%L[2]) if L[2] is not None else '–',(('%.1f'%L[0])+('*' if L[1]<3 else '')) if L[0] is not None else '–',('%.1f'%y) if y is not None else '–',('%d%%'%round(100*r['sit'])) if r['sit'] else '',r.get('note','')))
