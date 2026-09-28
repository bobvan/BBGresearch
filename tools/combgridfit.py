#!/usr/bin/env python3
"""Fit the comb grid SPACING in direct-sampling raw captures: the dongle's sample-clock scale against the PHC.

Per capture (0.512 s complex64/u8 at 2.048 MS/s): 2^20-pt Hann FFT (1.95 Hz bins), absolute frequency axis
from the recorded fc. For every ODD harmonic n with n*32 kHz inside the usable span, search +-search_hz for
the line (parabolic-interpolated peak), keep it if >= min_db over the local median, then fit
f_apparent = a * n + b robustly (iterative least squares, 3-sigma rejection). Reported:
    slope_ppm = (a / 32000 - 1) * 1e6        -- APPARENT spacing vs nominal, in the dongle's own clock
    intercept_hz = b                          -- the DDC/LO term (per-crystal truncation grid, ~7 Hz)
    resid_hz, n_lines
What the slope means (GLOSSARY: mind the sign): apparent = true / (1 + eps_dongle), true = 32000*(1 + eps_phc)
with eps_phc = -17.832e-6 before 2026-09-28 03:36:27Z (Caleb, GNSS-referenced), so
    eps_dongle = (1 + eps_phc) / (a / 32000) - 1  ~=  eps_phc - slope         (first order)
The tool reports slope_ppm only; the subtraction is done by the reader with the PHC rate of the epoch.
All n by default (NewHat's even family is only ~6 dB down, so both parities are lines on one 32 kHz grid); the
+-8 kHz sawtooth satellites lie outside the +-600 Hz search windows and are never fitted. LF/MF/2.5 MHz are
clipped on both dongles -- fit 5/7.5/10/12.5 MHz only (the default labels).

Usage: combgridfit.py RUNDIR [--before EPOCH] [--labels "HF 10 MHz,HF 5 MHz"] [--max N]  |  --selftest
"""
import json, os, sys, argparse
import numpy as np

