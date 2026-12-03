#!/bin/bash
# arm of1 (TRACKER_OWNER_FIRST) stage 1, 2026-12-02: cam2's three windows re-tracked with owner-first ON (swap back OFF,
# the default); cam2-only fleet of1 on the of1_ dumps against the same-day control sw1c; failing 5/95 cells; queue-theft
# census + chains + thefts on each window. Rig fold on held-out-camera models, as sw1c.
cd /c/dev/intersection-counter
PY=.venv/Scripts/python.exe; L=runs/v2_week1
export RIG_TRAILER_MODEL='models/rig_trailer_crop2_nocam{cam}.pt'
rt() { TRACKER_OWNER_FIRST=1 $PY -X utf8 scripts/arm_retrack_alias.py 97a7849a 2 $1 of1 > $L/of1_retrack_2_$1.log 2>&1; echo "$(date +%T) retrack cam2 $1: $(tail -c 160 $L/of1_retrack_2_$1.log)"; }
rt study_0700 & rt study_1100 & rt study_1600 & wait
FLEET_STEM=of1 FLEET_WORKERS=3 FLEET_ARMS=2:of1_study_0700,2:of1_study_1100,2:of1_study_1600 $PY -X utf8 scripts/fleet_flags.py > $L/fleet_of1_cam2.log 2>&1
echo "$(date +%T) of1 cam2 fleet done"
$PY -X utf8 scripts/research_failing_cells.py of1 of1_ > $L/failing_cells_of1.log 2>&1
for v in study_0700 study_1100 study_1600; do
  w=${v#study_}
  $PY -X utf8 scripts/research_queue_thefts.py 97a7849a 2 of1_$v > $L/research_qthefts_of1_cam2_$w.log 2>&1 &
  $PY -X utf8 scripts/research_tracker_break.py timeline_all of1_$v 97a7849a 2 > $L/wb_of1_cam2_$w.log 2>&1 &
  $PY -X utf8 scripts/research_thefts.py 97a7849a 2 of1_$v --no-stages > $L/thefts_of1_cam2_$w.log 2>&1 &
  wait
done
echo "$(date +%T) ALL"
