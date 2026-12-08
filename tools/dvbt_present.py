#!/usr/bin/env python3
"""dvbt_present.py FILE (cs16 or .c64) [--rate 9142857.14]: is a DVB-T 8K multiplex in this capture? (Caleb, 2026-12-08)
File only. The guard-interval (cyclic prefix) correlation: each OFDM symbol's last 256 samples (GI 1/32) repeat 8192 samples
later. The normalised correlation at lag 8192, summed over guard-length windows on the symbol grid and taken at its best
symbol phase, is compared with CONTROL lags that no DVB-T mode repeats at (8192 +- 137, +- 311). Needs neither the pilots
nor the mode's code rate, and the comb cannot fake it (a 32 kHz comb repeats every 31.25 us = 285.7 samples, so it
correlates at every lag near 8192 alike, which the controls catch).
Prints the lag-8192 value, the controls, and PRESENT when it exceeds 3x the largest control. NOT the same normalisation
as Survey's "8k-lag correlation" (hers: 0.021 to 0.026 at FiL1; this one, taken in guard windows at the best symbol phase,
reads 0.98 on her ch 23 capture), so do not compare the two numbers.
Validated 2026-12-08: FiL1 ch 23 capture 0.982 against controls 0.081 to 0.084 (PRESENT, 11.7x); noise alone 1.0x and a
strong 32 kHz comb with no DVB-T 0.5x (both NOT DETECTED). Limit: a strong comb raises the controls, so a weak multiplex
under a strong comb can read NOT DETECTED."""
import sys, argparse
import numpy as np
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("file"); ap.add_argument("--rate", type=float, default=64e6 / 7)
A = ap.parse_args()
if A.file.endswith(".c64"):
    x = np.fromfile(A.file, dtype=np.complex64)
else:
    raw = np.fromfile(A.file, dtype=np.int16).astype(np.float32); x = ((raw[0::2] + 1j * raw[1::2]) / 32768).astype(np.complex64); del raw
N, G = 8192, 256; L = N + G
lags = [N, N - 311, N - 137, N + 137, N + 311]
n = len(x) - max(lags) - 1
pw = float(np.mean(np.abs(x[:n]) ** 2))
def corr(d):
    a = x[:n] * np.conj(x[d:d + n]); c = np.concatenate([[0], np.cumsum(a)]); m = c[G:] - c[:-G]
    S = len(m) // L; acc = np.abs(m[:S * L]).reshape(S, L).sum(axis=0)
    return float(acc.max() / (S * G * pw))
v = {d: corr(d) for d in lags}
ctl = max(v[d] for d in lags if d != N)
print("%s: lag 8192 %.4f; controls %s; ratio %.1f -> %s" % (A.file, v[N], " ".join("%+d:%.4f" % (d - N, v[d]) for d in lags if d != N),
      v[N] / ctl, "PRESENT" if v[N] > 3 * ctl else "NOT DETECTED"))
