# DIAGNOSIS — cam2's EB-right over-count (2026-11-28)

Data on disk only: the sf0 fleet DBs and dumps (the 91.88 control), the Miovision reference, the operator's journey
labels and event audit a1. No new labels. Scripts: scripts/diag_cam2_eb_right/. Images: screenshots/cam2_eb_right_2026-11-28/.

## Bad news first
- The over-count is not cam2 1600 alone, and it is not mainly a swap with SB-thru. EB-right is over in all three
  windows: +91 (0700, ref 167), +46 (1100, ref 351), +101 (1600, ref 699). SB-thru is under only at 1600 (-84). At 0700
  and 1100 it is over (+73, +36).
- cam2 also over-counts three of its four approaches in most windows: EB +78/+68/+118, WB +60/+41/+58, SB +96/+66/-12.
  So the approach bar (50.0 / 62.5 / 65.6) is failed by EXTRA vehicles, not by wrong labels.
- The cause found below accounts for SOME of the EB-right excess, not all of it. The numbers are lower bounds.

## The reference can be trusted here
Operator journey labels and Miovision agree to within 1-2 vehicles per cell on both cam2 clips (16:05-16:08,
16:50-16:53; mio_vs_labels.py). In those 6 labelled minutes we are within +1 on EB-right. So the excess is real, but it
happens in minutes the labelled clips do not cover.

## Where it happens
- Per minute (permin.py): at 1600 the excess is bursty. 22 of 120 minutes carry +83 of the +101. Several have
  Miovision at 0 against our 5-8 (16:32 0/6, 16:14 0/5, 12:15 0/8, 08:05 0/5).
- By signal phase (phase.py; an "EB red" minute = Miovision saw no EB thru or left): the excess per minute is about 2x
  higher when EB is red. 1600: +1.24 red vs +0.56 green. 0700: +0.95 vs +0.57. 1100: +0.86 vs +0.24.

## The mechanism, seen on the video
Camera geometry: lines 28 (W, the EB entry) and 29 (S, the exit) both lie along the FAR band, top of frame at
y ~ 105-130 px. EB cars queue just past line 28 (top right) as small far boxes, 18-35 px wide. A second line of
stopped cars sits past line 29 (top left). SB-thru and other traffic sweeps right to left along the band, directly in
front of the EB queue, and exits over 29. EB-right = enter 28, exit 29 = the same right-to-left sweep.

All 6 EB-right events in 16:32 (Miovision EB-right = 0) were looked at (s1632a/b.png, d3952.png):
- 4 THEFTS (3907, 3928, 3952, 4008). The track sits on a STOPPED car in the EB queue for 10-16 s. A passing car covers
  it, and the box jumps onto the passer (3952: 19 -> 48 px wide, standstill to full speed in one step). The track rides
  the passer out over 29. The event keeps the queued car's origin (28) and takes the passer's exit (29) = EB-right.
  The queued car stays where it was (the next frames show it still parked).
- 2 STILL CARS (4014, 4052). The track never moves: one car is in the EB queue, one in the stopped line past line 29.
  They were counted anyway, by the rescue_supports and branch1 paths.
The phantoms on the labelled clip (655, 686, 929) show the same theft (strip655.png, strip686_929.png).

## How big (lower bounds)
- Theft signature (instant.py): a stationary run of >= 2 s, then within 1 s the box area changes >= 2x AND the box
  moves >= 0.08 widths/frame. Hits on counted EB-right: 17 (0700), 12 (1100), 49 (1600) = 6.6 / 3.0 / 6.1 % of the
  cell. Every other cell sits around 0.3-2.8 %. Exception: NB-right 4/27 and 2/26, too few to read.
  - Precision: 8 random 1600 hits checked on video (jv.png). All 8 were bad tracks: 4 thefts by a passer, 4 boxes
    hopping between neighbouring stopped cars.
  - Recall is LOW. The signature caught 1 of the 4 thefts in 16:32 (3952 only); 3907, 3928 and 4008 were missed.
    The true theft share is larger than 49 at 1600, by how much is unmeasured.
- Still tracks (path spans < 2 box widths, still.py): EB-right 18 (1600), 3 (1100), 0 (0700). Other cells at 1600:
  SB-right 26, WB-right 18, EB-left 17, EB-thru 12, SB-thru 12.

## What this does NOT explain (unproven)
- EB-right excess in EB-green minutes (+0.56/min at 1600). Not inspected.
- SB-thru at 1600: -84 net hides +119 / -203 per minute (histogram -13..+6). It looks like minute-boundary and
  platoon timing as much as missing cars; not inspected. SB-right +71 at 1600 is spread thinly (108 of 120 minutes
  within ±2).
- WB over-count (+41 to +60): never over by >= 3 in any minute, so a steady small excess. Not inspected.
- Whether the passer is ALSO counted on its own track (which would make each theft a true double), or whether its own
  track breaks. On 3952 the passer was a SB vehicle; its own count was not checked.

## What it points at (for the planner, not a decision)
This is tracking inside the box, not counting: per the operator rule, doubles are misses. A track holding a small
stationary far box is matched to a larger moving box when the passer covers it, probably through ByteTrack's
low-score or predicted-box association (the queued car's own detection disappears while it is covered). The
tracker's held-box guard (2026-09-15) covers recovery only, and THEFT_SPLIT covers a different shape (follow away,
slow at a small box, come back). The physical fact a fix can use without proportions: a stopped car cannot reach
full speed and double its image size in one frame.
Still tracks counted as turns are a separate, smaller leak in rescue_supports / branch1: a track whose whole path
spans under two box widths crossed nothing.

## ADDENDUM 2026-11-28 (later): where cam2 actually fails, and what will NOT fix it
Scripts: scripts/diag_cam2_eb_right/{ceiling,bins,bysrc,wide,worst,shift,sheet,phantoms}.py (read-only, sf0 DBs of 2026-11-21).
Stills: screenshots/cam2_phantoms_2026-11-28/ (local).

