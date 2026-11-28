"""WB-only event audit batch for cam2 on the sf0 control (91.88): counted events from origin 26, per window
full journeys by movement (right 4 / thru 3 / left 3 - full journeys hold ~90% of WB counts, so the +62/+43/+58 excess
must be mostly there) plus 5 partial-tag events, avoiding the journey-label clip minutes. Items go through
audit_sample.add_event, judged on /static/audit.html?batch=BATCH. usage: wb_audit_sample.py BATCH [DRY=1]"""
import random, sqlite3, sys
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as ej, audit_sample as AS
from backend.services.journey_labels import list_clips
BATCH=sys.argv[1]; DRY=len(sys.argv)<3 or sys.argv[2]!='0'
MV={27:'right',28:'thru',29:'left'}; K={'right':4,'thru':3,'left':3}; KP=5
rng=random.Random(20261128)
con=sqlite3.connect(f'file:data/projects/{ej.PROJ}/project.db?mode=ro',uri=True)
legname={l:c for l,c in con.execute('select leg_id,cardinal_direction from legs')}
vid,chash,fps=con.execute('select video_id,content_hash,fps from videos where camera_id=2').fetchone()
spans=[(c['start_frame'],c['end_frame']) for c in list_clips(ej.PROJ) if c['camera_id']==2]
n=0
for W in ('study_0700','study_1100','study_1600'):
    db,rows=ej.locate('sf0',{2:'sf0_'},2,W,chash); d=sqlite3.connect(f'file:{db}?mode=ro',uri=True)
    pool={}
    for t,o,de,mv,src,sf,gtag,go,gd in d.execute(
        "select e.vehicle_track_id,e.origin_leg_id,e.destination_leg_id,e.movement,e.posterior_source,"
        "coalesce(e.start_frame,e.frame_number),f.gate_tag,f.gate_origin_leg_id,f.gate_dest_leg_id from vehicle_events e "
        "left join track_fates f on f.camera_id=e.camera_id and f.vehicle_track_id=e.vehicle_track_id and f.disposition='counted' "
        "where e.camera_id=2 and coalesce(e.rejected,0)=0 and e.origin_leg_id=26"):
        if any(a-300<=sf<=b+300 for a,b in spans): continue
        tag=gtag or 'unknown'; key=MV.get(de,'?') if tag=='full' else 'partial'
        pool.setdefault(key,[]).append(dict(cam=2,window=W,vid=vid,fps=fps,t=int(t),o=o,de=de,mv=mv,src=src,tag=tag,go=go,gd=gd))
    for key,evs in sorted(pool.items()):
        k=K.get(key,KP if key=='partial' else 0); pick=rng.sample(evs,min(k,len(evs)))
        print(f'{W} {key:8} pool {len(evs):4} sampled {len(pick)}: {[e["t"] for e in pick]}')
        if not DRY:
            n+=sum(AS.add_event(BATCH,e,rows,legname) for e in pick)
print(f'{"DRY RUN - nothing written" if DRY else f"{n} items in batch {BATCH}"}')
