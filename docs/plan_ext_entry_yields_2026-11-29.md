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
