#!/usr/bin/env python3
"""Decode-only HD Radio frame fold on a TimeHat seqcap COPY (Survey, 2026-12-18; the lead's GO with terms, ~02:45Z).

Per station and per fold count N, prints ONLY: nrsc5 synchronized yes/no, the COUNT of blocks in fine sync out of the
number fed, and whether each search's best score was unique. Nothing else: no MER, PIDS, ALFN, block or edge position,
frame index, rate or carrier value, or time of any kind.
  * Rate: the comb's line spacing in this capture's own QUIET segments (seqpps.comb_rate, frequency only), then a
    residual-rate search over +-SEARCH_PPM (TimeHat's PHC runs free, so the comb gives the Mini against the PHC, not
    against the station). Both values live in memory only: never printed, logged, written or messaged.
  * From the sidecar only marks[].freq, marks[].sample and conditions.rate_hz are used. Its PHC reads are not touched.
  * nrsc5's stderr goes to a pipe, parsed in memory for the two counts; no log file is written. The folded IQ is written
    to WORKDIR/fold.cf32 for nrsc5 and deleted by that name after each decode.
  * Nothing here decodes a time code or folds the PPS.
usage: hd_fold_blind.py WORKDIR CAPTURE.cs16 STATIONS(MHz,comma) NS(comma)"""
import json, os, subprocess, sys
from fractions import Fraction as Fr
import numpy as np
from scipy.signal import resample_poly

