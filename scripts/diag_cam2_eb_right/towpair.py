"""For counted tracks T.. in window W: every other track sharing >= 5 of its frames, with share, median centre offset
(in T's box widths/heights), offset drift (box units) and that track's counted movement. Read-only. usage: towpair.py W T.."""
import sys, sqlite3, numpy as np
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as EJ
W=sys.argv[1]
con=sqlite3.connect('file:data/projects/97a7849a/project.db?mode=ro',uri=True)
chash=con.execute('select content_hash from videos where video_id=2').fetchone()[0]
db,rows=EJ.locate('sf0',{2:'sf0_'},2,W,chash); d=sqlite3.connect(f'file:{db}?mode=ro',uri=True)
ev={int(t):(o,de) for t,o,de in d.execute("select vehicle_track_id,origin_leg_id,destination_leg_id from vehicle_events where camera_id=2 and coalesce(rejected,0)=0")}
for t in map(int,sys.argv[2:]):
    p=rows[rows[:,0]==t]; p=p[np.argsort(p[:,1])]; fr=dict((int(r[1]),r) for r in p)
    sub=rows[np.isin(rows[:,1],p[:,1])&(rows[:,0]!=t)]
    print(f'--- {t} {ev.get(t)} n {len(p)} f {int(p[0,1])}..{int(p[-1,1])} w {np.median(p[:,4]):.0f} h {np.median(p[:,5]):.0f}')
    for u in np.unique(sub[:,0]).astype(int):
        q=sub[sub[:,0]==u]
        if len(q)<5: continue
        o=np.array([((r[2]-fr[int(r[1])][2])/fr[int(r[1])][4],(r[3]-fr[int(r[1])][3])/fr[int(r[1])][5]) for r in q])
        dist=np.hypot(*o.T)
        if np.median(dist)>1.5: continue
        print(f'   {u:6d} {str(ev.get(u)):10s} share {len(q)/len(p):.2f} off ({np.median(o[:,0]):+.2f},{np.median(o[:,1]):+.2f}) drift {np.ptp(o[:,0])+np.ptp(o[:,1]):.2f}  w {np.median(q[:,4]):.0f} h {np.median(q[:,5]):.0f}')
