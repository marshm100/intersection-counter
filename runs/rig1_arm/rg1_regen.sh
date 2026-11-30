#!/bin/bash
# arm rg1 (Step 9.169): .rig1 sidecar per fleet window, then pass-1 re-track with RIG_TRAILER_DROP=1 into rg1_<variant>.
cd /c/dev/intersection-counter
PY=.venv/Scripts/python.exe; L=runs/rig1_arm
export RIG_TRAILER_DROP=1 RIG_TRAILER_MODEL=models/rig_trailer_crop.pt
one() {
  c=$1; v=$2
  $PY -X utf8 scripts/build_rig_sidecar.py 97a7849a $c $v models/rig_trailer_crop.pt > $L/side_${c}_$v.log 2>&1 || { echo "$(date +%T) cam$c $v SIDECAR FAILED" >> $L/all.log; return; }
  $PY -X utf8 scripts/retrack_default_tracker.py 97a7849a $c $v rg1 > $L/retrack_${c}_$v.log 2>&1
  echo "$(date +%T) cam$c $v exit $?" >> $L/all.log
}
lane() { for w in "$@"; do one $w; done; }
lane "3 study_0600" "2 study_1600" "5 study_1600" &
lane "2 study_0700" "4 study_0700" "5 study_1100" &
lane "2 study_1100" "4 study_1100" "1 study_1600" &
lane "4 study_1600" "5 study_0700" &
wait; echo "ALL DONE" >> $L/all.log
