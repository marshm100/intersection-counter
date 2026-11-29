# ARM tw3 — the twin dedup's 35 px test OR containment (2026-11-28)

RESULT 2026-11-28: **letter PASS, sheets mixed - NOT shipped. Operator ruling 2026-11-29: "Hold, don't ship"; TWIN_DEDUP_CONTAIN stays off.**
Fleet (runs/v2_week1/twthree_fleet.log, 3 workers, 0 FAILED, fresh DBs 20:42-21:03): 91.88 -> 92.17 (+0.29); cam2 84.37 ->
84.70, cam4 92.70 -> 93.43, cams 1/3/5 identical; windows cam4 0700 +2.2, cam2 0700 +1.0, the rest +0.0 - none worse. (Same
numbers as tw1 to the decimal: checked, not a cache hit - tw3's rejections are a strict subset of tw1's and the window
scores land on the same values.) Labels (eval_journeys sfdel twthree): identical, 365/419, 0/0 - blind.
Changed events vs sfdel: 86 new rejections, 0 GIVEN BACK (sim said 85/0): cam1 6; cam2 34 / 6 / 14; cam3 6; cam4 2 / 0 / 7;
cam5 5 / 4 / 2 (tw1: 117).
FRAME SHEETS (screenshots/tw3_sheets/cam{1,3,4,5}.png, every new rejection on cams 1/3/4 and 10 of cam5's 11 = 31):
one vehicle 20 (rigs, trailers in tow, flatbeds, mixer, cab+box, SUV in two boxes), TWO REAL VEHICLES 7 (cam3 38335,
48864; cam4 1503, 2667; cam5 4000, 409, 4236), unsure 4 (cam1 7269 and cam5 3644 - the victim id starts on a separate car
and jumps onto the truck; cam3 38265; cam5 3163). Real-car rate 7 of 31 (23 %) vs tw1's 12 of 38 (32 %): fewer, but about
1 in 4 still - not "clearly fewer" by rate. cam2 (54 new) not sheeted here; tw1's cam2 sheets had 6 real-car pairs in 62
and the known one 6707 is in tw3's set.
Reading: the 35 px OR containment test keeps every shipped catch and the fleet likes the 86, but 0.65 containment still
admits a car beside or behind a truck (48864 inside a FedEx box, 409 a dark SUV in front of a dump truck, 4236 a car
behind a sedan) - containment of the smaller box cannot tell "part of" from "in front of / behind". The +0.29 is
cam4 0700 (2 events, both right) and cam2 0700 (34 events).
First fleet VOID (runs/v2_week1/twthree_fleet_VOID_cachehit.log, outputs in void_twthree_cache/): pass 2 reused arm tw2's
cached working DBs because its reuse key did not hash turn_merge.py; windows ran in 3-11 s and the DBs equal tw2's event
for event. Fixed in this arm (two_pass.flags_fingerprint hashes every backend/services module + config.py); re-run.
Follows arm tw2 (docs/plan_twin_contain_2026-11-28.md: containment as a REPLACEMENT for the 35 px test, fleet -0.72, gave
back 484 shipped rejections for 95 new). Flag TWIN_DEDUP_CONTAIN reused (its meaning is now tw3's; tw2 is not reachable).
Form: docs/ARM_TEMPLATE.md.

## Bad news and what is unproven (read first)
- **The 0.65 cut is still tw2's fitted constant** (32 judged tw1 pairs of cams 1/3/4/5; cam2 held-out). On those sheets it
  still drops 3 of 12 real cars (38335 0.99, 48864 0.95 - a car tucked behind a truck's box; 1503 0.72). Expect real-car
  drops among the new rejections; the gate asks for clearly fewer than tw1's 12 of 38, not none.
- **The labels are blind** to this rule (tw1 and tw2 both moved 0/0); the frame sheets are the real judge.
- Towed trailers that ride BESIDE the tow stay double counted (not contained).
- Pairwise the arm's test is a superset of the shipped one, but the dedup is greedy (a dropped event is skipped as a later
  candidate), so giving back is possible in principle; measured before the fleet (below), not assumed.

## 1. Requirement — question it
- Same failure and owner as tw1/tw2: one vehicle with two boxes counted twice; COEXISTING_TWIN_DEDUP (shipped 2026-08-27,
  KEEP trial 2026-11-21 fleet -1.71 off). tw2 proved the shipped pixel test's catches are right (giving them back cost
  -0.72); tw1 proved the pixel test misses near-field cab/trailer sub-boxes that sit 44-121 px off centre.
- Physics: a sub-box of one vehicle lies inside that vehicle's box whatever its image size. Raw video + calibration alone:
  yes, dump boxes only.

## 2. Delete
- Deleted: pass 2's hand-kept list of three hashed module sources (entry_gates, tracklet_linker,
  mouth_from_motion) in two_pass.flags_fingerprint - replaced by every backend/services module + config.py.
- The 35 px test stays (tw2 measured its value). tw1's flag already gone. If tw3 ships, the
  flag goes (containment always on as the second way in). Add-back: tw2 cut the pixel test and had to add 100 % back.

## 3. Simplify
- One constant added on top of the shipped test (TWIN_CONTAIN_MIN, reused from tw2). No new stage.

## 4. Accelerate
- scripts/diag_cam2_eb_right/sim_tw3.py re-runs the real twin_track_dedup on copies of the tw0 fleet DBs (twin dedup off)
  in both modes and diffs against sfdel: reproduces the control, then gives new and given-back per window, in minutes
  instead of a fleet. It is the check tw2 skipped.

## 5. Automate
- Nothing.

## Pre-fleet sim (sim_tw3.py, filled in before the fleet)
- Rule alone (arm vs shipped mode, both replayed on the same tw0 copies): **85 new rejections, 0 given back** - cam1 6;
  cam2 34 / 6 / 14; cam3 5; cam4 2 / 0 / 7; cam5 5 / 4 / 2.
- Against the sfdel fleet DBs: 88 new, 9 given back (cam3 8, cam2 0700 1) - but the shipped-mode replay itself differs
  from sfdel on 64 events (cam3 28, cam2 1600 15), so the tw0 basis is not an exact pre-twin sfdel; the 9 are basis
  noise, not the rule. The fleet is the real measure.
- Known real cars among the new: cam2 6707, cam3 48864, cam4 1503 (tw1/tw2 sheets). Known one-vehicle among the new:
  cam1 3687, 6092, 6529, 8685; cam3 7785, 9438, 25885, 38265; cam4 220, 5563, 731, 3696, 4116, 5808; cam5 3644, 4915.

## Gate (declared before scoring)
- control = sfdel (91.88, runs/v2_week1/sfdel_fleet.log).
  `TWIN_DEDUP_CONTAIN=1 FLEET_STEM=twthree FLEET_WORKERS=3 .venv/Scripts/python.exe -X utf8 scripts/fleet_flags.py`
  run ALONE; grep the log for FAILED first; check per-stem DB mtimes; then `eval_journeys.py sfdel twthree`.
- PASS: fleet rises; no camera mean falls > 1.0; no window falls > 3.0; labels none worse.
- AND: twsheet.py frame sheets of 10 changed events per camera on cams 1/3/4/5 (seed 0), judged one vehicle vs two real
  cars by eye; two-real-car drops clearly fewer than tw1's 12 of 38.
- Ship only on operator go.

## Review date
2027-02-28.
