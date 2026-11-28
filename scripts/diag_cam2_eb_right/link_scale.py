"""Linker join test in the SMALLER box's units (arm candidate lsc1, 2026-11-28): _link_cost measures the two-way
prediction residual in box units s = mean(sa, sb); joining a near w284 piece to a far w5 piece makes s ~145 px and a
200 px jump passes (all 5 wb1 thefts are linker joins of two cars). Here s = min(sa, sb). CPU, read-only: links the raw
pre_sf0 dump both ways and lists the links the change removes, with scale ratio, and the 1600 label owners.
usage: link_scale.py W [min|ratio]"""
import sys, sqlite3, math, numpy as np
from collections import Counter
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as ej
import backend.services.tracklet_linker as TL
from backend.services.detection_cache import parquet_path
from backend.services.pass2_replay import load_dump, tracks_dir
from backend.services.two_pass import _pinned_gates
W=sys.argv[1]
con=sqlite3.connect(f'file:data/projects/{ej.PROJ}/project.db?mode=ro',uri=True)
chash,fps=con.execute('select content_hash,fps from videos where camera_id=2').fetchone()
root=tracks_dir(parquet_path(ej.PROJ,2,chash,'sf0_study_0700')).parent
raw=np.asarray(load_dump(root/f'pre_sf0_{W}.tracks'))
gates,skip=_pinned_gates(ej.PROJ,2,raw); assert skip is None,skip
orig=TL._link_cost
log={}
def logged(A,B,fps_,mv,c):
    v=orig(A,B,fps_,mv,c); log[(A[0],A[1],B[0],B[1])]=(A[5],B[5]); return v
MODE=sys.argv[2] if len(sys.argv)>2 else 'min'
def small(A,B,fps_,mv,c):
    if MODE=='min':
        s=min(A[5],B[5]); return orig(A[:5]+(s,),B[:5]+(s,),fps_,mv,c)
    # 'ratio': the box may not change size across the gap by more than the residual gate allows in box units
    g=max((B[0]-A[0])/fps_,0.0); ratio=max(A[5],B[5])/max(min(A[5],B[5]),1.0)
    if ratio>1.0+c.LINKER_RESID_BASE+c.LINKER_RESID_PER_S*g: return None
    return orig(A,B,fps_,mv,c)
TL._link_cost=logged; r0,f0,s0=TL.link_rows(raw,fps,gates,(640,480))
TL._link_cost=small;  r1,f1,s1=TL.link_rows(raw,fps,gates,(640,480))
TL._link_cost=orig
pairs=lambda F:{(m[i],m[i+1]) for m in F.values() for i in range(len(m)-1)}
def edges(F):   # family membership as set of (root,member)
    return {(r,m) for r,ms in F.items() for m in ms if m!=r}
e0,e1=edges(f0),edges(f1)
fam_of1={m:r for r,ms in f1.items() for m in ms}
lost=[(r,m) for r,m in e0 if fam_of1.get(m)!=fam_of1.get(r) or m not in fam_of1]
print(f'{W}: links base {s0.get("level1_links",0)+s0.get("level2_links",0)}  min-scale {s1.get("level1_links",0)+s1.get("level2_links",0)};'
      f'  families {len(f0)} -> {len(f1)}; base memberships broken {len(lost)}')
# scale ratio of each piece pair in a broken family: size of the members at their join
P={int(t):raw[raw[:,0]==t] for t in {x for e in lost for x in e}}
def sc(p,tail):
    q=p[np.argsort(p[:,1])]; s=q[-5:] if tail else q[:5]; return float(np.median(np.sqrt(s[:,4]*s[:,5])))
rat=[]
for r,m in lost:
    members=sorted(f0[r]); i=members.index(m); prev=members[i-1]
    a=P.get(prev) if prev in P else raw[raw[:,0]==prev]; b=P[m]
    rat.append(max(sc(a,True)/sc(b,False),sc(b,False)/sc(a,True)))
print('  scale ratio at broken joins:',dict(Counter(('<1.5' if x<1.5 else '1.5-3' if x<3 else '3-10' if x<10 else '>=10') for x in rat)))
th={'study_0700':[10047,2638,7433],'study_1100':[6676],'study_1600':[2246]}.get(W,[])
for t in th: print(f'  theft family {t}: base {f0.get(t)}  min-scale {[ms for r,ms in f1.items() if t in ms] or "unlinked"}')
if W=='study_1600':
    from backend.services.journey_eval import score_clip
    from backend.services.journey_labels import list_clips, list_labels
    db=ej.locate('sf0',{2:'sf0_'},2,W,chash)[0]; d=sqlite3.connect(f'file:{db}?mode=ro',uri=True)
    events=[dict(zip(('vehicle_track_id','origin_leg_id','destination_leg_id','start_frame','src'),x)) for x in d.execute(
      "select vehicle_track_id,origin_leg_id,destination_leg_id,coalesce(start_frame,frame_number),coalesce(posterior_source,'-') from vehicle_events where camera_id=2 and coalesce(rejected,0)=0")]
    broken_roots={r for r,m in lost}
    for clip in list_clips(ej.PROJ):
        if clip['camera_id']!=2: continue
        res=score_clip(list_labels(ej.PROJ,clip['clip_id']),r0,events,clip,fps=float(fps))
        own={t:v['outcome'] for v in res['per_vehicle'] for t in v['tracks']}
        hit=[(r,own.get(r,'PHANTOM/uncounted')) for r in broken_roots if clip['start_frame']<=raw[raw[:,0]==r][:,1].min()<=clip['end_frame']]
        print(f"  {clip['clip_id']}: broken families in clip {Counter(o for _,o in hit)}")
