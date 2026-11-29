# Day 1 of the extension: decided before any difference is formed (Caleb, 2026-11-27)

The lead reports two USB sample drops on NewHat (BBG0, FoB1) in day 1, each detected by contobs and each breaking the
chain as designed (about 17:05:36Z 11-26 and 11:00:33Z 11-27). By the registration (Amendment 1) a chain does not
continue across a break and nothing is scored across one; and by the withdrawal of 11-26 nothing CAN be read across
blocks modulo the cell, because a block's anchor is arbitrary by whole cells and by whole field periods, which are
incommensurate. So the cell on either side of each drop is NOT compared and nothing about it will be reported, in
either direction. The drops are reported as counts of chain breaks, as the lead gave them.
Day 1 = the X310 blocks starting 14:34Z 11-26 to 11:34Z 11-27 (22 blocks; the last runs to 12:27Z); contobs rows are used
wherever the X310 series brackets them within 90 s. Scorer score_tie_v3.py (ac1230d4eef4f68b...), unchanged; the rows carry
their block's utc_base. T3's injection first.
