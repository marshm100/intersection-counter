#!/bin/bash
# arm qc2 (QUEUE_CUT + QUEUE_RELINK) stage 1, 2026-12-03: pass 2 only (the cut is in the linker), cam2's three production dumps,
# against the same-day control sw1c; failing cells; cell flips. Rig fold on held-out-camera models, as sw1c.
cd /c/dev/intersection-counter
PY=.venv/Scripts/python.exe; L=runs/v2_week1
export RIG_TRAILER_MODEL='models/rig_trailer_crop2_nocam{cam}.pt'
QUEUE_CUT=1 QUEUE_RELINK=1 FLEET_STEM=qc2 FLEET_WORKERS=3 FLEET_ARMS=2:study_0700,2:study_1100,2:study_1600 $PY -X utf8 scripts/fleet_flags.py > $L/fleet_qc2_cam2.log 2>&1
echo "$(date +%T) qc2 cam2 fleet done"
$PY -X utf8 scripts/research_failing_cells.py qc2 > $L/failing_cells_qc2.log 2>&1
echo "$(date +%T) ALL"
