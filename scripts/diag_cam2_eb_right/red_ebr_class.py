"""Classify every counted EB-right (28->29) event in EB-red minutes: where the track is born, which gate lines it crosses in
order, where along gate 28 it crosses (u: 0 = (614,167) right/lower end, 1 = (352,110) left/upper end), heading at the 28
crossing, and the posterior source. Red minute = Mio EB thru+left <= R (as ebr_phase.py). Read-only.
usage: red_ebr_class.py WINDOW [R=2] [ALL=0]   (ALL=1: green minutes too, tagged)"""
import sys, sqlite3, json, cv2, numpy as np
from collections import Counter
from datetime import datetime, time as dtime
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as EJ, v2_score_dev as S
W=sys.argv[1]; R=int(sys.argv[2]) if len(sys.argv)>2 else 2; ALL=len(sys.argv)>3 and sys.argv[3]=='1'
site=S.SITES[S.CORRIDOR]; mio=S.load_miovision(2,site)
con=sqlite3.connect('file:data/projects/97a7849a/project.db?mode=ro',uri=True)
vpath,chash=con.execute('select path,content_hash from videos where video_id=2').fetchone()
gates={lid:np.array(json.loads(g),float) for lid,g in con.execute('select leg_id,gate_segment from legs where camera_id=2')}
fps=cv2.VideoCapture(vpath).get(cv2.CAP_PROP_FPS)
db,rows=EJ.locate('sf0',{2:'sf0_'},2,W,chash)
d=sqlite3.connect(f'file:{db}?mode=ro',uri=True)
def red(ts):
    m=dtime(ts.hour,ts.minute); x=mio.get(m)
    if x is None: return None
    return (x.get(('EB','thru'),0)+x.get(('EB','left'),0))<=R
def cross(p):
    out=[]
    for lid,(a,b) in gates.items():
        s=np.sign((b[0]-a[0])*(p[:,1]-a[1])-(b[1]-a[1])*(p[:,0]-a[0])); idx=np.where(s[:-1]*s[1:]<0)[0]
        for i in idx:
            q=(p[i]+p[i+1])/2; u=np.dot(q-a,b-a)/np.dot(b-a,b-a)
            if -0.1<=u<=1.1:
                v=p[min(i+3,len(p)-1)]-p[max(i-3,0)]; out.append((i,lid,round(float(u),2),int(np.degrees(np.arctan2(v[1],v[0])))))
    return sorted(out)
res=[]
for t,o,de,ts,src in d.execute("select vehicle_track_id,origin_leg_id,destination_leg_id,timestamp_real,coalesce(posterior_source,'-') from vehicle_events where camera_id=2 and coalesce(rejected,0)=0 and origin_leg_id=28 and destination_leg_id=29"):
    ts=datetime.fromisoformat(ts); rd=red(ts)
    if rd is None or (not rd and not ALL): continue
    r=rows[rows[:,0]==int(t)]
    if not len(r): continue
    r=r[np.argsort(r[:,1])]; p=np.c_[r[:,2],r[:,3]+r[:,5]/2]; cr=cross(p)
    seq=[c[1] for c in cr]; c28=[c for c in cr if c[1]==28]
    # class: 'far' = born right of / above gate 28's far end region moving right-to-left along the far road (x decreasing,
    # first 28 crossing at u<=0.35 i.e. near (614,167) end and heading roughly west), 'queue' = born on the EB approach side
    a,b=gates[28]; s0=np.sign((b[0]-a[0])*(p[0,1]-a[1])-(b[1]-a[1])*(p[0,0]-a[0]))
    res.append(dict(t=int(t),ts=ts.strftime('%H:%M:%S'),red=rd,src=src,n=len(r),born=(int(p[0,0]),int(p[0,1])),end=(int(p[-1,0]),int(p[-1,1])),
                    born_side=int(s0),seq=seq,c28=[(c[2],c[3]) for c in c28],dx=int(p[-1,0]-p[0,0])))
for x in res: print(x)
print('\nN',len(res))
print('born side of 28 (sign):',Counter(x['born_side'] for x in res))
print('crossing sequences:',Counter(tuple(x['seq']) for x in res).most_common())
print('sources:',Counter(x['src'] for x in res).most_common())
