#!/bin/bash
# arm xe (EXIT_BY_END) 12-window fleet, 2026-12-03 (Step 9.206c): pass 2 only on the production dumps (the tracker is
# unchanged), against the same-day control sw1c; failing cells; dev journey labels sw1c vs xe. Rig fold as sw1c.
cd /c/dev/intersection-counter
PY=.venv/Scripts/python.exe; L=runs/v2_week1
export RIG_TRAILER_MODEL='models/rig_trailer_crop2_nocam{cam}.pt'
W=1:study_0700,1:study_1600,2:study_0700,2:study_1100,2:study_1600,3:study_0600,4:study_0700,4:study_1100,4:study_1600,5:study_0700,5:study_1100,5:study_1600
EXIT_BY_END=1 FLEET_STEM=xe FLEET_WORKERS=6 FLEET_ARMS=$W $PY -X utf8 scripts/fleet_flags.py > $L/fleet_xe.log 2>&1
echo "$(date +%T) xe fleet done"
$PY -X utf8 scripts/research_failing_cells.py xe > $L/failing_cells_xe.log 2>&1
$PY -X utf8 scripts/eval_journeys.py sw1c xe > $L/journeys_xe_dev.log 2>&1
echo "$(date +%T) ALL"
