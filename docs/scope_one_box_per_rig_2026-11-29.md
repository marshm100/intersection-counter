# SCOPE — one box per rig (towed trailers counted twice) (2026-11-29)

Task #2 of the 2026-11-29 handoff. Read-only scoping; nothing built, no labels asked for yet.

## Bad news first
- **A fine-tune from yolo26s_ft2 would not test the trailer fix on the cameras that have the problem.** The
  production detections are a per-camera mix (plan_basis "ITEM 4"): cam1/cam2 yolo26l @ 1280, cam3 yolo26s_ft2
  @ 640, cam4/cam5 stock yolo26s @ 960. A model trained from ft2 swaps cam4's and cam2's whole detector, and both
  times that was tried it failed the fleet for reasons unrelated to trailers (arm d4, ft2 @ 640 everywhere: cam1
  0700 91.0 -> 66.7; arm p1, pseudo-labelled ft2 @ 1280: fleet -1.77, phantoms 30 -> 51). A trailer gain would be
  buried under the detector swap.
- **The existing 594 human-labelled frames do not settle what a rig looks like.** The v2 taxonomy says
  "pickup+trailer stays class 0" but not whether that is one box or two. Unchecked; a detector route must check
  it first (a two-box rig label teaches the bug).
- **The verifier embedding is not a trailer detector.** scripts/diag_rig/trailer_nn.py, cam4 0700, seeded with
  the 5 trailers judged on video (3186, 3301, 6268, 6358, 6593): leave-one-out ranks 174 / 316 / 1273 / 1582 /
  2992 of 4912 counted tracks. Trailers differ (enclosed, utility, flatbed, dump), and an identity embedding
  does not group them by kind.
- Volume is small and unmeasured beyond one window: ~5 trailers in 19 sampled minutes of cam4 0700, so roughly
  30 per direction per 2 h. Expected effect: a quarter to a third of cam4 0700's thru excess; unknown elsewhere.

## What the dumps can supply (measured)
- Candidate mining works as a RANKER: the verifier top 40 on cam4 0700 held about 5 new trailers (4320, 3429,
  4679, 5210, maybe 6248) plus the seed 6593, about 13% against a base rate near 1% (screenshots/
  rig_nn_cam4_study_0700.png).
- The lockstep pair filter (scripts/diag_cam4_0700/trailer_count.py) fires 475 times on cam4 0700, mostly close
  followers. Its rear members ranked by verifier similarity should beat either alone. Not measured yet.
- Every window has per-box verifier embeddings (study_*.ver1) and dumps, so labels can be yes/no on candidate
  crops, with the box label derived automatically (the union of the tow box and the trailer box).

## How many examples
- A crop classifier or detector head learning a NEW concept usually needs a few hundred instances. For
  reference, 347 articulated instances took FM 51 articulated recall from 22 to 56 of 102 (ft2 retrain).
- A towed trailer is seen for 2-10 s, so one trailer track gives 20-100 boxes, but they are highly correlated.
  Plan on TRACKS: about 100-150 trailer tracks, spread over cam2 and cam4 (and a few on cam1/cam5), and held out
  by window.
