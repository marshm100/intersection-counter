"""Per pair A+B: the twin dedup's own measures (turn_merge.twin_track_dedup: span overlap / shorter life, median centre
distance px vs STITCH_STAT_DIST 35, median IoU vs 0.2) plus scale-free ones (distance / larger width, containment =
intersection / smaller area). Read-only. usage: pairfeat.py W a+b[:tag],..."""
import sys, sqlite3, numpy as np
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as EJ
W=sys.argv[1]
con=sqlite3.connect('file:data/projects/97a7849a/project.db?mode=ro',uri=True)
chash=con.execute('select content_hash from videos where video_id=2').fetchone()[0]
db,rows=EJ.locate('sf0',{2:'sf0_'},2,W,chash)
print(f'{"pair":14s} {"tag":6s} {"span":>5s} {"dpx":>6s} {"d/w":>5s} {"iou":>5s} {"cont":>5s} {"wA":>4s} {"wB":>4s}')
for it in sys.argv[2].split(','):
    p,_,tag=it.partition(':'); a,b=map(int,p.split('+'))
    A=rows[rows[:,0]==a]; B=rows[rows[:,0]==b]
    c,ia,ib=np.intersect1d(A[:,1],B[:,1],return_indices=True); pa,pb=A[ia],B[ib]
    span=(min(A[:,1].max(),B[:,1].max())-max(A[:,1].min(),B[:,1].min()))/min(np.ptp(A[:,1]),np.ptp(B[:,1]))
    d=np.hypot(pa[:,2]-pb[:,2],pa[:,3]-pb[:,3])
    x1=np.maximum(pa[:,2]-pa[:,4]/2,pb[:,2]-pb[:,4]/2); x2=np.minimum(pa[:,2]+pa[:,4]/2,pb[:,2]+pb[:,4]/2)
    y1=np.maximum(pa[:,3]-pa[:,5]/2,pb[:,3]-pb[:,5]/2); y2=np.minimum(pa[:,3]+pa[:,5]/2,pb[:,3]+pb[:,5]/2)
    inter=np.clip(x2-x1,0,None)*np.clip(y2-y1,0,None); aa=pa[:,4]*pa[:,5]; ab=pb[:,4]*pb[:,5]
    iou=inter/(aa+ab-inter); cont=inter/np.minimum(aa,ab)
    print(f'{p:14s} {tag:6s} {span:5.2f} {np.median(d):6.0f} {np.median(d/np.maximum(pa[:,4],pb[:,4])):5.2f} {np.median(iou):5.2f} {np.median(cont):5.2f} {np.median(pa[:,4]):4.0f} {np.median(pb[:,4]):4.0f}')
