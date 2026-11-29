# ARM ey1 — THE EXTENSION ENTRY YIELDS (cam4 driveway) — built, NOT shipped (2026-11-29)

## Bad news first
- First trial (cam4 0700 only, stem ey1, runs/v2_week1/ey1_cam4_0700.log): **86.4 -> 86.4**. 9 events changed. Three
  went NB thru -> EB left (345, 1517, 6204), the target fix; 1517 is a judged EB left on video at 07:26. Five NB
  lefts into the driveway were damaged: 1658 -> EB left, 3843 / 4329 / 4814 -> NB thru, 626 -> SB right. 1451, a
  judged EB left, is NOT fixed: its driveway crossing does not qualify. No fleet run yet.
- EB left on 0700 went 0 -> 4 (ref 15). NB left went 17 -> 12 (ref 20).

## Cause (from the video, scripts/diag_cam4_0700/drivesheet.py)
Every gate is lengthened by GATE_EXTENSION_MARGIN (0.25) at both ends. On cam4 the S line's top end (drawn to y 312)
reaches up to about y 272, across the driveway lane at y ~290. Cars leave the parking lot at the far left (x ~50),
drive along the driveway, wait at the mouth (x ~218) and pull out. Their first valid inward crossing is the S
EXTENSION, so the state machine (classify_pair, "inward while OCCUPYING: noise") takes S as the origin. An EB left
is booked as NB thru 35->33. Over three windows Miovision has EB 91, ours 16. Only one track in 0700 has
gate_origin 34.

## The rule (backend/services/entry_gates.py classify_pair + _on_drawn; config EXT_ENTRY_YIELDS, default OFF)
An origin witnessed only on its line's extension (projection outside the drawn segment) yields to a later inward
crossing of ANOTHER leg on that leg's DRAWN segment, before any exit. No new constants. Tests:
backend/tests/test_ext_entry_yields.py (3). Full suite 1377 passing.

## Next (refine, then fleet)
1. The NB-left damage looks like a driveway-line wobble: inward over 34, then out over 34. The yield makes origin =
   34, and the later 34 exit is then a same-leg exit that fails the u-turn test. Refinement, still with no
   constant: the yielding entry must not be undone by a later OUTWARD crossing of its own line before the exit.
   Check 1658 / 3843 / 4329 / 4814 / 626 against all_crossings and on video first.
2. Find why 1451 does not qualify (is its driveway crossing on the extension, or refused by the corner pair?).
3. Re-run cam4 0700, then 1100 / 1600 (EB ref 26 / 44). Then the full fleet (FLEET_STEM=ey2, never two fleets at
   once, never edit backend/ while one runs) against 91.88.

## ARM ey2 (refined) — cam4 three-window trial 2026-11-29: +0.10, none worse
- The ey1 "damaged NB lefts" 1658 / 3843 / 4329 / 4814 were NOT NB lefts: their tracks run parking lot (x 34-67)
  -> N exit (x 570-626), i.e. EB lefts the shipped default mis-booked as S->W (S extension in, W wobble out).
  ey1 classified all four 34->33 on the dump, but in the pipeline MOTION_QUALIFIED_EVIDENCE dropped the yielded
  origin of three: the car CREEPS over the W line from its wait at the driveway mouth (exit_only -> rescued as NB thru).
- Refinement (no constant): the yielded origin keeps the EXTENSION crossing's frame (the moment the car drove in);
  the drawn line names the leg and position. Same-leg W wobbles are still refused by the u-turn lane-shift test
  (position is the drawn crossing). Test test_yielded_origin_keeps_the_extension_moment; suite 1378 passing.
- 1451 (judged EB left) is a corner-pair problem, not this rule's: the car straddles the W line for 38 s, its two
  bottom corners cross 38 s apart, so pair_crossings refuses the crossing. Left alone.
- Trial (FLEET_STEM=ey2c4, runs/v2_week1/ey2c4_cam4.log, no FAILED): 0700 86.4 -> 86.7, 1100 93.6 -> 93.6,
  1600 98.1 -> 98.1. EB left 0700 0 -> 11 (ref 15), 1100 14 (ref 20), 1600 39 (ref 29). EB right still 1/1/4
  (ref 6/6/15) - not this rule.
- NEXT: full fleet, EXT_ENTRY_YIELDS=1 FLEET_STEM=ey2 FLEET_WORKERS=3, against 91.88; grep FAILED; ship on a
  fleet PASS with the operator's go (flip the config default, CLAUDE.md line).

### ARM ey2 FLEET VERDICT 2026-11-29: letter PASS (+0.03), awaiting the operator's go
- runs/v2_week1/ey2_fleet.log, 0 FAILED. Fleet 91.88 -> 91.91; cam4 mean 92.70 -> 92.80 (0700 86.4 -> 86.7);
  every other window +0.0. No camera or window worse.
- Events changed vs sfdel: cam4 12 / 13 / 32; cam1 1600 6, cam2 1100 1, cam3 1; all others 0. The rule fires
  almost only where a line extension crosses a driveway.
- cam4's three windows ran in 10-18 s: a pass-2 reuse of the ey2c4 trial DBs (same code, same flags, no backend
  edit between). Valid reuse, not the tw3 trap. The other 8 windows ran in full (6-48 min).
- Journey labels: identical, 365 / 419 both, no discordant vehicle. Blind to the arm (no driveway cars labelled).
