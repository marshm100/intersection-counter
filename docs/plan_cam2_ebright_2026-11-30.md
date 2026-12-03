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

## The stationary-car yardstick (Step 9.183, 2026-12-01)
scripts/research_queue_thefts.py. Truth = the cars that do NOT move: an ANCHOR is a run of detections that all overlap
one fixed reference box (IoU >= 0.5, gaps <= 8 f, >= 50 hits = 2 s) - one stopped vehicle. LEAVE = a track sat on
anchor A (>= 5 f) and left it while A went on being detected (>= 10 hits in the next 2 s) and the track lived on >= 2 s;
JOIN = a track (>= 2 s old) arrived on an anchor that had >= 10 hits in the 2 s before. A real queued car makes its own
anchor (it ends when the car drives off, starts when it stops), so it is neither. Anchors depend only on the detections
and are cached (runs/v2_week1/qanchors_*.npz): an arm re-scores in ~1 min of labelling.
- Validation on the operator's ebr1 verdicts (--audit ebr1): flags **7/8 thefts, 1/32 correct** (LEAVE 4, JOIN 3;
  missed 6944, a 72-box exit_only piece with no anchor run). Constants +-20-50% (REF_IOU 0.4/0.6, MIN_STAT 25/100,
  GAP 3, MIN_RUN 12/25): 5-8/8 at 0-3/32 - not knife-edge.
- Baseline, the shipped tracker's raw dumps (study_*): queue-theft TRACKS 722 / 721 / 1444 of 9943 / 8406 / 13767
  (0700 / 1100 / 1600); LEAVE 1179 / 1141 / 2638, JOIN 1255 / 1166 / 2760. Most at x < 256 (the far-left queue at the
  south-leg mouth) and x 384-640. Logs runs/v2_week1/research_qthefts_base_cam2_*.log. This is the bar for a tracker arm.

## What makes the queue thefts (Step 9.183, cam2 0700; in-process replay with the match log)
- LEAVE (the id walks off a stopped car): when the stage can be named, the move is most often made while the stopped
  car's own box is MISSING that frame (s25 recovery 287, s1/s2 114 of ~660), a jump of median 0.35 car widths after a
  median 1-frame gap; ~160 more with car A held by another id. 496 LEAVEs show no off-anchor match within 2 s (coast).
- A "STANDING HOLD" (a track whose own boxes stood still may not take a box > J widths away) was REJECTED OFFLINE
  before building: at SPAN 0.15 / J 0.25 it refuses 1339 matches of which only 137 move away into a census theft and
  537 move away otherwise (likely real cars pulling off - breaks); reach ~140 of ~2400 events. The reverse-jump
  guard's failure again (a slow car's own box moves too).
- JOIN (the id arrives on a car already standing): 681 of 1255 land on a standing car that NO track held in the 2 s
  before (owner left it 275, owner came back later 156, owner ended 85, alive elsewhere 58). Those cars are WEAK
  boxes: per-box confidence median 0.25 vs 0.66 for owned ones - under the 0.35 birth threshold, so a stopped weak
  car never gets an id, and weak-birth promotion is OFF and needs 0.5 widths of movement anyway.
- Second path seen in the unit test: the library's duplicate removal (tracked vs lost at IoU > 0.85 keeps the OLDER)
  deletes a live track when a coasting lost id's prediction slides over it. Not changed in sb1; noted.

