"""Counted tracks riding WITH another counted track of the SAME movement (a tow rig, a trailer's two pieces, or a tight
queue pair): they share >= SH of the shorter one's frames and the median centre distance is <= D of the larger box width.
No offset-drift test (a turning rig's offset rotates). Per cell, per window. Read-only.
usage: rigs.py W [SH=0.5] [D=1.2] [--list CELL]"""
import sys, sqlite3, numpy as np
from collections import Counter
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as EJ
a=[x for x in sys.argv[1:] if not x.startswith('--')]
W=a[0]; SH=float(a[1]) if len(a)>1 else 0.5; DD=float(a[2]) if len(a)>2 else 1.2
LC=sys.argv[sys.argv.index('--list')+1] if '--list' in sys.argv else None
D={26:'WB',27:'SB',28:'EB',29:'NB'}
MV={(28,29):'R',(28,26):'T',(28,27):'L',(27,29):'T',(27,28):'R',(27,26):'L',(29,27):'T',(29,26):'R',(29,28):'L',(26,28):'T',(26,27):'R',(26,29):'L'}
con=sqlite3.connect('file:data/projects/97a7849a/project.db?mode=ro',uri=True)
chash=con.execute('select content_hash from videos where video_id=2').fetchone()[0]
db,rows=EJ.locate('sf0',{2:'sf0_'},2,W,chash); d=sqlite3.connect(f'file:{db}?mode=ro',uri=True)
ev={int(t):(o,de) for t,o,de in d.execute("select vehicle_track_id,origin_leg_id,destination_leg_id from vehicle_events where camera_id=2 and coalesce(rejected,0)=0")}
cell={t:f"{D.get(o)}{MV.get((o,de),'?')}" for t,(o,de) in ev.items()}
R=rows[np.isin(rows[:,0],np.fromiter(ev,np.int64))]
R=R[np.lexsort((R[:,0],R[:,1]))]
F=R[:,1].astype(np.int64); T=R[:,0].astype(np.int64)
fu,start,cnt=np.unique(F,return_index=True,return_counts=True)
gi=np.repeat(np.arange(len(fu)),cnt); off=np.arange(len(R))-start[gi]
I=[];J=[]
for dk in range(1,int(cnt.max())):
    ok=off+dk<cnt[gi]; i=np.nonzero(ok)[0]; I.append(i); J.append(i+dk)
I=np.concatenate(I); J=np.concatenate(J)
same=np.array([cell[a]==cell[b] for a,b in zip(T[I],T[J])])
I,J=I[same],J[same]
dist=np.hypot(R[I,2]-R[J,2],R[I,3]-R[J,3])/np.maximum(R[I,4],R[J,4])
key=np.minimum(T[I],T[J])*10**7+np.maximum(T[I],T[J])
tl,tn=np.unique(T,return_counts=True); life=dict(zip(tl.tolist(),tn.tolist()))
pairs=[]
for k in np.unique(key):
    m=key==k; a_,b_=divmod(int(k),10**7); n=int(m.sum())
    if n>=SH*min(life[a_],life[b_]) and np.median(dist[m])<=DD:
        pairs.append((a_,b_,n/min(life[a_],life[b_]),float(np.median(dist[m]))))
inv=Counter(); tracks=set()
for a_,b_,*_ in pairs: tracks|={a_,b_}
c=Counter(cell[a_] for a_,b_,*_ in pairs)
print(f'{W} SH {SH} D {DD}: counted {len(ev)}  same-movement riding pairs {len(pairs)}  by cell {dict(sorted(c.items()))}')
for a_,b_,sh,dm in pairs:
    if LC and cell[a_]==LC:
        p=R[T==a_]; print(f'   {LC} {a_} + {b_} share {sh:.2f} dist {dm:.2f}  f {int(p[:,1].min())}  w {np.median(p[:,4]):.0f}/{np.median(R[T==b_][:,4]):.0f}  life {life[a_]}/{life[b_]}')
