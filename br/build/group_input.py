# Inputs for a per-slate build (run_group.sh). usage: group_input.py <br/input/groups/G.json> <br/data.json> <br/input/build.json> <work dir>
# The slate's player pool, ADP, room size and payouts come from the extension's "Save slate for build" (one DraftKings room of that draft group).
# Projections: the pasted sheet saved with it (every slate's rows), matched to the pool by name and position; only the pool's teams are kept.
import json,sys,re,os
G=json.load(open(sys.argv[1]));M=json.load(open(sys.argv[2]));B=json.load(open(sys.argv[3]));W=sys.argv[4]
nz=lambda n:re.sub(r'[^a-z]','',re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?",'',str(n).lower()))
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)));import sheet_src
_GS=os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])),'..','groupsheets',str(G['group'])+'.tsv')
if not os.path.exists(_GS):_GS=os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])),'..','groupsheets','current.tsv')
if os.path.exists(_GS):   # a sheet for this week's other slates (br/input/groupsheets/<group>.tsv, or current.tsv for every slate): wins over the Sunday sheet
    lines=[l for l in open(_GS).read().splitlines() if l.strip()];print('sheet:',_GS)
elif sheet_src.available():   # the one shared sheet (br/input/sheet.tsv) + player overrides, same as the Sunday build
    lines=['Player\tPos\tTeam\tOpp\tDK Proj\tDK Ceiling\tSlate']+['\t'.join([x['n'],x['p'],x['t'],x['o'],x['m'],x['ce'],x['sl']]) for x in sheet_src.rows()]
else:
    txt=(G.get('sheet') or {}).get('text') or ''
    lines=[l for l in txt.splitlines() if l.strip()]
if not lines:sys.exit('no sheet saved with this slate: paste the sheet in the extension drawer, then press Save slate for build again')
sep='\t' if '\t' in lines[0] else ',';H=[h.strip().lower() for h in lines[0].split(sep)];ix=lambda n:H.index(n)
c=dict(n=ix('player'),p=ix('pos'),t=ix('team'),o=ix('opp'),m=ix('dk proj'),ce=ix('dk ceiling'))
_si=H.index('sit') if 'sit' in H else -1;SIT={}
rows=[];byk={}
for l in lines[1:]:
    r=l.split(sep)
    if len(r)<=max(c.values()) or r[c['p']] not in('QB','RB','WR','TE'):continue
    x=dict(n=r[c['n']],p=r[c['p']],t={'LA':'LAR'}.get(r[c['t']],r[c['t']]),o=r[c['o']],m=r[c['m']],ce=r[c['ce']]);rows.append(x);byk[(nz(x['n']),x['p'])]=x
    if _si>=0 and len(r)>_si and r[_si].strip() not in('','0','0.0'):SIT[x['n']]=float(r[_si])/(100 if float(r[_si])>1 else 1)
pool=[];teams=set();miss=[];_bq=[]
for p in G['players']:
    pos=p.get('_pos');nm=(p.get('firstName','')+' '+p.get('lastName','')).strip() or p.get('displayName','')
    if pos not in('QB','RB','WR','TE'):continue
    s=byk.get((nz(nm),pos)) or byk.get((nz(p.get('displayName','')),pos))
    t=s['t'] if s else ''
    if s:teams.add(t)
    else:miss.append(nm)
    pool.append([p['playerId'],nm,pos,t])
    if not s and pos=='QB':_bq.append((p,nm))
_tid={}
for p in G['players']:
    k=byk.get((nz(p.get('displayName','')),p.get('_pos')))
    if k and p.get('teamId') is not None:_tid[p['teamId']]=k['t']
for p,nm in _bq:   # a QB on a slate team with no sheet row (third string, injured): 0.1 projected, 1.0 ceiling; real backups go in the sheet
    t=_tid.get(p.get('teamId'))
    if t:
        tm=next(x for x in rows if x['t']==t);x=dict(n=nm,p='QB',t=t,o=tm['o'],m='0.1',ce='1.0');rows.append(x);byk[(nz(nm),'QB')]=x
        for q in pool:
            if q[0]==p['playerId']:q[3]=t
        miss.remove(nm)
