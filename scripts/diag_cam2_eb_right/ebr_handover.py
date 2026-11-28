"""Counted 28->29 tracks born where another track died <= 2 s before and <= 20 px away (an id hand-over): what was the earlier
track's fate (track_fates: counted o->d / dropped reason), red vs green minute. A counted predecessor = the car may be counted twice.
usage: ebr_handover.py WINDOW [R=2] [SHOW=0]"""
import sys, sqlite3, numpy as np
from collections import Counter
from datetime import datetime, time as dtime
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as EJ, v2_score_dev as S
W=sys.argv[1]; R=int(sys.argv[2]) if len(sys.argv)>2 else 2; SHOW=len(sys.argv)>3 and sys.argv[3]=='1'
site=S.SITES[S.CORRIDOR]; mio=S.load_miovision(2,site)
con=sqlite3.connect('file:data/projects/97a7849a/project.db?mode=ro',uri=True)
chash=con.execute('select content_hash from videos where video_id=2').fetchone()[0]
db,rows=EJ.locate('sf0',{2:'sf0_'},2,W,chash); d=sqlite3.connect(f'file:{db}?mode=ro',uri=True)
rows=rows[np.lexsort((rows[:,1],rows[:,0]))]; ids,st=np.unique(rows[:,0],return_index=True); en=np.r_[st[1:],len(rows)]
T={int(i):rows[a:b] for i,a,b in zip(ids,st,en)}
g=lambda r:np.c_[r[:,2],r[:,3]+r[:,5]/2]
D=np.array([[t,r[-1,1],*g(r)[-1]] for t,r in T.items()])
fate={int(t):(disp,reason,o,de) for t,disp,reason,o,de in d.execute("select vehicle_track_id,disposition,reason,origin_leg_id,destination_leg_id from track_fates where camera_id=2")}
counted={int(t):(o,de) for t,o,de in d.execute("select vehicle_track_id,origin_leg_id,destination_leg_id from vehicle_events where camera_id=2 and coalesce(rejected,0)=0")}
def red(ts):
    x=mio.get(dtime(ts.hour,ts.minute)); return None if x is None else (x.get(('EB','thru'),0)+x.get(('EB','left'),0))<=R
out={True:Counter(),False:Counter()}; n={True:0,False:0}; ex=[]
for t,ts in d.execute("select vehicle_track_id,timestamp_real from vehicle_events where camera_id=2 and coalesce(rejected,0)=0 and origin_leg_id=28 and destination_leg_id=29"):
    t=int(t); ts=datetime.fromisoformat(ts); rd=red(ts)
    if rd is None or t not in T: continue
    n[rd]+=1; r=T[t]; b=g(r)[0]; f0=r[0,1]
    m=(D[:,0]!=t)&(D[:,1]<=f0)&(D[:,1]>=f0-50)&(np.hypot(D[:,2]-b[0],D[:,3]-b[1])<=20)
    if not m.any(): continue
    p=int(D[np.flatnonzero(m)[np.argmax(D[m,1])],0])
    if p in counted: k='counted %s->%s'%counted[p]
    elif p in fate: k='dropped %s'%fate[p][1]
    else: k='no fate row'
    out[rd][k]+=1; ex.append((ts.strftime('%H:%M:%S'),rd,p,t,k,int((f0-T[p][-1,1])),tuple(int(v) for v in b)))
for rd in (False,True):
    print(f"{'RED  ' if rd else 'GREEN'} n={n[rd]}  hand-overs {sum(out[rd].values())}:",out[rd].most_common(8))
if SHOW:
    for e in ex:
        if e[1]: print('  ',e)
