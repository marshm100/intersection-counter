"""Counted tracks that ride in lockstep with another track (a towed trailer / its cargo): for >= 70% of the counted
track's frames another track coexists, the two boxes touch (gap <= 0.25 of the smaller box scale) and their centre
offset drifts by < 0.5 box over the shared life. Audit items 154/155/157 (wb1, 'not in intersection') are trailers
behind a pickup / police SUV. Volume per cell vs the WB-right excess. Read-only. usage: towed.py W"""
import sys, sqlite3, numpy as np
from collections import Counter
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as EJ
W=sys.argv[1]
D={26:'WB',27:'SB',28:'EB',29:'NB'}
MV={(28,29):'R',(28,26):'T',(28,27):'L',(27,29):'T',(27,28):'R',(27,26):'L',(29,27):'T',(29,26):'R',(29,28):'L',(26,28):'T',(26,27):'R',(26,29):'L'}
con=sqlite3.connect('file:data/projects/97a7849a/project.db?mode=ro',uri=True)
chash,fps=con.execute('select content_hash,fps from videos where video_id=2').fetchone()
db,rows=EJ.locate('sf0',{2:'sf0_'},2,W,chash); d=sqlite3.connect(f'file:{db}?mode=ro',uri=True)
ev={int(t):(o,de) for t,o,de in d.execute("select vehicle_track_id,origin_leg_id,destination_leg_id from vehicle_events where camera_id=2 and coalesce(rejected,0)=0")}
rows=rows[np.lexsort((rows[:,1],rows[:,0]))]
byf={}
for i,f in enumerate(rows[:,1].astype(int)): byf.setdefault(f,[]).append(i)
hits=[]
for t in ev:
    p=rows[rows[:,0]==t]
    if len(p)<10: continue
    part=Counter(); offs={}
    for r in p:
        for j in byf.get(int(r[1]),[]):
            q=rows[j]; u=int(q[0])
            if u==t: continue
            s=min(np.sqrt(r[4]*r[5]),np.sqrt(q[4]*q[5]))
            gx=abs(r[2]-q[2])-(r[4]+q[4])/2; gy=abs(r[3]-q[3])-(r[5]+q[5])/2
            if max(gx,gy)<=0.25*s and not (abs(r[2]-q[2])<0.3*r[4] and abs(r[3]-q[3])<0.3*r[5]):
                part[u]+=1; offs.setdefault(u,[]).append((q[2]-r[2],q[3]-r[3],s))
    for u,n in part.items():
        if n>=0.7*len(p):
            o=np.array(offs[u]); drift=np.hypot(o[:,0]-o[0,0],o[:,1]-o[0,1]).max()/np.median(o[:,2])
            if drift<0.5: hits.append((t,u,n/len(p),drift)); break
cell=lambda t:f"{D.get(ev[t][0])}{MV.get(ev[t],'?')}"
c=Counter(cell(t) for t,*_ in hits)
print(f'{W}: counted {len(ev)}  towed-like {len(hits)}  by cell {dict(c)}  partner counted too {sum(u in ev for _,u,_,_ in hits)}')
for t,u,fr,dr in hits:
    if cell(t)=='WBR': print(f'   WBR {t} with {u} ({"counted "+cell(u) if u in ev else "not counted"}) share {fr:.2f} drift {dr:.2f}')
