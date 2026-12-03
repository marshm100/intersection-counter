#!/bin/bash
# arm es (ENTRY_BY_START) 12-window fleet, 2026-12-03 (Step 9.207): pass 2 only on the production dumps (the tracker is
# unchanged), against the shipped default xe; failing cells; dev journey labels xe vs es. Rig fold as sw1c.
cd /c/dev/intersection-counter
PY=.venv/Scripts/python.exe; L=runs/v2_week1
export RIG_TRAILER_MODEL='models/rig_trailer_crop2_nocam{cam}.pt'
W=1:study_0700,1:study_1600,2:study_0700,2:study_1100,2:study_1600,3:study_0600,4:study_0700,4:study_1100,4:study_1600,5:study_0700,5:study_1100,5:study_1600
ENTRY_BY_START=1 FLEET_STEM=es FLEET_WORKERS=6 FLEET_ARMS=$W $PY -X utf8 scripts/fleet_flags.py > $L/fleet_es.log 2>&1
echo "$(date +%T) es fleet done"
$PY -X utf8 scripts/research_failing_cells.py es > $L/failing_cells_es.log 2>&1
$PY -X utf8 scripts/eval_journeys.py xe es > $L/journeys_es_dev.log 2>&1
echo "$(date +%T) ALL"
