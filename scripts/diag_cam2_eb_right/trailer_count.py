"""Diagnosis-only volume of the towed-trailer signature (Addendum 16): counted pairs of the SAME movement sharing >= 0.5 of the
shorter life, median IoU < 0.2 (not a tw1 twin), median edge gap within +-0.5 box, gap p90-p10 < 1.0, B moving whenever A moves
(median speed ratio >= 0.7 on frames A moves > 1 px). Thresholds are a first cut for counting, NOT a rule. Read-only.
usage: trailer_count.py W [--list CELL]"""
import sys, sqlite3, numpy as np
from collections import Counter
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as EJ
W=sys.argv[1]; LC=sys.argv[sys.argv.index('--list')+1] if '--list' in sys.argv else None
D={26:'WB',27:'SB',28:'EB',29:'NB'}
MV={(28,29):'R',(28,26):'T',(28,27):'L',(27,29):'T',(27,28):'R',(27,26):'L',(29,27):'T',(29,26):'R',(29,28):'L',(26,28):'T',(26,27):'R',(26,29):'L'}
con=sqlite3.connect('file:data/projects/97a7849a/project.db?mode=ro',uri=True)
chash=con.execute('select content_hash from videos where video_id=2').fetchone()[0]
db,rows=EJ.locate('sf0',{2:'sf0_'},2,W,chash); d=sqlite3.connect(f'file:{db}?mode=ro',uri=True)
ev={int(t):(o,de) for t,o,de in d.execute("select vehicle_track_id,origin_leg_id,destination_leg_id from vehicle_events where camera_id=2 and coalesce(rejected,0)=0")}
cell={t:f"{D.get(o)}{MV.get((o,de),'?')}" for t,(o,de) in ev.items()}
R=rows[np.isin(rows[:,0],np.fromiter(ev,np.int64))]; R=R[np.lexsort((R[:,1],R[:,0]))]
u,st,ct=np.unique(R[:,0].astype(int),return_index=True,return_counts=True); seg={int(t):R[s:s+c] for t,s,c in zip(u,st,ct)}
span={t:(a[0,1],a[-1,1]) for t,a in seg.items()}
ids=sorted(seg,key=lambda t:span[t][0]); hits=[]
for i,a in enumerate(ids):
    for b in ids[i+1:]:
        if span[b][0]>span[a][1]: break
        if cell[a]!=cell[b]: continue
        A,B=seg[a],seg[b]; c,ia,ib=np.intersect1d(A[:,1],B[:,1],return_indices=True)
        if len(c)<10 or len(c)<0.5*min(len(A),len(B)): continue
        pa,pb=A[ia],B[ib]
        x1=np.maximum(pa[:,2]-pa[:,4]/2,pb[:,2]-pb[:,4]/2); x2=np.minimum(pa[:,2]+pa[:,4]/2,pb[:,2]+pb[:,4]/2)
        y1=np.maximum(pa[:,3]-pa[:,5]/2,pb[:,3]-pb[:,5]/2); y2=np.minimum(pa[:,3]+pa[:,5]/2,pb[:,3]+pb[:,5]/2)
        inter=np.clip(x2-x1,0,None)*np.clip(y2-y1,0,None); iou=inter/(pa[:,4]*pa[:,5]+pb[:,4]*pb[:,5]-inter)
        if np.median(iou)>=0.2: continue
        s=np.minimum(np.sqrt(pa[:,4]*pa[:,5]),np.sqrt(pb[:,4]*pb[:,5]))
        g=np.maximum(np.abs(pa[:,2]-pb[:,2])-(pa[:,4]+pb[:,4])/2,np.abs(pa[:,3]-pb[:,3])-(pa[:,5]+pb[:,5])/2)/s
        if abs(np.median(g))>0.5 or np.percentile(g,90)-np.percentile(g,10)>=1.0: continue
        va=np.hypot(*np.diff(pa[:,2:4],axis=0).T)/np.diff(c); vb=np.hypot(*np.diff(pb[:,2:4],axis=0).T)/np.diff(c)
        m=va>1.0
        if m.sum()<5 or np.median(vb[m]/va[m])<0.7: continue
        hits.append((a,b,len(c)))
c=Counter(cell[a] for a,*_ in hits)
print(f'{W}: counted {len(ev)}  trailer-like pairs {len(hits)}  by cell {dict(sorted(c.items()))}')
if LC: print('PAIRS '+','.join(f'{a}+{b}' for a,b,_ in hits if cell[a]==LC))