## ARM sb1 DECLARED 2026-12-01 (BEFORE re-tracking): STANDING BIRTH
Knob TRACKER_STANDING_BIRTH (default OFF), TRACKER_STANDING_BIRTH_S = 2.0: a weak tentative whose last 2 s of boxes
(>= 2 s worth of frames, within 4 s) all overlap their median box at IoU >= 0.5 - the census's own anchor rule, no new
number - is born as a track, under the promotion's existing coverage guard (cover < 0.6). Recorded in recovery_geom
and the dump meta (standing_births) only when on. Tests: off = the theft (A's id rides the weak standing car); on =
the standing car keeps its own id and A's does not take it; a moving weak box is never born by this rule.
BARS: (1) queue-theft tracks fall on every cam2 window; (2) chains (research_thefts / timeline_all) on every cam2
window: wrong switches do not rise, one-track does not fall, breaks rise less than switches fall; (3) fleet vs 92.10 on
the G-DEF-1 letter + 5/95 per window (cam2 EB right must fall toward 167 / 351 / 699). Ship only on the operator's go.
PREDICTION: most new tracks sit still and cross no gate, so counting drops them (NOCROSS_DROP_SMALL); the risk is
parked cars / static false positives becoming tracks that a passing car's id is pushed off, and twins on part boxes.

### ARM sb1 VERDICT 2026-12-01 (queue census): FAIL on bar (1) - queue thefts RISE on every cam2 window
Re-tracks sb1_study_* (TRACKER_STANDING_BIRTH=1; logs runs/v2_week1/sb1_retrack_2_*, research_qthefts_sb1_cam2_*;
baseline research_qthefts_base_cam2_*).
  cam2 window   standing births   tracks          queue-theft tracks   LEAVE           JOIN
  07:00         568               9943 -> 10362   722 -> 751 (+29)     1179 -> 1182    1255 -> 1281
  11:00         909               8406 -> 9104    721 -> 771 (+50)     1141 -> 1169    1166 -> 1218
  16:00         1005              13767 -> 14458  1444 -> 1511 (+67)   2638 -> 2685    2760 -> 2802
WHY: the births did not reach the cars the thefts land on - JOINs onto a standing car no track held: 681 -> 660 at
07:00. The rule's ~500-1000 new ids are elsewhere and add thefts of their own. Unproven guess at the gap: the weak
tentative dies on a > 0.2 s gap (TRACKER_WEAK_BIRTH_GAP_S), so a flickering queued car never holds 2 s of history;
the census's anchor tolerates 8-frame gaps. Not taken to chains / fleet (bar 1 first). TRACKER_STANDING_BIRTH stays
built and OFF. Chain baseline re-confirmed today on study_*: one-track 3602 / breaks 5431 / wrong switches 732 at
07:00 (= 2026-10-09), logs wb_base183_cam2_*, thefts_base183_cam2_*.
NEXT (open): measure, per untracked JOIN anchor, why no tentative reached 2 s (gap kill / coverage guard / stacked /
taken by a passing track at s2) before any sb2; the duplicate-removal path (a coasting lost id deleting a live
younger track) is the other mechanism to count.

## Why the standing cars got no id - and a census correction (Step 9.184, 2026-12-01)
Measured on cam2 study_0700 (shipped tracker, cached in-process replay): for each frame of the 2 s before every
"unowned" JOIN, what the tracker did with the standing car's box.
- CENSUS ARTEFACT FOUND: 16,816 of those 34,050 frames were taken by THE JOINING TRACK ITSELF, its output box on the
  car at IoU 0.84 - the track was already on its own stopped car and its run was split (two overlapping anchors, or a
  run under 5 frames). FIX (scripts/research_queue_thefts.py): a JOIN needs the track OFF the car (no box at IoU >= 0.5
  with the anchor's reference) for the 2 s before; a LEAVE needs it off the car for the 2 s after. ebr1 unchanged:
  7/8 thefts, 1/32 correct.
- Corrected baseline (shipped tracker, study_*): queue-theft tracks **480 / 495 / 1059** (was 722 / 721 / 1444);
  0700 LEAVE 1179 -> 302, JOIN 1255 -> 374. sb1 on the corrected census: 501 / 518 / 1084 (+21 / +23 / +25): still
  FAIL. Logs runs/v2_week1/research_qthefts2_{base,sb1}_cam2_*.log. Every census number above this section is the
  uncorrected one.
- The real JOINs (0700, 374) mostly take a car that HAS an owner, a median 1 frame (quartiles 1-5) after the owner's
  last box on it: owner comes back to the car later 123, owner was itself leaving (LEAVE) 80, owner's track ends 50,
  owner alive elsewhere 43; no owner 78 (21%).
- Those 78 unowned cars: their boxes are in the weak pool and eligible 52% of frames, covered >= 0.6 by a held box
  20%, undetected 19%, stacked 6%. Longest eligible run (gaps <= 0.2 s) median 24 frames: only 8 reach sb1's 2 s,
  39 reach 1 s. sb1 could not have worked, and a looser standing birth reaches at most ~10% of the JOINs.
- READING: the queue theft is a ONE-FRAME HAND-OFF between two ids on adjacent cars - the owner loses its car's box for
  a frame and the neighbour's id takes it - not a missing id. That is rd1's "A undetected" cause (45%) seen on the
  queue. Next to measure: in the hand-off frame, was the car's box detected, which stage gave it to the thief, the
  owner's state and lost age, and whether the library's tracked-vs-lost duplicate removal ended the owner (the 50).

## The one-frame hand-off, measured (Step 9.185, cam2 0700, owned JOINs of the corrected census; 287 reproduced)
scripts/research_queue_handoff.py (needs the in-process replay pickle of research_thefts.stage_run).
- The car IS detected at the hand-off in 257/287 (and the frame before too in 181): not a detection dropout.
- The owner had the car the frame before in 231/287 (lost age median 1, quartiles 1-1).
- The thief takes it at s25 position recovery 178 (95 thief lost, 83 thief a tracked leftover), s1 73, s2 36.
- Of the 231: the taken box is WEAK (< 0.25, a stage-2 box) 138, 0.25-0.35 41, >= 0.35 52; it overlaps the OWNER's
  last real box at IoU >= 0.5 in 153; IoU x conf with that box < 0.2 (stage 1 would refuse) in 183.
- Owner afterwards: matched again ON the car within 5 f 132, elsewhere 106 (a swap), never matched again 43
  (duplicate-removal suspect - removals are not logged by the replay).
- READING (unproven): the owner fails stage 1 (weak box, fused score) and stage 2 (plain IoU 0.5 against its
  PREDICTED box - a stopped car's prediction drifting with leftover velocity), then stage 2.5's nearest-first greedy
  gives the box to the thief. NEXT: log, at each hand-off, the owner's predicted-box IoU with the taken box and both
  tracks' s25 costs (decision_log has the runner-up / rival); a fix to test is matching stage 2 / s25 by the track's
  LAST OBSERVED box for a standing track, judged on this census (480 / 495 / 1059), then chains, then the fleet.

## The hand-off is a SECOND BOX on the owner's car, not a drifted prediction (Step 9.186, 2026-12-01, cam2 0700)
scripts/research_queue_handoff.py --build (replay pickle runs/v2_week1/qhandoff/stage_study_0700.pkl: match + decision
+ miss logs; research_thefts.stage_run now takes extra["miss"]). Logs runs/v2_week1/qhandoff/handoff186{,b,c}_0700.log.
Of the 229 hand-offs where the owner held the car the frame before:
- The 9.185 DRIFT READING IS WRONG. The owner is not left without a box: it MATCHES ANOTHER BOX in the hand-off frame
  in 207 (s1 110, s2 81, s25 16); only 22 go unmatched. Its prediction sits on its own last box (IoU median 0.88;
  < 0.5 in 11). Matching on the last observed box would change almost nothing - and stage 2.5 already takes the min
  over predicted and observed boxes.
- The other box the owner takes is a SECOND BOX ON ITS OWN CAR in 143 (both boxes on the car's anchor at IoU >= 0.5;
  the owner's has IoU 0.83 with its prediction, the taken one 0.51), the thief's box (a straight swap) in 19, a third
  box in 45. So the theft is mostly: the stopped car is detected twice (a full box and a part box), the owner keeps
  one and a neighbour's id takes the other - a double box the dedup (> 0.8) and the held-box guard (IoU >= 0.6) both
  let through. The thief's previous box was next to / on the car (IoU >= 0.3 with it) in 79 of 158.
- OFFLINE GUARD, REJECTED BEFORE BUILDING: refuse an s25 box lying >= 0.6 inside a box another track took this frame
  (the weak-birth MAX_COVER, no new constant). It refuses 7930 of 51766 s25 matches (15%; 7056 of them pass the old
  IoU guard) to stop 76 of 222 census hand-offs at s25 - ~1 theft per 100 refusals, the standing hold's failure again
  (in perspective a queued car's real box often lies inside the car in front). Not built, no re-track, no fleet.
- NEXT (open): the lever is the DOUBLE BOX itself, upstream of association - the part box on a stopped car. Measure
  what the 143 second boxes are (class, conf, share of the full box, which edge) and whether a pass-1 rule can merge
  them into the full box without touching two real queued cars (yardstick: the census anchors + research_dup_boxes).

## The second boxes: nested part boxes, and one frame cannot tell them from a hidden car (Step 9.187, 2026-12-02)
scripts/research_queue_doubles.py (cam2 0700; log runs/v2_week1/qhandoff/doubles187b_0700.log). The 143 hand-off pairs
of 9.186 (owner's box, taken box, both on the stopped car). ONE car or TWO by research_dup_boxes' separation test, but
over +-10 s instead of +-10 frames (stopped cars only separate when the queue moves), with a third verdict STILL =
neither box moved in +-10 s (undecided: two cars standing through a red look like one car).
- WHAT THEY ARE: the smaller box lies inside the larger (cover median 1.00), ~0.6 of its area, sharing the bottom and
  one side edge (LB / LTB / TRB / RB) - a part box of the same car. Both boxes are WEAK (conf medians 0.22-0.23), and
  the smaller is the weaker only half the time. Same class 138/143.
- ONE car 89, TWO 26, STILL 28: of the decided, 77% are the same car. The 26 TWO are a second, hidden car - there the
  census JOIN is not a theft (a census false-positive share of ~18-23% on this path; ebr1 audited 1/32 correct
  overall, so not contradicted).
- NO SINGLE-FRAME RULE SEPARATES THEM: hand-off ONE vs TWO pairs - IoU 0.58 vs 0.56, cover 1.00 vs 0.98, area 0.61 vs
  0.59, confidence the same. Over ALL overlapping stopped pairs (3196, every 50th frame; decided only): IoU 0.6-0.8 is
  one car 96% (1010 / 44), 0.45-0.6 78% (539 / 153), 0.3-0.45 28%. A pass-1 merge at IoU >= 0.6 (dedup 0.8 -> 0.6)
  reaches only 40 of the 143 hand-off pairs (34 real doubles) and merges ~4% real car pairs among stopped boxes; at
  0.45 it reaches ~128 but merges ~1 in 5 real pairs in that band. NOT BUILT: the reach is ~7% of the 480 theft
  tracks for a known cost on queued cars, the 2-14% that the 9.12 dedup study left to the tracker.
- READING: the double is only separable OVER TIME (does the inner box keep a fixed place inside the outer one and
  move with it, or does it emerge as its own car). A single-frame merge or guard cannot do it; any fix must use the
  pair's history. Unproven: whether the part box's flicker or its fixed offset in the full box tells them apart early
  enough to matter at the hand-off.

## The pair's PAST does separate them (Step 9.188, 2026-12-02, cam2 0700)
scripts/research_queue_doubles.py now also follows both boxes BACK 1 s / 2 s (what the tracker knows at the hand-off;
no future) and scores each feature by AUC (TWO vs ONE, decided pairs) and by REACH = share of real doubles a merge
rule would take while wrongly merging <= 5% of the two-car pairs. Log runs/v2_week1/qhandoff/doubles188_0700.log.
  feature (1 s back)                          hand-off pairs (89 ONE / 26 TWO)       all stopped pairs (1698 / 577)
  pair IoU now (9.187's single frame)         AUC 0.61, reach 17%                    AUC 0.89, reach 54%
  sep_min: lowest IoU of the pair in the past AUC 0.86, reach 52% (ONE med 1.00,     AUC 0.93, reach 54%
                                              TWO 0.22)
  distinct: share of past frames seen as 2    AUC 0.80, reach 52% (ONE med 0.00,     AUC 0.79, reach 30%
                                              TWO 0.50)
  rel_std: spread of the inner box's place    AUC 0.92, reach 85% - but only on      AUC 0.78, reach 16%
  inside the outer box                        pairs seen apart >= 3 f (20 ONE/17 TWO)
  (2 s back: the same within +-0.05)
- READING: at the hand-off the stolen part box is usually NEW - half the real doubles were never a distinct box
  in the second before (the full box's follower and the part box's are the same box: sep_min 1.00). A hidden second
  car was seen apart from the first before (sep_min 0.22). So the rule the data points at is causal: a box nested in
  a box another track holds, with NO distinct past of its own at that place, is that car's part box.
- REACH: ~half of the 89 real doubles at <= 5% wrong merges of the 26 two-car pairs; with the 28 undecided and the
  19 swaps / 45 third boxes of 9.186 outside it, roughly 45-60 of the 287 owned hand-offs (~10% of the 480 theft
  tracks at 0700). Modest.
- UNPROVEN: the TWO side is 26 pairs (5% = ONE pair, so the threshold is noisy); the ONE / TWO yardstick is the
  nearest-centre follow test, not labels; and the cost side is not measured - the 9.186 cover guard refused 7930 s25
  matches for 76 hand-offs, and whether "no distinct past" cuts that cost to something acceptable is the open number.
- NEXT (open): the offline guard again with the past condition - at s25, refuse a box nested (cover >= 0.6) in a box
  another track took this frame AND with no distinct box at that place in the past 1 s; count refusals vs census
  hand-offs on the 0700 replay before building anything.

## The part-box guard, priced offline: REJECTED (Step 9.189, 2026-12-02, cam2 0700 replay, no re-track)
scripts/research_queue_guard.py; log runs/v2_week1/qhandoff/guard189_0700.log. Rule: at s25, refuse a box lying
>= 0.6 inside a box another track took this frame at s1/s2 AND with no distinct past of its own in the last 1 s (9.188).
  s25 matches 51766; census hand-offs at s25 222
  9.186 cover guard (nested only)            refuses 7930, of them census hand-offs 76
  + no distinct past (this guard)            refuses 3604, of them census hand-offs 36
  what the 3604 are: the track ON its own previous box (a continuation the guard breaks) 1988; came from elsewhere
  onto the held car 1357; previously on the held car's box 259. Lost tracks 3290, tracked 314.
- The past condition halved the refusals AND the catch: ~1 hand-off per 100 refusals, unchanged, and over half the
  refusals break a track's own continuation. The 9.188 separation holds on the PAIRS, but at s25 the trigger
  (a nested box on a held car) is dominated by lost tracks recovering their own partly hidden car.
- Of the 222 s25 hand-offs only 76 are nested >= 0.6 in a s1/s2 box at all: most of the queue thefts are not reachable
  by any "box inside a held box" refusal.
- NOT BUILT. Three s25 refusal guards on this queue now all price at ~1% (standing hold 137 / 1339, cover 76 / 7930,
  part box 36 / 3604): the queue theft is not a refusal problem at s25. Remaining open levers, unmeasured: the
  detector's part boxes themselves (pass 1), and the owner's choice of box at s1/s2 when its car has two.

## The owner's box choice: NO LEVER (Step 9.190, 2026-12-02, cam2 0700 replay)
research_queue_handoff.py (9.190 lines; log runs/v2_week1/qhandoff/choice190_0700.log), the 143 two-box hand-offs.
- The owner keeps the box nearer its own last box (133 / 143) - the SMALLER part box in 91, the larger in 52. It is
  following the box it had; a different pick would only swap which box is left over.
- The thief had NOTHING ELSE to take: no decision record in 85 (s25 76, s1 9 - nothing competed: no runner-up box and
  no rival track) plus 20 at s2 (not logged); "the taken box was its only option" 20 more. Its own previous place was
  the runner-up in 4. Thief costs, where both exist (18): chosen 0.41, runner-up 0.44.
- Where the thief was: elsewhere 1 f before 45, 2-5 f before 22, > 5 f before 34 (coasting ids); already ON the taken
  box (IoU >= 0.5) 42 - a second id on the same car before the hand-off.
- READING: the hand-off is an id WITHOUT A CAR of its own (lost / coasting, or a twin already on the car) finding the
  stopped car's leftover box as its only box in reach. No assignment change can fix that - neither the owner's pick
  nor the thief's (it had no alternative). Refusing the leftover is the priced-and-rejected guard (9.186 / 9.189).
- What is left, all unmeasured: (a) the part boxes themselves (pass-1 detection), (b) why a carless id is alive near
  the queue at all - lost patience / the 42 twins already on the car (twin retirement exists: TRACKER_TWIN_RETIRE,
  arm dt1 2026-10-11, default OFF - read its verdict in plan_basis before touching it).

## Why a carless id is next to the queue: the ids SLIDE ALONG THE QUEUE (Step 9.191, 2026-12-02, cam2 0700 replay)
research_queue_handoff.py (9.191 lines; log runs/v2_week1/qhandoff/life191_0700.log), the 143 two-box hand-offs.
- Thief at the hand-off: LOST 69 (s25 55, s1 14), tracked 74. Age median 5.6 s (quartiles 3.8-13.9); born elsewhere
  134, born on this car 9. A young id that arrived with its own car, not a stale ghost.
- From elsewhere (101): its own last box was 0.55 widths away (median; 0.42-0.71) - the NEXT car in the queue - and
  that car was, at the hand-off: still detected and HELD BY ANOTHER ID 67 (the thief had itself been robbed),
  still detected and held by no id 12, no longer detected 22.
- "Already on the taken box" (42): both ids matched on this car together in the last 10 s in 0 frames for 27 - they
  alternate on one car (a flip-flop), not a standing twin; simultaneous twins 15 (1-5 f 7, 6-25 f 2, > 25 f 6).
- READING: the queue theft is mostly a CASCADE - id B takes car a's box from A, A (now carless, a car-width away)
  takes car b's leftover box, and so on: each id slides one car along the queue. Two-thirds of the thieves from
  elsewhere were themselves robbed first. A chain has one first link; stopping it would stop the links after it.
  dt2 (retire the younger twin + no nested births; built, OFF: fleet +0.92 but cam2 labels 13 worse / 2 better,
  queued cars nested in the leader's box retired or never born) targets the 15 standing twins, not the cascade.
- NEXT (open): follow each cascade back to its FIRST link (the robbery that robbed no robbed id) and measure what
  starts it - a newly arrived car's id over-shooting into the queue, a birth inside the queue, or a car pulling out.

## Tracing the cascades: there are almost none - it is mostly two-car SWAPS and one-car alternation (Step 9.192)
scripts/research_queue_cascade.py (cam2 0700 replay; logs runs/v2_week1/qhandoff/cascade192{,b}_0700.log). All 287
reproduced owned JOINs as robberies (thief id, victim id, frame); a robbery is a LINK when its thief was itself robbed
(a census JOIN) in the 2 s before.
- CORRECTION TO 9.191: chains are rare. First links 275, links 12; chains of length 1: 265, 2: 8, 3-4: 2. The
  "robbed itself" of 9.191 (its own car held by another id) is mostly NOT a queue theft the census sees.
- What starts the 275 (each is its own chain):
    thief already on the taken box (two ids alternating / twinned on one car)        91
    thief's own car held by THE VICTIM - a two-car id SWAP of adjacent cars          64 (car still there 46, pulled out 18)
    thief's own car held by a third id (an earlier non-census theft)                 50 (still there 36, pulled out 14)
    thief's own car still there, held by no id (the id walked off its car)           36 (pulled out 4)
    thief's own car no longer detected (hidden / gone)                               34
  Where another id holds the thief's car, it took it BEFORE the hand-off in 85 of 113 (<= 5 f 46, > 5 f 39), the same
  frame in 28: the thief usually loses its car first, then takes the neighbour's leftover.
- Thieves: age 3-10 s 153, > 10 s 83, 1-3 s 38, just born 1; moving the second before 142, standing 132; last box
  0.37 widths from the taken box (median). LOST 120, tracked 155.
- READING: there is no single first link to stop. The queue thefts are a MIX of the same few id errors between
  ADJACENT cars - two ids exchanging two neighbouring cars (64), two ids alternating on one car (91), and an id
  losing its car to someone else first (50) - all one-car-width moves. A tracker fix has to stop ids hopping to the
  adjacent car in general; the five refusal/assignment/merge levers measured so far (9.183-9.190) each reached
  <= ~10% of it. The swap share (64) is the one shape a pairwise rule could still target (two ids exchanging
  adjacent boxes within a few frames) - unmeasured whether such a rule is cheaper than the s25 guards.

## ARM sw1 DECLARED 2026-12-02 (BEFORE re-tracking; operator: "Dont price it, fix it"): SWAP BACK
Target: 9.192's two-car swaps - two ids exchange two neighbouring cars (64 of 275 first links at cam2 0700), and more
generally any two confirmed ids that trade places in one hop.
Rule (knob TRACKER_SWAP_BACK, default OFF): after all matching in a frame, two confirmed tracks A and B that both took
a box, their boxes now apart (IoU < 0.5), where A's box sits on B's last box from within the recovery patience
(lost_patience_s = 0.5 s) and B's box on A's (IoU >= 0.5 each), and each got there in ONE HOP (every observation since
it left its old place is on its new box - a car that drove there passes through boxes in between) - the two ids are
exchanged back from this frame on: id, start frame and tracklet length move with the id; the Kalman state stays with
the box. No new constant: IoU 0.5 (the library's stage-2 / the census anchor) and the existing 0.5 s patience.
Recorded in recovery_geom ("swap_back") and the dump meta (swaps_back) only when on. The frames between the two
halves of a swap keep the wrong id (one id rides the neighbour for <= 0.5 s and comes back) - not repaired.
Tests: off = the ids stay swapped; on = each id is back on its own car; two cars that DRIVE past each other (through
boxes in between) are never exchanged.
BARS (as sb1): (1) queue-theft tracks fall on every cam2 window (census 480 / 495 / 1059); (2) chains on every cam2
window: wrong switches do not rise, one-track does not fall, breaks rise less than switches fall; (3) fleet vs 92.10
on the G-DEF-1 letter + 5/95 per window. Ship only on the operator's go.
PREDICTION: reach <= ~20% of the queue thefts (the swap share); swaps in moving traffic repaired too; the risk is a
twin pair (two ids, one car + its part box) exchanging boxes being taken for a swap - harmless for counting.

## cam2 SB right (11/24 failing bins, +123) traced to the SAME far-road queue (Step 9.195, 2026-12-02, rf1 DBs)
- 1600 is a SWAP, not extras: SB right +71 and SB thru -84 in the same bins (the SB approach balances). 0700 / 1100
  have SB right AND SB thru over (+20/+73, +32/+34): extra SB counts there.
- The surplus is on the `full` path (both gates witnessed): at 1600 `full` alone is 335 vs Miovision's whole SB right 270.
- NOT doubles: coexisting counted twins on one car 13 / 5 / 6 tracks; sequential SB-right fragments (gap <= 2 s,
  < 60 px) 8 / 18 / 25 at most (some are queued cars following each other).
- Heading change does not separate right from thru in image space (17% of counted thru turn >= 60 deg).
- ON VIDEO (screenshots/cam2_sbright_endleft_1600.png, 16 of the 40 1600 "rights" ending at x < 420): most are
  LONG tracks (334-1015 frames = 13-40 s) that slide along the far road ON the W gate line through the queued cars
  (1283, 3125, 1260, 9230 runs to the left edge). The far road's queue is the queue the theft line studies
  (9.183-9.192): an id sliding car to car along it collects an N-gate entry and a W-gate exit.
- READING (unproven per car): cam2 SB right's 1600 surplus is the queue-slide fault, not a classification fault.
  sw1 (swap back) is on the fleet now; its cam2 SB right / SB thru cells are the first test. If they do not move,
  the next fix is in the same family (an id may not ride the queue car to car), judged on these cells.

## The SB-right witnesses are NEAR->FAR id hops, not queue rides - and a scale rule does not separate them (Step 9.196, 2026-12-02, production study_1600 dump, rf1 DB, no re-track)
scripts/research_scale_jumps.py WINDOW R [--online|--persist] [--outside] [--noedge] (dump rows vs the rf1 counted events).
- Two of 9.195's witnesses read box by box: 9230 (40 s, counted SB right) is a NEAR car (86x36 px) creeping up the N
  approach, lost 9 frames, then recovered onto a FAR car standing on the far road (32x17, 0.76 widths away, standing
  17 s before) which later drives out the W side. 1283 does the same in steps: 112x53 -> 60x30 (gap 4) -> 52x26 ->
  23x15 in ONE frame (nested, cover 0.79: the farther car sits higher in the picture, inside the near car's box).
  The N entry is one car, the W exit another. Not a ride along the queue: one hop from a near car to a far one.
- Can a box-scale rule catch it? Consecutive observations of one id whose box changes >= 1.5x (reinit_width_jump) in
  BOTH dimensions, cam2 1600 (counted SB right / SB thru / NB thru / NB left hit rates):
    any such step                                       55.6% / 34.4% / 38.8% / 45.5%   (box flicker, part boxes)
    online: vs last box AND median of last 4            45.4% / 26.3% / 32.2% / 34.3%   (right-edge clipping, far-left jitter)
    + the smaller box < half inside the larger           3.6% /  2.7% /  0.5% /  0.5%   (misses 1283: nested)
    persistent (median 10 obs before vs after), no edge 11.4% /  3.6% /  6.3% / 12.3%
  0700 / 1100 alike (persistent: SB right 11.3% / 6.7%, thru 4-6%, NB left 16% / 9%).
- READING: no scale test separates the hop: the strict one reaches 15 of 412 SB rights (surplus +71), the loose ones
  hit a third of correct thru tracks, and the persistent one hits NB left (already UNDER, -83) as often as SB right.
  NOT BUILT. Unproven: whether the other SB-right extras are this hop (2 of 4 witnesses read); the ground-point speed
  (1283 moved 0.44 box heights in one frame, ~40 m/s) is the unmeasured physical test left.

## ARM sw1 VERDICT (2026-12-02, runs/v2_week1/sw1_deliver.log ALL 16:48:57; no FAILED/Traceback in either fleet log)
BAD NEWS FIRST: sw1 does NOT fix cam2 SB right, the cell it was the first test for. SB right failing bins 11 -> 9 of 24,
net +123 -> +107; 1600 still fails 6 of 8 bins (+71 -> +63). EB right unchanged (13/24, +239 -> +238). The fleet gain is
within noise, and one window falls by a full point for a reason not looked at.
- Fleet (12 windows, against the control sw1c on the same day/environment): 92.00 -> 92.09 (+0.09). (Against the rf1
  live numbers in the fleet log, 92.12 -> 92.09: the control itself reads cam1 0700 at 90.9 vs live 92.4 - not traced.)
- Per window vs sw1c: cam2 0700 +1.0, 1100 +0.1, 1600 +1.4; cam3 0600 -0.3; cam5 1600 -1.0 (UNEXPLAINED); cam1 0700 -0.1;
  the other six identical. Camera means: cam2 +0.83, cam5 -0.33, cam3 -0.30, cam1 -0.05.
- G-DEF-1 letter vs sw1c: fleet rises (+0.09), no camera worse than -1.0 (worst -0.33), no window worse than -3.0 (worst
  -1.0): PASS on the letter, by a margin too small to mean anything.
- 5/95: failing cells 98 -> 97 of ~1228. cam2 SB thru 8 -> 7, cam2 NB left 6 -> 5, cam3 NB thru 17 -> 18.
- Journey labels: 448 -> 449 of 512 correct (cam2 1600 124 -> 125), none worse (McNemar 0 vs 1, p = 1.0).
- BAR 1 (queue-theft tracks fall on every cam2 window): PASS. 480 -> 453, 495 -> 458, 1059 -> 1003 (-5.6 / -7.5 / -5.3%),
  under the declared ~20% ceiling. BAR 2 (chains) NOT MEASURED. BAR 3: letter as above.
- READING: swap-back does what it says on the swaps it targets (thefts down 5-8%) but swaps are not what drives the
  failing cam2 cells. That agrees with 9.196: the SB-right witnesses read box by box are near->far HOPS (one id leaves a
  near car for a far standing car in one recovery), not two ids trading places.
- Knob stays built, default OFF. Ship only on the operator's go; recommendation: do NOT ship on this evidence (+0.09 is
  noise, cam5 1600 -1.0 unexplained, bar 2 unmeasured). Next in the family, per 9.196: the near->far hop itself - the
  ground-point speed of one recovery (1283 moved 0.44 box heights in one frame) is the unmeasured physical test.

## The ground-point speed test does not separate the near->far hop either (Step 9.198, 2026-12-02, study_1600 dump, rf1 DB)
scripts/research_ground_hops.py WINDOW S [--persist|--resid] [--ids ..] - ground point = bottom-centre of the box, in
units of the LARGER box height. Hit rates on counted SB right (target) / SB thru / NB left / EB right:
  raw step >= 0.3 heights/frame (p99 of all steps)     62.1% / 87.6% / 63.9% / 74.1%
  raw step >= 0.6 heights/frame (p99.9)                17.2% / 23.5% / 19.7% / 24.1%
  vs the car's OWN motion (median of 4 obs after vs the 4 before extrapolated), misplacement >= 0.8 heights
                                                       50.5% / 42.0% / 49.1% / 54.6%
- Witnesses: 1283 hits every form (raw 0.84/frame; residual 2.69). 9230 hits NONE: its hop came after a 9-frame gap
  (0.1 heights/frame, a plausible speed), and the far car sits further up the SAME image direction the near car was
  creeping, so its own-motion extrapolation half covers the hop (residual <= 0.74).
- READING: on this camera a correct track's ground point jumps as far as a hop does - part boxes and flicker move the
  bottom edge by a box height in one frame (residual p99.9 = 1.56). Like box scale (9.196), no ground-point threshold
  hits SB right more than the correct movements beside it. NOT BUILT. Two geometric families (scale, ground speed) are
  now priced on the same witnesses; the hop is not visible in a track's own boxes. Left: the MATCH that made it - which
  stage (s25 recovery vs s1/s2) took the far box and what the competing near-car detection was at that frame.

## The match that made the hops: s25 gave a briefly lost STANDING car's box to a different id (Step 9.199, 2026-12-02)
scripts/research_hop_match.py VARIANT ID:F0:F1 ... (whole-window in-process replay, match + decision logs on; the
replay agrees with the dump on 9230's rows 28/28, 1283's 23/31; trace in runs/v2_week1/hop_match_study_1600.log).
- 9230 (f1548445): the near car was detected at 0.89 until f1548435, then its box SHRANK FROM THE LEFT (left edge 384 ->
  397 -> 400, right edge fixed) and it went undetected for 6 frames. The shrinking box walked the centre right, so the
  Kalman velocity carried 9230's prediction up and right for 9 frames - onto the far standing car. The far car's own id
  9176 had held it (IoU ~1) for many frames, missed it at f1548440-442, took only a part box at f1548443, and was lost
  ONE frame when the car's full box came back at f1548445 (0.51). s25 greedy, cheapest first: 9230 (lost 9, drifted
  prediction, cost 0.116) beat 9176 (lost 1, cost 0.173). The near car's own box (347,120,434,155 at 0.91) was 9230's
  runner-up (cost 0.427) and was born as a NEW id 9256. Result: the near car's N entry and the far car's W exit on one
  id (counted SB right); the far car's id 9176 ends.
- 1283 (f1456536): born on a PART box of a large near vehicle (1279, ~115 px wide; 1283's boxes ~60 px inside it), it
  rode that vehicle's part boxes through two s25 recoveries (lost 9, then lost 2), then - a tracked track left over by
  s1/s2 - s25 took a 23x15 box of the far car the standing id 1271 had held (1271 lost at that moment; it re-matched by
  s1 at f1456543 with 1283 as the rival). It passed s25's 0.2 IoU floor by a hair (0.21 against the last observed box)
  and the 0.3 width-ratio floor at 0.40.
- READING: the hop is not visible in the track's own boxes (9.196, 9.198) because it is a decision between two
  claimants: s25 ranks by centre distance alone and does not ask whose box it was. Both times the box had an owner that
  had held it for seconds and was lost for 1 frame; the taker's claim was a prediction that had drifted (9230) or a
  part box of another vehicle (1283). Candidate rule (NOT built, NOT priced): OWNER FIRST in s25 - a box that overlaps
  (IoU >= 0.5, the census anchor) one of a lost-within-patience track's recent OBSERVED boxes is that track's before any
  pair is costed by centre distance. Lesson 2026-12-02 (s25 refusal guards) applies: price it over ALL s25 matches of a
  window (how many recoveries change hands, and whether the new owner is the right one) before building.
- Unproven: that the other SB-right extras are this event (2 witnesses traced). 9176/1271 being briefly lost is the
  standing-car detection flicker of the far road; how often an owner is in s25's candidate list at the moment its box
  is taken is the census this needs.

## ARM of1 DECLARED 2026-12-02 (BEFORE re-tracking; operator: "dont price it just fix it"): OWNER FIRST in s25
Requirement: cam2 SB right (9/24 failing bins after sw1, +107), operator "fix it"; mechanism 9.199 (9230).
Rule (knob TRACKER_OWNER_FIRST, default OFF): in s25, after the existing guards, a candidate pair (finite cost under the
reach) whose box overlaps one of the track's OBSERVED boxes from its last lost-patience window before it was last seen
(IoU >= 0.5, the census anchor) is an OWNER pair. Owner pairs are assigned first, highest overlap first, one-to-one;
the rest of the pairs then go by the existing nearest-centre greedy. No new constant (0.5 IoU, the 0.5 s patience).
Counted in the dump meta (owner_first_changed: s25 boxes that went to a different track than the greedy alone picked).
Reach, stated up front: the 9230 kind (the box's owner is lost <= 0.5 s). NOT 1283: its far car's owner 1271 was last
seen 17 frames (0.68 s at 25 fps) before the hop, past the patience, so it is not an s25 candidate.
Delete: if of1 ships, sw1 (TRACKER_SWAP_BACK, +0.09) goes to a removal trial - an owner that keeps its box leaves
fewer trades to undo.
Tests: off = the drifted lost id takes the standing car's box; on = the standing car's briefly lost id keeps it and the
drifted id does not; a scene with no contested box is tracked identically on and off; the recipe records it.
BARS: cam2 SB right failing bins fall (9.199's target) with no cam2 cell worse by more than one failing bin; then the
fleet on the G-DEF-1 letter + 5/95 per window + journey labels, all against a same-day control. Ship only on the
operator's go.

## ARM of1 STAGE 1 (cam2 only, 2026-12-02; runs/v2_week1/of1_cam2.sh, ALL 20:35:20, no Traceback/FAILED)
BAD NEWS FIRST: cam2 1100 fell 89.1 -> 87.3 (-1.8) against the same-day control sw1c; EB right gained a failing bin on
0700 and 1100; NB thru 1100, WB left 1600, NB uturn 1600 each gained one. Not explained yet.
- Bar 1 (SB right failing bins fall): sw1c 2 / 2 / 7 = 11 of 24 -> of1 0 / 2 / 6 = 8 (sw1 reached 9). 1600 SB right net
  +71 -> +44 of 341 (sw1 +63); 0700 SB right now passes. PASS.
- Bar 2 (no cam2 cell worse by more than one failing bin): worst +1 (EB right 0700 4->5, 1100 3->4; NB thru 1100 1->2;
  WB left / NB uturn 1600 0->1). PASS. Cells passing 86/90/85 -> 87/89/87.
- Window scores vs sw1c: 0700 86.0 -> 87.0, 1100 89.1 -> 87.3, 1600 78.0 -> 80.6; cam2 mean 84.37 -> 84.97 (+0.60;
  sw1 was +0.83 on the same three).
- Tracking evidence vs sw1 (not the default): queue-theft tracks 453/458/1003 -> 444/466/962; A-ENDS thefts
  208/129/241 -> 223/141/250. Mixed: fewer queue thefts on 0700/1600, more A-ENDS everywhere.
- Unproven: that witness 9230 is now held by 9176 (not re-read); the 1100 drop's cause.
NEXT (stage 2, per the declaration): all 12 windows, fleet on the G-DEF-1 letter + 5/95 per window + journey labels vs a
same-day control. Ship only on the operator's go.

## ARM of1 VERDICT (2026-12-02, runs/v2_week1/of1_deliver.log ALL 23:17:09; no Traceback/FAILED in re-tracks or fleet)
BAD NEWS FIRST: of1 FAILS the G-DEF-1 letter on its first clause - the fleet FALLS against the same-day control sw1c,
92.00 -> 91.73 (-0.27). It fixes part of what it was built for (cam2 SB right 11 -> 8 failing bins) and costs more
elsewhere. Knob stays OFF; not shipped.
- Per window vs sw1c: cam1 0700 90.9 -> 89.4 (-1.5), cam2 0700 +1.0 / 1100 -1.8 / 1600 +2.6, cam3 0600 -0.2,
  cam4 0700 86.7 -> 84.4 (-2.3), cam5 0700 94.2 -> 93.1 (-1.1); the other five windows unchanged.
- Camera means vs sw1c: cam1 -0.75, cam2 +0.60, cam3 -0.20, cam4 -0.77, cam5 -0.37 (camera clause -1.0: holds;
  window clause -3.0: holds, worst -2.3). Only the fleet clause fails.
- 5/95 failing cells: 98 -> 100 of ~1230. Journey labels 448 -> 451 of 512 (only-control-right 2, only-of1-right 5,
  p = 0.45: noise), phantoms 30 -> 31, broken 35 -> 33.
- Unproven / unexplained: why the 07:00 windows of cam1, cam4, cam5 and cam2 1100 fall - not read. The owner rule hands
  a box to the track whose recent box it overlaps; on a moving queue a FOLLOWING car's box overlaps the leader's recent
  box too, so the rule may give a follower to the leader's id. That is a hypothesis, not read on any track.
- sw1 stays as it was (not shipped, no removal trial needed).

## of1 LOSSES READ (2026-12-02, Step 9.202; operator: "read cam4 07:00"; cell-by-cell control sw1c vs of1)
The follower hypothesis above is NOT supported: the rule barely touched the windows that fell.
- cam4 07:00 (-2.3): over the whole 2-hour window of1 moved 6 vehicles between cells (movement totals vs control: NB thru
  +1, SB thru +1, every other movement identical). The -2.3 is ONE cell: SB thru 07:30, ref 258, control 270 (inside
  the 12.9 tolerance by 0.1), of1 271 (outside). One car on a cell already at the edge; 45 cells, one is 2.2 points.
- cam1 07:00 (-1.5): 36 vehicles moved; one cell lost (NB thru 08:00, 263 -> 264 vs 251, tol 12.6). Same kind.
- cam5 07:00 (-1.1): 28 moved; one cell lost (NB thru 08:00, 271 -> 269 vs 284, tol 14.2). Same kind.
- cam2 11:00 (-1.8): 54 moved; two cells lost (EB right 11:30 50 -> 51 vs 45; NB thru 11:45 157 -> 161 vs 152).
- Fleet: 660 vehicles moved between cells; 13 cells won, 15 lost. Outside cam2, of1 is threshold noise; the real
  movement is cam2's (SB right 08:00 / 08:45 / 17:00 / 17:30 won, SB right 16:45 lost, EB left / SB thru 17:00 won).
- What this means for the letter: the -0.27 is honest by the letter and is made of edge flips of 1-2 cars. It is not a
  ruin. The verdict stands (FAIL, not shipped) unless the operator rules otherwise; no argument is made here.

## ARM qc1 THE QUEUE CUT (2026-12-03, Step 9.203; operator: "fix these problems and stop bouncing around")
Built: backend/services/queue_cut.py (the 9.183/9.184 stationary-car census as a rule; the census script now imports
it - one copy), knob QUEUE_CUT (default OFF), run in the linker before linking; signature keyed only when on. 5 tests.
Stage 1, cam2 pass 2 only, production dumps, vs the same-day control sw1c (runs/v2_week1/qc1_cam2.sh):
BAD NEWS FIRST: it does not fix EB right and it loses cam2. 0700 86.0 -> 86.0, 1100 89.1 -> 86.1 (-3.0), 1600 78.0 ->
77.3; EB right net +91 / +47 / +101 -> +87 / +51 / +106. Evidence coverage fell (0.62 -> 0.60 on 0700). NOT shipped.
- It fires: 0700 647 cuts (LEAVE 302, JOIN 374); pieces 9995 -> 10630; the linker re-joined ~225 of them.
- The 8 audited thefts traced into the arm (scripts/research_trace_audit.py): 6 cut; EB-right counts from them 8 -> 6.
  The 32 audited-correct tracks: 32 EB-right counts before and after (no harm there).
- WHY it fails: a cut piece is a partial journey and the counter INFERS its missing end. 7084 (one fake 28->29) became
  28->26 thru (motion_ray) + 27->29 thru (motion_lane): two counts. 9966 became 28->29 + 29->27. 3661's last 41 rows
  still read 28->29 (both far-edge lines crossed - they lie along the path). Splitting a theft makes MORE events.
- THE CAP, stated plainly: the operator's ebr1 audit judged 32/40 counted 0700 EB-right events CORRECT. 80% of 258 is
  ~206 real EB-right counts against Miovision's 167. A perfect theft fix leaves 0700 EB right ~+39 (+23%) over. Theft is
  about half of the excess at most; the other half is cars the operator saw turn right that Miovision does not have as
  EB right. That is a yardstick question (what Miovision counts at this corner), not a tracker one.

## qc1's "cap" WITHDRAWN, and two more tests (2026-12-03, Step 9.204)
- WRONG above: "theft is at most half the excess". 32/40 correct has a 95% range of ~64-91% correct, i.e. 23-90 fake
  counts of 258 - the whole +91 excess is inside it (the ebr1 section said so). Theft can still be all of it.
- Operator: the top-left area where 227/258 counted EB-right tracks END (screenshots/cam2_ebright_ends_study_0700.png)
  "is the road" - not a parking lot. Not a yardstick difference there.
- Simultaneous twins: 78/258 EB-right tracks have another counted track within half a box width >= 10 frames (20 pairs
  both EB right). Five pairs read on video (screenshots/cam2_ebright_twins_study_0700.png): two different cars one
  behind the other (3140/3139, 4900/4928), one box spanning two cars (4536), one pickup + trailer-like rear (6841/6846),
  one theft onto a near car (9966). NOT a double-count mechanism.

## ARM qc2 THE STANDING CAR IS ONE CAR (2026-12-03, Step 9.204): qc1 + rejoin the pieces on the same stopped car
queue_cut.relink_by_anchor, knob QUEUE_RELINK (default OFF, with QUEUE_CUT): a piece that ENDS on a stopped car and a
later piece that STARTS on the same stopped car are joined. 2 tests. cam2 vs sw1c (runs/v2_week1/qc2_cam2.sh):
BAD NEWS FIRST: EB right is still untouched at 0700 (+91 -> +90), and two windows fall: 0700 86.0 -> 84.8, 1100 89.1 ->
86.1, 1600 78.0 -> 81.8 (+3.8; cells 85 -> 90). cam2 mean -0.13. NOT shipped.
- Fires: 0700 647 cuts / 287 rejoins; 1100 679 / 208; 1600 1546 / 595.
- READING: three different id-repairs on the far queue (sw1, of1, qc1/qc2) each move 0700 EB right by <= 4 of +91. The
  ids are being changed by the hundreds and the 0700 EB-right count does not follow. Whatever makes the 0700 excess, it
  is not visible to any of these; the next step needs a count by eye of the cars, not another id rule.

## THE 0700 EB-RIGHT EXCESS IS MIOVISION'S 08:00-09:00 HOUR (2026-12-03, Step 9.205; sw1c DB, per 15-min bin)
- Ours / Miovision EB right: 07:00 30/27, 07:15 28/23, 07:30 40/36, 07:45 44/40 - then 08:00 33/11, 08:15 22/8, 08:30
  26/11, 08:45 35/11. Miovision's EB right drops to ~a quarter at exactly 08:00 and stays there; EVERY other movement
  matches ours across 08:00 (EB left 25/27, EB thru 12/10, NB thru 235/234, SB right 69/76 ...), and no movement in
  Miovision picks up the missing ~30 per bin. The four failing 0700 EB-right bins are exactly 08:00-08:45.
- The operator's own ebr1 verdicts on the 17 audited events after 08:00: 14 correct right turns, 3 thefts. ~82% of
  our 116 = ~95 real EB-right turns in 08:00-09:00 against Miovision's 41.
- 11:00 and 16:00 have no such step: steady +0..+30% per bin (16:30 122/94) - those are real targets.
- READING: ~75 of the 0700 +91 is the reference, not the software. This is why sw1 / of1 / qc1 / qc2 could not move
  it. A dev yardstick defect; what to do with those four cells is the operator's call (no rule changed here).
- OPERATOR RULING 2026-12-03: "No, keep them" - Miovision's cam2 EB-right 08:00-09:00 cells stay in the score as they are.
  The four cells are counted as failing; no exclusion, no reference edit. Work moves to the real excesses.

## cam2 16:00 SB RIGHT READ ON VIDEO + ARM xe THE EXIT IS WHERE THE CAR WENT (2026-12-03, Step 9.206)
BAD NEWS FIRST: the cause is found, the fix built (knob EXIT_BY_END, OFF) moves SB right the right way, but offline on
all 12 windows it is near-neutral and cam2 itself does not improve. No 12-window pass-2 run made; not shipped.
- Worst bin 16:30 SB right, ours 62 / Miovision 46. All 62 counted tracks drawn (scripts/research_cell_tracks.py,
  research_cell_strips.py, research_burst_sheet.py; screenshots/cell_cam2_27to28_1630_*, cam2_sbr_burst_163700.png).
  Not parked-car thefts (research_cell_tails.py: no counted track ends standing >= 10 s). What they are: ~9 "gate_full"
  tracks drive the WHOLE far road to the far-left (end x 123-430) - SB THROUGH cars whose lane runs along the W (28)
  gate line, so the journey machine takes 28 as their exit; ~7 more end mid-far-road (x 458-490) the same way.
  One track (4801) is counted twice (second piece reversed, motion_lane).
- Confirmed in the cells: every 16:00-window bin where SB right is over, SB thru is under by about the same:
  16:30 +16 / -14, 17:00 +11 / -15, 17:15 +9 / -6, 17:45 +15 / -26. Window: SB right +71, SB thru -84.
- Not the parked-queue theft story and not a yardstick step: these are through cars filed as right turns.
- The October grazed-exit rule (EXIT_GRAZE_SKIP, eg1/eg2, OFF) misses them: they ride ~140 px along the 268 px line
  before vanishing, under its 0.75-of-line bar. Measuring run eg2r (rule as-is, cam2 x3): see below.
- ARM xe (backend/services/exit_by_end.py, after the mouth from motion): a fully witnessed counted track whose LAST
  MOVING SPOT (3x3 lane cells) is driven >= 90% by the same entry's fully seen journeys to another exit and <= 5% to
  its counted one (>= 20 journeys) takes that exit. 2 tests. Offline on the 12 sw1c DBs (scripts/research_xe_offline.py,
  XF=1 XG=0 XSO=0.9 XSN=0.05 XMN=20): 235 changed; 5/95 window %: cam1 0700 +1.4, 1600 -0.3, cam2 0700 -1.0, 1100 -1.0,
  1600 -0.2, cam4 1600 +1.9, cam5 0700 +1.9, cam5 1600 -1.0, rest 0; mean +0.14. cam2 16:00 SB right cells won
  16:00 / 17:15 / 17:30; lost SB thru 16:00 (294 -> 296 vs 281). Looser shares (0.8/0.1/10): cam2 1600 +1.4 with five
  SB-right cells won, but cam2 0700 -1.2 / 1100 -1.0, cam1 1600 -1.6. Every flip is 1-4 cars at a tolerance edge.
- WHY it does not win cam2: at 07:00 and 11:00 cam2 SB thru is already a few cars OVER Miovision (07:00 141 vs 135,
  11:00 126 vs 121), so moving through-cars out of SB right overshoots there; at 16:00 SB thru is under and it helps.
  Either the rule also moves some real right turns at 07:00/11:00, or those hours' SB right excess has another cause.
  Not read on video yet - that is the next read (07:00 / 11:00 SB-right tracks the rule moves, ~20 per window).
- Unproven: whether every moved track is right (only the 16:30 bin was read by eye). EB right 11:00/16:00 not started.
- eg2r RESULT (runs/v2_week1/fleet_eg2r_cam2.log): the October grazed-exit rule as-is on cam2 vs sw1c: 0700 86.0 -> 86.0,
  1100 89.1 -> 86.1 (-3.0), 1600 78.0 -> 74.5 (-3.5); cam2 mean -2.17. It makes cam2 worse, 16:00 most. Stays OFF.
- 07:00 / 11:00 MOVES READ (Step 9.206c): 21 of 23 SB moves at 07:00 and 12 of 15 at 11:00 are SB right -> SB thru tracks
  that end at the FAR LEFT (x 99-240), past the right-turn exit. On video (screenshots/xe_moves_cam2_0700_strips00.png)
  811 / 2087 / 6938 drive the whole far road: through cars. 4180 / 9655 hop between boxes: undecided. The fix moves them
  correctly; the 07:00 / 11:00 score dips are SB thru already a few cars over Miovision there, not real turns moved.
- Dev journey labels on the offline-applied DBs (xeo): 448 -> 449 of 512, only-xe-right 1, only-sw1c-right 0.
- Offline by the letter: fleet +0.14, camera means cam1 +0.55 / cam2 -0.73 / cam3 0 / cam4 +0.63 / cam5 +0.30, worst window
  -1.0: would PASS. Running the real 12-window pass-2 fleet (runs/v2_week1/xe_deliver.sh, EXIT_BY_END=1).

## ARM xe VERDICT (2026-12-03, Step 9.206d; runs/v2_week1/fleet_xe.log, no Traceback/FAILED)
BAD NEWS FIRST: the fleet barely moves, 92.12 -> 92.13 (+0.01), and cam2 - the camera it was built for - falls
84.37 -> 83.63 (-0.74). By the letter it PASSES on all three clauses (fleet up; worst camera cam2 -0.74 vs -1.0; worst
window -1.0 vs -3.0), by a hair on the first. Matches the offline check window for window. Knob OFF pending operator.
- Windows: cam1 0700 -0.2, 1600 -0.3; cam2 0700 -1.0, 1100 -1.0, 1600 -0.2; cam4 1600 +1.9; cam5 0700 +1.9, 1600 -1.0;
  rest 0. Failing 5/95 cells 98 -> 97 (of 1229 -> 1220).
- What it was built for: cam2 SB right net +123 -> +60 over the three windows, failing bins 11 -> 6 of 24. The cost:
  cam2 SB thru net +23 -> +75, failing bins 8 -> 11 (now over at 07:00/11:00). The moved cars read on video are
  through cars, so the SB thru overshoot is in the reference or in another SB-thru excess, not in this rule - unproven.
- Dev journey labels 448 -> 449 of 512 (only-xe-right 1, only-sw1c-right 0); phantoms 30, broken 35 unchanged.

## SB THRU DUG (2026-12-03, Step 9.206e; operator: "Hold, dig SB thru"; xe held, knob OFF)
- The whole SB APPROACH vs Miovision (all SB movements, sw1c): 16:00 window 2894 vs 2907 (-0.4%); 07:00 1973 vs 1879
  (+5.0%; bins +12 +11 +27 +6 +9 -2 +19 +12); 11:00 1663 vs 1599 (+4.0%; +19 +1 +16 +16 +3 +5 +2 +2).
- READING: at 16:00 the SB total is right and SB right/thru is a pure mix-up - xe fixes it. At 07:00 / 11:00 there are
  ~4-5% MORE SB cars than Miovision has, before any split; xe moves real through cars into SB thru (read on video) and
  that surplus shows up there. The xe "cost" at 07:00/11:00 is this separate approach-level surplus, not the rule.
- Is the surplus doubles? scripts/research_partial_heads.py (a counted SB track that starts where another counted SB
  track ended <= 3 s before, or that shares its spot at birth): 07:30 19 candidates, 08:30 10, 11:45 7 (16:30 28,
  where the total is right - so the test over-fires). Read on video (screenshots/cam2_sbthru_twin_3729_3732.png):
  3697 -> 3740 is two cars (3740 a blue car of its own); 3729 / 3732 two dark cars driving together. The test finds
  neighbours, not one car twice. 14/195 SB-thru tracks at 07:30 start mid-road (inferred entry); <= 7 of them doubles.
- Unproven: where the 07:00 / 11:00 SB surplus comes from (our extra cars vs Miovision missing some). Next: count one busy
  minute (07:33) by eye with ids drawn, every SB car entering, against our SB counts and Miovision's minute.

## ONE MINUTE COUNTED BY EYE (2026-12-03, Step 9.206f; operator: "Count the minute") - cam2 07:33 SB
- Ours 49 SB (thru 41, right 7, left 1), Miovision 42 (thru 34, right 7, left 1): right and left match, thru +7. All 49
  in one green phase (07:32:58-07:33:39 on our clock). Drawn every 10 frames at the SB entry with ids
  (screenshots/cam2_sb_0733_part0..2.png, scripts/research_burst_sheet.py).
- By eye: each counted id rides its own car, with ONE exception - 3195 and 3196 both sit on one silver pickup (two
  through counts). The semi (3235) and the work trucks with trailers (cable reel, forklift flatbed) are one count each.
  A motorcycle is not counted. So ~48 distinct SB cars counted vs Miovision 42: the eye count sides with ours, minus 1.
  Caveat: 640x480 at saturation, three lanes deep - an eye count at this resolution can miss a pair; not proof.
- The red-minute pattern (07:00: red minutes +57, green +38) is a CLOCK OFFSET, not phantoms: 66 of 88 red-minute SB
  counts fall at :50-:59, i.e. our green starts 2-5 s before Miovision's minute. It moves cars between adjacent minutes,
  adds none (16:00 shows it cleanly: green -40, red +38). The 07:00 SB surplus (+94) is green-phase counting.
- READING: at 07:00 the extra SB cars are mostly real by eye (1 double in 49); Miovision counts fewer SB through cars
  in saturated greens than we see. That is the xe "cost" at 07:00/11:00. It strengthens the case that xe is right and
  the 07:00/11:00 SB-thru cells are a yardstick limit - but one minute is one minute, not a window.

## SHIPPED (2026-12-03, Step 9.206g): operator "Ship it" - EXIT_BY_END default ON. The new default's fleet is 92.13 on
the 12 windows (runs/v2_week1/fleet_xe.log, xe_* DBs). Open: the cam2 07:00/11:00 SB surplus (+4-5% vs Miovision; one
minute by eye sides with ours) and cam2 EB right 11:00/16:00 (not started).

## cam2 EB RIGHT 11:00 / 16:00 READ ON VIDEO (2026-12-03, Step 9.207; xe DBs = the shipped default)
BAD NEWS FIRST: no matching deficit next door - EB thru and EB left are on target or over in every bin, and the whole EB
approach is over (07:00 +78/517 +15%, 11:00 +69/853 +8%, 16:00 +118/1650 +7%). These are cars filed under EB that
belong to another entry, not EB cars given the wrong exit. (scripts/research_entry_bins.py STEM CAM WINDOW: every
movement per bin + approach totals.) WB is over too, +10% in all three windows - not looked at yet.
- Per minute, the signal runs a 2-minute cycle. Split by EB phase (EB-green = Miovision has EB thru or left that minute):
  16:00 EB right RED minutes 198 vs 137 (+61, +45%), GREEN 597 vs 562 (+35, +6%); 11:00 red +24 of 63, green +21 of 288.
  07:00-08:00 red minutes match exactly (56 / 56); 08:00-09:00 red 60 vs 4 (the Miovision hour already ruled on).
  The red-minute extras fall evenly over the minute (16:00 35/30/28/37/35/33 per 10 s): not a clock offset.
- Worst red burst read on video, 17:09 (ours 6, Miovision 1; screenshots/cam2_ebr_red_1709_a/b.png, _ride.png):
  ids 8827 and 8838 sit 4-8 s on cars STANDING in the EB red queue behind the W line (x ~455-490, boxes ~17 px), then
  within ~1 s the box doubles (17 -> 44 px) and runs left at ~5 px/frame on a DIFFERENT car: a dark SUV / dark pickup
  driving SB THROUGH (27 -> 29), each trailing an SB car that is counted on its own id (8851, 8855). Each passing car is
  counted once, but with the standing car's entry W: an SB through car filed EB right. The standing cars stay in the
  queue and later leave under new ids (8825, 8840, 8860 ...). Matches 16:00 SB thru -61.
- Simultaneous twins are NOT it: 171 of 198 red-minute EB-right tracks have no counted track on the same car.
- Physical tests tried as the trigger (scratch): "stood still >= 1 s then moved >= 1.5 standing widths in 1 s" hits
  ~1/5 of red-minute EB right but ALSO ~200 real EB-left starts at the W stop line and ~150 NB thru; neither the share of
  the first 0.4 s nor the box-size ratio separates them (EB-left starts: early share 0.25, size x1.45; thefts bimodal).
  A backward ray from the moving part gives 27 for 67 of the jumped EB-right tracks - the right entry - but would also
  move 116 real EB lefts to NB thru. The motion jump alone is not proof of two cars.

## ARM es THE ENTRY IS WHERE THE CAR STARTED MOVING (2026-12-03, Step 9.207; knob ENTRY_BY_START, default OFF)
Built: backend/services/entry_by_start.py, run in pass 2 after the exit-by-end rule; 2 tests (test_entry_by_start.py).
A counted track is two cars when BOTH: (1) it LEFT a car that goes on standing and being detected (the queue census's
LEAVE, queue_cut.py, its constants unchanged - a real car that starts takes its standing detections with it), and
(2) it was at driving speed at once (>= 1.5 standing box widths in the first second; no car does that from rest). Then
the entry is re-decided from the part after the leave: kept if that part itself crosses the counted entry line inward
head-on (not riding along it - the graze angle); else the backward ray of its first 2 s of motion (ray_leg, skipping
grazed lines), taken only where that movement's lane fits the motion (>= MOTION_MIN_FIT). One new constant (1.5).
- What was tried and dropped on the way (offline, 12 windows from the xe DBs, scripts/research_es_offline.py):
  LEAVE alone: cells 1123 -> 1116 - cam3 moved 83 NB thru to EB left (EB left ref ~3/bin, ours to 10-13): far NB ids
  are born on a fixed standing thing at (389,140) beyond the NB line and then drive in through it. Adding the speed
  test: 1120 (cam3 still 78). Adding a lane margin (new lane must beat the counted one by MOTION_MARGIN): kills cam2 too
  (4 moves) - on the far road the two lanes are one lane. Adding "the moving part crosses its own entry head-on":
  cam3 78 -> 1 move. Final offline: 29 tracks changed fleet-wide, cells 1123 -> 1125; cam2 1600 77.8 -> 80.6 (won SB thru
  17:00 / 17:45, EB right 17:45; 16 EB right -> SB thru), cam2 0700 85.0 -> 84.0 (lost SB thru 08:00 186 -> 189 vs 179:
  the SB surplus the 07:33 eye count sides with ours on), everything else unchanged. runs/v2_week1/es_offline_final.log.
- Read on video (screenshots/cam2_es_move_490/7210/9616.png): all three correct - the id leaves a car that stays in the
  queue and goes on with a car already driving past (490, 7210: SB through cars on the far lane; 9616: a pickup from the
  S leg, EB left -> NB thru).
- REACH, plainly: 16 of the +96 EB-right excess at 16:00. Most stolen ids sit on queued far cars that never form a
  standing anchor (8838 at 17:09 is one; the 9.182 finding: slow far cars make no chain). The rest of the excess is not
  touched by this rule.
- FLEET RUN es (runs/v2_week1/es_deliver.sh, fleet_es.log) STOPPED before cam3 finished: INVALID for cams 1/3/4/5. My first
  offline script assumed 25 fps (cams 1/3/4/5 are 10 fps) and built their stationary-anchor caches at 25 fps; the cache was
  keyed by frame range only, so the fleet reused them. Fixed: queue_cut.anchors_for keys the cache by fps
  (`*.qanchors_F0_F1_{fps}fps.npz`), the nine bad files deleted, research_es_offline.py and research_xe_offline.py read
  each camera's fps (the xe offline numbers for non-cam2 windows were computed at 25 fps too; the xe FLEET used the real fps
  and stands). The stopped fleet's cam2 windows ARE valid (25 fps, same anchors) and match offline exactly: 0700 86.0 ->
  84.0 vs xe 85.0, 1100 88.1 (= xe), 1600 80.6 vs xe 77.8; es_cam2_* DBs, the same 6 / 4 / 18 tracks as offline.
- The two moved 07:00 tracks that the operator audited in ebr1 (3661, 7084) were both judged "theft". None judged correct.
- OFFLINE AT THE RIGHT FPS (runs/v2_week1/es_offline_fps.log): 30 tracks changed fleet-wide, cells 1123 -> 1126. cam2 0700
  -1.0 (SB thru 08:00), cam2 1600 +2.8 (SB thru 17:00 / 17:45, EB right 17:45), cam5 1600 +1.0 (EB left 17:30; 2 moves),
  cam3 0 moves, rest 0. By the letter (offline): fleet up, camera means cam2 +0.6 / cam5 +0.33, worst window -1.0: PASS.
- NEXT: re-run the 12-window fleet (bash runs/v2_week1/es_deliver.sh; cam3 rebuilds nothing - the 10fps caches exist),
  then failing cells + journey labels (the script does both), list flipped cells, ask the operator. Knob stays OFF.
