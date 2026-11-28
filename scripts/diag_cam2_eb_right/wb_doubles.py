"""WB (origin O, default 26) over-count: per window, Mio vs ours per movement, and how many counted WB events are a second
counted id on the same vehicle (box IoU >= 0.3 with another COUNTED track for >= 10 shared frames) - by posterior source and
by whether the other id was counted on the same movement. Read-only. usage: wb_doubles.py WINDOW [O=26] [SHOW=0]"""
import sys, sqlite3, numpy as np
from collections import Counter, defaultdict
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as EJ, v2_score_dev as S
W=sys.argv[1]; O=int(sys.argv[2]) if len(sys.argv)>2 else 26; SHOW=len(sys.argv)>3 and sys.argv[3]=='1'
con=sqlite3.connect('file:data/projects/97a7849a/project.db?mode=ro',uri=True)
chash=con.execute('select content_hash from videos where video_id=2').fetchone()[0]
db,rows=EJ.locate('sf0',{2:'sf0_'},2,W,chash); d=sqlite3.connect(f'file:{db}?mode=ro',uri=True)
ev={int(t):(o,de,src or '-') for t,o,de,src in d.execute("select vehicle_track_id,origin_leg_id,destination_leg_id,posterior_source from vehicle_events where camera_id=2 and coalesce(rejected,0)=0")}
rows=rows[np.isin(rows[:,0],list(ev))]
byf=defaultdict(list)
for r in rows: byf[int(r[1])].append(r)
def iou(a,b):
    ix=max(0,min(a[0]+a[2]/2,b[0]+b[2]/2)-max(a[0]-a[2]/2,b[0]-b[2]/2)); iy=max(0,min(a[1]+a[3]/2,b[1]+b[3]/2)-max(a[1]-a[3]/2,b[1]-b[3]/2))
    i=ix*iy; return i/(a[2]*a[3]+b[2]*b[3]-i)
pair=Counter()
for f,lst in byf.items():
    if len(lst)<2: continue
    for i in range(len(lst)):
        for j in range(i+1,len(lst)):
            a,b=lst[i],lst[j]
            if (ev[int(a[0])][0]==O or ev[int(b[0])][0]==O) and iou(a[2:6],b[2:6])>=0.3: pair[(int(a[0]),int(b[0]))]+=1
dbl=defaultdict(list)
for (a,b),n in pair.items():
    if n>=10: dbl[a].append((b,n)); dbl[b].append((a,n))
wb=[t for t,e in ev.items() if e[0]==O]
c=Counter(); src=Counter(); same=0
for t in wb:
    if t in dbl:
        c['in a pair']+=1; src[ev[t][2]]+=1
        if any(ev[o][:2]==ev[t][:2] for o,_ in dbl[t]): same+=1
pairs_wb=sum(1 for (a,b),n in pair.items() if n>=10 and (ev[a][0]==O or ev[b][0]==O))
print(f'{W}: counted from {O}: {len(wb)}  in a double pair: {c["in a pair"]}  (pairs {pairs_wb}; same movement both ids {same})  sources {src.most_common()}')
print('  WB events by source:',Counter(ev[t][2] for t in wb).most_common())
if SHOW:
    for (a,b),n in sorted(pair.items()):
        if n>=10 and (ev[a][0]==O or ev[b][0]==O): print('  ',a,ev[a],b,ev[b],n)
