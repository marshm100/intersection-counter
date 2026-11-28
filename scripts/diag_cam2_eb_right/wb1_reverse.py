"""wb1 items the operator judged 'wrong movement, really a car parked at W heading E' (claimed 26->28 / 26->29): the track
sampled every ~1 s (t, centre, width, step), gaps >= 5 frames marked, to see where the id was before the parked car. Read-only.
usage: wb1_reverse.py [ITEM...]"""
import sys, sqlite3, numpy as np
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as ej
con=sqlite3.connect(f'file:data/projects/{ej.PROJ}/project.db?mode=ro',uri=True)
chash=con.execute('select content_hash from videos where camera_id=2').fetchone()[0]
want=[int(x) for x in sys.argv[1:]] or [139,148,149,150,151,153,156,163,164,165,166,168,178,179,180]
dumps={}
for iid in want:
    W,t,mv=con.execute('select window,vehicle_track_id,claimed_movement from audit_items where item_id=?',(iid,)).fetchone()
    if W not in dumps: dumps[W]=ej.locate('sf0',{2:'sf0_'},2,W,chash)[1]
    r=dumps[W]; p=r[r[:,0]==t]; p=p[np.argsort(p[:,1])]; f0=p[0,1]
    print(f'--- {iid} {W[-4:]} id {t} {mv} life {(p[-1,1]-f0)/25:.1f}s n {len(p)}')
    out=[]; last=-99
    for i,q in enumerate(p):
        gap=q[1]-p[i-1,1] if i else 0
        if q[1]-last>=25 or gap>=5 or i==len(p)-1:
            out.append(f'{(q[1]-f0)/25:5.1f}s({q[2]:.0f},{q[3]:.0f})w{q[4]:.0f}'+(f'<gap{int(gap)}' if gap>=5 else '')); last=q[1]
    print('  '+'  '.join(out))
