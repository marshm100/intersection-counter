# ARM sg1 — the linker's scale gate (2026-11-28)

RESULT 2026-11-28: **FAIL - not shipped, LINKER_SCALE_GATE stays off.** Re-run (runs/v2_week1/sgone_fleet.log, 3 workers, 0 FAILED,
fresh per-stem DBs): fleet 91.88 -> 91.37 (-0.51); cam2 mean 84.37 -> 82.80 (-1.57, over the 1.0 bar); cam5 97.10 -> 96.80;
cams 1/3/4 identical. Windows: cam2 0700 -2.2, 1100 -0.9, 1600 -1.6, cam5 0700 -0.9, the rest +0.0. Labels (eval_journeys
sfdel sgone): 365 -> 366 of 419, only-ctl 1 (cam3) / only-arm 2 (cam2 1, cam3 1), p = 1.0; phantoms 28 -> 31 (cam3 9 -> 12),
cam3 31->30 cell 48 -> 53 against truth 39. Reading: refusing the ~5-7 % of cam2 links costs more count accuracy than the
thefts it stops - the refused joins are mostly real cars, as the bad-news list warned. (Earlier: first run VOID on a
mid-fleet backend edit, LESSONS 2026-11-28.)
Acts on docs/diag_cam2_eb_right_2026-11-28.md Addenda 13-15. Form: docs/ARM_TEMPLATE.md.

## Bad news and what is unproven (read first)
- **The CPU evidence is on the old basis.** link_scale.py / Addendum 14 re-linked `pre_sf0_*` (the collapsed basis renamed
  aside 2026-11-23); production is `study_*` (sf0). The two differ by 0.01-0.5 % of events (plan_twin_fracture RESULT arm F).
  The fleet below runs on production dumps, so its numbers are the real ones.
- **It cuts 5-7 % of all cam2 links** (1385 -> 1285, 1189 -> 1139, 2068 -> 1968; reproduced in code with the flag, identical).
  Only 5 of those ~250 refused joins have been seen on video (the wb1 thefts). The rest are unjudged; some will be real cars
  whose box changed size fast (edge clipping, a car turning broadside). 6 families of label-correct cars on the 1600 clips are
  touched - whether they stay correct is what the label run decides.
- **It does not fix item 167.** Under the gate 2246 (a merged box over an ambulance + jeep, 26 frames) re-links to 2259, a
  still far box beside the ambulance (ratio 3.81 under the 4.64 allowance at a 1.76 s gap). See Addendum 15.
- **WB-right is not what this arm moves.** The wb1 thefts are WB-left (+16/+5/+13 excess, 14/5/4 tracks carry the
  signature). The WB-right excess (+26/+20/+32) is a different leak (Addendum 15: towed trailers among it).
- Unproven: the count effect on any camera; the effect on cams 1, 3, 4, 5 (never looked at).

## 1. Requirement — question it
- **Failure:** wb1 audit (45 counted cam2 events, operator-judged): 5 thefts, all linker joins of a near big piece to a far
  small piece (136, 138, 152, 167 WB-left; 146 WB-right). Addendum 14.
- **Owner:** operator wb1 verdict ("most are thefts", Step 9.147); memory "fix tracking inside the box, not count patches";
  CLAUDE.md prime directive (accuracy, raw video + calibration alone).
- **Physics:** a vehicle's image scale cannot jump by several times across a sub-second gap. The residual gate already
  allows 1 + LINKER_RESID_BASE + LINKER_RESID_PER_S * gap box units of movement; the same allowance bounds the scale ratio.
  If we do nothing: two cars keep being counted as one journey, one of them with the other's movement.
- **Raw video + calibration alone?** Yes. It reads only the two pieces' own boxes.

## 2. Delete — before adding
- Nothing deleted yet: the gate is behind LINKER_SCALE_GATE (default 0). If it ships, the flag is removed and the gate
  becomes unconditional (one code path, no flag). Candidate for deletion in the same ship: none found - THEFT_SPLIT catches a
  different shape (follow away, slow, come back, no jump) and has its own labels (ts1).
- Add-back: n/a (adds one comparison, no constant).

## 3. Simplify
- No new constant: it reuses LINKER_RESID_BASE and LINKER_RESID_PER_S. `allow` is now computed once in _link_cost and used by
  both the scale gate and the residual gate.
- linker_signature() carries LINKER_SCALE_GATE only when ON, so the default's `lka2190b_*` dumps keep their hash and the
  arm writes its own `lk<sig>_*` linked dumps.

## 4. Accelerate
- Slowest stage: pass 2 over 11 windows (fleet ~1 h with FLEET_WORKERS). No pass 1 / re-track needed: the linker runs in
  pass 2 from the existing study_* dumps. Labels: eval_journeys reads the arm's DBs, minutes.

## 5. Automate
- Nothing yet.

## Gate (declared before scoring)
- ARMS: control = sfdel (study_* dumps, current default, fleet 91.88 over the 11 default windows, runs/v2_week1/sfdel_fleet.log);
  arm sg1 = default + LINKER_SCALE_GATE=1. Commands:
  `LINKER_SCALE_GATE=1 FLEET_STEM=sgone FLEET_WORKERS=4 .venv/Scripts/python.exe -X utf8 scripts/fleet_flags.py`
  (stem without underscore, LESSONS 2026-11-21), then `eval_journeys.py sfdel sgone` car by car.
- SCORE: fleet mean over the 11 windows + per camera + per window + per-vehicle labels (never totals alone).
- PASS: fleet rises; no camera mean falls > 1.0; no window falls > 3.0; labels none worse (McNemar not against the arm).
- Also report: cam2 WB-left per window vs Miovision; the 6 label-correct 1600 families the gate touches, each outcome.
- Known risks: real-car splits where a box was edge-clipped (the near-left and right edges of cam2); cam3/cam4 far fields.
- Verify the scorer reads FRESH DBs (print mtimes), LESSONS 2026-10-15.

## Independent review
`/review-arm docs/plan_linker_scale_gate_2026-11-28.md` after the result.

## Review date
2027-02-28.