Bad news first:
- **Removing the diagnosed causes does not pass cam2.** Dropping every still track AND every theft-signature track
  (ceiling.py) moves approach 50.0 / 62.5 / 65.6 -> 65.6 / 68.8 / 71.9 and movement 86.0 / 89.1 / 78.0 -> 88.0 / 87.1 / 78.0.
  Even with the signature's low recall, the theft arm (docs/plan_far_queue_theft_2026-11-28.md) is not the path to 5/95 on cam2 alone.
- **No single counting path is the culprit** (bysrc.py): dropping any one posterior source / gate tag raises approach by
  at most ~12 points in one window and lowers it elsewhere. Most counts (and most excess) are ordinary full journeys.
- **The journey labels cannot see the over-count.** Most cam2 "phantoms" (29 on the two clips) are cars that finish after
  the clip ends (6773, 6737, 6805, 6801, 6822, 6790, 796: smooth real EB-left / WB paths), as Step 9.103 found.
  Inside labelled minutes we match labels within 1-3 per approach-minute.
- **Not a clock offset** (shift.py): shifting our timestamps by -60..+90 s, shift 0 is best or tied on all 11 windows.
  (Miovision's per-minute split differs from the labels — 16:50 EB labels 11 / Mio 3; 16:51 labels 12 / Mio 19 — but this
  washes out in 15-min bins.)

Where it fails (bins.py, approach level): almost every failing bin is an OVER-count on the two light approaches,
EB +5..+21 per bin in every window, WB +4..+16. NB passes; SB fails some bins (+11..+27 at 0700/1100).
EB per-minute (worst.py, 1600): +244 in over-minutes vs -126 in under-minutes; the over-minutes are packed with
28->26 / 28->27 / 28->29 full journeys from the far EB queue.

Seen on video (sheet.py): near-field WB queue at the left edge, big boxes (130-250 px): tracks hop between neighbouring
queued cars (6801 red car -> white SUV, 6798 pickup -> red car, 6790 parked silver car for 50 s then a far box).
Far EB queue: tracks sit 20-60 s on queued cars; their exits are smooth and look real.

Unproven / next: which extra EB/WB full journeys are doubles (one car, two tracks) vs hops vs real. The fastest test is
an operator-free look at every counted EB event in the 3 worst minutes (worst.py lists them: 17:14, 16:50, 16:37) -
26+12+12 events - classifying each as real / double / hop.

## ADDENDUM 2 2026-11-28 (evening): the worst-minute classification, and a reference question
Scripts (read-only, sf0 DBs): pairs, nested, seqdbl, cross, cycles, onset, sheet2, xsheet, paths .py in
scripts/diag_cam2_eb_right/. Stills: screenshots/cam2_worst_2026-11-28/ (local).

Bad news first:
- **Doubles and hops are NOT the bulk of the EB excess.** Counted tracks co-moving on one car (nested.py: overlap
  >= 0.7 of the smaller box for >= 0.5 s, both moving >= 1 width, offset steady): EB 3 / 6 / 13 per window against an
  EB excess of +83 / +72 / +118. Sequential fragment doubles (seqdbl.py: B born <= 3 s after A dies, at A's extrapolated
  position, same heading): EB 2 / 2 / 5. A tracking fix for doubles cannot pass cam2 EB.
- **The whole EB excess is EB-right.** EB thru+left, Mio vs ours: 347/337, 502/524, 950/968 (fine). EB-right:
  167/258, 351/397, 699/800.
- **0700: EB-right matches until 08:00, then Miovision drops 4x at the hour boundary.** Per 15-min bin, Mio/ours:
  07:00 27/30, 07:15 23/28, 07:30 36/40, 07:45 40/44 | 08:00 11/33, 08:15 8/22, 08:30 11/26, 08:45 11/35.
  No other Mio movement absorbs it (all 16 slots printed; Lights/Mediums/Trucks all drop together). In red minutes
  07:01-07:47 Mio and we agree (~49 vs ~47); from 07:49 Mio has 0 EB-right in almost every red minute, we have 1-5.
- The 7 post-08:00 extras inspected on video (9228, 9263, 9073, 9098, 9136, 9144, 9169): all are real vehicles that come
  from the far right on the W leg, (some wait ~20 s at the far corner), and leave along the S leg. onset.py: none sat
  still then jumped, no box-size jump at motion onset, no other track died on its box. No theft, no double.
  Whether they are EB approach right turns (Mio missed them, or right-on-red is excluded) or e.g. driveway traffic at
  the far corner that a stop-bar count would not include is NOT decidable from the data; it needs a person on the video.
- 1600, cycle 17:14 (+17 vs Mio): line-28 crossings (cross.py) come at 1.6-3.6 s headways per lane position, i.e.
  saturation flow of distinct cars; on video 1 co-moving double (9553/9550), 1 nested box (9569 in 9548), 1 still car
  (9502, counted motion_lane). The rest look like real distinct cars. Mio per-minute split (16+15 over 17:14-15
  against our 26+15) cannot be checked further without labels.
- Side finding (not EB): an SB car leaving over line 29 often gets a second, same-heading fragment counted 29>27
  (NB) or 29>28: 27>29 -> 29>27 is the top sequential pair (15 / 4 / 9). One instance seen: 9271 (29>28) on 9228's car.

Unproven: WB worst minutes not classified. 1100 (excess grows after 12:15) and 1600 bins not checked against the
0700 pattern.

What it points at: before any arm, an operator ruling on the reference. 2-3 minutes of video (08:31-08:33, cam2) counted
by hand for EB-right decides whether cam2 0700 EB is a tracking problem or a Miovision one.

## ADDENDUM 3 2026-11-28 (night): the EB-right excess is right-on-red, and our tracks do not change at 08:00
Scripts (read-only, sf0 DBs): movbins.py (per-movement 15-min bins), ebr_phase.py (EB-right split by EB phase),
ebr_permin.py (per-minute EB-right), ebr_origin.py (start/end/wait/source of EB-right tracks, match vs excess bins).

Bad news first:
- **Nothing here is a tracking cause.** No arm is proposed. The reference question is now sharper, not answered.
- **WB is not doubles either** (nested.py: co-moving WB doubles 4 / 2 / 1 vs WB excess +62 / +43 / +58). The WB excess
  is spread over every WB movement at +5..+10 % per bin (movbins.py), all three windows. Not classified further.

