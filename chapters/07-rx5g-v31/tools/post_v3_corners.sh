#!/bin/bash
# Chapter 6 (v3) post-layout check 1: 15-corner locked system run on the v3 layout (R_DEG 180).
# Wraps the existing run_corners.sh; output goes to logs/corners_v3.log and data/corner_sys.jsonl, data/corner_lock.jsonl.
TUT=$(cd "$(dirname "$0")/.." && pwd)
export RX5G_WORK=/root/rx5g_ch7
export TAG=v31
bash "$TUT/tools/run_corners.sh"
python3 "$TUT/tools/lock_summary.py" "$TUT/data/corner_lock.jsonl" v31
