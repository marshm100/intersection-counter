"""WB-right per minute, ours vs Miovision, per window: distribution of (ours - Mio) per minute and per 15-min bin, and the
minutes with the largest excess. Read-only. usage: wbr_permin.py [APP=WB] [MV=right]"""
import sys
from collections import Counter
from datetime import time as dtime
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import v2_score_dev as S
A=sys.argv[1] if len(sys.argv)>1 else 'WB'; M=sys.argv[2] if len(sys.argv)>2 else 'right'
site=S.SITES[S.CORRIDOR]; leg_dir=S.leg_dir_for(S.CORRIDOR,2,site); mio=S.load_miovision(2,site)
for win in ('study_0700','study_1100','study_1600'):
    db=f'data/projects/97a7849a/_replay_scratch/fleet_20260908/sf0_cam2_sf0_{win}.db'
    lo,hi=site['windows'][win]; pm=S.per_min_from_events(S.events_from_db(db,2,site),leg_dir)
    k=next(k for m in mio for k in mio[m] if k[0]==A and str(k[1]).lower().startswith(M[:2]))
    mins=sorted(m for m in mio if lo<=m.hour<hi)
    dif=[(m,pm.get(m,{}).get(k,0)-mio[m].get(k,0),mio[m].get(k,0)) for m in mins]
    tot=sum(x for _,x,_ in dif); mt=sum(r for *_,r in dif)
    print(f'{win} {k}: Mio {mt} ours {mt+tot} excess {tot:+d} over {len(mins)} min; per-minute diff {dict(sorted(Counter(x for _,x,_ in dif).items()))}')
    print('   top minutes:',' '.join(f'{m.strftime("%H:%M")}{x:+d}(mio {r})' for m,x,r in sorted(dif,key=lambda t:-t[1])[:6]))
    print('   by 15 min  :',' '.join(f'{sum(x for m,x,_ in dif if m.hour==h and q<=m.minute<q+15):+d}' for h in range(lo,hi) for q in (0,15,30,45)))
