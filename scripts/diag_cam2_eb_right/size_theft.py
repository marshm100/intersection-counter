"""Size-theft signature on COUNTED tracks (from the operator's wb1 audit, 2026-11-28: 'most are thefts'): between two
consecutive observations of one id (any gap) the box area changes >= R x (138: x478 after a 16-frame gap). Also lives >= 30 s.
Per window and cell vs Mio's excess; on study_1600 the label judgement inside the two clips. Read-only. usage: size_theft.py W [R=4] [MINGAP=1]"""
import sys, sqlite3, numpy as np
from collections import Counter
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as EJ
W=sys.argv[1]; R=float(sys.argv[2]) if len(sys.argv)>2 else 4; G=int(sys.argv[3]) if len(sys.argv)>3 else 1
D={26:'WB',27:'SB',28:'EB',29:'NB'}
MV={(28,29):'R',(28,26):'T',(28,27):'L',(27,29):'T',(27,28):'R',(27,26):'L',(29,27):'T',(29,26):'R',(29,28):'L',(26,28):'T',(26,27):'R',(26,29):'L'}
con=sqlite3.connect('file:data/projects/97a7849a/project.db?mode=ro',uri=True)
chash,fps=con.execute('select content_hash,fps from videos where video_id=2').fetchone()
db,rows=EJ.locate('sf0',{2:'sf0_'},2,W,chash); d=sqlite3.connect(f'file:{db}?mode=ro',uri=True)
events=[dict(zip(('vehicle_track_id','origin_leg_id','destination_leg_id','start_frame','src'),r)) for r in d.execute(
  "select vehicle_track_id,origin_leg_id,destination_leg_id,coalesce(start_frame,frame_number),coalesce(posterior_source,'-') from vehicle_events where camera_id=2 and coalesce(rejected,0)=0")]
ev={int(e['vehicle_track_id']):e for e in events}
r=rows[np.isin(rows[:,0],list(ev))]; r=r[np.lexsort((r[:,1],r[:,0]))]
tid=r[:,0].astype(int); same=(tid[1:]==tid[:-1])&(np.diff(r[:,1])>=G); a=r[:,4]*r[:,5]
ar=np.maximum(a[1:],a[:-1])/np.maximum(np.minimum(a[1:],a[:-1]),1)
st=set(tid[1:][same&(ar>=R)].tolist())
u,first=np.unique(tid,return_index=True); last=np.r_[first[1:]-1,len(tid)-1]
lg={int(t) for t,f,l in zip(u,first,last) if (r[l,1]-r[f,1])/fps>=30}
cell=lambda t:f"{D.get(ev[t]['origin_leg_id'])}{MV.get((ev[t]['origin_leg_id'],ev[t]['destination_leg_id']),'?')}"
tot=Counter(map(cell,ev)); cs=Counter(map(cell,st)); cl=Counter(map(cell,lg)); cu=Counter(map(cell,st|lg))
print(f'{W} R={R}: size-theft {len(st)}  long {len(lg)}  either {len(st|lg)} of {len(ev)}')
print('  cell  counted  size-theft  long  either')
for k in sorted(tot): print(f'  {k:5s} {tot[k]:6d} {cs[k]:8d} {cl[k]:8d} {cu[k]:6d}')
if W=='study_1600':
    from backend.services.journey_eval import score_clip
    from backend.services.journey_labels import list_clips, list_labels
    for clip in list_clips('97a7849a'):
        if clip['camera_id']!=2: continue
        res=score_clip(list_labels('97a7849a',clip['clip_id']),rows,events,clip,fps=float(fps))
        own={t:v['outcome'] for v in res['per_vehicle'] for t in v['tracks']}
        ins=[t for t in ev if clip['start_frame']<=int(ev[t]['start_frame'])<=clip['end_frame']]
        print(f"  {clip['clip_id']}: size-theft {Counter(own.get(t,'PHANTOM') for t in ins if t in st)}  rest {Counter(own.get(t,'PHANTOM') for t in ins if t not in st)}")
