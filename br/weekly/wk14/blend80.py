# Dec 9 (evening): Eric's ask - 80% the new sheet (ext_sheet/sheet_1209b.tsv, DK Proj / DK Ceiling), 20% our current numbers (proj_final_5050.json). Player missing or blank on the sheet -> our number.
import json,re
nz=lambda n:" ".join(re.sub(r"\b(jr|sr|ii|iii|iv|v)\b","",re.sub(r"[.'’]","",n.lower())).split())
A=json.load(open('proj_final_5050.json'));W=json.load(open('lines.json'))['W14'];S={}
for l in open('ext_sheet/sheet_1209b.tsv').read().splitlines()[1:]:
    r=l.split('\t')
    if len(r)>=13 and r[1] in('QB','RB','WR','TE') and r[4].strip():
        try:S[(nz(r[0]),r[1])]={'n':r[0],'p':r[1],'t':{'LA':'LAR'}.get(r[2],r[2]),'m':float(r[4]),'c':float(r[10]),'sl':r[12]}
        except ValueError:pass
out=[];log=[];blank=[]
for r in A:
    k=(nz(r['n']),r['p']);s=S.get(k);old=r['m']
    if s and r['sit']<1 and s['m']>0:
        new=round(.8*s['m']+.2*old,1);r=dict(r,m=new,c=round(max(new,.8*s['c']+.2*r['c']),1),note='80% sheet / 20% ours');log.append((round(new-old,1),r['n'],r['p'],r['t'],old,s['m'],new))
    elif old>=5:blank.append((r['n'],r['p'],r['t'],old,r['sit']))
    out.append(r)
ks={(nz(r['n']),r['p']) for r in out};new=[]
for k,s in S.items():
    if k not in ks and s['sl']=='Main' and s['t'] in W and W[s['t']]['day']=='Sun' and s['m']>=1:
        out.append({'n':s['n'],'p':s['p'],'t':s['t'],'o':('' if W[s['t']]['home'] else '@')+W[s['t']]['opp'],'m':s['m'],'c':s['c'],'last':None,'prev':None,'sit':0,'tt':W[s['t']]['tot'],'only12':False,'only13':False,'ret':True,'note':'sheet (new)'});new.append((s['n'],s['p'],s['t'],s['m']))
out.sort(key=lambda r:-r['m']);json.dump(out,open('proj_final.json','w'));json.dump({'log':log,'blank':blank,'new':new},open('blend80_log.json','w'))
log.sort();print('players',len(out),'blended',len(log),'avg abs move %.2f'%(sum(abs(a[0]) for a in log)/len(log)))
f=lambda a:'%s|%s %s|%.1f|%.1f|%.1f|%+.1f'%(a[1],a[2],a[3],a[4],a[5],a[6],a[0])
print('UP');[print(f(a)) for a in log[::-1][:12]];print('DOWN');[print(f(a)) for a in log[:12]]
print('BLANK (ours kept):',blank);print('NEW from sheet:',new)
for p in('QB','RB','WR','TE'):print(p,', '.join('%s %.1f'%(r['n'],r['m']) for r in [r for r in out if r['p']==p and r['sit']<1][:16]))
