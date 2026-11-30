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

## ebr1 ANSWERED 2026-11-30 (Step 9.179) - the extra EB-right counts are tracker THEFT
- 40/40 judged by the operator: **32 correct, 8 "the box jumps between cars (one id rides two vehicles)"**, 0 wrong
  movement, 0 not-in-intersection, 0 double. By gate tag: full 15/19 correct (4 theft), exit_only 16/19 (3), entry_only
  1/2 (1). Theft is in every decision path - it is upstream of counting, in the tracker.
- 20% of 258 = ~52 fake EB-right counts at 0700 (binomial 95% range ~23-90) against an excess of 91: theft is the
  mechanism, possibly with part of the excess still unexplained.
- What the 8 thefts look like on the track (scripts in the session scratchpad; per-track max one-frame jump, heading
  turn, width log-ratio, x reversals): NO clean single signal. They are SMOOTH slides - jumps 0.4-0.8 box widths on 5 of
  8 - and LONG (5 of 8 at 720-833 frames, correct median ~300), with frame-to-frame width changes >= 0.56 log on all 8
  (but correct tracks reach 1.04). The box slides car to car along the queue at the far-left (south-leg mouth, cones).
- Theft tracks (cam2 study_0700, rf1 linked dump): 3661 7084 3024 6944 4900 5281 9966 796. Correct: the other 32 ebr1.

## NEXT (a tracker arm, not a count patch - memory "fix tracking inside the box")
- History to read first: arm av1 (TRACKER_APPEARANCE_VETO, same-car check by verifier embedding) failed on cam2
  (16:00 net -378, docs/plan_basis_2026-09-11.md ~line 3689); arm pf1 recovery patience in frames (cam2 25 fps);
  THEFT_SPLIT (linker) cuts a different pattern (follow away, slow at a small box, come back).
- Instrument: scripts/research_tracker_break.py (one track per vehicle vs detection chains; "THEFT" counts) on cam2
  0700 - check it sees these 8; if not, the chains miss the slow queue slide and that is the first thing to fix.
- Bar: chains THEFT on every cam2 window falls, then fleet vs 92.10 on the letter + 5/95 per window.

## The theft is the TRACKER's, and the chain census cannot see it (Step 9.182, 2026-11-30)
- Linker families (lka2190b_study_0700.tracks/families.json): 6 of the 8 audited thefts are ONE tracker piece (3024 has
  3 pieces, 796 has 2); correct tracks are linked more often (14/32). The id slide happens inside the tracker.
- research_thefts.py on cam2 study_0700 (runs/v2_week1/research_thefts_rf1_cam2_0700.log): 1044 switches, THEFT 208
  (73 at x < 128) - but **7 of the 8 audited thefts have no switch at all**, 9966 is filed A ENDS.
- Why: the yardstick chains (vehicles_all_97a7849a_2_study_0700.json; >= 15 hits, >= 120 px) do not exist for most of
  these tracks' lives - 3661 unmatched 635/721 frames, 7084 708/818, 5281 563/563; 4900 rides chain 2506 (689 hits),
  which may slide with it. Slow/queued far-field cars never make a chain, so a queue theft is invisible to the census.
- NEXT: fix the instrument for the queue first - a stationary-car yardstick (a detection cluster that stays put for
  >= N s is one vehicle; a track that leaves one cluster for another while the first is still detected = THEFT),
  validated on the 8 audited thefts + 32 correct (it must flag the 8 and few of the 32). Only then design the tracker
  change (history: av1 appearance veto failed on cam2; pf1 frame patience) and judge it on that census, then the fleet.
