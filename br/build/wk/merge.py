# Merge a fresh prep.py output with the fields the pipeline carries over, stamp a version, and write every copy.  usage: merge.py <new data.json> <ver> <built>
import json,sys,os
R=os.environ.get('BR_ROOT','/home/claude/br')
N=json.load(open(sys.argv[1]));L=json.load(open(R+'/data.json'));ver,built=sys.argv[2],sys.argv[3]
_S={x['name']:x for x in json.load(open(R+'/tools/slate.json'))}
for p in N['players']:   # id, DK ADP, % drafted, status, source and note come from the slate file
    x=_S[p['n']];p.update(id=x['id'],dkadp=x['dkadp'],dp=x['dp'],st='' if x['status'] in ('None',None) else x['status'],src=x['src'],note=x['note'],h=1 if x['home'] else 0)
_SC=json.load(open(R+'/wk/scen.json'))
for p in N['players']:
    if p['n'] in _SC:p['sit']=round(1-_SC[p['n']]['p'],4)   # sit chance built into his simulated scores
_BS={x['name']:x['bsit'] for x in json.load(open(R+'/tools/slate.json')) if x.get('bsit')}
for p in N['players']:
    if p['n'] in _BS:p['sit']=_BS[p['n']]   # a backup: sits whenever his starter plays
for k in ('colors','group','note','gameType','dkpool'):N[k]=L[k]
if 'assume' not in N:N['assume']=L['assume']
N['ver']=ver;N['built']=built
json.dump(N,open(R+'/out.json','w'),separators=(',',':'))
print('written',ver,len(json.dumps(N))//1024,'KB',[k for k in N if k not in L],[k for k in L if k not in N])
