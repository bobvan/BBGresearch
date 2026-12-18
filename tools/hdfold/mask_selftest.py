"""Selftest for the line mask (hd_fold13.mask_lines): on line-free white noise the fraction of bins masked must be
near zero at EVERY N including 1 and 2 (rerun 4 over-ate at N<=2); with one injected narrow line the mask must take
it, and take fewer than ~40 bins (300 Hz at 7.4 Hz bins) around it. Exit 1 on failure: the test must be able to fire."""
import numpy as np, sys
sys.argv = [sys.argv[0]]
import hd_fold15 as H
rng = np.random.default_rng(3); ok = True
for N in (1, 2, 4, 16):
    X = (rng.standard_normal((N, H.LF)) + 1j * rng.standard_normal((N, H.LF))) / np.sqrt(2)
    f = np.fft.fftfreq(H.LF, 1 / H.FS)
    keep, nbad, _ = H.mask_lines(X, f); frac = nbad / H.LF
    # one line 30 dB over the per-bin floor at bin 5000, 2 bins wide
    Xl = X.copy(); Xl[:, 5000] += np.sqrt(1000); Xl[:, 5001] += np.sqrt(300)
    keep2, nbad2, _ = H.mask_lines(Xl, f); took = not keep2[5000]
    line_ok = took and nbad2 - nbad < 40
    print(f"N={N:2d} white-noise masked {frac*100:6.3f} %  ({nbad} bins)   line: taken={took} extra_bins={nbad2-nbad}  {'ok' if frac < 0.005 and line_ok else 'FAIL'}")
    ok &= frac < 0.005 and line_ok
# the old mask (hd_fold12) must FAIL this at N=1: the test fires on the case it was written for
import hd_fold12 as H12
X = (rng.standard_normal((1, H.LF)) + 1j * rng.standard_normal((1, H.LF))) / np.sqrt(2)
_, nb12, _ = H12.mask_lines(X, np.fft.fftfreq(H.LF, 1 / H.FS)); print(f"hd_fold12 mask at N=1 on white noise: {nb12/H.LF*100:.1f} % masked (expected to FAIL, >0.5 %)")
ok &= nb12 / H.LF > 0.005
print("PASS" if ok else "FAIL"); sys.exit(0 if ok else 1)
