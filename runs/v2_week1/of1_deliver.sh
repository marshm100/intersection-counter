#!/bin/bash
# arm of1 stage 2, 2026-12-02 (operator: "Run stage 2"): of1 re-tracks of the 9 windows that have none (cam2's three
# exist from stage 1); of1 fleet on all 12 of1_ dumps; failing 5/95 cells; dev journey labels sw1c vs of1. Control is
# sw1c (same day, same environment, production dumps unchanged since). Rig fold on held-out-camera models, as sw1c.
cd /c/dev/intersection-counter
PY=.venv/Scripts/python.exe; L=runs/v2_week1
export RIG_TRAILER_MODEL='models/rig_trailer_crop2_nocam{cam}.pt'
W=1:study_0700,1:study_1600,2:study_0700,2:study_1100,2:study_1600,3:study_0600,4:study_0700,4:study_1100,4:study_1600,5:study_0700,5:study_1100,5:study_1600
rt() { TRACKER_OWNER_FIRST=1 $PY -X utf8 scripts/arm_retrack_alias.py 97a7849a $1 $2 of1 > $L/of1_retrack_$1_$2.log 2>&1; echo "$(date +%T) retrack cam$1 $2: $(tail -c 120 $L/of1_retrack_$1_$2.log)"; }
rt 1 study_0700 & rt 1 study_1600 & rt 3 study_0600 & rt 4 study_0700 & rt 4 study_1100 & wait
rt 4 study_1600 & rt 5 study_0700 & rt 5 study_1100 & rt 5 study_1600 & wait
FLEET_STEM=of1 FLEET_WORKERS=6 FLEET_ARMS=$(echo $W | sed 's/:/:of1_/g') $PY -X utf8 scripts/fleet_flags.py > $L/fleet_of1.log 2>&1
echo "$(date +%T) of1 fleet done"
$PY -X utf8 scripts/research_failing_cells.py of1 of1_ > $L/failing_cells_of1.log 2>&1
$PY -X utf8 scripts/eval_journeys.py sw1c of1:1=of1_,2=of1_,3=of1_,4=of1_,5=of1_ > $L/journeys_of1_dev.log 2>&1
echo "$(date +%T) ALL"
