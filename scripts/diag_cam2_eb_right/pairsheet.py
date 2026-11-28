"""Per counted pair A+B (rigs.py): 4 crops across their shared frames, A red, B cyan, every other counted box thin yellow.
Read-only. usage: pairsheet.py WINDOW OUT.png a+b,a+b,..."""
import sys, sqlite3, cv2, numpy as np
sys.path.insert(0,'scripts'); sys.path.insert(0,'.')
import eval_journeys as EJ
W,out=sys.argv[1],sys.argv[2]; prs=[tuple(map(int,p.split('+'))) for p in sys.argv[3].split(',')]
con=sqlite3.connect('file:data/projects/97a7849a/project.db?mode=ro',uri=True)
path,chash=con.execute('select path,content_hash from videos where video_id=2').fetchone()
db,rows=EJ.locate('sf0',{2:'sf0_'},2,W,chash)
d=sqlite3.connect(f'file:{db}?mode=ro',uri=True)
cnt={int(t):f'{o}>{de}' for t,o,de in d.execute("select vehicle_track_id,origin_leg_id,destination_leg_id from vehicle_events where camera_id=2 and coalesce(rejected,0)=0")}
rows=rows[np.isin(rows[:,0],list(cnt))]
cap=cv2.VideoCapture(path)
def box(img,b,col,lab,t=1):
    x,y,w,h=b; cv2.rectangle(img,(int(x-w/2),int(y-h/2)),(int(x+w/2),int(y+h/2)),col,t)
    if lab: cv2.putText(img,lab,(int(x-w/2),int(y-h/2)-2),0,0.4,col,1)
S=240; out_rows=[]
for a,b in prs:
    A=rows[rows[:,0]==a]; B=rows[rows[:,0]==b]
    sh=np.intersect1d(A[:,1],B[:,1]); fs=sh[np.linspace(0,len(sh)-1,4).astype(int)]
    tiles=[]
    for f in fs:
        cap.set(cv2.CAP_PROP_POS_FRAMES,int(f)); ok,img=cap.read(); H,Wd=img.shape[:2]
        for q in rows[(rows[:,1]==f)&(rows[:,0]!=a)&(rows[:,0]!=b)]: box(img,q[2:6],(0,255,255),'')
        ra=A[A[:,1]==f][0]; rb=B[B[:,1]==f][0]
        box(img,ra[2:6],(0,0,255),str(a),2); box(img,rb[2:6],(255,255,0),str(b),2)
        x0=min(ra[2]-ra[4]/2,rb[2]-rb[4]/2)-20; x1=max(ra[2]+ra[4]/2,rb[2]+rb[4]/2)+20
        y0=min(ra[3]-ra[5]/2,rb[3]-rb[5]/2)-20; y1=max(ra[3]+ra[5]/2,rb[3]+rb[5]/2)+20
        s=max(x1-x0,y1-y0,80); cx,cy=(x0+x1)/2,(y0+y1)/2
        X0,Y0=int(max(0,min(Wd-s,cx-s/2))),int(max(0,min(H-s,cy-s/2)))
        c=cv2.resize(img[Y0:Y0+int(s),X0:X0+int(s)],(S,S))
        cv2.putText(c,f'{a}+{b} f{int(f)}',(3,14),0,0.45,(0,255,0),1)
        tiles.append(c)
    out_rows.append(np.hstack(tiles))
cv2.imwrite(out,np.vstack(out_rows)); print(out)