print('backup QBs added:',[n for p,n in _bq if _tid.get(p.get('teamId'))])
opp={}
for x in rows:
    if x['t'] in teams:o=x['o'];opp[x['t']]=({'LA':'LAR'}.get(o.replace('@',''),o.replace('@','')),not o.startswith('@'))
os.makedirs(W+'/tools',exist_ok=True)
with open(W+'/sheet.tsv','w') as f:
    f.write('Player\tPos\tTeam\tOpp\tDK Proj\tDK Ceiling\tSlate\n')
    for x in rows:
        if x['t'] in teams:f.write('\t'.join([x['n'],x['p'],x['t'],x['o'],x['m'],x['ce'],'Main'])+'\n')
json.dump([dict(name=n,pos=p,team=t,opp=opp[t][0],home=opp[t][1],status='None',rank=999,id=i) for i,n,p,t in pool if t in opp],open(W+'/tools/slate_ours.json','w'))
sc=100 if max((p.get('draftPercentage') or 0) for p in G['players'])<=1 else 1
_AD={str(p['playerId']):[p['averageDraftPosition'],(p.get('draftPercentage') or 0)*sc] for p in G['players'] if (p.get('averageDraftPosition') or 0)>0}
# Early in a slate DraftKings has ADP for only some players: the rest of the slate's matched players go after them, in projection order, so the field can still take them.
_mx=max([v[0] for v in _AD.values()] or [0]);_pr={(nz(x['n']),x['p']):float(x['m'] or 0) for x in rows}
_rest=sorted([q for q in pool if str(q[0]) not in _AD and q[3] in opp],key=lambda q:-_pr.get((nz(q[1]),q[2]),0))
for _i,q in enumerate(_rest):_AD[str(q[0])]=[round(_mx+1+_i*0.5,2),0.0]
print('ADP from DraftKings',len(_AD)-len(_rest),'+ filled by projection',len(_rest))
json.dump({'adp':_AD},open(W+'/adp.json','w'))
CL=json.loads(json.dumps(B.get('calls',{}))) if not os.path.exists(_GS) else {'sit':{}}   # the Sunday sheet's sit calls belong to that sheet
CL.setdefault('sit',{}).update(SIT)
for k,v in (G.get('calls') or {}).items():CL.setdefault(k,{}).update(v)  # per-slate sit calls override the Sunday ones
json.dump(CL,open(W+'/calls.json','w'))
for _f,_v in (G.get('obs') or {}).items():   # per-slate field-habit overrides: obs/fit.json keys merged, obs/kshare.json replaced
    _p=W+'/obs/'+_f+'.json';_o=json.load(open(_p)) if _f=='fit' else {};_o.update(_v);json.dump(_o,open(_p,'w'))
k=G.get('contest') or {}
json.dump(dict(seats=G.get('seats') or 6,tiers=k.get('tiers'),entries=k.get('max') or G.get('maxEntries'),fee=k.get('fee'),src='DraftKings tournament: '+str(k.get('name') or G['group'])),open(W+'/cfg.json','w'))
D=dict(M);[D.pop(x,None) for x in ('assume','stk')]
D.update(group=int(G['group']),dkpool=pool,note='%s: per-slate build. Projections from the saved sheet (%d players matched), ADP and %% drafted from DraftKings when the slate was saved, %s seats, this contest\'s payouts.'%(k.get('name') or 'Draft group '+str(G['group']),len(pool)-len(miss),G.get('seats')))
json.dump(D,open(W+'/data.json','w'))
print('group',G['group'],'seats',G.get('seats'),'pool',len(pool),'teams',sorted(teams),'unmatched',len(miss),miss[:15])