Findings:
- **The EB-right excess is in EB-red minutes.** Phase proxy: a minute is "red" when Miovision EB thru+left <= 2
  (those match ours, so the proxy does not lean on the disputed cell). EB-right Mio/ours:
  0700 07-08 red 57/61 (+4), green 69/81 | 08-09 red 7/64 (+57), green 34/52
  1100 red 88/130 (+42), green 263/267 (+4)
  1600 red 172/238 (+66), green 527/562 (+35)
  At 1600 the per-minute pattern alternates with the cycle: green minutes match (11/13, 12/11, 15/14), red minutes are
  0/5, 0/6, 1/6, 0/3.
- **Our EB-right population does not change at 08:00; Miovision's does.** Our red-minute EB-right is 61 in 07-08 and 64
  in 08-09; Miovision's is 57 then 7. The tracks counted in the post-08:00 excess bins start, end, wait and are decided
  exactly like those in the bins that match (ebr_origin.py, 0700: start x median 467 vs 490, y 121 vs 121; end x 117 vs
  98; duration 14 s vs 14 s; still 4 s vs 3 s; same mix of posterior sources). If the tracker were inventing ~20 cars
  a bin from 08:00, something in the scene or the tracks would have to change at 08:00. Nothing does.
- 1100/1600 excess bins have somewhat longer waits than matching bins (1600 still-time p90 19 s vs 9 s; more branch1 /
  rescue_supports). This is the only hint left of a queue-related tracking cause, and the ceiling test (Addendum 1:
  dropping theft-signature + still tracks) already bounds it at a few points of approach.

What it points at: the dispute is right-turn-on-red from the EB approach. Either Miovision under-counts / excludes
RTOR (consistently after 08:00 at 0700, partially at 1100/1600), or our red-phase EB-right tracks include vehicles
a stop-bar count rightly excludes (e.g. driveway traffic at the far corner). The hand count should therefore count
EB right turns made while EB is red, separately from those on green.
Unproven: everything above about which side is right. Journey labels (16:05-08, 16:50-53) agree with Miovision on
EB-right (15 vs 14, 10 vs 10) but contain few red-phase minutes.

## ADDENDUM 4 2026-11-28: operator hand count, 08:31:00-08:33:59 — Miovision under-counts EB right-on-red
Tool: frontend/handcount.html (Step 9.137), session cam2_ebr_083100; scored by scripts/diag_cam2_eb_right/handcount_compare.py.
| minute | Miovision | ours | hand red | hand green |
| 08:31 | 0 | 5 | 5 | 0 |
| 08:32 | 1 | 2 | 0 | 1 |
| 08:33 | 0 | 1 | 2 | 0 |
| total | 1 | 8 | 7 | 1 |
- The hand count is 8 (7 on red, 1 on green). Miovision has 1. Ours has 8. **This is a reference defect, not ours**: in this
  sample Miovision misses EB right-on-red after 08:00 (consistent with Addendum 3: Mio red-minute EB-right 57 -> 7 at 08:00
  while ours stays 61 -> 64).
- Car by car (press time vs our origin-crossing time, <= 4 s): 5 of 8 match (9136, 9144, 9169, 9203, 9263). 3 presses
  (08:31:22, 08:31:49, 08:33:42) and 3 of our events (9073 08:31:00, 9098 08:31:13, 9228 08:32:50) are unmatched at 4 s.
  The totals agree; whether the 3 + 3 are the same cars with a late or inferred timestamp (9098 rescue_supports,
  9228 branch1) or 3 misses + 3 false counts is NOT shown. Not yet checked on video.
- Unproven: one 3-minute sample, one counter. 1100 / 1600 red-minute excess (+42 / +66) are not covered; a 16:32 count
  (Mio 0, ours 6) would show whether Mio's RTOR under-count also explains 1600.
Consequence: cam2 0700 EB-right after 08:00 (~+75) should be treated as a Miovision defect when judging cam2; no tracking arm
follows from it.

## ADDENDUM 5 2026-11-28: the 3+3 are the same cars; event time is first sighting; WB is not phase-bound
Scripts (read-only): hc_cars.py (who is at the EB line at each press), handcount_compare.py (now matches on the exit-line
crossing), retime.py (re-times every event at its track's LAST origin-line crossing and rescores; PHASE=WB|EB adds the
red/green split both ways), phase_split.py (phase_split for any approach).

Bad news first:
- **Our event timestamps are not crossing times.** `timestamp_real` comes from `vehicle["origin_frame"]`, which is set when
  the origin is ASSIGNED (path-shape prefix match after 4-8 points, pipeline.py:1223; rescues stamp `start_frame`,
  :1530/:2152) - for a queued car that is its first sighting, up to minutes before it leaves the stop line. The comment at
  pipeline.py:2218 says the intent is the crossing. This is a production timing defect on every camera.
- **Fixing it does not fix cam2.** Re-timed at the stop-line departure, only 21 / 32 / 32 events change 15-min bin;
  cam2 movement / approach 5/95 86.0/50.0 -> 85.0/56.2 (0700), 89.1/62.5 -> 87.1/62.5 (1100), 78.0/65.6 -> 78.9/62.5 (1600).
- Addendum 3's WB red/green split was mostly this artefact (below). No tracking cause found; no arm.

Findings:
- **Hand count 08:31-08:33: all 8 presses are our 8 cars.** Matched on the exit-line crossing, 7 of 8 presses lead our
  track's exit crossing by 1.0-2.1 s (9073, 9136, 9144, 9169, 9203, 9228, 9263); per minute 5/1/2 = hand 5/1/2. The 8th car
  (press 08:31:27) is one car in two pieces: 9098 (queue fragment 08:31:10-15, x 524->431, never reaches a line, COUNTED
  by rescue_supports) and 9117 (starts 3 s later at x 420 where 9098 ended, makes the turn, DROPPED classifier_insufficient).
  Counted once, timestamped 14 s early. Not a miss, not a false count. The earlier "3+3 unmatched" was the comparator
  matching on the first-sighting timestamp.
