"""Every counted 28->29 event: how long the track sits still from birth (ground point within 12 px of its birth point) and where
it is born; split by EB red/green minute (Mio EB thru+left <= R). Plus the still-box population in the top row. Read-only.
usage: ebr_wait.py WINDOW [R=2]"""
import sys, sqlite3, numpy as np
from collections import Counter
from datetime import datetime, time as dtime
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as EJ, v2_score_dev as S
W=sys.argv[1]; R=int(sys.argv[2]) if len(sys.argv)>2 else 2
site=S.SITES[S.CORRIDOR]; mio=S.load_miovision(2,site)
con=sqlite3.connect('file:data/projects/97a7849a/project.db?mode=ro',uri=True)
chash=con.execute('select content_hash from videos where video_id=2').fetchone()[0]
db,rows=EJ.locate('sf0',{2:'sf0_'},2,W,chash); d=sqlite3.connect(f'file:{db}?mode=ro',uri=True)
rows=rows[np.lexsort((rows[:,1],rows[:,0]))]; ids,st=np.unique(rows[:,0],return_index=True); en=np.r_[st[1:],len(rows)]
T={int(i):rows[a:b] for i,a,b in zip(ids,st,en)}
def wait(r):
    p=np.c_[r[:,2],r[:,3]+r[:,5]/2]; dd=np.hypot(*(p-p[0]).T); k=np.argmax(dd>12) if (dd>12).any() else len(r)-1
    return (r[k,1]-r[0,1])/25, p[0]
def red(ts):
    x=mio.get(dtime(ts.hour,ts.minute)); return None if x is None else (x.get(('EB','thru'),0)+x.get(('EB','left'),0))<=R
top=lambda b: 440<=b[0]<=640 and 100<=b[1]<=145
out={True:[],False:[]}
for t,ts in d.execute("select vehicle_track_id,timestamp_real from vehicle_events where camera_id=2 and coalesce(rejected,0)=0 and origin_leg_id=28 and destination_leg_id=29"):
    rd=red(datetime.fromisoformat(ts)); r=T.get(int(t))
    if rd is None or r is None: continue
    w,b=wait(r); out[rd].append((w,top(b)))
for rd in (False,True):
    a=np.array(out[rd]); 
    if not len(a): continue
    w=a[:,0]; tp=a[:,1].astype(bool)
    print(f"{'RED  ' if rd else 'GREEN'} n={len(a):4d}  born in top row {tp.sum():4d}  still>=5s {int((w>=5).sum()):4d}  still>=5s AND top row {int(((w>=5)&tp).sum()):4d}  median still {np.median(w):.1f}s")
# still-box population: tracks whose ground point never moves > 12 px, centred in the top row
dur=[]
for t,r in T.items():
    p=np.c_[r[:,2],r[:,3]+r[:,5]/2]
    if np.hypot(*(p-p[0]).T).max()<=12 and top(p[0]): dur.append((r[-1,1]-r[0,1])/25)
dur=np.array(dur); print(f"\nnever-moving tracks in top row: {len(dur)}; life s: median {np.median(dur):.0f}, p90 {np.percentile(dur,90):.0f}, max {dur.max():.0f}; >=120 s: {(dur>=120).sum()}")
