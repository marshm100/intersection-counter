"""Simulate COEXISTING_TWIN_DEDUP without its pixel distance test (STITCH_STAT_DIST 35 px; a near-field cab sub-box
sits 44-78 px off the whole-truck centre at IoU 0.28-0.48): same span >= 0.6 of the shorter life, median IoU >= 0.2,
the shorter track's event rejected. Run on the already-deduped counted events of the sf0 DB -> the NEW rejections only.
Per cell vs Miovision excess; on study_1600 the label owner of each victim. Read-only. usage: sim_twin.py W"""
import sys, sqlite3, numpy as np
from collections import Counter
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as EJ
import v2_score_dev as S
from backend.services.turn_merge import TWIN_OVERLAP_FRAC, TWIN_IOU_MIN
W=sys.argv[1]
D={26:'WB',27:'SB',28:'EB',29:'NB'}
MV={(28,29):'R',(28,26):'T',(28,27):'L',(27,29):'T',(27,28):'R',(27,26):'L',(29,27):'T',(29,26):'R',(29,28):'L',(26,28):'T',(26,27):'R',(26,29):'L'}
con=sqlite3.connect('file:data/projects/97a7849a/project.db?mode=ro',uri=True)
chash,fps=con.execute('select content_hash,fps from videos where video_id=2').fetchone()
db,rows=EJ.locate('sf0',{2:'sf0_'},2,W,chash); d=sqlite3.connect(f'file:{db}?mode=ro',uri=True)
evs=d.execute("select event_id,vehicle_track_id,origin_leg_id,destination_leg_id from vehicle_events where camera_id=2 and coalesce(rejected,0)=0 and vehicle_track_id>=0").fetchall()
rows=rows[np.isin(rows[:,0],[e[1] for e in evs])]; rows=rows[np.lexsort((rows[:,1],rows[:,0]))]
u,st,ct=np.unique(rows[:,0].astype(int),return_index=True,return_counts=True); seg={int(t):rows[s:s+c] for t,s,c in zip(u,st,ct)}
L=sorted([e for e in evs if e[1] in seg],key=lambda e:seg[e[1]][0,1])
drop={}
for i,(ei,ti,*_) in enumerate(L):
    if ei in drop: continue
    ai=seg[ti]; i0,i1=ai[0,1],ai[-1,1]
    for ej,tj,*_ in L[i+1:]:
        if ej in drop or tj==ti: continue
        aj=seg[tj]; j0,j1=aj[0,1],aj[-1,1]
        if j0>i1: break
        ov=min(i1,j1)-max(i0,j0); sl=min(i1-i0,j1-j0)
        if sl<=0 or ov<TWIN_OVERLAP_FRAC*sl: continue
        c,ii,jj=np.intersect1d(ai[:,1],aj[:,1],return_indices=True)
        if len(c)<5: continue
        pi,pj=ai[ii],aj[jj]
        x1=np.maximum(pi[:,2]-pi[:,4]/2,pj[:,2]-pj[:,4]/2); x2=np.minimum(pi[:,2]+pi[:,4]/2,pj[:,2]+pj[:,4]/2)
        y1=np.maximum(pi[:,3]-pi[:,5]/2,pj[:,3]-pj[:,5]/2); y2=np.minimum(pi[:,3]+pi[:,5]/2,pj[:,3]+pj[:,5]/2)
        inter=np.clip(x2-x1,0,None)*np.clip(y2-y1,0,None); iou=inter/np.maximum(pi[:,4]*pi[:,5]+pj[:,4]*pj[:,5]-inter,1e-6)
        if np.median(iou)<TWIN_IOU_MIN: continue
        dpx=np.median(np.hypot(pi[:,2]-pj[:,2],pi[:,3]-pj[:,3]))
        v,k=(ej,tj) if (j1-j0)<=(i1-i0) else (ei,ti)
        drop[v]=(k,ti if k==tj else tj,float(dpx),float(np.median(iou)),float(np.median(np.maximum(pi[:,4],pj[:,4]))))
        if v==ei: break
cellof={e[0]:f"{D.get(e[2])}{MV.get((e[2],e[3]),'?')}" for e in evs}
c=Counter(cellof[e] for e in drop)
# Miovision excess per cell over the window
site=S.SITES[S.CORRIDOR]; leg_dir=S.leg_dir_for(S.CORRIDOR,2,site); mio=S.load_miovision(2,site)
pm=S.per_min_from_events(S.events_from_db(str(db),2,site),leg_dir)
ex=Counter()
lo,hi=site["windows"][W]
for m in mio:
    if not (lo<=m.hour<hi): continue
    for k,v in mio[m].items(): ex[k]-=v
    for k,v in pm.get(m,{}).items(): ex[k]+=v
name={'right':'R','thru':'T','through':'T','left':'L'}
exc={}
for k,v in ex.items():
    a,mv=k[0],str(k[1]).lower(); exc[f"{a}{name.get(mv,mv[:1].upper())}"]=v
print(f'{W}: counted {len(evs)}  new twin rejections {len(drop)}  (all with dpx > 35: {sum(v[2]>35 for v in drop.values())})')
print('  cell  newrej  ours-Mio')
for k in sorted(set(c)|set(exc)):
    print(f'  {k:4s}  {c.get(k,0):6d}  {exc.get(k,"-")!s:>8}')
if W=='study_1600':
    from backend.services.journey_eval import score_clip
    from backend.services.journey_labels import list_clips, list_labels
    events=[dict(zip(('vehicle_track_id','origin_leg_id','destination_leg_id','start_frame'),r)) for r in d.execute(
      "select vehicle_track_id,origin_leg_id,destination_leg_id,coalesce(start_frame,frame_number) from vehicle_events where camera_id=2 and coalesce(rejected,0)=0")]
    _,allrows=EJ.locate('sf0',{2:'sf0_'},2,W,chash)
    tid2ev={e[1]:e[0] for e in evs}
    for clip in list_clips('97a7849a'):
        if clip['camera_id']!=2: continue
        r=score_clip(list_labels('97a7849a',clip['clip_id']),allrows,events,clip,fps=float(fps))
        own={t:v for v in r['per_vehicle'] for t in v['tracks']}
        f0,f1=clip['start_frame'],clip['end_frame']
        for ev,(t,keep,dpx,iou,w) in drop.items():
            if not (f0<=seg[t][0,1]<=f1): continue
            v=own.get(t); vk=own.get(keep)
            print(f"  clip {clip['clip_id']} victim {t} ({cellof[ev]}) keep {keep} dpx {dpx:.0f} iou {iou:.2f} w {w:.0f}: "
                  f"victim label {v['label_id'] if v else 'PHANTOM'} {v['outcome'] if v else ''} | keep label {vk['label_id'] if vk else 'PHANTOM'} {vk['outcome'] if vk else ''}")
if '--list' in sys.argv:
    print('PAIRS '+','.join(f'{k}+{t}' for ev,(t,k,dpx,iou,w) in sorted(drop.items(),key=lambda x:cellof[x[0]]) ))
    for ev,(t,k,dpx,iou,w) in sorted(drop.items(),key=lambda x:cellof[x[0]]): print(f'  {cellof[ev]} victim {t} keep {k} dpx {dpx:.0f} iou {iou:.2f} w {w:.0f}')
