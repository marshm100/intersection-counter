"""Draw gates, branch1/exit_only tracks (red), and a sample of full SB/NB thru tracks (green/blue) on a frame."""
import json, sqlite3, random
import cv2, numpy as np
from common import *
d = con()
vid = d.execute("select path from videos where camera_id=4 and video_id=4").fetchone()[0]
cap = cv2.VideoCapture(vid); cap.set(cv2.CAP_PROP_POS_FRAMES, 252100); ok, img = cap.read(); assert ok
legs = list(d.execute("select label,gate_segment from legs where camera_id=4"))
tag = dict(d.execute("select vehicle_track_id,gate_tag from track_fates where camera_id=4 and disposition='counted'"))
rows = list(d.execute("select vehicle_track_id,trajectory_data,coalesce(posterior_source,'-'),origin_leg_id,movement from vehicle_events where camera_id=4 and coalesce(rejected,0)=0"))
random.seed(0)
def draw(im, sel, col, n):
    for t, js, src, o, mv in random.sample(sel, min(n, len(sel))):
        p = np.asarray(json.loads(js), np.int32)
        cv2.polylines(im, [p], False, col, 1); cv2.circle(im, tuple(p[0]), 3, col, -1)
out = []
for name, pred, col in (("branch1/exit_only", lambda r: r[2] == 'branch1' and tag.get(r[0]) == 'exit_only', (0, 0, 255)),
                        ("full SB thru", lambda r: tag.get(r[0]) == 'full' and r[3] == 33 and r[4] == 'through', (0, 200, 0)),
                        ("full NB thru", lambda r: tag.get(r[0]) == 'full' and r[3] == 35 and r[4] == 'through', (255, 128, 0))):
    im = img.copy(); draw(im, [r for r in rows if pred(r)], col, 60)
    for lab, g in legs:
        g = np.asarray(json.loads(g), np.int32); cv2.line(im, tuple(g[0]), tuple(g[1]), (0, 255, 255), 2)
        cv2.putText(im, lab[:8], tuple(g[0]), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1)
    cv2.putText(im, name, (10, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2); out.append(im)
cv2.imwrite('screenshots/diag_cam4_0700_overlay.png', np.vstack(out))
