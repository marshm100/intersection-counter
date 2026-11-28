# ARM tw1 — the twin dedup without its pixel distance (2026-11-28)

Built (flag + unit tests), NOT scored. Operator GO 2026-11-28; first run KILLED by Claude Code for low system memory before any window finished (runs/v2_week1/twone_fleet_KILLED_lowmem.log); NOT scored; re-run one fleet at a time. Runs AFTER arm sg1 (never two
fleets at once). Acts on docs/diag_cam2_eb_right_2026-11-28.md Addendum 16. Form: docs/ARM_TEMPLATE.md.

## Bad news and what is unproven (read first)
- **It drops real cars too.** Simulated on cam2's three windows (scripts/diag_cam2_eb_right/sim_twin.py), 62 new
  rejections, all judged on frame sheets (screenshots/cam2_wbr_rigs/tw*.png): 51 one vehicle carrying two boxes, 6 two
  real cars (9131+9135, 7394+7402 at 0700; 2055+2082, 2162+2176, 13449+13608 at 1600; 6710+6707 at 1100), 2 unsure, 3 not
  viewed. The 6 two-car pairs all sit at median IoU 0.21-0.27, inside the band where real doubles also sit (2408 0.21,
  1837 0.25, 3294 0.24, 4414 0.21): no IoU cut separates them, and none is proposed.
- **Cam2 only.** Cams 1, 3, 4, 5 were not simulated or looked at. Cam3/cam4 carry heavy trucks too; the effect there is
  unknown until the fleet.
- **One labelled event moves** (1600 m50: 6798, the known double of 6780 -> rejected, 6780 stays correct). The labels hold
  almost no near-field trucks; the label run will be close to blind on this arm.
- It does not reach the WB-right excess's bulk: 11 / 4 / 8 of +26 / +20 / +32.

## 1. Requirement — question it
- **Failure:** one vehicle counted twice because the detector gives it two boxes the tracker keeps as two tracks: a
  near-field pickup/SUV whole + cab/half, a semi's cab + trailer, a pickup + its towed trailer. Seen on video, Addendum 16.
- **Owner:** shipped rule COEXISTING_TWIN_DEDUP (counted-path C2, 2026-08-27; KEEP trial 2026-11-21, fleet -1.71 off).
  Its distance test STITCH_STAT_DIST (35 px) was set for the stitch statistics (track_chains), not for twins.
- **Physics:** two boxes on one vehicle overlap (IoU >= 0.2 for most of the shorter life); the centre distance between
  them grows with the vehicle's image size. A pixel constant is a size assumption; for a w250-350 near truck it fails
  every time (measured 44-121 px).
- **Raw video + calibration alone?** Yes: the dump boxes only.

## 2. Delete
- The pixel distance test in turn_merge.twin_track_dedup (one constant use). If shipped, the flag goes and the test line
  with it; STITCH_STAT_DIST stays for track_chains.

## 3. Simplify
- Fewer constants: the twin test becomes span >= TWIN_OVERLAP_FRAC and median IoU >= TWIN_IOU_MIN, both scale-free.

## 4. Accelerate
- Pass 2 only over the existing study_* dumps (~1 h fleet, 4 workers). The CPU simulator (sim_twin.py) answers the per-cell
  volume in seconds per window and was used instead of a fleet to decide whether the arm is worth running.

## 5. Automate
- Nothing.

## Gate (declared before scoring)
- ARMS: control = sfdel (91.88, 11 windows, runs/v2_week1/sfdel_fleet.log) - or sgone if sg1 ships first (then the
  control is the shipped default and the number is restated here before the run).
  `TWIN_DEDUP_SCALE_FREE=1 FLEET_STEM=twone FLEET_WORKERS=4 .venv/Scripts/python.exe -X utf8 scripts/fleet_flags.py`
  then `eval_journeys.py sfdel twone` car by car.
- PASS: fleet rises; no camera mean falls > 1.0; no window falls > 3.0; labels none worse.
- Also report: cam2 WB-right / NB-thru / SB-thru per window vs Miovision; twin_rejected counts per window (stats) arm vs
  control; for cams 1, 3, 4, 5 a frame sheet of 10 new rejections each before any ship.
- Verify fresh DBs (print mtimes), LESSONS 2026-10-15.

## Review date
2027-02-28.
