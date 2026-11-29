"""Shared loaders for the cam4 study_0700 diagnosis (read-only, sfdel DB)."""
import sys, sqlite3
from collections import defaultdict
from datetime import datetime, time as dtime
sys.path.insert(0, 'scripts'); sys.path.insert(0, '.')
import v2_score_dev as S
import os
CAM, WIN = 4, os.environ.get('WIN', 'study_0700')
DB = f"data/projects/97a7849a/_replay_scratch/fleet_20260908/{os.environ.get('STEM', 'sfdel')}_cam4_{WIN}.db"
site = S.SITES[S.CORRIDOR]
leg_dir = S.leg_dir_for(S.CORRIDOR, CAM, site)
mio = S.load_miovision(CAM, site)
lo, hi = site['windows'][WIN]
MINUTES = [m for m in (dtime(h, x) for h in range(lo, hi) for x in range(60)) if m in mio]
MSET = set(MINUTES)

def con():
    return sqlite3.connect(f'file:{DB}?mode=ro', uri=True)

def minute(ts):
    return datetime.fromisoformat(ts).time().replace(second=0, microsecond=0)

def events(extra_cols=''):
    """Counted events in scored minutes: dicts with tid, origin_leg, dest, movement, wallclock, cell, src, frame."""
    d = con()
    tag = {t: g for t, g in d.execute(
        "select vehicle_track_id,gate_tag from track_fates where camera_id=? and disposition='counted'", (CAM,))}
    out = []
    for t, o, de, mv, ts, src, f in d.execute(
            "select vehicle_track_id,origin_leg_id,destination_leg_id,movement,timestamp_real,"
            "coalesce(posterior_source,'-'),frame_number from vehicle_events "
            "where camera_id=? and coalesce(rejected,0)=0", (CAM,)):
        if not ts: continue
        m = minute(ts)
        if m not in MSET: continue
        mvn = S.NORM.get(mv, mv)
        out.append(dict(tid=t, origin_leg=o, dest=de, movement=mv, wallclock=ts, minute=m,
                        cell=(leg_dir.get(o), mvn), src=src, tag=tag.get(t, '?'), frame=f))
    d.close()
    return out

def ap(pm):
    o = defaultdict(lambda: defaultdict(int))
    for m, c in pm.items():
        for k, v in c.items(): o[m][k[0]] += v
    return o
