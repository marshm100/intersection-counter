"""Id-jump signature on COUNTED tracks: a JUMP = one frame step (consecutive frames only) longer than J box widths
(the larger of the two widths), or an area change >= 2x with a step >= 0.3 widths. Per window: counted tracks with
>= 1 jump, and long-lived (>= 30 s) tracks, by cell, against Mio's excess. On study_1600 also how the labels judge
the jumping tracks inside the two labelled clips. Read-only. usage: idjump.py WINDOW [J=0.6]"""
import sys, sqlite3, numpy as np
from collections import Counter
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as EJ, v2_score_dev as S
W=sys.argv[1]; J=float(sys.argv[2]) if len(sys.argv)>2 else 0.6
D={26:'WB',27:'SB',28:'EB',29:'NB'}
MV={(28,29):'right',(28,26):'thru',(28,27):'left',(27,29):'thru',(27,28):'right',(27,26):'left',(29,27):'thru',(29,26):'right',(29,28):'left',(26,28):'thru',(26,27):'right',(26,29):'left'}
con=sqlite3.connect('file:data/projects/97a7849a/project.db?mode=ro',uri=True)
chash,fps=con.execute('select content_hash,fps from videos where video_id=2').fetchone()
db,rows=EJ.locate('sf0',{2:'sf0_'},2,W,chash); d=sqlite3.connect(f'file:{db}?mode=ro',uri=True)
events=[dict(zip(('vehicle_track_id','origin_leg_id','destination_leg_id','start_frame','src'),r)) for r in d.execute(
  "select vehicle_track_id,origin_leg_id,destination_leg_id,coalesce(start_frame,frame_number),coalesce(posterior_source,'-') from vehicle_events where camera_id=2 and coalesce(rejected,0)=0")]
ev={int(e['vehicle_track_id']):e for e in events}
r=rows[np.isin(rows[:,0],list(ev))]; r=r[np.lexsort((r[:,1],r[:,0]))]
tid=r[:,0].astype(int); same=(tid[1:]==tid[:-1])&(np.diff(r[:,1])==1)
step=np.hypot(np.diff(r[:,2]),np.diff(r[:,3])); wmax=np.maximum(r[1:,4],r[:-1,4])
a=r[:,4]*r[:,5]; ar=np.maximum(a[1:],a[:-1])/np.maximum(np.minimum(a[1:],a[:-1]),1)
jump=same&((step>J*wmax)|((ar>=2)&(step>=0.3*wmax)))
nj=Counter(tid[1:][jump].tolist())
u,first=np.unique(tid,return_index=True); last=np.r_[first[1:]-1,len(tid)-1]
span={int(t):(r[l,1]-r[f,1])/fps for t,f,l in zip(u,first,last)}
cell=lambda t:(D.get(ev[t]['origin_leg_id']),MV.get((ev[t]['origin_leg_id'],ev[t]['destination_leg_id']),'?'))
jt=[t for t in nj]; lt=[t for t in ev if span.get(t,0)>=30]
print(f'{W} J={J}: counted {len(ev)}; with a jump {len(jt)}; long-lived >=30 s {len(lt)}; both {len(set(jt)&set(lt))}')
print('  jump by cell', sorted(Counter(map(cell,jt)).items(),key=lambda x:-x[1])[:10])
print('  long by cell', sorted(Counter(map(cell,lt)).items(),key=lambda x:-x[1])[:10])
print('  jump by source', Counter(ev[t]['src'] for t in jt).most_common(6))
if W=='study_1600':
    from backend.services.journey_eval import score_clip
    from backend.services.journey_labels import list_clips, list_labels
    for clip in list_clips('97a7849a'):
        if clip['camera_id']!=2: continue
        res=score_clip(list_labels('97a7849a',clip['clip_id']),rows,events,clip,fps=float(fps))
        own={t:v for v in res['per_vehicle'] for t in v['tracks']}
        f0,f1=clip['start_frame'],clip['end_frame']
        inside=[t for t in ev if f0<=int(ev[t]['start_frame'])<=f1]
        jin=[t for t in inside if t in nj]; lin=[t for t in inside if span.get(t,0)>=30]
        judge=lambda t: own[t]['outcome'] if t in own else 'PHANTOM'
        print(f"  {clip['clip_id']}: counted {len(inside)}, jump {len(jin)} {Counter(map(judge,jin))}, no-jump {Counter(judge(t) for t in inside if t not in nj)}; long {len(lin)} {Counter(map(judge,lin))}")
