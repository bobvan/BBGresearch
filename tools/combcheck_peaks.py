#!/usr/bin/env python3
# RECORD: 2026-09-28 -- 70-100 % of direct-sampling top peaks on the odd 32 kHz grid on both NewHat dongles (chance 6.25 %); NESDR1 direct=1 at chance (dead branch).
"""Are the direct-sampling top peaks comb lines? A 32 kHz PEROUT puts lines at ODD multiples of 32 kHz.
For each run/dongle, over direct-sampling captures: fraction of top-10 peaks within +-2 kHz of an odd
32 kHz multiple, vs the chance rate (4 kHz window / 64 kHz spacing = 6.25 %), per tune label."""
import json, sys, collections
import numpy as np
for run in sys.argv[1:]:
    for d in ("BBG0", "NESDR1"):
        try: rows = [json.loads(l) for l in open(f"/home/bob/survey_night/{run}/{d}/scan.jsonl")]
        except FileNotFoundError: continue
        caps = [r for r in rows if r.get("kind") == "cap" and r.get("direct", 0) != 0 and r.get("peaks")]
        by = collections.defaultdict(lambda: [0, 0, []])
        for r in caps:
            for f, over, _ in r["peaks"]:
                n = f / 32000.0; k = round(n)
                on = abs(f - k * 32000) <= 2000 and k % 2 == 1
                by[r["label"]][0] += on; by[r["label"]][1] += 1
                if on: by[r["label"]][2].append(over)
        print(f"== {run} {d}: {len(caps)} direct captures (branch {caps[0]['direct'] if caps else '-'})")
        for lab, (on, tot, ov) in by.items():
            print(f"   {lab:12s} peaks on ODD 32 kHz grid: {on}/{tot} = {100*on/max(tot,1):5.1f} %  (chance 6.25 %)  median over-median of those {np.median(ov) if ov else float('nan'):5.1f} dB")
