# Arm rf1 — one count per rig, decided per TRACK (2026-11-30)

## 1. Requirement
- **Failure:** a towed trailer gets its own detector box, is tracked, and is counted as a second vehicle of the tow's
  movement. 117 trailer rear tracks judged on video by the operator (rig1 + rig2, all 5 cameras), each one an extra count.
- **Ruling:** operator 2026-11-30, asked whether to build a per-track rule after tracking against "fix tracking inside
  the box, not count patches": **"Yes, build it"**. Task #2 one box per rig, route 1 (pass-1 box drop) closed in Step 9.171.
- **Physics:** a trailer is a rigid body hitched to the tow: same path, same moment, fixed gap, never moving on its own.
  The classifier only says WHICH of a lockstep pair is the trailer; the lockstep itself is seen motion of that vehicle.
- **Raw video + calibration alone:** yes. The model is trained on dev labels once and ships as a file, like the detector.

## 2. Delete
- RIG_TRAILER_DROP (pass-1 box drop): config, the pass-1 hooks and .rig1 loader in two_pass.py, drop_trailer_boxes,
  the embedding-logreg model kind, scripts/build_rig_sidecar.py, scripts/diag_rig/train_trailer.py,
  scripts/diag_rig/drop_sheet.py, their tests. Camera-held-out box recall 0.09 at P 0.95: it cannot move a track.
- The lockstep test in scripts/diag_rig/mine_candidates.py moves into backend/services/rig_trailer.py (one copy).
- Add-back expected ~0 %.

## 3. Simplify
- Constants: the lockstep test's own (from mine_candidates, unchanged; not new), RIG_FOLD_P = 0.5 (track mean, from the
  camera-held-out curve: 53/53 right), RIG_FOLD_BOXES = 16 crops per rear track. Model threshold/gap files unused.

## 4. Accelerate
- Slowest stage: decoding the rear tracks' frames in pass 2 (up to ~2,200 rear tracks on cam3). Frames read in order
  (grab, not seek); per-track means cached per (window, model sha) so a fleet re-run decodes nothing.

## 5. Automate
- Nothing yet.

## Gate (declared before scoring)
- ARM rf1: RIG_TRACK_FOLD=1 with RIG_TRAILER_MODEL=models/rig_trailer_crop2_nocam{cam}.pt — every camera scored by a
  model that never saw it (the honest blank-site number). Base: the shipped default, live 91.88 / 91.91 (ey2).
- PASS: G-DEF-1 letter (fleet rises; no camera mean falls > 1.0; no window falls > 3.0) on held-out-camera models.
- Also: frame sheet of folded rear tracks on the unseen-camera-heaviest windows (cam3 0600, cam5 1600): count wrong folds.
- Known risks: the 0.5 line was set on the MINED candidates (ranked trailer-looking); the full lockstep population is
  ~10x larger and mostly real cars side by side or following. cam3 has 3 judged trailers.
- Ship model (if PASS + operator go): a fit on all 5 cameras.

## Review date
2027-02-28.

## BUILT 2026-11-30 (Step 9.172) - fleet NOT yet run
- backend/services/rig_trailer.py rewritten (lockstep_pairs moved in from mine_candidates.py, sample_boxes,
  iter_frames, score_tracks, rig_fold_pass); hook LAST in two_pass.run_pass2 after the mouth from motion
  (stats["rig_fold"]; cache <workdir>/rigfold_cam{cam}_{variant}.json). Config RIG_TRACK_FOLD (off), RIG_TRAILER_MODEL
  (may hold {cam}), RIG_FOLD_P 0.5, RIG_FOLD_BOXES 16.
