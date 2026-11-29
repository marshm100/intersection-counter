"""Print pair_crossings (frame, leg, inward, pos, on_drawn) and classify_pair for given cam4 track ids.
usage: STEM=sfdel WIN=study_0700 crossings.py TID [TID...]"""
import os, sys, sqlite3
from pathlib import Path
import numpy as np
sys.path.insert(0, '.'); sys.path.insert(0, 'scripts')
from backend.database import leg_geometry_for_camera, list_paths_for_camera
from backend.services.entry_gates import build_gates, classify_pair, pair_crossings, _on_drawn, extend_gates
from backend.config import GATE_EXTENSION_MARGIN
import eval_journeys as EJ
PROJ, cam = "97a7849a", int(os.environ.get('CAM', 4))
WIN = os.environ.get('WIN', 'study_0700'); STEM = os.environ.get('STEM', 'sfdel')
con = sqlite3.connect(f"file:data/projects/{PROJ}/project.db?mode=ro", uri=True)
chash, fps = con.execute("SELECT content_hash, fps FROM videos WHERE camera_id=?", (cam,)).fetchone()
legs = dict(con.execute("SELECT leg_id, cardinal_direction FROM legs WHERE camera_id=?", (cam,)))
geom = leg_geometry_for_camera(PROJ, cam)
gates = build_gates({l: g["mouth"] for l, g in geom.items() if g.get("mouth")}, list_paths_for_camera(PROJ, cam),
                    {l: g.get("heading") for l, g in geom.items()}, leg_gates={l: g["gate"] for l, g in geom.items() if g.get("gate")})
for l, (p1, p2, inw) in gates.items(): print('gate', l, legs.get(l), [round(v) for v in p1], [round(v) for v in p2], inw)
_db, rows = EJ.locate(STEM, {}, cam, WIN, chash); rows = np.asarray(rows)
for t in map(int, sys.argv[1:]):
    trk = rows[rows[:, 0] == t]; trk = trk[np.argsort(trk[:, 1])].copy()
    if os.environ.get("IDX"): trk[:, 1] = trk[0, 1] + np.arange(len(trk))
    L = [(float(r[1]), float(r[2]) - float(r[4]) / 2, float(r[3]) + float(r[5]) / 2) for r in trk]
    R = [(float(r[1]), float(r[2]) + float(r[4]) / 2, float(r[3]) + float(r[5]) / 2) for r in trk]
    print(f'--- {t} n={len(trk)} f{int(trk[0,1])}-{int(trk[-1,1])} start ({trk[0,2]:.0f},{trk[0,3]+trk[0,5]/2:.0f}) end ({trk[-1,2]:.0f},{trk[-1,3]+trk[-1,5]/2:.0f})')
    for c in pair_crossings(L, R, gates, fps):
        print('   ', int(c[0]), c[1], legs.get(c[1]), 'IN ' if c[2] else 'OUT', [round(v) for v in c[3]], 'drawn' if _on_drawn(c, gates) else 'EXT')
    print('   classify:', classify_pair(L, R, gates, fps)[:2], classify_pair(L, R, gates, fps)[6])
