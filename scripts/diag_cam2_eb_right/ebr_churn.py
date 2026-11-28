"""Does a counted 28->29 track come out of the top-row churn of short still boxes? Read-only.
churn box = a track whose ground point never moves > 12 px, centred in the top row (x 440-640, y 100-145).
Per counted 28->29 event: C_self = the track itself starts as a still box in the top row (first 1 s within 12 px);
C_near = a churn box is alive within 15 px of the track's birth point within +-1 s of its birth (re-born next to / on one);
C_prev = the nearest earlier track that died within 2 s and 20 px of the birth point (an id hand-over), and whether it was still.
Split by EB red/green minute (Mio EB thru+left <= R); with LABELS=1 (study_1600) also by labelled truth in the 2 clips.
usage: ebr_churn.py WINDOW [R=2] [LABELS=0]"""
import sys, sqlite3, numpy as np
from collections import Counter
from datetime import datetime, time as dtime
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as EJ, v2_score_dev as S
W=sys.argv[1]; R=int(sys.argv[2]) if len(sys.argv)>2 else 2; LAB=len(sys.argv)>3 and sys.argv[3]=='1'
site=S.SITES[S.CORRIDOR]; mio=S.load_miovision(2,site)
con=sqlite3.connect('file:data/projects/97a7849a/project.db?mode=ro',uri=True)
chash,fps=con.execute('select content_hash,fps from videos where video_id=2').fetchone()
db,rows=EJ.locate('sf0',{2:'sf0_'},2,W,chash); d=sqlite3.connect(f'file:{db}?mode=ro',uri=True)
rows=rows[np.lexsort((rows[:,1],rows[:,0]))]; ids,st=np.unique(rows[:,0],return_index=True); en=np.r_[st[1:],len(rows)]
T={int(i):rows[a:b] for i,a,b in zip(ids,st,en)}
g=lambda r:np.c_[r[:,2],r[:,3]+r[:,5]/2]
top=lambda b: 440<=b[0]<=640 and 100<=b[1]<=145
info={}
for t,r in T.items():
    p=g(r); info[t]=dict(f0=r[0,1],f1=r[-1,1],b=p[0],e=p[-1],still=np.hypot(*(p-p[0]).T).max()<=12)
churn={t:i for t,i in info.items() if i['still'] and top(i['b'])}
cb=np.array([[t,i['f0'],i['f1'],*i['b']] for t,i in churn.items()])
births=np.array([[t,i['f0'],*i['b']] for t,i in info.items()]); deaths=np.array([[t,i['f1'],*i['e']] for t,i in info.items()])
def flags(t):
    r=T[t]; p=g(r); i=info[t]; k=r[:,1]<=r[0,1]+25
    cself=top(p[0]) and np.hypot(*(p[k]-p[0]).T).max()<=12
    m=(cb[:,0]!=t)&(cb[:,1]<=i['f0']+25)&(cb[:,2]>=i['f0']-25)&(np.hypot(cb[:,3]-p[0,0],cb[:,4]-p[0,1])<=15)
    dm=(deaths[:,0]!=t)&(deaths[:,1]<=i['f0'])&(deaths[:,1]>=i['f0']-50)&(np.hypot(deaths[:,2]-p[0,0],deaths[:,3]-p[0,1])<=20)
    prev=None
    if dm.any():
        j=np.flatnonzero(dm)[np.argmax(deaths[dm,1])]; prev=int(deaths[j,0])
    return dict(self=bool(cself),near=bool(m.any()),prev=prev is not None,prev_still=prev is not None and prev in churn)
def red(ts):
    x=mio.get(dtime(ts.hour,ts.minute)); return None if x is None else (x.get(('EB','thru'),0)+x.get(('EB','left'),0))<=R
ev=[(int(t),datetime.fromisoformat(ts),int(sf)) for t,ts,sf in d.execute("select vehicle_track_id,timestamp_real,coalesce(start_frame,frame_number) from vehicle_events where camera_id=2 and coalesce(rejected,0)=0 and origin_leg_id=28 and destination_leg_id=29")]
def show(name,fl):
    n=len(fl); c=Counter(); [c.update(k for k,v in f.items() if v) for f in fl]
    anyc=sum(f['self'] or f['near'] or f['prev_still'] for f in fl)
    print(f"{name:14s} n={n:4d}  self {c['self']:4d}  near {c['near']:4d}  prev(hand-over) {c['prev']:4d}  prev_still {c['prev_still']:4d}  ANY churn {anyc:4d} ({100*anyc/max(n,1):.0f}%)")
grp={True:[],False:[]}
for t,ts,_ in ev:
    rd=red(ts)
    if rd is not None and t in T: grp[rd].append(flags(t))
print(f'{W}: churn boxes {len(churn)}'); show('GREEN',grp[False]); show('RED',grp[True])
if LAB:
    from backend.services.journey_eval import score_clip
    from backend.services.journey_labels import list_clips, list_labels
    events=[dict(zip(('vehicle_track_id','origin_leg_id','destination_leg_id','start_frame'),r)) for r in d.execute(
      "select vehicle_track_id,origin_leg_id,destination_leg_id,coalesce(start_frame,frame_number) from vehicle_events where camera_id=2 and coalesce(rejected,0)=0")]
    tr,ph=[],[]
    for clip in list_clips('97a7849a'):
        if clip['camera_id']!=2: continue
        r=score_clip(list_labels('97a7849a',clip['clip_id']),rows,events,clip,fps=float(fps))
        own={t:v for v in r['per_vehicle'] for t in v['tracks']}
        for t,ts,sf in ev:
            if not (clip['start_frame']<=sf<=clip['end_frame']): continue
            v=own.get(t); (tr if v is not None and tuple(v['truth'])==(28,29) else ph).append((t,flags(t)))
    show('LABEL true',[f for _,f in tr]); show('LABEL not',[f for _,f in ph]); print('  not-true tids:',[(t,{k for k,x in f.items() if x}) for t,f in ph])
