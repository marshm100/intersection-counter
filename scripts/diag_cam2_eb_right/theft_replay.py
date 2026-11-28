"""Replay the default tracker (CPU, from the sf0 detection cache) over a wb1 theft item and log every match the
replayed id makes: stage, was_lost, frames since seen, predicted box vs observed-before vs detection. Shows WHICH
stage makes the gap re-association with the impossible size change. Read-only (no dump written).
usage: theft_replay.py ITEM [WARM_S=30]"""
import sys, sqlite3, numpy as np
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as ej
from backend.services.detection_cache import parquet_path, DetectionCacheReader
from backend.services.tracker import create_tracker_backend
from backend.services.pipeline import _class_agnostic_nms
from backend import config as C
iid=int(sys.argv[1]); warm=float(sys.argv[2]) if len(sys.argv)>2 else 30
con=sqlite3.connect(f'file:data/projects/{ej.PROJ}/project.db?mode=ro',uri=True)
chash,fps=con.execute('select content_hash,fps from videos where camera_id=2').fetchone()
W,t=con.execute('select window,vehicle_track_id from audit_items where item_id=?',(iid,)).fetchone()
rows=ej.locate('sf0',{2:'sf0_'},2,W,chash)[1]; p=rows[rows[:,0]==t]; p=p[np.argsort(p[:,1])]
f0,f1=int(p[0,1]),int(p[-1,1]); s0=f0-int(warm*fps)
be=create_tracker_backend('bytetrack',track_activation_threshold=0.25,minimum_matching_threshold=0.8,frame_rate=int(fps),
                          frame_size=(640,480),collect_backfill=True)
be.byte_track.match_log=[]
dump={int(r[1]):r for r in p}
mine=None; seen={}
for f,dets in DetectionCacheReader(parquet_path(ej.PROJ,2,chash,'sf0_'+W)).iter_frames():
    if f<s0: continue
    if f>f1: break
    if C.PRE_TRACK_NMS_IOU is not None and len(dets)>1: dets=_class_agnostic_nms(dets,float(C.PRE_TRACK_NMS_IOU))
    out=be.update(dets,f)
    if mine is None and f in dump:   # the replay id whose box sits on the dump's first box
        d=dump[f]
        for o in out:
            if np.hypot(o['center'][0]-d[2],o['center'][1]-d[3])<3: mine=o['track_id']; print(f'dump id {t} = replay id {mine} at f {f}')
    for o in out:
        if o['track_id']==mine: seen[f]=o
ml=be.byte_track.match_log
ints=set()
for m in ml:
    o=seen.get(m[0])
    if o and max(abs(a-b) for a,b in zip(m[6],o['bbox']))<1: ints.add(m[1])
print(f'replay ext id {mine}: frames {len(seen)} (dump {len(p)}), internal ids {sorted(ints)}')
last=None
for m in ml:
    if m[1] not in ints: continue
    pw=m[5][2]-m[5][0]; dw=m[6][2]-m[6][0]; lw=(last[2]-last[0]) if last else dw
    if m[4]>=3 or m[2]!='s1' or (lw and max(dw/lw,lw/dw)>=2):
        print(f'  f+{m[0]-f0:5d} {m[2]:11s} lost={int(m[3])} since {m[4]:3d}  last-obs w{lw:5.0f} pred w{pw:5.0f} ({(m[5][0]+m[5][2])/2:.0f},{(m[5][1]+m[5][3])/2:.0f})  det w{dw:5.0f} ({(m[6][0]+m[6][2])/2:.0f},{(m[6][1]+m[6][3])/2:.0f}) conf {m[7]:.2f}')
    last=m[6]
