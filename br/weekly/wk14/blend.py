# Dec 9: blend with the outside sheet (ext_sheet/sheet_1209.tsv).
#   - players Eric set by hand: 50/50 his number and the sheet's
#   - players he did not touch (my placeholder estimate): the sheet's number
#   - role calls kept as Eric made them: Giants backfield, Deebo, Goedert, Mariota (80% of Daniels); Montgomery out (IR), Marks at the sheet's number; Daniels at the sheet's number
import json,re,sys
nz=lambda n:" ".join(re.sub(r"\b(jr|sr|ii|iii|iv|v)\b","",re.sub(r"[.'’]","",n.lower())).split())
MODE=sys.argv[1] if len(sys.argv)>1 else 'smart'      # 'smart' as above, or 'half' = 50/50 for every matched player
A=json.load(open('proj_wk14_v1.json'));ov={nz(k) for k in json.load(open('overrides.json'))};W=json.load(open('lines.json'))['W14']
S={}
for l in open('ext_sheet/sheet_1209.tsv').read().splitlines()[1:]:
    r=l.split('\t')
    if len(r)>=8 and r[0].strip():S[nz(r[0])]={'n':r[0],'p':r[1],'t':{'LA':'LAR'}.get(r[2],r[2]),'m':float(r[6]),'c':float(r[7])}
A0={nz(r['n']):r['m'] for r in A}
KEEP={nz(x) for x in('Cam Skattebo','Tyrone Tracy','Devin Singletary','Deebo Samuel','Dallas Goedert')};TAKE={nz(x) for x in('Woody Marks','Jayden Daniels')};DROP={nz('David Montgomery')}
out=[];log=[]
for r in A:
    k=nz(r['n']);s=S.get(k);old=r['m']
    if k in DROP:continue
    if s and k not in KEEP and r['sit']<1:
        new=s['m'] if (k in TAKE or (MODE=='smart' and k not in ov)) else round((old+s['m'])/2,1)
        r=dict(r,m=round(new,1),c=round(new*s['c']/s['m'],1),note=('sheet' if new==s['m'] else '50/50 with sheet'))
        if abs(new-old)>=0.05:log.append((round(new-old,1),r['n'],r['p'],r['t'],old,s['m'],r['m'],k in ov))
    out.append(r)
ks={nz(r['n']):r for r in out}
# the sheet has no Deebo; Eric keeps him at 9.0 with half of that taken from the other 49ers pass catchers (his Dec 7 rule), re-applied to the sheet's numbers
sf=[r for r in out if r['t']=='SF' and r['p'] in('WR','TE') and nz(r['n'])!=nz('Deebo Samuel') and nz(r['n']) in S];C=json.load(open('calls.json'))['sit'];SIT={nz(k):v for k,v in C.items()};T=sum(S[nz(r['n'])]['m'] for r in sf);f=(T-4.5*(1-SIT.get(nz('Deebo Samuel'),0)))/T   # room for Deebo shrinks with his chance of sitting
for r in sf:
    k=nz(r['n']);base=S[k]['m']*f;old=A0.get(k,r['m']);new=base if (MODE=='smart' and k not in ov) else (old+base)/2;r['m']=round(new,1);r['c']=round(new*S[k]['c']/S[k]['m'],1);r['note']='sheet, less room for Deebo'
# a backup's number rises by the starter's sit chance x 60% of the starter's projection (the share of the work assumed to pass to him)
for bk,st in(('Dylan Sampson','Quinshon Judkins'),('Tyrone Tracy','Cam Skattebo')):
    b,t=ks[nz(bk)],ks[nz(st)];add=SIT.get(nz(st),0)*0.6*t['m'];r0=b['c']/b['m'];b['m']=round(b['m']+add,1);b['c']=round(b['m']*r0,1);b['note']='plus %s sit share'%st
d=ks[nz('Jayden Daniels')];m=ks[nz('Marcus Mariota')];m['m']=round(0.8*d['m'],1);m['c']=round(0.8*d['c'],1)
for k,s in S.items():
    if k not in ks and k not in DROP and s['t'] in W and W[s['t']]['day']=='Sun':
        out.append({'n':s['n'],'p':s['p'],'t':s['t'],'o':('' if W[s['t']]['home'] else '@')+W[s['t']]['opp'],'m':s['m'],'c':s['c'],'last':None,'prev':None,'sit':0,'tt':W[s['t']]['tot'],'only12':False,'only13':False,'ret':True,'note':'sheet (new)'});log.append((s['m'],s['n'],s['p'],s['t'],0,s['m'],s['m'],False))
out.sort(key=lambda r:-r['m']);json.dump(out,open('proj_final.json','w'));json.dump(log,open('blend_log.json','w'))
if __name__=='__main__':
    log.sort();print(MODE,'players',len(out),'moved',len(log),'| avg abs move %.2f'%(sum(abs(a[0]) for a in log)/len(log)))
    f=lambda a:'| %s%s | %s %s | %.1f | %.1f | %.1f | %+.1f |'%(a[1],'*' if a[7] else '',a[2],a[3],a[4],a[5],a[6],a[0])
    print('UP');[print(f(a)) for a in log[::-1][:10]];print('DOWN');[print(f(a)) for a in log[:10]]
    for p in('QB','RB','WR','TE'):print(p,', '.join('%s %.1f'%(r['n'],r['m']) for r in [r for r in out if r['p']==p and r['sit']<1][:6]))
