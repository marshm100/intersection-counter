"""Every counted event from origin O (default 26 = WB) inside the two labelled cam2 1600 clips: which label owns its track
(truth, outcome) or phantom; and every label truly from O we got wrong. Read-only. usage: wb_labels.py [O=26]"""
import sys, sqlite3
from collections import Counter
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as EJ
from backend.services.journey_eval import score_clip
from backend.services.journey_labels import list_clips, list_labels
O=int(sys.argv[1]) if len(sys.argv)>1 else 26
con=sqlite3.connect('file:data/projects/97a7849a/project.db?mode=ro',uri=True)
chash,fps=con.execute('select content_hash,fps from videos where video_id=2').fetchone()
db,rows=EJ.locate('sf0',{2:'sf0_'},2,'study_1600',chash)
d=sqlite3.connect(f'file:{db}?mode=ro',uri=True)
events=[dict(zip(('vehicle_track_id','origin_leg_id','destination_leg_id','start_frame','src'),r)) for r in d.execute(
  "select vehicle_track_id,origin_leg_id,destination_leg_id,coalesce(start_frame,frame_number),coalesce(posterior_source,'-') from vehicle_events where camera_id=2 and coalesce(rejected,0)=0")]
for clip in list_clips('97a7849a'):
    if clip['camera_id']!=2: continue
    labels=list_labels('97a7849a',clip['clip_id']); r=score_clip(labels,rows,events,clip,fps=float(fps))
    own={t:v for v in r['per_vehicle'] for t in v['tracks']}
    f0,f1=clip['start_frame'],clip['end_frame']
    mine=[e for e in events if e['origin_leg_id']==O and f0<=int(e['start_frame'])<=f1]
    truth=[v for v in r['per_vehicle'] if v['truth'][0]==O]
    print(f"\n== clip {clip['clip_id']}  labels from {O}: {len(truth)}  ours from {O}: {len(mine)}")
    print('   label outcomes:',Counter(v['outcome'] for v in truth))
    for e in mine:
        v=own.get(int(e['vehicle_track_id']))
        tag=f"label {v['label_id']} truth {v['truth']} {v['outcome']} tracks {v['tracks']}" if v else 'PHANTOM'
        print(f"  ours {O}->{e['destination_leg_id']} tid {e['vehicle_track_id']} {e['src']:18s} -> {tag}")
    for v in truth:
        if v['outcome']!='correct': print('  label wrong:',{k:v[k] for k in ('label_id','truth','outcome','tracks') if k in v})
