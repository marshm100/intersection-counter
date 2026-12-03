#!/bin/bash
# Step 9.206 measuring run: the October grazed-exit rule (EXIT_GRAZE_SKIP, eg2) as-is on cam2's three windows vs sw1c,
# to see how much of cam2 SB right +71 / SB thru -84 at 16:00 it moves before building the end-zone version.
cd /c/dev/intersection-counter
PY=.venv/Scripts/python.exe; L=runs/v2_week1
export RIG_TRAILER_MODEL='models/rig_trailer_crop2_nocam{cam}.pt'
EXIT_GRAZE_SKIP=1 FLEET_STEM=eg2r FLEET_WORKERS=3 FLEET_ARMS=2:study_0700,2:study_1100,2:study_1600 $PY -X utf8 scripts/fleet_flags.py > $L/fleet_eg2r_cam2.log 2>&1
echo "$(date +%T) ALL"
