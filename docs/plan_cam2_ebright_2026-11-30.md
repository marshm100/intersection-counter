# cam2 EB right over-count (2026-11-30) - toward 5/95 on every window

## Requirement
- Operator 2026-11-30: "the point of this is to fix the problems in the app to pass the 5/95 rule"; "Yes, cam2 EB right".
- 5/95 shortfall on the shipped default (rf1, 92.10), cells needed to reach 95: cam2 1600 +19, cam2 0700 +9, cam2 1100 +6,
  cam3 0600 +5, cam4 0700 +4, cam1 1600 +1, cam5 0700 +1. cam2 EB right is over in every listed failing bin (mean +17/bin).

## Facts so far
- EB right = origin leg 28 (west, gate (614,167)-(351,109)) -> destination leg 29 (south, gate (334,108)-(51,147)).
- Totals ref / ours: 0700 167 / 258 (+91, +54%), 1100 351 / 398 (+47), 1600 699 / 800 (+101). EB thru/left near the
  reference: the excess is EXTRA counts, not taken from another movement.
- Decision source of counted 28->29 (0700/1100/1600): None (gate_full both seen) 125/211/525, branch1 73/120/108,
  motion_lane 24/20/80, others small. Most are NOT the mouth-from-motion guesses.
- Journey labels (cam2 1600 3-min clip): no 28->29 error - the clip is too short for ~2 extras per 3 min.
- Pictures: screenshots/cam2_ebright_study_0700.png (all paths), cam2_ebright_tiles_study_0700.png (36 events): long
  near-straight paths along the FAR edge, right (28) to left (29). Gates 28 and 29 both lie along that edge, nearly
  parallel to the paths.

## Suspects (to test on tracks, not by redrawing lines - gate lines are drawn fine)
1. GRAZE: a far-curb car crosses two lines lying along its own path and is given 28->29 without turning.
2. QUEUE HOP: several paths wiggle through a line of stopped cars at the far edge - a track hopping car to car draws a
   fake 28->29 path (id theft along a queue).
Test: per counted 28->29 track, (a) the angle between motion and each crossed line at the crossing, (b) speed/box-size
continuity and whether its boxes sit on stationary detections (queue) - compare the distribution per 15-min bin with
the excess (0700 +54%: about a third should be fake).

## Tested 2026-11-30 (Step 9.177) - three track signals, NONE separates the extras
Measured on rf1 cam2 tracks (box = polygon of the four gate segments in perimeter order):
- GRAZE: every far-edge line is crossed at ~10-12 deg by every far movement (EB thru crosses 28 at 12.5 too). Ruled out.
- QUEUE HOP / reversal (a one-frame jump > 1.5 box widths, or heading turned > 90 deg): 86/257 EB-right tracks at 0700
  (excess 91) - but NB left has 138 flagged and is UNDER (390 vs 411), NB thru 348 flagged and on target. Noise of far
  tracks, not a fake marker. Ruled out as a rule.
- NEVER INSIDE THE BOX (deepest point <= 0 px): EB right 62 / 132 / 67 (0700 / 1100 / 1600) vs excess 91 / 47 / 101.
  Does not track the excess; real right turns cut the thin far corner too. Ruled out.
- Zoomed strips (screenshots/cam2_ebright_strips_study_0700_3*.png): tracks are long (230-1400 frames), move right to
  left along the far edge and end in a queue of cars by traffic cones at the south-leg (29) mouth. Boxes are ~30 px:
  real turn vs fake cannot be judged by eye at this size.

## Next
Ground truth is needed and the instruments exist: an event-audit batch of ~40 counted cam2 0700 28->29 events
(scripts/audit_sample.py samples strata, not a movement - add a movement filter), judged by the operator on
/static/audit.html (correct / wrong movement / not in the intersection / double). The verdict mix says which mechanism
makes the +54% and therefore which fix. Only then build.

## Audit batch ebr1 (Step 9.178) - waiting on the operator
- 40 counted cam2 study_0700 28->29 events from rf1 (the shipped default), drawn UNIFORMLY from the 259-event pool
  (full 119 / exit_only 121 / entry_only 15 / no_crossing 4); in the batch: full 19, exit_only 19, entry_only 2.
  Built by AUDIT_OD=28-29 AUDIT_WINDOWS=2:study_0700 AUDIT_N=40 scripts/audit_sample.py ebr1 rf1.
- Judge at http://127.0.0.1:5000/static/audit.html?batch=ebr1 (serve.bat). Expect about a third not-correct
  (ref 167 vs ours 258). Read out: scripts/audit_report.py ebr1 - verdict mix by gate tag says which mechanism.
