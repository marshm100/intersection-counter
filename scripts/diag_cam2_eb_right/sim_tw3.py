"""Arm tw3 both-directions sim: re-run the REAL turn_merge.twin_track_dedup on a copy of each window's tw0 DB (the fleet
with COEXISTING_TWIN_DEDUP off, otherwise the shipped default), once as shipped (35 px test) and once with
TWIN_DEDUP_CONTAIN on, and compare each to the control fleet's rejected set (sfdel). The shipped run must reproduce sfdel
(else the basis is wrong); the arm run gives NEW rejections and GIVEN BACK (should be 0). Read-only on the fleet DBs.
usage: sim_tw3.py OUTDIR [CTL=sfdel] [BASIS=tw0]"""
import sys, sqlite3, shutil
from pathlib import Path
sys.path.insert(0, 'scripts'); sys.path.insert(0, '.')
import eval_journeys as EJ
import backend.config as cfg
from backend.services.turn_merge import twin_track_dedup

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
CTL = sys.argv[2] if len(sys.argv) > 2 else 'sfdel'; BASIS = sys.argv[3] if len(sys.argv) > 3 else 'tw0'
WINS = [(1, 'study_1600'), (2, 'study_0700'), (2, 'study_1100'), (2, 'study_1600'), (3, 'study_0600'),
        (4, 'study_0700'), (4, 'study_1100'), (4, 'study_1600'), (5, 'study_0700'), (5, 'study_1100'), (5, 'study_1600')]
con = sqlite3.connect('file:data/projects/97a7849a/project.db?mode=ro', uri=True)


def rej(db, cam):
    d = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    r = {int(t): int(x or 0) for t, x in d.execute(
        "select vehicle_track_id,rejected from vehicle_events where camera_id=? and vehicle_track_id>=0", (cam,))}
    d.close(); return r


def run(src, cam, rows, contain, tag):
    dst = OUT / f'{tag}_cam{cam}.db'
    if dst.exists(): dst.unlink()
    s = sqlite3.connect(f'file:{src}?mode=ro', uri=True); t = sqlite3.connect(dst); s.backup(t); s.close(); t.close()
    cfg.TWIN_DEDUP_CONTAIN = contain
    twin_track_dedup(dst, cam, rows, 25.0)
    return rej(dst, cam)


tot_new = tot_back = tot_mis = 0
print('cam window   ship-vs-ctl-mismatch  new  given_back  (ctl twin-rejections)')
for cam, W in WINS:
    chash, = con.execute('select content_hash from videos where video_id=?', (cam,)).fetchone()
    db_b, rows = EJ.locate(BASIS, {}, cam, W, chash); db_c, _ = EJ.locate(CTL, {}, cam, W, chash)
    c, b = rej(db_c, cam), rej(db_b, cam)
    ship = run(db_b, cam, rows, False, f'ship_{W}'); arm = run(db_b, cam, rows, True, f'arm_{W}')
    mis = sum(ship.get(t) != c.get(t) for t in set(c) | set(ship))
    new = [t for t in arm if arm[t] == 1 and c.get(t) == 0]
    back = [t for t in arm if arm[t] == 0 and c.get(t) == 1]
    twin_c = sum(1 for t in c if c[t] == 1 and b.get(t) == 0)
    tot_new += len(new); tot_back += len(back); tot_mis += mis
    print(f'{cam:3d} {W}  {mis:6d}  {len(new):12d}  {len(back):6d}  ({twin_c})  new: {sorted(new)[:12]}')
print(f'TOTAL mismatch {tot_mis}  new {tot_new}  given back {tot_back}')
