# ARM tw2 — the twin dedup's distance test made scale-free by containment (2026-11-28)

RESULT 2026-11-28: **FAIL - not shipped, TWIN_DEDUP_CONTAIN stays off.** Fleet (runs/v2_week1/twtwo_fleet.log, 3 workers,
0 FAILED): 91.88 -> 91.16 (-0.72); camera means cam1 94.70 -> 93.30 and cam4 92.70 -> 91.30 (both over the 1.0 bar), cam2
-0.97, cam3 -0.30, cam5 +0.30; windows cam4 0700 -2.3, cam2 1600 -1.9, cam4 1600 -1.9, cam1 -1.4, cam5 0700 +1.9. Labels
identical (0/0 on 419). WHY: vs sfdel it newly rejects 95 but GIVES BACK 484 of today's rejections (cam3 205, cam5 112,
cam2 99): most twins the shipped 35 px test catches sit under 0.65 containment, and the fleet says catching them is right.
Containment is a second way IN, not a replacement. NEXT (arm tw3, unbuilt): reject when (centre distance <= 35 px OR
containment >= 0.65) - keeps every shipped catch, adds only the far-centre near-field twins (~95 events; frame-sheet them).
Built (flag TWIN_DEDUP_CONTAIN + 2 unit tests). Operator GO 2026-11-28 ("Yes, build tw2").
Follows arm tw1 (docs/plan_twin_scale_free_2026-11-28.md, letter PASS but a real car in ~1 of 3 new rejections).
Form: docs/ARM_TEMPLATE.md.

## Bad news and what is unproven (read first)
- **The constant is fitted.** TWIN_CONTAIN_MIN = 0.65 was read off the 32 judged tw1 pairs of cams 1/3/4/5
  (scripts/diag_cam2_eb_right/twfeat.py, runs/v2_week1/twfeat_1345.txt). There it keeps 16 of 20 one-vehicle twins
  (gives back 13012, 24560, 3207, 452 - a trailer beside its tow, a half-box) and still drops 3 of 12 real cars
  (38335 0.99, 48864 0.95: a car tucked fully behind a truck's box; 1503 0.72).
- **Held-out check is small.** On cam2 (judged in Addendum 16, not used to pick the cut; runs/v2_week1/twfeat_2.txt)
  4 of the 6 known real-car pairs fall under 0.65 (9135 0.46, 2082 0.50, 13608 0.58, 2176 0.54); 6707 (0.76) and 7402
  (0.82 against 7403) are still dropped. About 5 of ~51 cam2 doubles fall under the cut; two sit at 0.64 (9998, 1391).
- **It also gives back current rejections.** Pairs the shipped 35 px test rejects today with containment < 0.65 come
  back as two counts. Not measured before the fleet.
- Towed trailers that ride BESIDE the tow (not inside its box) are not twins under this test; the trailer double counts
  stay (Addendum 16's 12:47 minute).

## 1. Requirement — question it
- Same failure and owner as tw1: one vehicle with two boxes counted twice (COEXISTING_TWIN_DEDUP, shipped 2026-08-27,
  KEEP trial 2026-11-21). tw1 showed the pixel test's job is real - it was protecting queued cars - but done in pixels.
- Physics: a second box ON one vehicle lies inside that vehicle's box; a second car overlapping in perspective is a
  separate body and sticks out. Box containment is scale-free. Raw video + calibration alone: yes, dump boxes only.

## 2. Delete
- tw1's flag TWIN_DEDUP_SCALE_FREE (deleted in this arm). If tw2 ships: the pixel test and its import go, the flag goes.

## 3. Simplify
- One constant swapped for one: STITCH_STAT_DIST (35 px) use -> TWIN_CONTAIN_MIN (fraction). No new stage.

## 4. Accelerate
- twfeat.py measures any candidate twin test on the judged pairs in seconds per camera; it replaced a fleet per guess.

## 5. Automate
- Nothing.

## Gate (declared before scoring)
- control = sfdel (91.88, runs/v2_week1/sfdel_fleet.log).
  `TWIN_DEDUP_CONTAIN=1 FLEET_STEM=twtwo FLEET_WORKERS=3 .venv/Scripts/python.exe -X utf8 scripts/fleet_flags.py`
  then `eval_journeys.py sfdel twtwo`; grep the log for FAILED first; check per-stem DB mtimes.
- PASS: fleet rises; no camera mean falls > 1.0; no window falls > 3.0; labels none worse.
- AND (LESSONS 2026-11-28, labels are blind here): twsheet.py-style frame sheets of the arm's changed events
  (new rejections and given-back events) on cams 1/3/4/5, 10 each - two-real-car drops must be clearly fewer than tw1's
  12 of 38 before any ship.

## Review date
2027-02-28.
