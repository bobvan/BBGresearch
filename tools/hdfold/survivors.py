#!/usr/bin/env python3
"""Survivor check (the lead's comb-line question), X310 control only: does a CW line survive the frame fold?
For each strong narrow line in a station's channel, R = |folded spectrum|^2 / mean_k |frame spectrum|^2 at its bin:
R = 1 folds coherently (survives), R ~ 1/N averages away like noise. The reference subcarriers are the positive control
(R near 1 by construction). Frequency only. usage: survivors.py RAW RATE FC STATION_MHZ N"""
import sys
import numpy as np
sys.path.insert(0, '/tmp/claude-1000/s/544686877527/scratchpad/fold')
import hd_fold5 as H

raw, R, fc, st, N = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]), int(sys.argv[5])
y = H.channelize(raw, R, fc, st * 1e6, 0.0, None)
delta, tau, *_ = H.acquire(y, N, 0.0, 2e-6 * H.TF)
Yb, nu, tau, sc, f, un = H.fold(y, N, tau, delta)
X, f = H.frames(y, N, tau)
Pm = (np.abs(X) ** 2).mean(axis=0); Pf = np.abs(Yb) ** 2; del X
# narrow lines: bins > 25 dB over the median of +-2 kHz around them, at least 1 kHz apart, outside the reference windows
fs_ = np.fft.fftshift(f); Ps = np.fft.fftshift(Pm); Pfs = np.fft.fftshift(Pf)
w = int(2000 / (H.FS / H.LF)); cand = []
order = np.argsort(Ps)[::-1][:4000]
for j in order:
    if j < w or j > len(Ps) - w: continue
    med = np.median(Ps[j - w:j + w])
    if Ps[j] < med * 10 ** 2.5: continue
    if any(abs(fs_[j] - fs_[c]) < 1000 for c in cand): continue
    cand.append(j)
    if len(cand) >= 25: break
ref = np.array([r * H.DSC + delta for r in H.REFS])
print('N=%d fold nu=%.3f  1/N=%.3f' % (N, nu, 1 / N))
print('  line offset_hz   level_dB_over_local_median   R=folded/mean   near_ref')
for j in sorted(cand, key=lambda j: fs_[j]):
    med = np.median(Ps[j - w:j + w]); nr = bool(np.min(np.abs(ref - fs_[j])) < 250)
    print('  %+10.1f   %6.1f   %6.3f   %s' % (fs_[j], 10 * np.log10(Ps[j] / med), Pfs[j] / Ps[j], nr))
ib, _ = H.ref_bins(H.LF, delta, 60.0)
print('reference-subcarrier bins (+-60 Hz), median R = %.3f (positive control)' % np.median(Pf[ib] / Pm[ib]))
