"""Where NB-thru counted tracks that never cross mid-box (x=300) are born: drawn on a frame (red = rescue_exit/exit_only,
yellow = other), plus a birth-point histogram. Read-only."""
import json, random
import cv2, numpy as np
from collections import Counter
from common import *
d = con(); vid = d.execute("select path from videos where video_id=4").fetchone()[0]
cap = cv2.VideoCapture(vid); cap.set(cv2.CAP_PROP_POS_FRAMES, 300000); ok, img = cap.read()
ev = [e for e in events() if e['cell'] == ('NB', 'thru')]
tj = {t: np.asarray(json.loads(js), float) for t, js in d.execute("select vehicle_track_id,trajectory_data from vehicle_events where camera_id=4 and coalesce(rejected,0)=0 and origin_leg_id=35")}
firsts = []
random.seed(1)
for e in ev:
    p = tj[e['tid']]
    if np.any((p[:-1, 0] < 300) & (p[1:, 0] >= 300)): continue
    firsts.append(p[0])
    if random.random() < 0.5:
        col = (0, 0, 255) if e['src'] == 'rescue_exit' else (0, 255, 255)
        cv2.polylines(img, [p.astype(np.int32)], False, col, 1); cv2.circle(img, tuple(p[0].astype(int)), 3, col, -1)
for g, in d.execute("select gate_segment from legs where camera_id=4"):
    g = np.asarray(json.loads(g), np.int32); cv2.line(img, tuple(g[0]), tuple(g[1]), (255, 255, 0), 2)
cv2.line(img, (300, 0), (300, 479), (255, 255, 255), 1)
cv2.imwrite('screenshots/diag_cam4_0700_nbborn.png', img)
f = np.array(firsts)
print(len(f), 'non-crossers; birth y bands', Counter((int(y) // 20 * 20) for y in f[:, 1]).most_common(8))
print('birth x bands', Counter((int(x) // 50 * 50) for x in f[:, 0]).most_common(8))