- Deleted: RIG_TRAILER_DROP + pass-1 hooks + .rig1 loader + drop_trailer_boxes + emb model kind,
  scripts/build_rig_sidecar.py, scripts/diag_rig/train_trailer.py, scripts/diag_rig/drop_sheet.py, their tests.
  New: scripts/diag_rig/fold_sheet.py (dry run on a copy of ey2's DB + frame sheet). Suite 1392 passing.
- Dry runs on ey2 with held-out-camera models (fold_sheet.py): cam4 0700 475 pairs / 10 folds (42 s);
  cam3 0600 2231 pairs / **0 folds** (154 s); cam5 1600 853 pairs / 9 folds (52 s), **9 of 9 real trailers on video**
  (screenshots/rig_folds_cam5_study_1600.png). Small: ~10 folds per window will move the fleet by tenths at most.

## RESULT 2026-11-30 (Step 9.173) - arm rf1: letter PASS, NOT yet default (operator go needed)
- Fleet (runs/v2_week1/rf1_fleet.log, no FAILED), held-out-camera models: **91.91 -> 92.10** (live 91.88). Camera means
  cam1 94.70 / cam2 84.37 / cam3 93.50 unchanged, cam4 92.80 -> 93.50, cam5 97.10 unchanged. Only window moved:
  cam4 1100 93.6 -> 95.7 (+2.1); none worse. G-DEF-1 letter: PASS on every clause.
- Folds: 56 events removed vs ey2 (cam1 1600 5, cam2 0700 6 / 1100 5 / 1600 2, cam3 0 , cam4 0700 10 / 1100 15 /
  1600 1, cam5 0700 1 / 1100 2 / 1600 9) - exactly the 56 the dry-run sheets show.
- Frame sheets (screenshots/rig_folds_cam*_*.png, 10 windows) judged by eye: **56 / 56 rear tracks are real towed
  trailers, 0 wrong folds.** Two unclear single tiles checked on 6-frame strips (rig_fold_strip_cam4_study_1600_r768,
  _cam5_study_0700_r1926): both trailers. In a few pairs the "front" track is not the tow itself (a neighbour in
  lockstep) - harmless, only the rear event is removed and the rear is the trailer every time.
- Unproven: recall. 117 judged trailers on video vs 56 folds; the misses (cam3 especially, 2231 pairs / 0 folds) are
  not measured here. Small effect by design: most windows move by < 0.1 point.
- Ship model: models/rig_trailer_crop2.pt = fit on all 5 cameras (train_crop.py HOLDOUT=camera --reuse; gitignored,
  local, like the nocam models). Default ON (RIG_TRACK_FOLD=1, RIG_TRAILER_MODEL=models/rig_trailer_crop2.pt) only on
  the operator's go; the all-camera model itself was not fleet-scored (every window is in its training set).
- SHIPPED 2026-11-30 (Step 9.174): operator go "Ship it". RIG_TRACK_FOLD default ON, model models/rig_trailer_crop2.pt; a missing model or a fold failure skips the fold (stats['rig_fold'] state skipped/error), never stops the run. Fleet baseline 92.10.

## RECALL 2026-11-30 (Step 9.175) - where the missed trailers go
- BAD NEWS FIRST: one of the 56 shipped folds, cam4 1600 rear 768 (p 0.68), is labelled **vehicle** in rig_answers;
  on a 6-frame strip I read it as a cage trailer behind a dark SUV. The label is the ground truth until the operator
  re-judges it: shipped precision is 55/56 by label (48 labelled trailers + 7 unlabelled that look like trailers on the sheets).
- Of the 116 judged trailers in the 11 fleet windows, all are in lockstep pairs (the pairing loses none); **48 fold,
  68 score below 0.5**. The whole recall gap is the classifier's track mean (held-out-camera models, 16 boxes).
- Threshold sweep (held-out-camera p; 6800 scored rears, 116 judged trailer, 475 judged vehicle):
  0.5: 48 trailers / 1 vehicle / 56 rears folded · 0.4: 64 / 2 / 80 · 0.3: 75 / 3 / 109 · 0.2: 84 / 9 / 139 · 0.1: 94 / 12 / 178.
  Judged vehicles above 0.3: cam4 1600 r768 (0.68), cam4 1600 r4636 (0.45), cam5 0700 r5281 (0.34).
- NEXT: arm rf2 = the shipped default with RIG_FOLD_P=0.3 (env, held-out-camera models), fleet vs 92.10 + frame sheets of
  the ~24 unlabelled extra folds. The 0.3 line is read off the same labelled pool it is scored on: say so in the result.

## ARM rf2 2026-11-30 (Step 9.180) - line 0.3: letter PASS, frame check finds real vehicles dropped; NOT shipped
- Fleet (runs/v2_week1/rf2_fleet.log, no FAILED), held-out-camera models, RIG_FOLD_P=0.3: **92.10 -> 92.47 (+0.37)**.
  cam2 0700/1100/1600 +0.0/+1.0/+0.9, cam4 0700 +2.2, rest unchanged, none worse. Letter: PASS.
- BUT the frame sheet of the 26 extra folds without a trailer label (screenshots/rig_folds_rf2_extras.png): 17 trailers
  (one a van's ladder rack - a duplicate box), **7 real vehicles dropped** - a school bus (cam4 1600 r4636), a work truck
  (cam5 0700), labelled-vehicle cam5 0700 r5281, cars on cam2 1600 r12287, cam3 r48122, cam5 1600 r6293 and one dark car
  on cam2 - and 2 unclear. Precision of the extra folds ~44/53. The 0.3 line was read off the same labelled pool.
- The 5/95 score rises because the dropped real vehicles happen not to push a cell out of tolerance; deleting a school
  bus to gain a tenth is the rg1 lesson again. Recommendation: keep 0.5; operator ruling needed to ship 0.3.
- RULING 2026-11-30: operator "Keep 0.5" - RIG_FOLD_P stays 0.5; arm rf2 closed.
