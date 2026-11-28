"""Across every internal gap >= G of a counted track: the area ratio before/after the gap. Per-track max over its gaps.
Label judgement on study_1600 clips by bins of that ratio; per-cell counts by bin per window. Read-only. usage: gap_size.py W [G=10]"""
import sys, sqlite3, numpy as np
from collections import Counter, defaultdict
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as EJ
W=sys.argv[1]; G=int(sys.argv[2]) if len(sys.argv)>2 else 10
D={26:'WB',27:'SB',28:'EB',29:'NB'}
MV={(28,29):'R',(28,26):'T',(28,27):'L',(27,29):'T',(27,28):'R',(27,26):'L',(29,27):'T',(29,26):'R',(29,28):'L',(26,28):'T',(26,27):'R',(26,29):'L'}
con=sqlite3.connect('file:data/projects/97a7849a/project.db?mode=ro',uri=True)
chash,fps=con.execute('select content_hash,fps from videos where video_id=2').fetchone()
db,rows=EJ.locate('sf0',{2:'sf0_'},2,W,chash); d=sqlite3.connect(f'file:{db}?mode=ro',uri=True)
events=[dict(zip(('vehicle_track_id','origin_leg_id','destination_leg_id','start_frame','src'),r)) for r in d.execute(
  "select vehicle_track_id,origin_leg_id,destination_leg_id,coalesce(start_frame,frame_number),coalesce(posterior_source,'-') from vehicle_events where camera_id=2 and coalesce(rejected,0)=0")]
ev={int(e['vehicle_track_id']):e for e in events}
r=rows[np.isin(rows[:,0],list(ev))]; r=r[np.lexsort((r[:,1],r[:,0]))]
tid=r[:,0].astype(int); same=tid[1:]==tid[:-1]; gap=np.diff(r[:,1]); a=r[:,4]*r[:,5]
ar=np.maximum(a[1:],a[:-1])/np.maximum(np.minimum(a[1:],a[:-1]),1)
mx=defaultdict(float)
for t,x in zip(tid[1:][same&(gap>=G)],ar[same&(gap>=G)]): mx[int(t)]=max(mx[int(t)],float(x))
B=[(1,1.5),(1.5,2),(2,3),(3,5),(5,10),(10,1e9)]
bn=lambda x:next(f'{lo}-{hi if hi<1e8 else "inf"}' for lo,hi in B if lo<=x<hi)
cell=lambda t:f"{D.get(ev[t]['origin_leg_id'])}{MV.get((ev[t]['origin_leg_id'],ev[t]['destination_leg_id']),'?')}"
print(f'{W} G={G}: tracks with a gap {len(mx)}')
for lo,hi in B:
    k=bn(lo); ts=[t for t in mx if bn(mx[t])==k]; c=Counter(map(cell,ts))
    print(f'  x{k:8s} n {len(ts):5d}  WB L/T/R {c["WBL"]}/{c["WBT"]}/{c["WBR"]}  EBR {c["EBR"]}  gate_full {sum(ev[t]["src"]=="gate_full" for t in ts)}')
if W=='study_1600':
    from backend.services.journey_eval import score_clip
    from backend.services.journey_labels import list_clips, list_labels
    agg=defaultdict(Counter)
    for clip in list_clips('97a7849a'):
        if clip['camera_id']!=2: continue
        res=score_clip(list_labels('97a7849a',clip['clip_id']),rows,events,clip,fps=float(fps))
        own={t:v['outcome'] for v in res['per_vehicle'] for t in v['tracks']}
        for t in ev:
            if clip['start_frame']<=int(ev[t]['start_frame'])<=clip['end_frame']: agg[bn(mx[t]) if t in mx else 'nogap'][own.get(t,'PHANTOM')]+=1
    for k,v in agg.items(): print(f'  labels {k:8s} {dict(v)}')
