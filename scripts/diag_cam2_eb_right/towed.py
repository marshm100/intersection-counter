"""Counted tracks that ride in lockstep with another track (a towed trailer / its cargo): for >= 70% of the counted
track's frames another track coexists, the two boxes touch (gap <= 0.25 of the smaller box scale) and their centre
offset drifts by < 0.5 box over the shared life. Audit items 154/155/157 (wb1, 'not in intersection') are trailers
behind a pickup / police SUV. Volume per cell vs the WB-right excess. Read-only. Vectorised (frame join in numpy).
usage: towed.py W [--list]   (--list prints every hit with its first frame, for frame sheets)"""
import sys, sqlite3, numpy as np
from collections import Counter
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as EJ
W=sys.argv[1]; LIST='--list' in sys.argv
D={26:'WB',27:'SB',28:'EB',29:'NB'}
MV={(28,29):'R',(28,26):'T',(28,27):'L',(27,29):'T',(27,28):'R',(27,26):'L',(29,27):'T',(29,26):'R',(29,28):'L',(26,28):'T',(26,27):'R',(26,29):'L'}
con=sqlite3.connect('file:data/projects/97a7849a/project.db?mode=ro',uri=True)
chash,fps=con.execute('select content_hash,fps from videos where video_id=2').fetchone()
db,rows=EJ.locate('sf0',{2:'sf0_'},2,W,chash); d=sqlite3.connect(f'file:{db}?mode=ro',uri=True)
ev={int(t):(o,de) for t,o,de in d.execute("select vehicle_track_id,origin_leg_id,destination_leg_id from vehicle_events where camera_id=2 and coalesce(rejected,0)=0")}
rows=rows[np.lexsort((rows[:,0],rows[:,1]))]          # by frame, then id
F=rows[:,1].astype(np.int64); T=rows[:,0].astype(np.int64)
fu,start,cnt=np.unique(F,return_index=True,return_counts=True)
# all ordered pairs (a counted row i, any other row j) in the same frame
isc=np.isin(T,np.fromiter(ev,np.int64))
I=[];J=[]
gi=np.repeat(np.arange(len(fu)),cnt)                   # frame-group of each row
off=np.arange(len(rows))-start[gi]                     # position within its frame
for dk in range(-int(cnt.max())+1,int(cnt.max())):
    if dk==0: continue
    j=np.arange(len(rows))+dk
    ok=isc&(off+dk>=0)&(off+dk<cnt[gi])
    I.append(np.nonzero(ok)[0]); J.append(j[ok])
I=np.concatenate(I); J=np.concatenate(J)
r=rows[I]; q=rows[J]
s=np.minimum(np.sqrt(r[:,4]*r[:,5]),np.sqrt(q[:,4]*q[:,5]))
dx=q[:,2]-r[:,2]; dy=q[:,3]-r[:,3]
gx=np.abs(dx)-(r[:,4]+q[:,4])/2; gy=np.abs(dy)-(r[:,5]+q[:,5])/2
keep=(np.maximum(gx,gy)<=0.25*s)&~((np.abs(dx)<0.3*r[:,4])&(np.abs(dy)<0.3*r[:,5]))
I,J,dx,dy,s=I[keep],J[keep],dx[keep],dy[keep],s[keep]
tl,tn=np.unique(T,return_counts=True); life=dict(zip(tl.tolist(),tn.tolist()))
hits=[]
key=T[I]*10**7+T[J]
order=np.lexsort((F[I],key)); key,I,J,dx,dy,s=key[order],I[order],J[order],dx[order],dy[order],s[order]
ku,ks,kc=np.unique(key,return_index=True,return_counts=True)
best={}
for k,a,n in zip(ku.tolist(),ks.tolist(),kc.tolist()):
    t,u=divmod(k,10**7)
    if life[t]<10 or n<0.7*life[t] or t in best: continue
    drift=np.hypot(dx[a:a+n]-dx[a],dy[a:a+n]-dy[a]).max()/np.median(s[a:a+n])
    if drift<0.5: best[t]=(u,n/life[t],drift,int(F[I[a]]))
hits=[(t,*v) for t,v in best.items()]
cell=lambda t:f"{D.get(ev[t][0])}{MV.get(ev[t],'?')}"
c=Counter(cell(t) for t,*_ in hits)
print(f'{W}: counted {len(ev)}  towed-like {len(hits)}  by cell {dict(sorted(c.items()))}  partner counted too {sum(u in ev for _,u,*_ in hits)}')
for t,u,fr,dr,f0 in sorted(hits):
    if LIST or cell(t)=='WBR':
        print(f'   {cell(t)} {t} with {u} ({"counted "+cell(u) if u in ev else "not counted"}) share {fr:.2f} drift {dr:.2f} f0 {f0}')
