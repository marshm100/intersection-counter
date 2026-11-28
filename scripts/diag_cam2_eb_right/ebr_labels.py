"""Every counted 28->29 event inside the two labelled cam2 clips (16:05, 16:50): which labelled vehicle owns its track
(and that label's true movement), or phantom; plus every label truly 28->29 and what we gave it. Read-only."""
import sys, sqlite3
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as EJ
from backend.services.journey_eval import score_clip
from backend.services.journey_labels import list_clips, list_labels
con=sqlite3.connect('file:data/projects/97a7849a/project.db?mode=ro',uri=True)
chash,fps=con.execute('select content_hash,fps from videos where video_id=2').fetchone()
db,rows=EJ.locate('sf0',{2:'sf0_'},2,'study_1600',chash)
d=sqlite3.connect(f'file:{db}?mode=ro',uri=True)
events=[dict(zip(('vehicle_track_id','origin_leg_id','destination_leg_id','start_frame','src'),r)) for r in d.execute(
  "select vehicle_track_id,origin_leg_id,destination_leg_id,coalesce(start_frame,frame_number),coalesce(posterior_source,'-') from vehicle_events where camera_id=2 and coalesce(rejected,0)=0")]
for clip in list_clips('97a7849a'):
    if clip['camera_id']!=2: continue
    labels=list_labels('97a7849a',clip['clip_id']); r=score_clip(labels,rows,events,clip,fps=float(fps))
    own={}
    for v in r['per_vehicle']:
        for t in v['tracks']: own[t]=v
    print('\n==',clip['clip_id'],'cells 28->29',r['cells'].get('28->29'),' 27->29',r['cells'].get('27->29'))
    f0,f1=clip['start_frame'],clip['end_frame']
    for e in events:
        if (e['origin_leg_id'],e['destination_leg_id'])!=(28,29) or not (f0<=int(e['start_frame'])<=f1): continue
        v=own.get(int(e['vehicle_track_id']))
        print('  ours 28->29 tid',e['vehicle_track_id'],e['src'],'->', ('label %s truth %s %s'%(v['label_id'],v['truth'],v['outcome'])) if v else 'PHANTOM (no label owns it)')
    for v in r['per_vehicle']:
        if v['truth']==(28,29) and v['outcome']!='correct': print('  label 28->29',v)