- **WB excess is not right-on-red.** Stamped: WB-right red +28 / green -2 (0700), WB-thru red +20. Re-timed: WB-right red +7 /
  green +19, thru red +7 / green +11; 1100 and 1600 the same way. Queued WB cars first seen in a red minute were binned
  into it. Re-timed, the WB excess is spread over phases and movements: a uniform over-count of fully seen journeys
  (partial-track rescues are only 30 / 33 / 60 WB events against +62 / +43 / +58). Still unclassified.
- **EB-right red-minute excess survives re-timing** (+61 -> +71, +42 -> +32, +66 -> +72) while the control cells move as they
  should (0700 EB thru / left on red +30 / +45 -> +1 / +11). Addendum 3-4's right-on-red reading stands.
- Labelled clips, WB: 16:05 labels 7 = ours 7; 16:50 labels 13, ours 16 (+2 26->27, +1 26->29). Of the +3, two tracks end after
  the clip (6801, 6822: not phantoms); 6798 (n 22, rescue_supports) is a second id on a near-field van that 6801 also
  carries - one double. Too few to classify the window-level WB excess.
Unproven: which side is right on WB (no WB hand count yet); whether the timestamp fix helps the fleet (not run).

## ADDENDUM 6 2026-11-28: hand counts at 16:32 and 12:15 - at 1100/1600 the red-minute EB-right excess is OURS
Sessions cam2_ebr_163200 (presses 16:31:40-16:34:24, 24) and cam2_ebr_121500 (12:14:48-12:16:08, 8); handcount_compare.py now
takes [FROM TO] and aligns minute rows to whole minutes (the old code looked Mio up at the span's start SECOND and read 0).
Bad news first: **this reverses Addendum 4's generalisation.** Only the 08:31 sample shows a Miovision RTOR gap.
| minute | Mio | ours | hand |
| 16:32 (EB red) | 0 | 6 | 1 |
| 16:33 | 15 | 17 | 15 |
| 12:15 (red until ~:55) | 0 | 4 | 2 (both green, 12:15:56/58) |
- 16:32-16:34: 22 of 24 presses match our tracks (exit-line time, 1-2 s lag); 2 presses missed. 10 of ours unmatched, 7 of them inside
  the 66 s red gap 16:32:01-16:33:07 where the operator pressed nothing and Mio has 0: 3873 motion_lane, 3907, 3928 motion_lane,
  3952, 4008, 4014 rescue_supports, 4052 branch1. Four (3873, 3907, 3952, 4008) are FULL journeys: they cross the EB line's upper
  (far-road) end and then the exit line, running right-to-left along the far road (stills: paths.py study_1600 1488150 / 1488735).
  i.e. cross-street traffic moving while EB is red is being given origin 28 (EB) where the EB gate's far end reaches across the far
  lanes. The same shape is in the labelled-clip phantoms (16:05: 655, 686, 929) and in 27->29 labels counted as 28->29 (16:50: 689, 772).
- 12:15: the 2 unmatched (5566 motion_wait, 5606 branch1) are partial tracks with no exit crossing, in red.
- Where they really come from is NOT shown: SB-left is not under-counted (+4 / +0 / +12), NB-left is (-21 / -33 / -29). Needs the
  far-road tracks' full paths against all four gates (which leg's line do they cross before 28?).
Next: classify the 1600 red-minute EB-right tracks by where they are born and which gates they cross (far-road right-to-left vs EB
queue); if far-road traffic is the bulk, that is a tracking/origin cause -> one-page arm (no line redraws: solve in software).

## ADDENDUM 7 2026-11-28: the red-minute EB-right tracks take the TRUE EB-right path - geometry cannot separate them
Scripts (read-only): red_ebr_class.py WINDOW [R] [ALL] (every counted 28->29 in EB-red minutes: birth, gate-crossing order,
where along 28 it crosses, u=0 at (614,167), u=1 at (352,110)); ebr_labels.py (every 28->29 in the two labelled 1600 clips:
which label owns the track); zoom.py OUT WINDOW N tids (crops of the far corner along a track). Stills: screenshots/cam2_redebr/.
Bad news first:
- **Addendum 6's "far-road cross traffic over the far end of gate 28" is wrong as geometry.** The red-minute EB-right tracks
  cross 28 at the 28/29 corner (u 0.75-0.9, heading due left) and leave by 29 toward (60-170,105) - the same place and path as
  the operator's labelled TRUE EB-rights (labels enter 28 at (360-384,110-117), u ~0.85-0.93; true track 664 ends at (90,107)).
  1600: 238 red-minute EB-right events = 165 full journeys crossing 28 at the corner + 27 full at u<0.75 + 46 partials.
  1100: 130 = 106 corner + 9 + 15 partials. The excess (+66 / +42) is a minority hidden inside this shape: no line, side,
  heading or birth-place test splits it from real right turns. **No software arm can be written from geometry.**
- The labelled clips do not show the excess: 16:05 truth 15 / ours 14, 16:50 truth 10 / ours 11 on 28->29 (Mio 14 / 10).
  Their phantoms: 929 crosses after the clip end (not a phantom), 686 is the front piece of label 119's car (a double), 655
  unread. Labelled minutes are mostly EB green; the operator labelled one 28->29 in red 16:06 (at 16:06:00.0), ours 2.
- What the 16:32 cars ARE is still unproven. 3907 (zoom_3907.png): a dark car sits at the corner 16:32:02-12 while SB-thru
  traffic crosses in front, then moves left along the top into the S leg at 16:32:12-16 - it LOOKS like a right on red,
  yet the operator pressed nothing and Mio has 0. 4008 (zoom_4008.png): the box starts on a car in the static rows at the
  top right (they look like a parking lot), then sits on a moving car at the corner 2 s later - possibly an id jump.
Next: operator eyes on 16:32:00-16:32:40 at the top corner (3907, 4008, 3952): right turns from Town East, cars leaving
the corner lot, or a tracker id jump? Only that answer says whether this is a reference question, a lot-driveway rule, or
a tracking defect. Still pending: the confirming fleet on the promoted sf0 dumps (expect 91.88).

