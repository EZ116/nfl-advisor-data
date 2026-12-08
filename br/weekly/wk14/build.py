# Week 14 placeholder projections: last two weekly sheets, each scaled by (Week 14 team total / that week's team total) ^ position power, blended 81/19.
import json,re,csv
nz=lambda n:" ".join(re.sub(r"\b(jr|sr|ii|iii|iv)\b","",re.sub(r"[.'’]","",n.lower())).split())
TF={'LA':'LAR','WSH':'WAS','JAC':'JAX'}
def load(f,cp,cc):
    W={}
    for l in open(f).read().splitlines()[1:]:
        r=l.split('\t')
        if len(r)>max(cp,cc) and r[1] in('QB','RB','WR','TE'):
            try:W[nz(r[0])]={'n':r[0],'p':r[1],'t':TF.get(r[2],r[2]),'m':float(r[cp]),'c':float(r[cc])}
            except:pass
    return W
A=load('../tools/etr1129full.tsv',5,10);B=load('../in/final_proj_1206.tsv',4,10)
L=json.load(open('lines.json'));W12,W13,W14=L['W12'],L['W13'],L['W14'];C=json.load(open('calls.json'))
RET=set(nz(x) for x in C['in'])
CAP=0.30
rat=lambda x:max(1-CAP,min(1+CAP,x))
PW={'QB':0.83,'RB':0.68,'WR':0.45,'TE':0.62};sit={nz(k):v for k,v in C['sit'].items()}
out=[]
for k in set(A)|set(B):
    b=B.get(k);a=A.get(k);x=b or a;t=x['t']
    if t not in W14 or W14[t]['day']!='Sun':continue
    parts=[]
    if b and b['t'] in W13:parts.append((0.81,b['m']*rat(W14[t]['tot']/W13[b['t']]['tot'])**PW[x['p']],b))
    if a and a['t']==t and a['t'] in W12:parts.append((0.19,a['m']*rat(W14[t]['tot']/W12[a['t']]['tot'])**PW[x['p']],a))
    if not parts:continue
    ret=k in RET
    if not b and t in W13 and not ret:continue      # his team played last week and he was not on that sheet: out or benched, so dropped unless Eric says he is back
    w=sum(p[0] for p in parts);m=sum(p[0]*p[1] for p in parts)/w;src=parts[0][2];cr=src['c']/src['m'] if src['m']>0 else 1.7
    out.append({'n':x['n'],'p':x['p'],'t':t,'o':('' if W14[t]['home'] else '@')+W14[t]['opp'],'m':round(m,1),'c':round(m*cr,1),'last':b['m'] if b else None,'prev':a['m'] if a and a['t']==t else None,'sit':sit.get(k,0),'tt':W14[t]['tot'],'only12':not(b and b['t'] in W13),'only13':not(a and a['t']==t),'ret':ret})
# Eric's manual rules (12/7)
ks={nz(r['n']):r for r in out}
def put(n,p,t,m,like,s=None,note=''):
    k=nz(n);r=ks.get(k)
    if not r:
        r={'n':n,'p':p,'t':t,'o':('' if W14[t]['home'] else '@')+W14[t]['opp'],'last':None,'prev':None,'tt':W14[t]['tot'],'only12':False,'only13':False,'ret':True};out.append(r);ks[k]=r
    L=ks[nz(like)];r['c']=round(m*L['c']/L['m'],1) if L['m'] else round(m*1.7,1);r['m']=round(m,1);r['sit']=sit.get(k,0) if s is None else s;r['note']=note
put('Tee Higgins','WR','CIN',0.8*ks['jamarr chase']['m'],"Ja'Marr Chase",note='80% of Chase')
g3=[sum(v['m'] for v in B.values() if v['t']=='NYG' and v['p']=='RB'),sum(v['m'] for v in A.values() if v['t']=='NYG' and v['p']=='RB'),sum(float(r[5]) for r in (l.split('\t') for l in open('../tools/weeks2.tsv').read().splitlines()) if len(r)>5 and r[0]=='1122' and r[3]=='NYG' and r[2]=='RB')]
print('NYG RB totals 12/6, 11/29, 11/22:',[round(x,1) for x in g3])
gp=sum(g3)/3-2
sk=dict(ks['cam skattebo'])
put('Devin Singletary','RB','NYG',2,'Devin Singletary',note='set to 2')
ks['cam skattebo'].update(sk);put('Tyrone Tracy','RB','NYG',gp/2,'Cam Skattebo',note='half of NYG pool');put('Cam Skattebo','RB','NYG',gp/2,'Cam Skattebo',note='half of NYG pool')
put('Andy Dalton','QB','ATL',ks['michael penix']['m'],'Michael Penix',s=0,note='= Penix')
put('Marcus Mariota','QB','WAS',0.8*ks['jayden daniels']['m'],'Jayden Daniels',s=1-sit.get('jayden daniels',0),note='80% of Daniels, plays only if Daniels sits')
# returning players Eric called in (12/7): average of their last healthy sheets
def newp(n,p,t,m,cr,note):
    out.append({'n':n,'p':p,'t':t,'o':('' if W14[t]['home'] else '@')+W14[t]['opp'],'m':round(m,1),'c':round(m*cr,1),'last':None,'prev':None,'sit':0,'tt':W14[t]['tot'],'only12':False,'only13':False,'ret':True,'note':note})
