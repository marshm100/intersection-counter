"""Per-bin ours vs Miovision for EVERY movement of one camera window, grouped by entry, plus approach totals
(Step 9.207, cam2 EB right). A movement over with a matching deficit next door = cars filed under the wrong exit.
Usage: research_entry_bins.py STEM CAM WINDOW. Dev-validation only."""
import sys, sqlite3
from collections import defaultdict
from datetime import time as dtime
sys.path[:0] = [".", "scripts"]
from backend.services.rule595 import score_cells
from v2_score_dev import CORRIDOR, SITES, events_from_db, leg_dir_for, load_miovision, per_min_from_events
from research_failing_cells import BASE

stem, cam, w = sys.argv[1], int(sys.argv[2]), sys.argv[3]
site = SITES[CORRIDOR]
lo, hi = site["windows"][w]
mins = [dtime(h, m) for h in range(lo, hi) for m in range(60)]
mio = load_miovision(cam, site); ld = leg_dir_for(CORRIDOR, cam, site); mm = [m for m in mins if m in mio]
db = str(BASE / f"{stem}_cam{cam}_{w}.db")
rows = score_cells(per_min_from_events(events_from_db(db, cam, site), ld), mio, mm)
by = defaultdict(dict)
for r in rows:
    by[r["cell"]][r["bin"]] = r
bins = sorted({r["bin"] for r in rows})
print(f"cam{cam} {w} {stem}  leg_dir {ld}")
print(" " * 12 + " ".join(f"{b:>9}" for b in bins) + "     window")
appr = defaultdict(lambda: defaultdict(lambda: [0, 0]))
for cell in sorted(by):
    line = []
    for b in bins:
        r = by[cell].get(b)
        if r: appr[cell.split()[0]][b][0] += r["ours"]; appr[cell.split()[0]][b][1] += r["ref"]
        line.append(f"{(r['ours']-r['ref']):+4d}{'!' if r and not r['ok'] else ' '}/{r['ref']:<3d}" if r else " " * 9)
    o = sum(r["ours"] for r in by[cell].values()); rf = sum(r["ref"] for r in by[cell].values())
    print(f"{cell:11} " + " ".join(line) + f"   {o-rf:+5d}/{rf}")
print("approach totals (ours-ref/ref):")
for a in sorted(appr):
    o = sum(v[0] for v in appr[a].values()); rf = sum(v[1] for v in appr[a].values())
    print(f"{a:11} " + " ".join(f"{appr[a][b][0]-appr[a][b][1]:+4d} /{appr[a][b][1]:<3d}" for b in bins) + f"   {o-rf:+5d}/{rf} ({100*(o-rf)/max(rf,1):+.1f}%)")
c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
print("counted origin->dest pairs (movement):")
for r in c.execute("SELECT origin_leg_id, destination_leg_id, movement, count(*) FROM vehicle_events WHERE camera_id=? "
                   "AND COALESCE(rejected,0)=0 GROUP BY 1,2,3 ORDER BY 1,2", (cam,)):
    print("  ", r)
