#!/usr/bin/env python3
"""Same-edge-second difference of two GNSS references through one PHC.

    edgediff.py EXTINT_CSV EXTTS_CSV [--tai-minus-tm2 37]

EXTINT_CSV: bbgld dense EXTINT log (phase_ns = PHC edge minus receiver second, TM2-stamped).
EXTTS_CSV:  bbgld extts-gnssdo-pps.csv (PHC timestamps of the reference PPS, both edges; the earliest
            edge in each second is taken as the on-time rise).

Each EXTINT row is keyed by its EDGE time (tm2_wn, tm2_tow_ms), never its arrival.  The PHC label of
that edge is the TM2 second plus --tai-minus-tm2: 37 when TM2 timeBase is UTC (flags bits 3-4 = 2,
e.g. 0xf5; PHC on TAI), 19 when it is GPS.  The reference edge is keyed by the nearest PHC second.  phase + offset = REF second - RECEIVER second, and the PHC cancels:
a free-running PHC is fine, and is the check (corr with the PHC rate should be ~0).
Prints the result at the physical lag and its neighbours: a one-second slip shifts the mean by the
PHC's rate (ns/s), so the neighbours show how far the pairing is from ambiguous.
"""
import argparse, csv
import numpy as np

GPS_EPOCH_UNIX = 315964800


def load(extint, extts):
    # Key each reference edge to the nearest PHC second; of the two edges in a second (rise, then the
    # fall ~5 ms later) keep the EARLIEST, which is the on-time rise at any PHC offset under ~0.5 s.
    g = {}
    for r in csv.DictReader(open(extts)):
        sec, ns = int(r['sec']), int(r['nsec'])
        key = sec + (1 if ns >= 500_000_000 else 0)
        off = (sec - key) * 1_000_000_000 + ns
        if key not in g or off < g[key]:
            g[key] = off
    x = {}
    for line in open(extint):
        if line.startswith('#'):
            continue
        f = line.strip().split(',')
        if len(f) < 14 or f[12] == '':
            continue
        x[int(f[12]) * 604800 + int(f[13]) // 1000] = int(f[1])
    return x, g


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('extint'); ap.add_argument('extts')
    ap.add_argument('--tai-minus-tm2', type=int, default=37)
    a = ap.parse_args()
    x, g = load(a.extint, a.extts)
    L0 = GPS_EPOCH_UNIX + a.tai_minus_tm2
    for k in (-1, 0, 1):
        L = L0 + k
        G = np.array([s for s in sorted(x) if s + L in g])
        if len(G) < 10:
            print(f'lag {k:+d}: {len(G)} pairs'); continue
        d = np.array([x[s] + g[s + L] for s in G], float)
        med = np.median(d); mad = 1.4826 * np.median(abs(d - med)); ok = abs(d - med) < 6 * mad + 1
        tag = '  <- physical' if k == 0 else ''
        print(f'lag {k:+d}: n={len(d)} median {med:.1f} mean {d[ok].mean():.1f} sd {d[ok].std():.1f} ns '
              f'outliers {np.sum(~ok)}{tag}')
        if k == 0:
            t = G - G[0]; rate = np.gradient(np.array([x[s] for s in G], float))
            print(f'   span {t[-1]/60:.1f} min, trend {np.polyfit(t[ok], d[ok], 1)[0]*3600:.2f} ns/h, '
                  f'corr with PHC rate {np.corrcoef(d[ok], rate[ok])[0,1]:.3f}')
            y = d[ok] - d[ok].mean(); c = np.cumsum(np.r_[0, y])
            for tau in (1, 4, 16, 64, 256):
                s1 = (c[tau:] - c[:-tau]) / tau
                if len(s1) <= 2 * tau: break
                tdev = np.sqrt(np.mean((s1[2*tau:] - 2*s1[tau:-tau] + s1[:-2*tau])**2) / 6)
                print(f'   TDEV({tau} s) {tdev:.2f} ns')


if __name__ == '__main__':
    main()