def fit_capture(x, fs, fc, search_hz=600.0, min_db=10.0, nfft=1 << 20, odd_only=False):
    n = min(x.size, nfft); xw = x[:n] * np.hanning(n).astype(np.float32)
    X = np.fft.fftshift(np.fft.fft(xw)); db = 20 * np.log10(np.abs(X) + 1e-12)
    f = fc + np.fft.fftshift(np.fft.fftfreq(n, 1 / fs)); binw = fs / n
    lo, hi = fc - 0.85e6, fc + 0.85e6
    # ALL n, both parities: on NewHat as padded (10 dB) the even family is only ~6 dB under the odd one (an
    # injector nonlinearity product, Caleb 2026-09-28), so the grid is effectively 32 kHz-spaced and parity
    # is not meaningful here. Pass odd_only=True for a chain with the evens ~37 dB down.
    ns = [k for k in range(int(np.ceil(lo / 32000)), int(hi // 32000) + 1) if (not odd_only or k % 2 == 1) and abs(k * 32000 - fc) > 5e3]
    pts = []
    for k in ns:
        f0 = k * 32000.0; w = np.abs(f - f0) <= search_hz
        if not w.any(): continue
        idx = np.nonzero(w)[0]; j = idx[np.argmax(db[idx])]
        nb = (np.abs(f - f0) > 2000) & (np.abs(f - f0) < 6000); loc = np.median(db[nb]) if nb.any() else np.median(db)
        if db[j] - loc < min_db or j < 1 or j > n - 2: continue
        y0, y1, y2 = db[j - 1], db[j], db[j + 1]; d = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2) if (y0 - 2 * y1 + y2) != 0 else 0.0
        pts.append((k, f[j] + d * binw, db[j] - loc))
    if len(pts) < 8: return None
    kk = np.array([p[0] for p in pts], float); ff = np.array([p[1] for p in pts]); keep = np.ones(len(kk), bool)
    for _ in range(5):
        a, b = np.polyfit(kk[keep], ff[keep], 1); r = ff - (a * kk + b); s = np.std(r[keep]) or 1e-9
        nk = np.abs(r) < 3 * s
        if nk.sum() < 8 or np.array_equal(nk, keep): keep = nk; break
        keep = nk
    a, b = np.polyfit(kk[keep], ff[keep], 1); r = ff[keep] - (a * kk[keep] + b)
    # FIT-QUALITY GATE, fired by the selftest on pure noise: with ~55 search windows of ~615 bins each, the max
    # noise bin sits ~+8 dB over the local median (extreme-value, CLAUDE.md "threshold a peak found by searching
    # a window"), so a 10 dB level gate alone passed 26 noise "lines" and fitted them to -123 ppm. Noise picks
    # scatter uniformly over +-search_hz (rms ~ search_hz/sqrt(3) = 346 Hz); real lines fit to ~bin width
    # (1-5 Hz). 30 Hz sits an order of magnitude from both -- a physics-set gate, not a tuned constant.
    if np.std(r) > 30.0 or keep.sum() < 8: return None
    return {"slope_ppm": (a / 32000.0 - 1) * 1e6, "intercept_hz": float(b), "resid_hz": float(np.std(r)), "n_lines": int(keep.sum()),
            "n_found": len(pts), "line_db_med": float(np.median([p[2] for p in pts]))}

def selftest():
    fs, fc = 2.048e6, 10.0e6; n = 1 << 20; t = np.arange(n) / fs; rng = np.random.default_rng(5)
    eps_true = -30.0e-6                                   # dongle clock 30 ppm FAST -> lines appear 30 ppm LOW
    ddc = 6.866                                           # a DDC truncation offset
    x = (rng.standard_normal(n) + 1j * rng.standard_normal(n)).astype(np.complex64) * 0.01
    for k in range(int((fc - 0.9e6) / 32000), int((fc + 0.9e6) / 32000) + 1):
        if k % 2 == 1:
            fa = k * 32000.0 * (1 + eps_true) + ddc
            x += (0.003 * np.exp(2j * np.pi * (fa - fc) * t + 1j * rng.uniform(0, 6.28))).astype(np.complex64)
    r = fit_capture(x, fs, fc, odd_only=True)
    assert r and abs(r["slope_ppm"] - eps_true * 1e6) < 0.3 and abs(r["intercept_hz"] - ddc) < 3 and r["n_lines"] >= 20, r
    r2 = fit_capture((rng.standard_normal(n) + 1j * rng.standard_normal(n)).astype(np.complex64) * 0.01, fs, fc)
    assert r2 is None, ("noise must not fit", r2)
    print(f"selftest OK: planted {eps_true*1e6:+.1f} ppm, fitted {r['slope_ppm']:+.3f} ppm, intercept {r['intercept_hz']:.2f} Hz (planted {ddc}), {r['n_lines']} lines, resid {r['resid_hz']:.2f} Hz; noise -> None")

def main():
    if "--selftest" in sys.argv: selftest(); return
    ap = argparse.ArgumentParser(); ap.add_argument("rundir"); ap.add_argument("--before", type=float, default=None)
    ap.add_argument("--labels", default="HF 5 MHz,HF 7.5 MHz,HF 10 MHz,HF 12.5 MHz"); ap.add_argument("--max", type=int, default=400)
    a = ap.parse_args(); labs = [l.strip() for l in a.labels.split(",")]
    rows = [json.loads(l) for l in open(os.path.join(a.rundir, "scan.jsonl"))]
    caps = [r for r in rows if r.get("kind") == "cap" and "raw" in r and r.get("direct", 0) != 0 and r.get("label") in labs and (a.before is None or r["t"] < a.before)]
    caps = caps[:a.max]; by = {}
    for r in caps:
        u = np.fromfile(os.path.join(a.rundir, r["raw"]), np.uint8).astype(np.float32)
        x = ((u[0::2] - 127.5) + 1j * (u[1::2] - 127.5)).astype(np.complex64) / 127.5
        res = fit_capture(x, r["rate_hz"], r["fc_hz"])
        rec = {"t": r["t"], "label": r["label"], "fc": r["fc_hz"], "clip": r["clip_frac"], "fit": res}
        by.setdefault(r["label"], []).append(rec); print(json.dumps(rec))
    print(f"# {a.rundir}: {len(caps)} captures", file=sys.stderr)
    for lab, recs in by.items():
        ok = [q["fit"] for q in recs if q["fit"]]
        if not ok: print(f"#   {lab:12s} no fits", file=sys.stderr); continue
        sl = np.array([q["slope_ppm"] for q in ok]); ic = np.array([q["intercept_hz"] for q in ok])
        print(f"#   {lab:12s} n {len(ok):3d}/{len(recs):3d}  slope {np.median(sl):+8.3f} ppm (sd {sl.std():.3f}, p10 {np.percentile(sl,10):+.3f}, p90 {np.percentile(sl,90):+.3f})  intercept {np.median(ic):+7.2f} Hz  resid {np.median([q['resid_hz'] for q in ok]):.2f} Hz  lines {int(np.median([q['n_lines'] for q in ok]))}", file=sys.stderr)

if __name__ == "__main__":
    main()
