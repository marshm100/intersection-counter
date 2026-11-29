#!/bin/bash
cd /c/dev/intersection-counter
LINKER_SCALE_GATE=1 FLEET_STEM=sgone FLEET_WORKERS=3 .venv/Scripts/python.exe -X utf8 scripts/fleet_flags.py > runs/v2_week1/sgone_fleet.log 2>&1
echo "SG1 EXIT $?" >> runs/v2_week1/sgone_fleet.log
TWIN_DEDUP_SCALE_FREE=1 FLEET_STEM=twone FLEET_WORKERS=3 .venv/Scripts/python.exe -X utf8 scripts/fleet_flags.py > runs/v2_week1/twone_fleet.log 2>&1
echo "TW1 EXIT $?" >> runs/v2_week1/twone_fleet.log
