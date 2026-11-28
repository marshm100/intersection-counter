"""Tightened double test (from pair_validate.py: on the labelled clips the one true pair with a short id - 6798 on 6780 -
overlaps for 77% of the shorter life; every two-real-car pair <= 26%): a SHADOW = a counted track whose box has IoU >= 0.3
with ONE other counted track on >= FR of its own frames. Per window: shadows per movement cell and posterior source,
against Mio's excess. Read-only. usage: shadow.py WINDOW [FR=0.5]"""
import sys, sqlite3, numpy as np
from collections import Counter, defaultdict
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as EJ
W=sys.argv[1]; FR=float(sys.argv[2]) if len(sys.argv)>2 else 0.5
D={26:'WB',27:'SB',28:'EB',29:'NB'}
MV={(28,29):'right',(28,26):'thru',(28,27):'left',(27,29):'thru',(27,28):'right',(27,26):'left',(29,27):'thru',(29,26):'right',(29,28):'left',(26,28):'thru',(26,27):'right',(26,29):'left'}
con=sqlite3.connect('file:data/projects/97a7849a/project.db?mode=ro',uri=True)
chash=con.execute('select content_hash from videos where video_id=2').fetchone()[0]
db,rows=EJ.locate('sf0',{2:'sf0_'},2,W,chash); d=sqlite3.connect(f'file:{db}?mode=ro',uri=True)
ev={int(t):(o,de,src or '-') for t,o,de,src in d.execute("select vehicle_track_id,origin_leg_id,destination_leg_id,posterior_source from vehicle_events where camera_id=2 and coalesce(rejected,0)=0")}
rows=rows[np.isin(rows[:,0],list(ev))]
life=Counter(rows[:,0].astype(int).tolist())
byf=defaultdict(list)
for r in rows: byf[int(r[1])].append(r)
def iou(a,b):
    ix=max(0,min(a[0]+a[2]/2,b[0]+b[2]/2)-max(a[0]-a[2]/2,b[0]-b[2]/2)); iy=max(0,min(a[1]+a[3]/2,b[1]+b[3]/2)-max(a[1]-a[3]/2,b[1]-b[3]/2))
    i=ix*iy; return i/(a[2]*a[3]+b[2]*b[3]-i)
pair=Counter()
for f,lst in byf.items():
    for i in range(len(lst)):
        for j in range(i+1,len(lst)):
            if iou(lst[i][2:6],lst[j][2:6])>=0.3: pair[tuple(sorted((int(lst[i][0]),int(lst[j][0]))))]+=1
sh={}
for (a,b),n in pair.items():
    for s,o in ((a,b),(b,a)):
        if n>=10 and n/life[s]>=FR and (s not in sh or n>sh[s][1]): sh[s]=(o,n)
cell=Counter(); src=Counter(); same=Counter()
for s,(o,n) in sh.items():
    k=(D.get(ev[s][0]),MV.get(ev[s][:2],'?')); cell[k]+=1; src[ev[s][2]]+=1
    same['same movement' if ev[s][:2]==ev[o][:2] else 'other movement']+=1
print(f'{W} FR {FR}: shadows {len(sh)} of {len(ev)} counted; {dict(same)}')
print('  by cell', sorted(cell.items(),key=lambda x:-x[1]))
print('  by source', src.most_common())
if len(sys.argv)>3:
    for s,(o,n) in sorted(sh.items()): print('  ',s,ev[s],life[s],'on',o,ev[o],life[o],n)
