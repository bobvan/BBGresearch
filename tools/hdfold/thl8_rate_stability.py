"""Rate STABILITY from thl8's two quiet comb segments (Survey, 12-18; the lead: keep it exactly this narrow).
Prints: per quiet segment the comb fit's sd (ppb) and line count; the spread (sd, ppb) of r over consecutive
sub-windows inside each quiet segment; and the DIFFERENCE between the two segments' r (ppb) with the interval between
them (s). NO absolute rate, no PHC read, no PPS fold, no time quantity. Rate only, frequency only."""
import json, os, sys
import numpy as np
sys.path.insert(0, '/tmp/claude-1000/s/544686877527/scratchpad/seq'); import seqpps
cap = sys.argv[1]; side = json.load(open(cap[:-5] + '.json')); fs = float(side['conditions']['rate_hz'])
marks = [(float(m['freq']), int(m['sample'])) for m in side['marks']]; del side
mm = np.memmap(cap, np.int16, 'r'); NS = mm.size // 2
segs = [(f, s, marks[i + 1][1] if i + 1 < len(marks) else NS) for i, (f, s) in enumerate(marks)]
quiet = [g for g in segs if abs(g[0] - segs[0][0]) < 1.0]
rs = []; out = []
for qi, (_, s0, s1) in enumerate(quiet):
    full = seqpps.comb_rate(mm, s0, s1, fs)
    if not full.get('ok'): out.append(dict(segment=qi, ok=False, why=full.get('why'))); continue
    sub = []; a = s0 + int(seqpps.TRANSIENT_S * fs); L = 1 << 22
    while a + L <= s1:
        c = seqpps.comb_rate(mm, a, a + L, fs)
        if c.get('ok'): sub.append(c['r'])
        a += L
    rs.append((full['r'], 0.5 * (s0 + s1) / fs))
    out.append(dict(segment=qi, seconds=round((s1 - s0) / fs, 2), fit_sd_ppb=round(full['sd_ppm'] * 1e3, 2), n_lines=full['n_lines'],
                    subwindows=len(sub), subwindow_s=round(L / fs, 2), subwindow_spread_ppb=round(float(np.std(sub) * 1e9), 2) if len(sub) > 1 else None))
print(json.dumps(dict(quiet_segments=out)))
if len(rs) == 2:
    print(json.dumps(dict(segment_difference_ppb=round((rs[1][0] - rs[0][0]) * 1e9, 2), interval_s=round(rs[1][1] - rs[0][1], 1),
                          combined_fit_sd_ppb=round(float(np.hypot(out[0]['fit_sd_ppb'], out[1]['fit_sd_ppb'])), 2))))
del rs
