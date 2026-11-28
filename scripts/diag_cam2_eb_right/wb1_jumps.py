"""For each wb1 audit item: the biggest frame-to-frame jumps of its track in the sf0 dump (step in box widths, area ratio,
speed before/after), to see whether the operator's 'theft' items carry a jump signature. Read-only. usage: wb1_jumps.py"""
import sys, sqlite3, numpy as np
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as ej
con=sqlite3.connect(f'file:data/projects/{ej.PROJ}/project.db?mode=ro',uri=True)
chash=con.execute('select content_hash from videos where camera_id=2').fetchone()[0]
items=con.execute("select i.item_id,i.window,i.vehicle_track_id,i.stratum,i.claimed_movement,a.verdict from audit_items i left join audit_answers a using(item_id) where i.batch='wb1' order by i.item_id").fetchall()
dumps={}
for iid,W,t,st,mv,vd in items:
    if W not in dumps: dumps[W]=ej.locate('sf0',{2:'sf0_'},2,W,chash)[1]
    r=dumps[W]; p=r[r[:,0]==t]; p=p[np.argsort(p[:,1])]
    df=np.diff(p[:,1]); st_=np.hypot(np.diff(p[:,2]),np.diff(p[:,3]))/np.maximum(df,1)
    w=np.maximum(p[1:,4],p[:-1,4]); a=p[:,4]*p[:,5]; ar=np.maximum(a[1:],a[:-1])/np.maximum(np.minimum(a[1:],a[:-1]),1)
    sc=st_/w; k=np.argsort(-(sc+0.3*np.log2(ar)))[:2]
    life=(p[-1,1]-p[0,1])/25
    j=' '.join(f'[f+{int(p[i+1,1]-p[0,1])} step {sc[i]:.2f}w area x{ar[i]:.1f} gap {int(df[i])}]' for i in k)
    print(f'{iid} {W[-4:]} {t:6d} {mv:8s} {st:20s} {vd or "":8s} life {life:5.1f}s n {len(p):4d} ({p[0,2]:.0f},{p[0,3]:.0f})w{p[0,4]:.0f}->({p[-1,2]:.0f},{p[-1,3]:.0f})w{p[-1,4]:.0f} {j}')