sys.path.insert(0, '/tmp/claude-1000/s/544686877527/scratchpad/seq'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seqpps                                   # comb_rate: frequency only
import hd_fold18 as H                           # acquire / fold_tracked / tile: the code the X310 control runs (hd_fold18)
H.MASK = True                                   # line mask from measured amplitude + carrier from sideband edges

SEARCH_PPM = float(os.environ.get('SEARCH_PPM', '20'))
NRSC5 = '/home/bob/src/nrsc5/build/src/nrsc5'


def chan(mm, s0, s1, fs, fc, st_hz):
    off = st_hz - fc; n = s1 - s0; y = np.empty(n, np.complex64); step = 5_000_000
    for i in range(0, n, step):
        a = np.asarray(mm[2 * (s0 + i):2 * (s0 + min(n, i + step))], np.float32) / 32767.0
        x = a[0::2] + 1j * a[1::2]; k = np.arange(i, i + len(x), dtype=np.float64)
        y[i:i + len(x)] = (x * np.exp(-2j * np.pi * off * k / fs)).astype(np.complex64)
    d = max(1, int(fs // 1.0e6)); y = resample_poly(y, 1, d).astype(np.complex64) if d > 1 else y
    q = Fr(1488375, 2) / Fr(int(round(fs)), d)
    return resample_poly(y, q.numerator, q.denominator).astype(np.complex64)


def decode_counts(y, W):
    fn = os.path.join(W, 'fold.cf32'); y.tofile(fn)
    p = subprocess.run([NRSC5, '-r', fn, '-o', '/dev/null', '-t', 'raw', '-l', '1', '0'], stdout=subprocess.DEVNULL,
                       stderr=subprocess.PIPE, text=True, timeout=900)
    os.remove(fn); L = p.stderr.splitlines(); del p
    blk = [l.split() for l in L if l.startswith('HDT BLK')]
    r = dict(sync=any('Synchronized' in l for l in L), blocks_fine=len(blk), fed=len(y) // H.BLK)
    # within-fold block-timing scatter (the production gate, 12-18): the decoder's own block positions inside the
    # folded frame against block index, residual sd after a linear fit, in us. An INTERVAL statistic: no absolute time.
    if len(blk) >= 6:
        pos = np.array([int(b[3]) + float(b[4]) for b in blk]); d = np.diff(pos); nb = np.round(d / H.BLK); rs = d - nb * H.BLK
        cut = np.flatnonzero(np.abs(rs) > 100e-6 * H.FS) + 1; runs = [q for q in np.split(np.arange(len(pos)), cut) if len(q) >= 4]
        if runs:
            lg = max(runs, key=len); n = np.cumsum(np.concatenate([[0], nb[lg[:-1]]])); co = np.polyfit(n, pos[lg], 1); res = []
            for q in runs:
                n = np.cumsum(np.concatenate([[0], nb[q[:-1]]])); y = pos[q] - n * co[0]; res.extend(y - np.median(y))
            res = np.array(res); sd = 1.4826 * np.median(np.abs(res - np.median(res))) if len(res) >= 6 else float(np.std(res))
            r['blk_scatter_us'] = round(float(sd / H.FS * 1e6), 3); r['blk_runs'] = len(runs)
        else: r['blk_scatter_us'] = None
    del L; return r


if __name__ == '__main__':
    W, cap, stations, Ns = sys.argv[1], sys.argv[2], sys.argv[3].split(','), [int(x) for x in sys.argv[4].split(',')]
    side = json.load(open(cap[:-5] + '.json')); fs = float(side['conditions']['rate_hz'])
    marks = [(float(m['freq']), int(m['sample'])) for m in side['marks']]; del side
    mm = np.memmap(cap, np.int16, 'r'); NS = mm.size // 2
    segs = [(f, s, marks[i + 1][1] if i + 1 < len(marks) else NS) for i, (f, s) in enumerate(marks)]
    quiet = [g for g in segs if abs(g[0] - segs[0][0]) < 1.0]; blocks = [g for g in segs if abs(g[0] - segs[0][0]) >= 1.0]
    assert len(blocks) == 1, 'expected one block segment'
    cr = [seqpps.comb_rate(mm, s0, s1, fs) for _, s0, s1 in quiet]; ok = [c for c in cr if c.get('ok')]
    print(json.dumps(dict(comb_rate_segments_ok=len(ok), of=len(cr), comb_lines=[c.get('n_lines') for c in cr])), flush=True)
    if not ok: sys.exit('no comb rate: refusing to fold without it')
    r = float(np.mean([c['r'] for c in ok])); del cr, ok
    fc, b0, b1 = blocks[0]; b0 += int(0.5 * fs)                       # skip the retune transient
    tau0 = H.TF * (1.0 / r - 1.0); Wsamp = SEARCH_PPM * 1e-6 * H.TF
    print(json.dumps(dict(residual_rate_search_ppm=SEARCH_PPM, coarse_step_ppm=round(0.05 / H.TF * 1e6, 4),
                          fine_step='0.4/N samples per frame (%.4f ppm at N=32)' % (0.4 / 32 / H.TF * 1e6))), flush=True)
    for st in stations:
        y = chan(mm, b0, b1, fs, fc, float(st) * 1e6)
        for N in Ns:
            if (N - 1) * (H.TF + abs(tau0) + Wsamp) + H.LF + 1 > len(y): continue
            if N > 1:
                delta, tau, _, _, ud, ut = H.acquire(y, N, tau0, Wsamp)
            else:
                delta, tau, ud, ut = 0.0, tau0, None, None
            Yb, nu, tau, _, f, un = H.fold_tracked(y, N, tau, delta)   # phase+frequency tracking (LO wander)
            res = decode_counts(H.tile(Yb, f, nu, tau, 4), W)
            del Yb, nu, tau, delta, f
            tk = H.LAST_TRACK if N > 1 else {}; sh = tk.get('shift_hz') or [0.0]
            gate = dict(coh=tk.get('coh'), max_adjacent_shift_hz=round(float(np.max(np.abs(np.diff(sh)))), 2) if len(sh) > 1 else None,
                        mask_frac=(H.LAST_MASK.get('masked_frac') if N > 1 else None), ref_bins_lost=(H.LAST_MASK.get('ref_bins_lost') if N > 1 else None))
            print(json.dumps(dict(station=st, N=N, unique_carrier=ud, unique_rate=ut, unique_fold=un) | res | gate), flush=True)
        del y
