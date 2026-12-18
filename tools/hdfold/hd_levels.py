#!/usr/bin/env python3
"""Per-station FM main and HD-sideband density over the floor, Caleb's estimator (caleb_vhf_step.blocks, unchanged math)
generalized to any rate and window: floor = 10th percentile over |f| < 2.5 MHz of 10 kHz blocks' median 1 Hz density / ln 2;
main = mean over |f - ch| < 70 kHz; HD = mean over 130-195 kHz from the channel, both sides. Medians over 1 s windows.
Levels only: no time is read or printed.
usage: hd_levels.py FILE RATE FC_HZ [START_SAMPLE END_SAMPLE] [--add-noise-db X --seed N]   (int16 IQ)"""
import sys, numpy as np
sys.path.insert(0, '/tmp/claude-1000/s/544686877527/scratchpad/seq')
import caleb_vhf_step as C

db = lambda v: 10 * np.log10(v)


def levels(x, R, fc, stations):
    c, d = C.blocks(x, R=R); floor = np.percentile(d[np.abs(c) < 2.5e6], 10); out = {}
    for ch in stations:
        o = ch - fc
        if abs(o) > 2.3e6: continue
        main = d[np.abs(c - o) < 70e3].mean(); hd = d[(np.abs(c - o) > 130e3) & (np.abs(c - o) < 195e3)].mean()
        out[round(ch / 1e6, 1)] = (db(main) - db(floor), db(hd) - db(floor))
    return db(floor), out


def windows(fn, R, a, b):
    mm = np.memmap(fn, np.int16, 'r'); n = int(R)
    for s in range(a, b - n + 1, n):
        seg = np.asarray(mm[2 * s:2 * (s + n)]); yield (seg[0::2].astype(np.float64) + 1j * seg[1::2]) / 32768.0


if __name__ == '__main__':
    fn, R, fc = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
    a = int(sys.argv[4]) if len(sys.argv) > 4 and not sys.argv[4].startswith('--') else 0
    b = int(sys.argv[5]) if len(sys.argv) > 5 and not sys.argv[5].startswith('--') else len(np.memmap(fn, np.int16, 'r')) // 2
    st = np.arange(88.1e6, 108.0e6, 0.2e6); F = []; S = {}
    for x in windows(fn, R, a, b):
        f, o = levels(x, R, fc, st); F.append(f)
        for k, v in o.items(): S.setdefault(k, []).append(v)
    print('floor median %.1f dB/Hz over %d x 1 s' % (np.median(F), len(F)))
    for k in sorted(S):
        v = np.array(S[k]); print('  %.1f: main %+5.1f  HD %+5.1f' % (k, np.median(v[:, 0]), np.median(v[:, 1])))