newp('Brock Bowers','TE','LV',15.5,1.85,'set by Eric')
sf=[r for r in out if r['t']=='SF' and r['p'] in('WR','TE')];S=sum(r['m'] for r in sf);f=(S-4.5)/S   # half of Deebo's 9 comes from the group (Eric, 12/7)
print('SF WR/TE pool',round(S,1),'factor',round(f,3))
for r in sf:r['m']=round(r['m']*f,1);r['c']=round(r['c']*f,1);r['note']='cut to make room for Deebo'
newp('Deebo Samuel','WR','SF',9.0,1.9,'set by Eric, taken from SF WR/TE')
my=ks['michael mayer'];my['c']=round(my['c']*5.5/my['m'],1);my['m']=5.5;my['note']='set by Eric'
# Eric's game-by-game review overrides (12/8): exact projection, ceiling keeps its ratio
import os
if os.path.exists('overrides.json'):
    kk={nz(r['n']):r for r in out}
    for n,v in json.load(open('overrides.json')).items():
        r=kk[nz(n)];r['c']=round(r['c']*v/r['m'],1) if r['m'] else round(v*1.8,1);r['m']=v;r['note']='set by Eric in review'
out.sort(key=lambda r:-r['m'])
w=csv.writer(open('proj_wk14_v1.tsv','w',newline=''),delimiter='\t');w.writerow(['Player','Pos','Team','Opp','DK Proj','DK Ceiling','Sit','Last week','Two weeks ago','Team total'])
for r in out:w.writerow([r['n'],r['p'],r['t'],r['o'],r['m'],r['c'],r['sit'],r['last'] or '',r['prev'] or '',r['tt']])
json.dump(out,open('proj_wk14_v1.json','w'))
if __name__=='__main__':
    print('players projected',len(out),'| 8+ pts',sum(1 for r in out if r['m']>=8))
    for pos in ['QB','RB','WR','TE']:
        g=[r for r in out if r['p']==pos][:10 if pos!='TE' else 7];print(pos+': '+' | '.join('%s %s %.1f%s%s'%(r['n'].split(' ',1)[1] if ' ' in r['n'] else r['n'],r['o'],r['m'],(' (%.1f)'%r['last']) if r['last'] else ((' (W12 %.1f)'%r['prev']) if r['prev'] else ' (set)'),(' sit %d%%'%round(100*r['sit'])) if r['sit'] else '') for r in g))
    ks={nz(r['n']):r for r in out}
    need=['Andy Dalton','Marcus Mariota','Cam Skattebo','Tyrone Tracy','Dallas Goedert','Brenton Strange','Tee Higgins','Davante Adams','Bhayshul Tuten','Brock Bowers','Lamar Jackson','Jonathan Taylor','Ashton Jeanty','Breece Hall','Derrick Henry','Daniel Jones','Geno Smith','Justin Fields','Aaron Rodgers','Tyrod Taylor','Mark Andrews','Zay Flowers','Garrett Wilson','Michael Pittman','Jakobi Meyers']
    print('check:',' | '.join('%s %s'%(n,('%.1f%s'%(ks[nz(n)]['m'],' (2-wk-old sheet only)' if ks[nz(n)]['only12'] else '')) if nz(n) in ks else 'NONE') for n in need))
    print('QBs by team:',' | '.join('%s %s %.1f'%(r['t'],r['n'],r['m']) for r in out if r['p']=='QB' and r['m']>=9))
    print('teams with no QB 9+:',sorted(set(W14[t]['opp'] for t in W14)-set(r['t'] for r in out if r['p']=='QB' and r['m']>=9)-set(t for t in W14 if W14[t]['day']!='Sun')))
