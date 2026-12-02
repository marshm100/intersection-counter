#!/usr/bin/env bash
# arm sw1: wait for the three cam2 re-tracks, then census + chains on each window
cd /c/dev/intersection-counter
for v in study_0700 study_1100 study_1600; do
  until grep -q "pass-1 cam2 sw1_$v" runs/v2_week1/sw1_retrack_2_$v.log 2>/dev/null; do
    if grep -qi "traceback" runs/v2_week1/sw1_retrack_2_$v.log 2>/dev/null; then echo "RETRACK FAILED $v"; exit 1; fi
    sleep 20
  done
done
for v in study_0700 study_1100 study_1600; do
  w=${v#study_}
  .venv/Scripts/python.exe -X utf8 scripts/research_queue_thefts.py 97a7849a 2 sw1_$v > runs/v2_week1/research_qthefts_sw1_cam2_$w.log 2>&1 &
  .venv/Scripts/python.exe -X utf8 scripts/research_tracker_break.py timeline_all sw1_$v 97a7849a 2 > runs/v2_week1/wb_sw1_cam2_$w.log 2>&1 &
  .venv/Scripts/python.exe -X utf8 scripts/research_thefts.py 97a7849a 2 sw1_$v --no-stages > runs/v2_week1/thefts_sw1_cam2_$w.log 2>&1 &
  wait
done
echo JUDGE DONE
