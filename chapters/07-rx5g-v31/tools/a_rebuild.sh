# restore the topic-B-only generator and re-apply the clamp patch, then LVS + DRC
W=/root/rx5g_ch7L; P=$W/projects/rx5g_student; T=/mnt/d/cursor/openPDK/docs/rx5g_v7_tutorial
cp $P/layout_top_v31b.py $P/layout_top.py; cp $P/blocks_v3.py $P/blocks.py
python3 $T/tools/patch_a.py $P || exit 1
RX5G_WORK=$W bash $T/tools/v3_build.sh | tail -3
RX5G_WORK=$W TAG=v31a bash $T/tools/chip_drc.sh main
python3 $T/tools/mslot_where.py $T/logs/chip_drc_v31a_main.lyrdb