NOTE 2026-11-28 (after Addendum 7): the "pending confirming fleet" is NOT pending - it ran 2026-11-23 20:03 as stem sfdel
(runs/v2_week1/sfdel_fleet.log: study_* dumps, deleted-collapse code, 11 windows 91.88, every window identical to sf0). The
only backend change since af16001 is the hand-count router. No re-run. 16:32 cars, tracker rows only: no other track shadows
3907/3952/4008 while they move (max IoU 0.5 for <1 s), so not a double of a counted car; 3907 and 3952 sit 8-10 s at the
corner then turn left along the top; 4008 is born on static box 3971 (d 0). The corner (x 470-520, y 120-130) holds boxes static
12-32 s (3921, 3924, 3971). Operator clip: screenshots/cam2_redebr/corner_163200.mp4 (scripts/diag_cam2_eb_right/corner_clip.py).

## ADDENDUM 8 2026-11-28: operator re-count of 16:32 on the annotated clip; the corner-wait signature does not hold the excess
Scripts (read-only): corner_clip.py (annotated crop clip), ebr_wait.py WINDOW [R] (every counted 28->29: seconds still from
birth, born in the top row x 440-640 / y 100-145, split by EB red/green minute; plus the never-moving box population there).
Bad news first: **still no separable class, so still no arm.**
- Operator second pass, session cam2_look_163200 (on corner_163200.mp4 with 3907/3952/4008 highlighted): 16:32 = 1 (3878),
  16:33 = 16, the same as the first pass (1 / 15) and Mio (0 / 15). No press for 3907, 3952, 4008: by eye they are NOT EB rights.
  The operator gave no further class (lot / id jump / other movement).
- The "sits at the corner, then turns" signature is not the excess. Events still >= 5 s from birth, red vs green: 1600 38 vs 25
  (red excess +66), 1100 12 vs 20 (+42), 0700 13 vs 8. Born in the top row AND still >= 5 s: 15 / 5 / 4 red. Median still
  time is 1.2 s red vs 1.0 s green. Too few in red, and the same shape turns up in green.
- No parked lot in the tracks: no box in the top row sits still >= 120 s (max 106 / 42 / 51 s). But there is a churn of
  short still boxes (729 / 317 / 263 never-moving tracks, median life 1-3 s) - something there is re-born over and over.
Unproven: what 3907/3952/4008 are, and whether the churn of short still boxes feeds the 28->29 excess.

## ADDENDUM 9 2026-11-28: the top-row churn and id hand-overs do not carry the red EB-right excess - EB-right PARKED
Scripts (read-only): ebr_churn.py WINDOW [R] [LABELS] (is a counted 28->29 a still top-row box itself, re-born beside one, or
handed over from one), ebr_handover.py WINDOW [R] [SHOW] (a predecessor died <= 2 s / 20 px before the birth: its fate).
Bad news first: **negative both ways; nothing to build.**
- Churn: counted 28->29 tracks that come from the top-row still boxes, green vs red: 1600 37% / 30%, 1100 41% / 45%,
  0700 39% / 37%. Labelled clips: true 28->29 8/20 (40%), not-true 2/5 (40%). The "churn" is mostly the EB queue itself (a
  right-turner first seen standing in the queue): every right turn has it, so it cannot separate anything.
- Hand-overs are twice as common in red at 1600 (63/238 vs 72/562) and 0700 (29/125 vs 15/133), not at 1100 (17/130 vs 29/267).
  But the predecessor is mostly a DROPPED piece (no_origin / classifier_insufficient / derive_insufficient): the car is still
  counted once. Predecessors that were themselves counted (a possible double) in red: 10 / 3 / 9 - against excesses of +66 / +42 / +61.
- Ruling of this diagnosis: the red-minute EB-right excess is real (two operator hand counts at 16:32, one at 12:15), but no
  geometric, timing, wait, churn or hand-over signature in the tracks isolates it. EB-right is PARKED until a new instrument or
  a labelled red phase gives car-level truth for those minutes. Next: the WB over-count (+62 / +43 / +58, full journeys).

## ADDENDUM 10 2026-11-28: WB over-count, first pass - labels are clean, the excess looks like twin ids, unproven
Scripts (read-only): wb_labels.py [O=26] (every counted event from O in the two labelled 1600 clips: which label owns it),
wb_doubles.py WINDOW [O] [SHOW] (counted WB tracks whose box has IoU >= 0.3 with ANOTHER COUNTED track for >= 10 frames).
Legs: 26 WB, 27 SB, 28 EB, 29 NB. Stills: screenshots/cam2_redebr/pair_8443_8482.png.
Bad news first: **no arm yet; the double measure is not validated.**
- Labelled 1600 clips: WB labels 20/20 correct (7/7 at 16:05, 13/13 at 16:50). 6 "phantoms": 4 cross the exit after the clip
  ends (796, 6790, 6801, 6822: not phantoms). Real errors 2/20: 6798 (rescue_supports, 22 points) overlaps the correct
  6780 for 17 frames = a double; 6727 (motion_lane, h 17, far road (498,159)->(103,121)) given origin WB = wrong origin.
- Box-overlap pairs involving a counted WB track: 0700 75 pairs (73 WB events whose partner has the SAME movement), 1100 34 (25),
  1600 38 (22). Against excess +62 / +43 / +58: same-movement pairs could carry about half of 0700's excess, but only about 11 of 1600's.
- Cross-movement pairs include long ones (8443 26->28 with 8482 28->29, 100 frames; 13601 28->29 with 13608 26->29, 55;
  8443 with 8550, 52). Stills of 8443/8482: 8443 lives 70 s (17:06:01-17:07:11), from the near-left edge (parked car) to
  the far top-right corner; 8482 lives 34 s from the far right to the top-left parked rows. They look like long-lived ids
  jumping between cars, not one car counted twice. If true, ONE tracker defect feeds both the WB and the EB-right cells.
Unproven: whether the same-movement pairs are doubles or neighbouring queued cars (a short pair at IoU 0.3 can be two real
cars); whether long-lived wandering ids exist in volume. Next: (1) validate wb_doubles pairs against labels (pairs with both
ids owned by different correct labels = false doubles) and tighten the test; (2) count tracks that live >= 30 s AND travel
between far-apart regions (id-jump signature), per window, and see if they carry WB + EB-right excess.

