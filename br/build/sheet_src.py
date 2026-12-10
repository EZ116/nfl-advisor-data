# One projection source for every slate: br/input/sheet.tsv (the full pasted sheet, all slates) with
# br/input/proj_overrides.json (Eric's player-specific numbers) on top. Used by run.sh (Sunday main) and group_input.py (per-slate).
import json,os
R=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','input')
def available():return os.path.exists(os.path.join(R,'sheet.tsv'))
def rows():
    L=[l for l in open(os.path.join(R,'sheet.tsv')).read().splitlines() if l.strip()]
    sep='\t' if '\t' in L[0] else ',';H=[h.strip().lower() for h in L[0].split(sep)];ix=H.index
    c=dict(n=ix('player'),p=ix('pos'),t=ix('team'),o=ix('opp'),m=ix('dk proj'),ce=ix('dk ceiling'));sl=ix('slate') if 'slate' in H else None
    out=[]
    for l in L[1:]:
        r=l.split(sep)
        if len(r)<=max(c.values()):continue
        out.append(dict(n=r[c['n']],p=r[c['p']],t=r[c['t']],o=r[c['o']],m=r[c['m']],ce=r[c['ce']],sl=(r[sl] if sl is not None and len(r)>sl else 'Main') or 'Main'))
    p=os.path.join(R,'proj_overrides.json')
    if os.path.exists(p):
        O=json.load(open(p)).get('players',{});seen=set()
        for x in out:
            v=O.get(x['n'])
            if v:x['m']='%.1f'%v['proj'];x['ce']='%.1f'%v.get('ceil',float(x['ce'] or 0));seen.add(x['n'])
        for n,v in O.items():
            if n not in seen and 'pos' in v:out.append(dict(n=n,p=v['pos'],t=v['team'],o=v['opp'],m='%.1f'%v['proj'],ce='%.1f'%v['ceil'],sl=v.get('slate','Main')))
    return out