- Supply: about 60 per window on cam4 0700 by the sampled rate, so cam4's three windows plus cam2's three should
  hold enough. At about 13% precision, 100-150 positives means judging about 800-1,000 candidates as yes/no crops,
  roughly 30-45 min of operator time at 2-3 s a crop. Active ranking (re-seed with each batch's yeses) should cut
  that, which is unproven.

## Routes, recommended first
1. **Trailer box classifier ahead of the tracker (detector-agnostic).** Train a small crop classifier ("towed
   trailer / not") on the judged crops; at pass 1, a box classified trailer that sits directly behind another box
   is dropped before tracking (or merged into the tow box). It works on every camera's detector as is, so the
   arm tests only the trailer change. Cost: mining (mine), ~30-45 min yes/no (operator), training (minutes on
   the GPU), a pass-1 regen of the affected windows, then the fleet.
2. **Detector fine-tune with union-box rig labels.** Needs one fine-tune per production model (yolo26s for
   cam4/5, yolo26l for cam1/2), a relabel check of the 594 frames for two-box rigs, and full regen. It is the
   cleaner end state but it reopens the one-default detector question, which item 4 left unresolved. Not now.
3. Count-side merges: ruled out (operator, fix tracking not counts; LESSONS twin lines).

## Next step if the operator says go (route 1)
I build the candidate sheets (lockstep rear members, ranked by verifier similarity, cam2 and cam4 windows) as a
yes/no page, about 300 crops for the first batch. Nothing is asked for before that go.

## BUILT 2026-11-29 (operator go on route 1): the rig page, batch rig1
- scripts/diag_rig/mine_candidates.py BATCH [PER] [--dry]: per window (cam4 and cam2, 0700 / 1100 / 1600, on the
  ey2 default DBs) the lockstep pairs (233-569 per window), the REAR member ranked by verifier similarity to the 5
  seeds; top 50 per window -> 300 rig_items with a two-frame crop (front green, rear red) under
  data/projects/97a7849a/rig_labels/rig1/.
- Page /static/rig.html (T = trailer, V = own vehicle, U = unsure, arrows to move; resumes where left off).
  Tables rig_items / rig_answers (backend/database.py RIG_SCHEMA), backend/services/rig_labels.py,
  backend/routers/rig.py, tests backend/tests/test_rig_labels.py. Suite 1381 passing.
- Precision, eyeballed on the first 24 of cam4 0700 (screenshots/rig1_cam4_0700_first24.png): about 9-10 trailers,
  roughly 40% - pairing plus ranking beats ranking alone (13%). Unproven on cam2 and lower in each window's tail.
- NEXT after the answers: count trailers per window; train the crop classifier (rear-box crops, held out by
  window); re-seed and mine batch rig2 if positives are under ~100.

## rig1 ANSWERED 2026-11-29 (operator, 300 / 300): 70 trailer, 223 own vehicle, 7 unsure (23% trailer)
| window | trailer | vehicle | unsure |
|---|---|---|---|
| cam2 0700 | 12 | 37 | 1 |
| cam2 1100 | 16 | 30 | 4 |
| cam2 1600 | 8 | 42 | 0 |
| cam4 0700 | 18 | 30 | 2 |
| cam4 1100 | 15 | 35 | 0 |
| cam4 1600 | 1 | 49 | 0 |
- 70 is under the ~100 target, so mine batch rig2 (re-seeded with these 70) before training.
- cam4 1600 has 1 trailer in 50. Either PM-peak trailer traffic is genuinely rare there, or the 1600 lockstep pairs are
  dominated by dense-platoon followers that outrank trailers. Unchecked.
- The 223 "own vehicle" answers are the hard negatives: close followers that ride in lockstep. Keep them in training.

## rig2 MINED 2026-11-29: 308 items, 28 per window over 11 windows (cams 1-5), awaiting answers
- Re-seeded from rig1's answers: `SEED_BATCH=rig1 WINDOWS=1:study_1600,2:...,5:study_1600 mine_candidates.py rig2 28`.
  Every rear track judged in rig1 is skipped. cam1 1600, cam3 0600 and cam5 x3 are new, so they are held-out windows
  for the classifier.
- Ranker changed from the seed mean to a logistic regression on the rear-track verifier embedding (mean of up to 12
  boxes), fitted on rig1's 70 trailer vs 223 own-vehicle answers. Checked on rig1 first, held out by window
  (fit on five windows, score the sixth; scratch rank_check.py), on the lockstep candidates only:
  | window | trailers | AUC old seed | AUC trailer mean | AUC logreg | P@10 old / mean / logreg |
  |---|---|---|---|---|---|
  | cam2 0700 | 12/49 | 0.92 | 0.94 | 0.99 | 0.6 / 0.9 / 1.0 |
  | cam2 1100 | 16/46 | 0.68 | 0.72 | 0.86 | 0.7 / 0.7 / 1.0 |
  | cam2 1600 | 8/50 | 0.71 | 0.87 | 0.95 | 0.4 / 0.5 / 0.6 |
  | cam4 0700 | 18/48 | 0.47 | 0.85 | 0.91 | 0.5 / 0.8 / 0.9 |
  | cam4 1100 | 15/50 | 0.56 | 0.73 | 0.93 | 0.3 / 0.4 / 0.8 |
  | cam4 1600 | 1/50 | 0.67 | 0.67 | 0.65 | 0 / 0 / 0 |
- What this does and does not show: the verifier embedding of a whole track separates trailers from close followers
  WITHIN the lockstep-pair population, on windows it never saw. It is a track-level score on candidates already
  pre-filtered by pairing; the pass-1 rule needs a per-BOX score on every box behind another box, which is untested.
  rig2's precision will also be the first test on cams 1/3/5.

## BUILT 2026-11-29 (operator: "Yes, build it"): the pass-1 rule, flag OFF, and the trainer; NO model shipped
- Bad news first: **one box at a time, the verifier-embedding classifier is not precise enough to drive the rule.**
  scripts/diag_rig/train_trailer.py on rig1 (580 tracks, 16,277 boxes, 1,854 trailer boxes; up to 30 boxes per rear
  AND front track, the fronts as negatives because a tow called trailer would drop the pickup), logistic regression,
  held out by window, pooled:
  | box threshold | precision | recall | front (tow) boxes called trailer, of 8,213 |
  |---|---|---|---|
  | 0.50 | 0.32 | 0.73 | 1,254 |
  | 0.80 | 0.51 | 0.48 | 342 |
  | 0.90 | 0.64 | 0.36 | 155 |
  | 0.95 | 0.73 | 0.25 | 64 |
  | 0.98 | 0.82 | 0.12 | 19 |
  No threshold reaches 0.95. The track-level AUC 0.86-0.99 (rig2 MINED above) came from averaging a track's boxes;
  a single box is noisy. These denominators are the candidate pairs only; at pass 1 every adjacent box is exposed,
  so production precision would be lower still. No models/rig_trailer.npz saved; the flag cannot be turned on yet.
- Built anyway (the operator's go, and it is the same for any classifier that emits a box probability):
  backend/services/rig_trailer.py (TrailerModel, save/load, drop_trailer_boxes: drop a box with p >= thresh whose
  IoU < 0.2 and edge gap <= GAP box sizes to a box with p < thresh; boxes without an embedding never drop and never
  tow), config RIG_TRAILER_DROP (default OFF) / RIG_TRAILER_MODEL, wired in two_pass.run_pass1 after the pre-track
  NMS; the recipe key rig_trailer (model sha, thresh, gap) is in PASS1_RESUME_KEYS; meta rig_dropped counts drops.
  From cache only (needs the .ver1 sidecar). tests backend/tests/test_rig_trailer.py (11, one end to end through
  run_pass1). Suite 1392 passing.
- Next, in order: (1) rig2's answers roughly double the positives; re-run train_trailer.py --dry. (2) If the box
  curve is still short of the bar, the planned crop classifier on pixels (a small CNN on the rear-box crops) is the
  next feature, not more embedding tuning. (3) A per-track decision (mean box probability, which ranks well) is a
  different route: it acts after tracking, so it needs the operator's ruling against "fix tracking, not counts".

## BUILT 2026-11-29 (Step 9.168): the crop classifier on PIXELS, held out by window; NO model saved yet
- Bad news first: **recall per box is under half (0.43 at the 0.95 bar), so a trailer TRACK keeps most of its boxes.**
  Whether dropping 43% of a trailer's boxes stops it being tracked and counted is unmeasured; only the fleet and a
  frame sheet will say. Two held-out windows sit just under 0.95 on their own (cam2 1600 0.94, cam4 1100 0.92), and
  the "rand" negatives are UNJUDGED (some of the 10 called trailer may be real trailers the miner never paired).
- Crops: scripts/diag_rig/cut_crops.py (per judged window: up to 40 detector boxes per rear and front track, plus
  3,000 random boxes adjacent to another box and not on any lockstep rear track; square crop 2.2x the box's longer
  edge, 128 px, outside the box dimmed to 0.5 so the net knows which object it judges - a tow's crop shows its
  trailer too). Sample: screenshots/rig_crops_cam4_0700_sample.png. 38,361 boxes, 2,256 trailer.
- Net: backend/services/rig_crop.py, osnet_x1_0 from the local MSMT17 start (no download) + one logit, fine-tuned end
  to end (scripts/diag_rig/train_crop.py, 6 epochs, balanced batches, flip/brightness/shift). ~8-10 min per fold.
  Held-out probabilities: rig_labels/crops/heldout_p.npz. Log runs/rig_crop_cv1.log.
  | box threshold | judged P | R | +rand P | front (tow) boxes called trailer, of 10,359 | rand called, of 18,000 |
  |---|---|---|---|---|---|
  | 0.50 | 0.88 | 0.59 | 0.87 | 90 | 33 |
  | 0.90 | 0.92 | 0.52 | 0.91 | 47 | 18 |
  | 0.95 | 0.94 | 0.49 | 0.93 | 37 | 14 |
  | 0.98 | 0.96 | 0.43 | 0.95 | 20 | 10 |
  | 0.99 | 0.97 | 0.38 | 0.97 | 10 | 7 |
  At 0.98 per held-out window (box P / R): cam2 0700 0.97/0.65, cam2 1100 1.00/0.39, cam2 1600 0.94/0.53,
  cam4 0700 0.95/0.26, cam4 1100 0.92/0.38, cam4 1600 -/0 (1 trailer). Embeddings at the nearest precision: 0.82/0.12.
- Pass-1 path: a per-row sidecar <stem>.rig1/p.npy (scripts/build_rig_sidecar.py PROJ CAM VARIANT [MODEL]; scores
  only boxes within 1.0 box sizes of another; stamped with the model sha, refused at pass 1 on mismatch). The rule
  reads d["p_trailer"]; load_model on a .pt (+ .json thresh/gap) gives kind "crop"; the recipe records kind.
  Chosen over decoding at pass 1: built once per window, every arm regen stays from cache. 4 new tests; 1396 passing.
- NEXT: (a) rig2's answers (0/308 at commit) -> cut_crops.py for its 11 windows, re-run train_crop.py --dry on
  rig1+rig2 (cams 1/3/5 are then the first truly new cameras); (b) on the bar: train_crop.py without --dry (saves
  models/rig_trailer_crop.pt + .json, gap 0.5 must be added to the .json), build .rig1 sidecars, arm regen, fleet.

## ARM rg1 IN FLIGHT 2026-11-29 (Step 9.169): model saved, pass-1 regen running, fleet NOT yet run
- rig2 still unanswered (0/308), so the model is rig1-only: models/rig_trailer_crop.pt (sha 169254df7918, gitignored,
  local only) + .json {thresh 0.98, gap 0.5}. train_crop.py --reuse took rig1's held-out probabilities (same boxes)
  instead of re-fitting 6 folds (~54 min saved) and now writes gap itself. Log runs/rig_crop_fit1.log. Track-level line:
  only 9% of trailer tracks have a MEAN box probability >= 0.98.
- Regen: runs/rig1_arm/rg1_regen.sh (4 lanes; .rig1 sidecar per window, then retrack_default_tracker.py -> rg1_<variant>
  with RIG_TRAILER_DROP=1). Old rg1_ aliases from 2026-09 existed for cam4/cam5 1600: parquets checked byte-identical
  to study_*, so reuse is sound. Progress in runs/rig1_arm/all.log.
- First results, bad news first: **very few boxes dropped** - cam4 1600 31 boxes (~6 runs), cam5 0700 30 boxes (~12
  runs) of 0.5-0.7 M rows. On cam5 (UNSEEN camera) **2 of 5 zoomed drops are real vehicles** (an emergency vehicle's
  rear, a Jeep with a spare tyre; screenshots/rig_drops_cam5_0700_zoom.png). cam4 1600's 24 sampled drops are all
  trailers. At ~1-20 boxes per trailer a track survives the gap; expect the fleet near-neutral. Frame sheets:
  scripts/diag_rig/drop_sheet.py CAM VARIANT [N] [--list] (replays the rule offline from cache + sidecar).

## ARM rg1 RESULT 2026-11-29 (Step 9.170): letter PASS on the fleet, but the gain is IN-SAMPLE; held-out cameras -0.26. NOT shipped
Bad news first: **the model was trained on rig1 = cam2 x3 + cam4 x3, i.e. six of the eleven fleet windows.** Every
point of gain is on those six. On the five windows it never saw (cam1 1600, cam3 0600, cam5 x3) it is 0 / -0.3 / 0 /
0 / -1.0 = **mean -0.26**. On an unseen site, which the prime directive says is the deliverable, the measured
effect is zero or slightly negative. Wrong drops on video agree.
- Fleet (runs/rig1_arm/rg1_fleet.log, 0 FAILED): live 91.88 -> **92.44 (+0.55)**. Camera means cam1 94.70 -> 94.70,
  cam2 84.37 -> 85.30, cam3 93.50 -> 93.20, cam4 92.70 -> 94.23, cam5 97.10 -> 96.77. Worst window cam5 1600 -1.0.
  G-DEF-1 letter (fleet rises; no camera -1.0; no window -3.0): PASS, against 91.91 shipped as well.
- In-sample windows: cam2 0700 +1.0, 1100 +0.0, 1600 +1.8; cam4 0700 +2.5, 1100 +2.1, 1600 +0.0.
- Boxes dropped per window (drop_sheet.py): cam1 1600 160, cam2 0700 2491 / 1100 2968 / 1600 1175, cam3 0600 18,
  cam4 0700 554 / 1100 717 / 1600 31, cam5 0700 30 / 1100 125 / 1600 591. The training camera drops ~100x what
  an unseen camera does: the model recognises the trailers it was trained on, not trailers.
- Wrong drops on the 24-box sheets of the UNSEEN cameras (screenshots/rig_drops_cam*_study_*.png): cam1 1600 2 clear
  (black pickup, dump truck) + ~3 unclear; cam3 0600 ~5 of 18 (cars, pickups); cam5 1100 1 clear (work pickup)
  + ~5 unclear (edge slivers); **cam5 1600 ~11 of 24 boxes, 5-6 distinct vehicles: school bus nose at the frame edge
  (6 samples), motorcycle, pickup, box truck, dump truck** - that is the -1.0 window. cam5 0700 had 2 of 5 earlier.
  cam2 0700 (training camera) ~4 of 24.
- Verdict: do not ship. The letter was written for defaults trained on nothing; an arm with a learned model needs its
  score split by in-sample vs held-out windows, and held-out is the number that speaks for a blank site.
- What would change it: rig2's 308 answers (cams 1-5, 11 windows) widen the training set to the unseen cameras, then
  a leave-one-CAMERA-out fit scored only on the held-out camera's windows. Without that, any rg arm's fleet gain is
  partly memorisation of the six rig1 windows.

## rig2 ANSWERED + CAMERA-HELD-OUT FIT 2026-11-30 (Step 9.171): the per-BOX rule does not carry to an unseen camera; a per-TRACK decision does
- rig2 answered by the operator: 47 trailer / 253 own vehicle / 10 unsure (cam1 6/21, cam2 12/68, cam3 3/26, cam4 17/66,
  cam5 9/72). With rig1: 117 trailers (116 with crops), all 11 fleet windows. Crops re-cut for all 11 (74,023 boxes,
  3,629 trailer; runs/rig2_fit/cut.log).
- train_crop.py gained HOLDOUT=camera (each fold leaves out every window of one camera) and --save-folds
  (models/rig_trailer_crop2_no{cam}.pt + .json, gitignored). Log runs/rig2_fit/fit_cam.log; held-out probabilities
  data/projects/97a7849a/rig_labels/crops/heldout_p_cam.npz.
- **Bad news, per BOX (the grain RIG_TRAILER_DROP decides on), camera held out:** precision 0.95 needs threshold 0.999
  and then recall is **0.09**; at 0.98 it is P 0.90 / R 0.27; at 0.5 P 0.81 / R 0.43. The window-held-out 0.95 at
  0.43 of Step 9.168 was flattered by training on the same camera's other windows. At P 0.90 one drop in ten is a real
  vehicle, which is what the rg1 sheets showed on cam5. **Route 1 (drop single boxes at pass 1) is closed**: no held-out
  fleet regen was run, since 9% box recall cannot move a track.
- **Good news, per TRACK, camera held out** (the mean box probability over a lockstep rear track): AUC **0.979**
  (cam1 1.00, cam2 0.993, cam3 0.84 on 3 trailers, cam4 0.976, cam5 0.991). Track mean >= 0.5: 53 called, **53 trailers,
  0 wrong (P 1.00, R 0.46)**; >= 0.3: 73 called, 71 right (P 0.97, R 0.61). Unproven: this is measured on the MINED
  lockstep candidates, not every track that sits next to another; cam3 has only 3 trailers.
- What a per-track rule would be: after tracking, a rear track that moves in lockstep with a front track and whose
  mean trailer probability >= 0.5 is folded into its tow (one vehicle). It is a decision after tracking, so it needs the
  operator's ruling against "fix tracking inside the box, not count patches" before it is built.
