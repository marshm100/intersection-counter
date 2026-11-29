# ARM tw1 — the twin dedup without its pixel distance (2026-11-28)

SUPERSEDED by arm tw2 (docs/plan_twin_contain_2026-11-28.md; its flag TWIN_DEDUP_SCALE_FREE deleted).
RESULT 2026-11-28: **letter PASS, but the frame sheets say do not ship as built; TWIN_DEDUP_SCALE_FREE stays off pending
an operator ruling.** Fleet (runs/v2_week1/twone_fleet.log, 3 workers, 0 FAILED, fresh per-stem DBs): 91.88 -> 92.17
(+0.29); cam2 84.37 -> 84.70, cam4 92.70 -> 93.43, cams 1/3/5 identical; windows cam4 0700 +2.2, cam2 0700 +1.0, the rest
+0.0 - none worse. Labels (eval_journeys sfdel twone): identical car for car, 365/419, 0/0 - blind, as predicted.
New rejections per window (arm vs sfdel, nothing un-rejected): cam1 8; cam2 38 / 7 / 18 (= the sim's 62); cam3 10;
cam4 3 / 1 / 10; cam5 7 / 6 / 9; total 117, of which 42 class "car".
FRAME SHEETS (scripts/diag_cam2_eb_right/twsheet.py, screenshots/tw1_sheets/cam{1,3,4,5}.png, 10 per camera, seed 0;
cam1 has only 8): one vehicle 20 (trucks + trailers, semis, cab+box, one SUV in two boxes), TWO REAL VEHICLES 12
(cam1 6264; cam3 38335, 47137, 48864; cam4 1503, 1873, 2058; cam5 1004, 1089, 1395, 2082, 5980), unsure 6. About a
third of the new rejections off cam2 are real cars, mostly far-field queue pairs (box w 70-105, IoU 0.20-0.27) that
the 35 px test was protecting. The +2.2 on cam4 0700 comes from 3 rejections, 2 of them seen (220 a flatbed, 5563 a
trailer rig) and both right.
Reading: a scale-free test is the right idea - the near-field rigs are real twins - but dropping the distance outright
over-reaches. Unproven candidate (NOT built): the distance as a fraction of box width (twins seen 0.22-0.36; wrong pairs
mostly 0.36-0.55, but 38335 0.24 and 48864 0.28 overlap), a scale-free form of the deleted constant.
Earlier: first run KILLED by Claude Code for low system memory before any window finished (runs/v2_week1/twone_fleet_KILLED_lowmem.log). Runs AFTER arm sg1 (never two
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
