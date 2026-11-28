"""Validate wb_doubles-style box-overlap pairs (two COUNTED ids, IoU >= 0.3 for >= 10 shared frames) against the
operator journey labels on the two cam2 1600 clips: both ids owned by the SAME label = true double; by DIFFERENT
labels = false double (two real cars); else phantom-involved. All movements, not only WB, to get enough pairs.
Prints per pair: shared frames, mean IoU, shared/min(life), mean speed during overlap (px/frame), size ratio.
Read-only. usage: pair_validate.py"""
import sys, sqlite3, numpy as np
from collections import Counter, defaultdict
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
ev={int(e['vehicle_track_id']):e for e in events}
rows=rows[np.isin(rows[:,0],list(ev))]
life={int(t):np.sum(rows[:,0]==t) for t in np.unique(rows[:,0])}
def iou(a,b):
    ix=max(0,min(a[0]+a[2]/2,b[0]+b[2]/2)-max(a[0]-a[2]/2,b[0]-b[2]/2)); iy=max(0,min(a[1]+a[3]/2,b[1]+b[3]/2)-max(a[1]-a[3]/2,b[1]-b[3]/2))
    i=ix*iy; return i/(a[2]*a[3]+b[2]*b[3]-i)
pos={}
for r in rows: pos[(int(r[0]),int(r[1]))]=r[2:6]
out=Counter()
for clip in list_clips('97a7849a'):
    if clip['camera_id']!=2: continue
    labels=list_labels('97a7849a',clip['clip_id']); res=score_clip(labels,rows,events,clip,fps=float(fps))
    own={t:v['label_id'] for v in res['per_vehicle'] for t in v['tracks']}
    f0,f1=clip['start_frame'],clip['end_frame']
    sub=rows[(rows[:,1]>=f0)&(rows[:,1]<=f1)]
    byf=defaultdict(list)
    for r in sub: byf[int(r[1])].append(r)
    pair=defaultdict(list)
    for f,lst in byf.items():
        for i in range(len(lst)):
            for j in range(i+1,len(lst)):
                a,b=lst[i],lst[j]; v=iou(a[2:6],b[2:6])
                if v>=0.3:
                    k=tuple(sorted((int(a[0]),int(b[0])))); pair[k].append((f,v))
    print(f"\n== {clip['clip_id']}")
    for (a,b),lst in sorted(pair.items()):
        if len(lst)<10: continue
        la,lb=own.get(a),own.get(b)
        cls='TRUE-dbl' if la is not None and la==lb else 'FALSE(2 cars)' if la is not None and lb is not None else 'phantom'
        fr=[f for f,_ in lst]; sp=[]
        for f in fr:
            p,q=pos.get((a,f)),pos.get((a,f+1))
            if q is not None: sp.append(np.hypot(q[0]-p[0],q[1]-p[1]))
        ra=np.mean([pos[(a,f)][2]*pos[(a,f)][3] for f in fr]); rb=np.mean([pos[(b,f)][2]*pos[(b,f)][3] for f in fr])
        out[cls]+=1
        print(f"  {cls:13s} {a}({ev[a]['origin_leg_id']}->{ev[a]['destination_leg_id']} {ev[a]['src']}) {b}({ev[b]['origin_leg_id']}->{ev[b]['destination_leg_id']} {ev[b]['src']})"
              f" n={len(lst)} iou={np.mean([v for _,v in lst]):.2f} n/minlife={len(lst)/min(life[a],life[b]):.2f} spd={np.mean(sp) if sp else 0:.1f} area={min(ra,rb)/max(ra,rb):.2f} lab {la},{lb}")
print(out)
