#!/usr/bin/env python3
# Survey, 2026-10-11. Allan-type stability of the SAME-SESSION frequency difference between two ATSC pilots on one dongle.
"""Pilot-pair stability from bbgld's pn511 pilot log.

One bbgld pn511 session measures every channel with ONE dongle-scale estimate (eps_ppb is identical across the channels of a
session), so the per-channel fractional offsets (f_meas - f_nom)/f_nom differ by exactly the two stations' fractional
frequency difference: the dongle's scale error cancels.  That is why this script never applies eps.  A tune-dependent
additive LO offset (Hz) does not cancel, but it is constant per tune and so drops out of any Allan-type difference.

The statistic is Allan-TYPE, not a textbook ADEV: each value is one channel's ~2 s segment (81 fields) once per 240 s slot (large dead time).
At tau = m*240 s it averages m consecutive slots into a block, differences adjacent blocks, and requires >= 80 % of slots
present in both blocks.  A difference bounds the SUM of the two stations' instabilities (plus receiver noise); a wander
COMMON to both transmitters cancels and is invisible here.

usage: pilot_pair_stability.py LOG.csv START_UTC END_UTC [--pairs 24-33,24-19,19-33] [--snr 15] [--clip 5]
  START/END as 2026-10-08T15:00  (UTC).  Sessions whose pair difference is > --clip ppb from the median are dropped
  (pilot mis-detections); the count dropped is printed.
"""
import argparse, csv, datetime as dt, sys
import numpy as np

def utc(s): return dt.datetime.fromisoformat(s).replace(tzinfo=dt.timezone.utc).timestamp()

def load(path, t0, t1, snr_min):
    D, info = {}, {}
    for r in csv.DictReader(open(path)):
        if r['epoch_ok'] != '1': continue
        t = float(r['t_session_start'])
        if not t0 <= t < t1: continue
        try:
            if float(r['pilot_snr_db']) < snr_min: continue
            nom = float(r['pilot_nominal_hz'])
            ppb = (float(r['fc_hz']) + float(r['pilot_bb_hz']) - nom) / nom * 1e9
        except ValueError:
            continue
        D.setdefault(t, {})[r['channel']] = ppb
        info.setdefault(r['channel'], []).append(float(r['pilot_snr_db']))
    return D, info

def allan_type(slots, y, ms):
    idx = {s: i for i, s in enumerate(slots)}; out = []
    for m in ms:
        v = []
        for k0 in range(slots[0], slots[-1] - 2 * m + 2, m):
            A = [y[idx[s]] for s in range(k0, k0 + m) if s in idx]
            B = [y[idx[s]] for s in range(k0 + m, k0 + 2 * m) if s in idx]
            if len(A) >= 0.8 * m and len(B) >= 0.8 * m: v.append(np.mean(B) - np.mean(A))
        if len(v) > 3: out.append((m * 240, float(np.sqrt(0.5 * np.mean(np.square(v)))), len(v)))
    return out

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('log'); ap.add_argument('start'); ap.add_argument('end')
    ap.add_argument('--pairs', default='24-33,24-19,19-33'); ap.add_argument('--snr', type=float, default=15.0)
    ap.add_argument('--clip', type=float, default=5.0)
    a = ap.parse_args()
    D, info = load(a.log, utc(a.start), utc(a.end), a.snr)
    for ch, v in sorted(info.items(), key=lambda x: int(x[0])):
        v = np.array(v); print(f"ch{ch}: {len(v)} sessions, pilot SNR median {np.median(v):.1f} dB (min {v.min():.1f})")
    for pr in a.pairs.split(','):
        c1, c2 = pr.split('-')
        ts = sorted(t for t in D if c1 in D[t] and c2 in D[t])
        if len(ts) < 10: print(f"ch{c1}-ch{c2}: too few sessions"); continue
        y = np.array([D[t][c1] - D[t][c2] for t in ts]); med = np.median(y); keep = np.abs(y - med) < a.clip
        first = {}                                      # one session per 240 s slot: the slot's EARLIEST (as bbgnd does);
        for t, v, k in zip(ts, y, keep):                # extra sessions exist before 10-11 too, and every slot after 19:51Z
            if k and int(t // 240) not in first: first[int(t // 240)] = v
        slots = sorted(first); y = np.array([first[s] for s in slots]) * 1e-9
        res = allan_type(slots, y, [1, 4, 15, 60])
        print(f"ch{c1}-ch{c2}: kept {keep.sum()}/{keep.size} sessions, {len(slots)} slots, median {med:+.2f} ppb, robust sd "
              f"{1.4826*np.median(np.abs(y*1e9-np.median(y*1e9))):.2f} ppb | " +
              ' | '.join(f"{t} s {s:.1e} (n{n})" for t, s, n in res))

if __name__ == '__main__':
    main()
