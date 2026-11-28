"""Tow vehicle A + trailer B vs a queued leader A + follower B: per pair, over shared frames, the edge gap between boxes
(max(gx,gy) / smaller box scale; <= 0 = touching), its spread (p90-p10), the centre distance's relative spread
(p90-p10 / median), and the speed ratio |vB|/|vA| median and spread. Read-only. usage: trailer_feat.py W a+b:tag,..."""
import sys, sqlite3, numpy as np
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as EJ
W=sys.argv[1]
con=sqlite3.connect('file:data/projects/97a7849a/project.db?mode=ro',uri=True)
chash=con.execute('select content_hash from videos where video_id=2').fetchone()[0]
db,rows=EJ.locate('sf0',{2:'sf0_'},2,W,chash)
print(f'{"pair":12s} {"tag":7s} {"n":>4s} {"gap":>6s} {"gapsp":>6s} {"dsp":>5s} {"vrat":>5s} {"vsp":>5s}')
for it in sys.argv[2].split(','):
    p,_,tag=it.partition(':'); a,b=map(int,p.split('+'))
    A=rows[rows[:,0]==a]; B=rows[rows[:,0]==b]; A=A[np.argsort(A[:,1])]; B=B[np.argsort(B[:,1])]
    c,ia,ib=np.intersect1d(A[:,1],B[:,1],return_indices=True); pa,pb=A[ia],B[ib]
    s=np.minimum(np.sqrt(pa[:,4]*pa[:,5]),np.sqrt(pb[:,4]*pb[:,5]))
    gx=np.abs(pa[:,2]-pb[:,2])-(pa[:,4]+pb[:,4])/2; gy=np.abs(pa[:,3]-pb[:,3])-(pa[:,5]+pb[:,5])/2
    g=np.maximum(gx,gy)/s; d=np.hypot(pa[:,2]-pb[:,2],pa[:,3]-pb[:,3])
    va=np.hypot(*np.diff(pa[:,2:4],axis=0).T)/np.diff(c); vb=np.hypot(*np.diff(pb[:,2:4],axis=0).T)/np.diff(c)
    mv=va>1.0; r=vb[mv]/va[mv] if mv.sum()>3 else np.array([np.nan])
    q=lambda x:np.percentile(x,90)-np.percentile(x,10)
    print(f'{p:12s} {tag:7s} {len(c):4d} {np.median(g):6.2f} {q(g):6.2f} {q(d)/np.median(d):5.2f} {np.nanmedian(r):5.2f} {q(r) if len(r)>3 else np.nan:5.2f}')