## ADDENDUM 11 2026-11-28: twin ids and id jumps do NOT carry the WB over-count - no arm
Scripts (read-only): pair_validate.py (every counted-track overlap pair, IoU >= 0.3 for >= 10 frames, inside the two labelled
1600 clips, judged by which labels own the two ids), shadow.py WINDOW [FR=0.5] (a counted track sharing its box with ONE other
counted track on >= FR of its own frames), idjump.py WINDOW [J=0.6] (a frame step > J box widths, or area x2 with step >= 0.3 w;
plus tracks living >= 30 s; label judgement on 1600).
Bad news first: **neither lead is the bulk; no tracking arm.**
- The Addendum 10 pair test is mostly two real cars. Labelled clips, all movements: 19 pairs = 12 two different labelled cars,
  2 true doubles (6600/6609, 6731/15492), 5 with an unlabelled id (incl. the known double 6798 on 6780). IoU, duration and
  size ratio do not separate them. The 75/34/38 pairs of Addendum 10 are NOT doubles.
- The one separating feature seen: share of the shorter id's life spent on the other box (6798 0.77; every two-car pair <= 0.26).
  Shadows at 0.5: 18 / 4 / 6 counted events (0700/1100/1600) in all cells; WB 5 / 3 / 5 against WB excess +62 / +43 / +58.
- Id jumps: 1441 / 1161 / 1679 counted tracks have one, mostly NB-thru (small fast far boxes - physics, not id switches).
  Labelled clips: jumping tracks 77% correct vs 84% without - too weak. Long-lived (>= 30 s) tracks are queued cars (NB-thru
  29->27 waiting 40-70 s), labelled correct; 8 of their 9 "phantoms" end after the clip end (exit after the clip, not phantoms).
  8443/8482 look rare, not a population.
- What the WB excess is: a steady trickle, WB-right +26 / +20 / +32, WB-thru +18 / +16 / +13, WB-left +16 / +5 / +13; 115-120
  of 120 minutes within +-2 per cell. Labelled 6 minutes: ours = labels + 1, Mio = labels (2 errors: 6798 double, 6727 wrong
  origin) - about the window rate, but 2 cases cannot name a class.
