# Reads a DraftKings contest standings CSV (or the .zip DK downloads) and writes the field's roster shapes (QB-RB-WR-TE) as a refit target:
#   python3 standings_shapes.py <standings.csv|zip> <out.json>
# Lobby size: a slate with 120+ distinct players drafted is a Sunday main (6 seats), fewer is a small slate (4 seats). The extension's
# "Refit field from standings" does the same in the browser and writes br/input/shapes/seats<N>.json.
import sys,csv,re,io,json,zipfile,collections,time
src,out=sys.argv[1],sys.argv[2]
if src.endswith('.zip'):
    z=zipfile.ZipFile(src);txt=z.read([n for n in z.namelist() if n.endswith('.csv')][0]).decode('utf-8-sig')
else:txt=open(src,encoding='utf-8-sig').read()
R=list(csv.reader(io.StringIO(txt)))
rx=re.compile(r'(QB|RB|WR|TE|FLEX|BENCH) (.+?)(?= (?:QB|RB|WR|TE|FLEX|BENCH) |$)')
L=[rx.findall(r[5]) for r in R[1:] if len(r)>5 and r[5]]
pos={}
for l in L:
    for s,nm in l:
        if s in('QB','RB','WR','TE'):pos[nm]=s
C=collections.Counter();n=0;pl=set()
for l in L:
    if len(l)!=7:continue
    pl.update(nm for s,nm in l)
    c=collections.Counter(pos.get(nm,'?') for s,nm in l)
    if c['?']:continue
    n+=1;C['%d-%d-%d-%d'%(c['QB'],c['RB'],c['WR'],c['TE'])]+=1
seats=6 if len(pl)>=120 else 4
o=dict(seats=seats,n=n,players=len(pl),at=int(time.time()*1000),src=src.split('/')[-1],shapes={k:round(v/n,4) for k,v in C.most_common()})
json.dump(o,open(out,'w'),indent=1);print('lineups',n,'players',len(pl),'-> seats',seats,'|',' '.join('%s %.0f%%'%(k,100*v) for k,v in list(o['shapes'].items())[:5]))
