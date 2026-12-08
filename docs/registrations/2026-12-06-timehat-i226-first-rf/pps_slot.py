#!/usr/bin/env python3
"""pps_slot.py FILE.iq RATE : is ONE comb-edge slot per half-second larger than the rest? (Caleb 2026-12-05)
The half-second holds exactly 32,000 comb edges (15.625 us apart), so a fold of the envelope at the half-second shows
the COMB's edges in fixed bins whether or not a PPS is there: a prominence over the fold's median (pps_sigma without its
off arm) cannot tell the two apart. Here: fold |x|^2 at the receiver's half-second (searched in ppm), take the peak of
each of the 32,000 comb-edge slots, and compare the largest slot with the population of slots (median, 99.9th
percentile, second largest outside +-2 slots). A PPS edge is one slot standing above ALL the others."""
import sys, numpy as np
fn, R = sys.argv[1], float(sys.argv[2]); FOLD = float(sys.argv[3]) if len(sys.argv) > 3 else 0.5; NS = int(round(FOLD / 15.625e-6)); a = np.fromfile(fn, dtype=np.int16)[2 * 65536:]
e = (a[0::2].astype(np.float32) ** 2 + a[1::2].astype(np.float32) ** 2); del a
dec = 4; m = (e.size // dec) * dec; e = e[:m].reshape(-1, dec).mean(axis=1).astype(np.float64); r = R / dec; t = np.arange(e.size, dtype=np.float64)
best = (0, None, 0)
for d in np.linspace(-30e-6, 30e-6, 241):
    half = (r * FOLD) * (1 + d); nb = int(half); ph = np.minimum((t % half).astype(np.int64), nb - 1)
    prof = np.bincount(ph, weights=e, minlength=nb)[:nb] / np.maximum(np.bincount(ph, minlength=nb)[:nb], 1)
    v = prof.max() / np.median(prof)
    if v > best[0]: best = (v, prof, d)
_, prof, d = best; nb = len(prof); per = nb / float(NS)
slot = (np.arange(nb) / per).astype(int) % NS; pk = np.zeros(NS); np.maximum.at(pk, slot, prof)
i = int(np.argmax(pk)); far = np.ones(NS, bool); far[[(i + k) % NS for k in range(-2, 3)]] = False
print("  folds %.1f; clock %+.1f ppm; largest slot %.1f dB over the median slot; 99.9th pct %.1f dB; second largest elsewhere %.1f dB; slot spread (sd, dB) %.2f" % (
    e.size / (r * FOLD), d * 1e6, 10 * np.log10(pk[i] / np.median(pk)), 10 * np.log10(np.percentile(pk, 99.9) / np.median(pk)), 10 * np.log10(pk[far].max() / np.median(pk)), np.std(10 * np.log10(pk / np.median(pk)))))
top = np.argsort(pk)[::-1][:8]; print("  top slots (index: dB over median): " + "  ".join("%d:%.1f" % (j, 10 * np.log10(pk[j] / np.median(pk))) for j in top))
