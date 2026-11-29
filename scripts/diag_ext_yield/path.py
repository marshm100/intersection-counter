"""Print a track's bottom corners every K frames. usage: STEM= WIN= path.py TID [K]"""
import os, sys, sqlite3
import numpy as np
sys.path.insert(0, '.'); sys.path.insert(0, 'scripts')
import eval_journeys as EJ
cam = 4; WIN = os.environ.get('WIN', 'study_0700'); STEM = os.environ.get('STEM', 'sfdel')
con = sqlite3.connect("file:data/projects/97a7849a/project.db?mode=ro", uri=True)
chash, = con.execute("SELECT content_hash FROM videos WHERE camera_id=?", (cam,)).fetchone()
_db, rows = EJ.locate(STEM, {}, cam, WIN, chash); rows = np.asarray(rows)
t = int(sys.argv[1]); K = int(sys.argv[2]) if len(sys.argv) > 2 else 10
trk = rows[rows[:, 0] == t]; trk = trk[np.argsort(trk[:, 1])]
for r in trk[::K]:
    print(int(r[1]), 'L', round(r[2]-r[4]/2), 'R', round(r[2]+r[4]/2), 'y', round(r[3]+r[5]/2), 'w', round(r[4]), 'h', round(r[5]))