Unproven: what carries the WB trickle. Next options (operator's pick): (a) no labels - WB-right excess by posterior source vs
SB-right / NB-right rates; (b) labels - a third labelled cam2 1600 clip or a WB-only event audit batch for car-level precision.

## ADDENDUM 12 2026-11-28: WB event audit wb1 - the operator sees thefts; a separating theft definition is NOT found yet
Scripts (read-only): wb_audit_sample.py (batch wb1: 45 counted WB events on the sf0 control, per window full right 4 / thru 3 /
left 3 + 5 partial, clip minutes avoided), wb1_jumps.py (per wb1 item, the two largest frame-to-frame jumps of its track:
step in box widths, area ratio, gap), size_theft.py W [R=4] [MINGAP=1] (counted tracks with an area change >= R between two
consecutive observations at gap >= MINGAP, plus lives >= 30 s, per cell; label judgement on study_1600).
Audit change: a 'theft' verdict (key 6: one id rides two vehicles) in event_audit.VERDICTS, audit.html and audit_report.py; the
server was restarted so it accepts it.
Bad news first: **no arm. The theft signature is the operator's first look, not a count; at writing 7/45 items are judged,
all 'correct' (6 WB-right, 1 WB-left), and no item carries the 'theft' verdict yet.**
- Operator on first look at wb1: "most are thefts" (the box jumps between cars); the E->N (WB-right) items are real and fine.
- The WB-left items show gap re-associations with an impossible size change: 138 (0700, 60 s life) w284 near -> w29 far after
  a 16-frame gap, area x478; 136 x123 after 46 frames; 152 x124 after 50; 167 x22 after 10 (167 lives 101 s). A car cannot
  change its distance to the camera ~10x in under 2 s.
- No threshold separates yet. Area >= 4x between observations (any gap) fires on ~18% of counted tracks and they are mostly
  correct (labels 54/68 at 1600): detection jitter and partial boxes make 4x common. Area >= 10x after a gap >= 2 frames fires
  on only 82 counted tracks at 1600 (WB 13) against WB excess +58: too narrow to be the bulk.
Unproven: that thefts carry the WB trickle at all; which physical quantity separates a theft from a partial box (size jump
after a gap, position jump, speed jump, a long parked life then motion). Next: when wb1 is judged, audit_report.py wb1, list the
'theft' items with wb1_jumps.py, find what they share, count it per window and cell (WB, EB-right) against Mio's excess and on the
two labelled 1600 clips; only if it carries the bulk, a one-page tracker arm (association gated by physically possible change),
judged on the chains (research_tracker_break.py), GPU only with operator go.

## ADDENDUM 13 2026-11-28: wb1 fully judged - 34/45 correct; the thefts are WB-left gate_full re-associations after a gap
Scripts (read-only): audit_report.py wb1, wb1_jumps.py, gap_theft.py W [G=8] (counted tracks with an internal gap >= G),
gap_size.py W [G=10] (per track, the max area ratio across its gaps >= G; per cell; label bins on 1600), wb1_reverse.py.
Page fix (Step 9.149): audit.html skipped 17 items - a clicked button kept focus and Space (play/pause) also clicked Next; the
page now blurs buttons, lists unanswered items ('Left:'), and stores an answer by item id. 15 answers 'wrong movement' with the
claimed legs re-saved were the operator reading the batch as E->N only; on asking, the movements are right - recoded 'correct'
(note on each answer).
Bad news first: **45 items is a small, path-stratified sample; the rates below are not cell rates and do not sum to Mio's excess.**
- 34/45 correct. full|- 16/16, exit_only|branch1 3/3. Errors: 5 theft (all full|gate_full: 136, 138, 152, 167 WB-left; 146
  WB-right), 4 not-in-intersection (154, 155, 157 WB-right partials at 1100, lives 1.2-4 s, near boxes w131-268; 172 WB-thru
  motion_ray), 2 wrong movement (142 motion_ray: true S->W; 158 motion_lane: true W->E, the one flipped car).
- By cell: WB-left 8/12 correct (4 thefts), WB-thru 11/14, WB-right 15/19.
- The 4 WB-left thefts share one physical impossibility: after a gap of 10-50 frames the id's box comes back x22-x478 in area
  (near w284 -> far w29 in 16 frames). Among the 45 items, "area >= 10x across a gap >= 10" picks those 4 and no correct item
  (the nearest correct ones: 148 x3.5 after 10, 166 x3.9 after 9). 146 (WB-right, x2.4 after 11) is not caught.
- Volume of that signature (gap_size.py, gap >= 10 and area >= 10x): all cells 79 / 28 / 68 counted tracks (0700/1100/1600),
  WB-left 14 / 5 / 4 against WB-left excess +16 / +5 / +13. On the labelled 1600 clips only 2 tracks carry it, both correct.
- A gap >= 10 alone is common (25-30% of counted tracks; queue occlusion) and only weakly worse on labels (65/86 correct vs 209/235).
Unproven: that a gap-size gate in the tracker removes these thefts without breaking real cars (2 labelled correct tracks carry the
signature); what the WB-thru/WB-right over-count is - the thefts do not carry it (WB-thru and WB-right errors here are partials).

## ADDENDUM 14 2026-11-28: the wb1 thefts are the TRACKLET LINKER joining two cars - not the tracker
Scripts (CPU, read-only): theft_pieces.py ITEM.. (which raw pre_sf0 tracker ids make up a counted lka2190b linked id),
theft_replay.py (tracker replay from the detection cache with match_log; did NOT reproduce the dump - not used),
link_scale.py W [min|ratio] (re-links the raw pre_sf0 dump with a changed join test; lists the joins it removes and the
1600 label owners of the families it breaks).
Bad news first: **every analysis since Addendum 10 read the LINKED dump (EJ.locate picks lka2190b_pre_sf0_*); the "gap
re-associations" are linker joins, not tracker associations. No arm run yet; the candidate below is unscored.**
- All 5 thefts are two raw tracker ids joined by the linker, and the raw tracker was right to break them: 136 = 10047
  (near w236-243, 6 rows) + 10055 (far w20, from f+53); 138 = 2638 (near w284-300) + 2650 (w5 at the left edge, from f+162)
  + 2719; 152 = 6676 (ends near w203) + 6712 (far w21); 167 = 2246 (w34->w92) + 2252 (far w21); 146 = 7433 (ends at the right
  edge (633,251)) + 7436 (born at (628,182)).
- Cause: tracklet_linker._link_cost measures the two-way prediction residual in box units s = mean(sa, sb). A near w284 piece
  joined to a far w5 piece gets s ~145 px, so a 200 px jump reads as ~1.4 box units and passes LINKER_RESID_BASE + PER_S * gap.
- Candidate "min": s = min(sa, sb). Refuses 4 of the 5 thefts (2246 then links to 2259), but removes 17-18% of all links
  (1385->1145, 1189->1017, 2068->1703) and breaks 8 families of label-correct cars on the 1600 clips - too blunt.
- Candidate "ratio" (no new constant): refuse a join when the scale ratio max/min exceeds 1 + LINKER_RESID_BASE +
  LINKER_RESID_PER_S * gap (the residual gate's own allowance, in box units). Refuses the 4 thefts at 0700/1100 (2246 at 1600
  re-links to 2259), removes 5-7% of links (1385->1285, 1189->1139, 2068->1968), and touches 6 families of label-correct
  cars on the 1600 clips (whether they stay correct needs the pass-2 replay).
Unproven: the count effect of either candidate (needs the arm: pass-2 replay of the 12 windows + journey labels); whether
146 (edge exit then a near-edge birth) needs its own rule; what 2259 is.

## ADDENDUM 15 2026-11-28: the scale gate is built (flag off, arm sg1 drafted); 146 is scale, 167 is a merged box, the WB-right "fragments" are trailers
Code (Step 9.152): backend/services/tracklet_linker.py _link_cost - THE SCALE GATE behind LINKER_SCALE_GATE (config, default 0):
refuse a join when max(sa,sb)/min(sa,sb) > 1 + LINKER_RESID_BASE + LINKER_RESID_PER_S * gap (no new constant). linker_signature()
carries the key only when ON (default lka2190b dumps keep their hash). 3 unit tests (test_tracklet_linker.py); full suite exit 0.
Plan: docs/plan_linker_scale_gate_2026-11-28.md (control sfdel 91.88 / 11 windows; arm stem sgone). NOT scored - needs operator go.
Scripts (CPU, read-only): towed.py W (counted tracks riding in lockstep with another track).
Bad news first: **the gate does not fix 167, and the trailers are not the WB-right excess (0700 only measured).**
- In-code gate = link_scale.py 'ratio' exactly: links 1385->1285 / 1189->1139 / 2068->1968 (pre_sf0 basis).
- 146 (7433 + 7436, 0700): IS scale. 7433 is a near car sliding out at the right edge (tail scale 111.6, boxes w250->w19 as it
  clips); 7436 a far w24 box born at (628,182). Ratio 6.40 > limit 2.66 -> refused. No edge rule needed.
- 167 (2246, 1600): NOT scale. Video: 2246 is ONE box over the ambulance + teal jeep (26 frames, w34->w145->w92), dies when the
  white pickup passes in front. Both vehicles have their own tracks (ambulance 2243 from f1466442, jeep 2250). Under the gate
  2246 links to 2259 instead of 2252: 2259 is a still far box (w16-22) beside the ambulance, ratio 3.81 < limit 4.64 at a 1.76 s
  gap. 2246 is a merged double box (tracker stacked-box guard territory), not a linker failure - no new rule.
- 154 / 155 / 157 (1100, 'not in intersection'): on video all three are TOWED TRAILERS - a boat trailer behind a white pickup
  (5153), a trailer carrying a police UTV behind a police SUV (920), a landscaping trailer behind a pickup (8239). The detector
  boxes the trailer/cargo as a vehicle; its track follows the tow vehicle and is counted as a second WB-right.
- Volume (towed.py: another track coexists >= 70% of the life, boxes touch within 0.25 box, offset drift < 0.5 box): 0700
  counted 5887, towed-like 30 (NBT 7, SBT 8, EBT 5, EBR 3, ...), WB-right only 1 (6187 with 6193), partner counted too in 27.
  So at 0700 trailers explain ~1 of the +26 WB-right excess. 1100 / 1600 not finished (stopped for the handoff; ~10 min each).
  Caveat: the test is a first cut - queue followers at a stop also touch with constant offset; the 30 are unjudged.
Unproven: the arm's count effect; towed volume at 1100/1600 and how many of the 30 are trailers vs queued pairs; what the
WB-right excess is.

## ADDENDUM 16 2026-11-28: the WB-right trickle is ONE VEHICLE, TWO BOXES - near-field cab/half boxes the twin dedup misses by a pixel constant, and towed trailers
Scripts (CPU, read-only): towed.py W [--list] (vectorised: 0700 in 12 s, was ~10 min; same 30 hits), towpair.py W T..,
rigs.py W [SH] [D] [--list CELL] (counted pairs of the SAME movement riding together), pairsheet.py W OUT a+b,.. (4 crops per
pair), pairfeat.py W a+b:tag,.. (the twin dedup's own measures), sim_twin.py W [--list] (COEXISTING_TWIN_DEDUP re-run on the
counted events WITHOUT its 35 px distance test: the NEW rejections, per cell vs Miovision, label owners on 1600),
wbr_permin.py [APP] [MV], trailer_feat.py W a+b:tag,.. Sheets: screenshots/cam2_wbr_rigs/.
Bad news first: **the fix found (arm tw1) carries only 11 / 4 / 8 of the WB-right excess +26 / +20 / +32, and it drops 6 real
cars of 57 judged. The trailers carry the rest of the disputed minute and have no rule yet. Nothing here is scored.**
- towed.py at 1100 / 1600: 34 / 51 towed-like counted tracks, WB-right 0 / 3. It misses the three audit trailers (154/155/157):
  a turning rig's offset rotates (drift 0.9-4.7 > 0.5). The towed.py hits are mostly cross-movement pairs - two cars, not rigs.
- rigs.py: WB-right same-movement riding pairs 15 / 14 / 14. On video (0700, all 15): 9 are ONE vehicle with two boxes (the
  whole pickup/SUV + a box on its cab or one half: 3889+3893, 4323/4325/4328 (three ids), 6187+6283, 7395+7396, 7640+7679,
  8380+8390, 10007+10058), 6 are a real queued follower.
- Why the shipped twin dedup misses them (pairfeat.py): every double has median IoU 0.28-0.48 (passes its IoU >= 0.2) but centre
  distance 44-78 px - over STITCH_STAT_DIST 35 px, a pixel constant that fails on any w200-350 near-field box. Every two-car pair
  had IoU 0.00-0.05.
- sim_twin.py (the dedup without the pixel test): new rejections 37 / 7 / 18, WB-right 11 / 4 / 8; they fall in cells we
  over-count (0700 NB-thru 11 vs +27, SB-thru 8 vs +73; WB-thru 3 vs +18). Labels: one victim in a clip - 6798 (1600 m50), the
  known double of 6780; 6780 stays correct. Judged on sheets, all 62: 51 one vehicle two boxes (semis cab+trailer, box trucks,
  pickups towing, near pickups/SUVs), 6 two real cars (9131+9135, 7394+7402, 2055+2082, 2162+2176, 13449+13608, 6710+6707), 2
  unsure (5422+5430, 14346+14344), 3 not viewed (WB-right 6276, 8105, 9238). The 6 real-car pairs sit at IoU 0.21-0.27, a band
  real doubles share (2408 0.21, 1837 0.25, 3294 0.24, 4414 0.21): no cut separates them; none proposed.
- Arm tw1 built: TWIN_DEDUP_SCALE_FREE (config, default 0) skips the pixel test in turn_merge.twin_track_dedup; 2 unit tests;
  plan docs/plan_twin_scale_free_2026-11-28.md. A deletion (one constant use), not a new rule. Needs operator go after sg1.
- Per minute (wbr_permin.py): the excess is a trickle - per-minute diff within -2..+4, 15-min bins +0..+7, in all three windows.
  Worst minute 1100 12:47 (ours 7, Mio 3), checked by eye (m1247.png + tw1100.png): the minute has 3 real WB-right vehicles -
  pickup 8191 towing a landscaping trailer, pickup 8253, white van 8259 towing an enclosed trailer. Mio 3 is right. Our extra 4
  are the two trailers, two ids each (8239 + 8241; 8261 + 8266). tw1 removes 8239 only (a trailer box sits BESIDE its tow
  vehicle, IoU ~0).
- Trailer vs queued follower (trailer_feat.py, 6 trailer pairs vs 5 queue pairs, small): trailers touch their tow (median edge
  gap -0.29..+0.29 box), the gap holds (p90-p10 0.42-0.88) and the trailer moves whenever the tow moves (speed ratio >= 1.3);
  followers' gap swings 1.9-8.7 and they sit still while the leader pulls away (ratio 0.06-0.38). A candidate separation,
  not a rule - it would need thresholds, and 6 trailers are too few.
Unproven: tw1's count effect on any camera (cams 1, 3, 4, 5 not looked at); whether the 6 real-car losses cost more than the
51 doubles gain on the labels (the labelled clips hold almost no near trucks); trailer volume per window; what the remaining
WB-right excess is after tw1 and trailers (0700 +15, 1100 +16, 1600 +24 left after tw1's simulated cut).
- Trailer volume, first cut (trailer_count.py: same movement, IoU < 0.2, edge gap +-0.5 box, gap spread < 1.0, speed ratio
  >= 0.7): 464 / 258 / 526 pairs, but NB-thru 194/89/157 and SB-thru 206/123/320 - far-field platoons (small cars bumper to
  bumper, moving together) carry the same signature. NOT specific; not a rule. WB-right 0 / 13 / 7 (1100 holds all three
  audit trailers and the 12:47 van trailer 8259+8261).
Next: (1) arm tw1 fleet + labels, after sg1, operator go; (2) trailer test: count rigs by the touching-and-moving-together
signature per window and cell, sheet 20 hits, compare with WB-right / SB-thru excess - only then a tracker or pass-2 arm.
