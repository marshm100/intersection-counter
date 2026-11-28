"""Annotated crop clip of the top corner: every track box with its id, the gate lines, wall clock.
usage: corner_clip.py OUT WINDOW FROM TO [HIGHLIGHT tids] [X0,X1,Y0,Y1]   (FROM/TO as HH:MM:SS)"""
import sys, sqlite3, json, cv2, numpy as np
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as EJ
con=sqlite3.connect('file:data/projects/97a7849a/project.db?mode=ro',uri=True)
path,chash=con.execute('select path,content_hash from videos where video_id=2').fetchone()
legs=con.execute('select leg_id,gate_segment from legs where camera_id=2').fetchall()
out,W,a,b=sys.argv[1:5]; hl={int(t) for t in sys.argv[5].split(',')} if len(sys.argv)>5 and sys.argv[5] else set()
X0,X1,Y0,Y1=[int(v) for v in (sys.argv[6].split(',') if len(sys.argv)>6 else (40,640,70,260))]
sec=lambda w:(lambda h,m,s:h*3600+m*60+s)(*map(float,w.split(':')))
f0,f1=int((sec(a)-2)*25),int((sec(b)-2)*25)
db,rows=EJ.locate('sf0',{2:'sf0_'},2,W,chash); rows=rows[(rows[:,1]>=f0)&(rows[:,1]<=f1)]
byf={}
for r in rows: byf.setdefault(int(r[1]),[]).append(r)
cap=cv2.VideoCapture(path); cap.set(cv2.CAP_PROP_POS_FRAMES,f0); S=2
vw=cv2.VideoWriter(out,cv2.VideoWriter_fourcc(*'mp4v'),25,((X1-X0)*S,(Y1-Y0)*S))
for f in range(f0,f1+1):
    ok,img=cap.read()
    if not ok: break
    for lid,g in legs:
        p=np.array(json.loads(g)).astype(int); cv2.line(img,tuple(p[0]),tuple(p[1]),(255,255,255),1)
        cv2.putText(img,str(lid),tuple(p[0]),0,0.35,(255,255,255),1)
    c=cv2.resize(img[Y0:Y1,X0:X1],None,fx=S,fy=S)
    for r in byf.get(f,[]):
        t=int(r[0]); x,y,w,h=r[2:6]; col=(0,0,255) if t in hl else (0,200,255)
        p0=(int((x-w/2-X0)*S),int((y-h/2-Y0)*S)); p1=(int((x+w/2-X0)*S),int((y+h/2-Y0)*S))
        cv2.rectangle(c,p0,p1,col,2 if t in hl else 1); cv2.putText(c,str(t),(p0[0],p0[1]-3),0,0.45,col,1+(t in hl))
    s=f/25+2; cv2.putText(c,f'{int(s//3600):02}:{int(s%3600//60):02}:{s%60:04.1f}',(8,22),0,0.7,(0,255,0),2)
    vw.write(c)
vw.release(); print(out)
