# Fits the field's roster-shape spread to a standings target: python3 fitshapes.py <target.json> <fit.json to update>
# Run from wk/ after foundation2. Tries values of e (picks a seat waits before a third RB) with calib.py and keeps the one whose
# field shapes are closest (sum of absolute share gaps) to the target. Position averages stay pinned to DK draft % by calib.
# Skips when fit.json already records this target (shp_at). Writes e, shp_at, shp_err into fit.json.
import sys,json,subprocess
T=json.load(open(sys.argv[1]));FP=sys.argv[2];F=json.load(open(FP))
if F.get('shp_at')==T['at']:print('fitshapes: target already fitted (e=%s)'%F.get('e'));sys.exit(0)
tgt=T['shapes'];best=None
def err(S):return sum(abs(tgt.get(k,0)-S.get(k,0)) for k in set(tgt)|set(S))
for e in (3,6,9,12,15,18,21,24):
    F['e']=e;json.dump(F,open(FP,'w'),separators=(',',':'))
    subprocess.run(['python3','calib.py'],check=True,stdout=subprocess.DEVNULL)
    S=json.load(open('shapes_out.json'));x=err(S)
    print('fitshapes e=%d err %.3f |'%(e,x),' '.join('%s %.0f%%'%(k,100*v) for k,v in sorted(S.items(),key=lambda z:-z[1])[:4]))
    if best is None or x<best[0]:best=(x,e)
F['e']=best[1];F['shp_at']=T['at'];F['shp_err']=round(best[0],3);F['shp_n']=T.get('n')
json.dump(F,open(FP,'w'),separators=(',',':'));print('fitshapes: e=%d (err %.3f) from %s lineups'%(best[1],best[0],T.get('n')))
