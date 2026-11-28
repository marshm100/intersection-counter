"""For a wb1 item: which RAW tracker ids (pre_sf0 dump) make up its LINKED id (lka2190b_pre_sf0 dump, what the counts use),
with each piece's frames, first/last box. Tells whether a theft is the tracker or the tracklet linker. Read-only.
usage: theft_pieces.py ITEM..."""
import sys, sqlite3, numpy as np
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as ej
from backend.services.detection_cache import parquet_path
from backend.services.pass2_replay import load_dump, tracks_dir
con=sqlite3.connect(f'file:data/projects/{ej.PROJ}/project.db?mode=ro',uri=True)
chash=con.execute('select content_hash from videos where camera_id=2').fetchone()[0]
root=tracks_dir(parquet_path(ej.PROJ,2,chash,'sf0_study_0700')).parent
cache={}
def dump(n):
    if n not in cache: cache[n]=np.asarray(load_dump(root/f'{n}.tracks'))
    return cache[n]
for iid in map(int,sys.argv[1:]):
    W,t=con.execute('select window,vehicle_track_id from audit_items where item_id=?',(iid,)).fetchone()
    L=dump(f'lka2190b_pre_sf0_{W}'); R=dump(f'pre_sf0_{W}')
    p=L[L[:,0]==t]; p=p[np.argsort(p[:,1])]; f0=p[0,1]
    key={(int(r[1]),round(float(r[2]),1),round(float(r[3]),1)) for r in p}
    sub=R[(R[:,1]>=p[0,1])&(R[:,1]<=p[-1,1])]
    hit=[r for r in sub if (int(r[1]),round(float(r[2]),1),round(float(r[3]),1)) in key]
    ids=sorted({int(r[0]) for r in hit},key=lambda i:min(h[1] for h in hit if int(h[0])==i))
    print(f'--- {iid} {W[-4:]} linked id {t}: {len(p)} rows, {len(hit)} found in raw, raw ids {ids}')
    for i in ids:
        q=np.array([h for h in hit if int(h[0])==i]); q=q[np.argsort(q[:,1])]
        print(f'   raw {i:6d} f+{int(q[0,1]-f0):5d}..f+{int(q[-1,1]-f0):5d} n {len(q):4d}  ({q[0,2]:.0f},{q[0,3]:.0f})w{q[0,4]:.0f} -> ({q[-1,2]:.0f},{q[-1,3]:.0f})w{q[-1,4]:.0f}')
