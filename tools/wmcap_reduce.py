#!/usr/bin/env python3
"""wmcap_reduce -- step 1 of the offline analysis of a wmcap run: the HARMONIC FIT of every capture (Caleb, 2026-11-16).

For each raw capture: find the comb's lines at the ABSOLUTE odd harmonics n of 32 kHz, measure each line's apparent
frequency (Hann window, its matching three-point interpolation), and fit  f_apparent(n) = a + b*n  robustly.
  sample rate error   eps = 32000/b - 1          (eps > 0: the receiver's clock runs FAST, lines read closer together)
  intercept           a                           (Hz; the displacement common to all lines)
  tune error          a reported as  -(a)  =  frequency actually set minus frequency requested, IN THE RECEIVER'S OWN
                      CLOCK UNITS.  That reading holds where the tuning oscillator and the sampling clock share one
                      crystal, and where the comb's lines are its own harmonics (HF).  It is a property of the fit, and
                      what it means for each receiver is the paper's to say (section 4.5).
The comb is on the PHC's time, which bbgld steers to its GNSS receiver; eps is therefore against that clock, with the
servo's short-term wander in it (the sidecar's applied_ppb is carried into the output).

No hardware, read-only on the run directory.  Timing (the comb's epoch, the pulse, FIGURE 4) is step 2 and not here.
usage: wmcap_reduce.py RUN_DIR [--csv out.csv]      |      wmcap_reduce.py --selftest
"""
import argparse, glob, json, os, sys
import numpy as np

COMB = 32000.0


def load(path, fmt):
    a = np.load(path)
    if fmt.startswith("int16"):
        s = 32767.0 if "32767" in fmt else 32768.0
        return (a[:, 0].astype(np.float32) + 1j * a[:, 1].astype(np.float32)) / s
    if fmt.startswith("uint8"):
        return ((a[:, 0].astype(np.float32) - 127.5) + 1j * (a[:, 1].astype(np.float32) - 127.5)) / 127.5
    return a.astype(np.complex64)


def harmonic_fit(x, rate, fc, search_hz=1500.0, min_db=15.0, max_n=1 << 22):
    """Returns a dict (eps_ppm, intercept_hz, n_lines, n_pos, resid_hz, snr_med_db) or None.  Indexed by ABSOLUTE harmonic."""
    n = 1 << int(np.floor(np.log2(min(len(x), max_n))))
    X = np.fft.fftshift(np.fft.fft(x[:n] * np.hanning(n))); P = np.abs(X); df = rate / n
    floor = np.median(P); h = max(2, int(search_hz / df))
    lo, hi = fc - 0.42 * rate, fc + 0.42 * rate
    cand = []
    for nh in range(max(1, int(lo // COMB)), int(hi // COMB) + 1):
        if nh % 2 == 0 or abs(nh * COMB - fc) < 4 * search_hz: continue
        k0 = int(round((nh * COMB - fc) / df)) + n // 2
        if k0 - h < 1 or k0 + h + 2 > n: continue
        k = k0 - h + int(np.argmax(P[k0 - h:k0 + h + 1]))
        if k < 1 or k > n - 2: continue
        cand.append((nh, k))
    if len(cand) < 8: return None
    # the lines share one displacement (tune error plus a small scale term): take it as the MEDIAN, then refine near it
    disp = np.median([(k - n // 2) * df + fc - nh * COMB for nh, k in cand]); h2 = max(2, int(150.0 / df))
    ns, fs, ws, snr = [], [], [], []
    for nh, _ in cand:
        k0 = int(round((nh * COMB + disp - fc) / df)) + n // 2
        if k0 - h2 < 1 or k0 + h2 + 2 > n: continue
        k = k0 - h2 + int(np.argmax(P[k0 - h2:k0 + h2 + 1]))
        s = 20 * np.log10(P[k] / floor)
        if s < min_db or k < 1 or k > n - 2: continue
        a_, b_, c_ = P[k - 1], P[k], P[k + 1]; d = 2 * (c_ - a_) / (a_ + 2 * b_ + c_)
        ns.append(nh); fs.append((k + d - n // 2) * df + fc); ws.append(P[k]); snr.append(s)
    if len(ns) < 8: return None
    ns, fs, ws = np.array(ns, float), np.array(fs), np.array(ws); keep = np.ones(len(ns), bool)
    for _ in range(6):                                            # weighted least squares, 4-sigma clipped
        A = np.vstack([np.ones(keep.sum()), ns[keep]]).T; sw = np.sqrt(ws[keep] / ws.max())
        c, *_ = np.linalg.lstsq(A * sw[:, None], fs[keep] * sw, rcond=None)
        r = fs - (c[0] + c[1] * ns); sd = np.std(r[keep]); nk = keep & (np.abs(r) < 4 * max(sd, 1e-6))
        if (nk == keep).all() or nk.sum() < 8: break
        keep = nk
    return {"eps_ppm": float((COMB / c[1] - 1) * 1e6), "intercept_hz": float(c[0]), "n_lines": int(keep.sum()), "n_pos": len(cand),
            "resid_hz": float(np.std(r[keep])), "snr_med_db": float(np.median(snr)), "bin_hz": float(df)}


def _selftest():
    rng = np.random.default_rng(5); ok = True
    for rate, fc, secs, eps, tune in ((2.0e6, 10.3e6, 4.0, +0.87e-6, +3.4), (6.25e6, 10.3e6, 0.12, 0.0, 0.0), (2.048e6, 10.3e6, 2.0, -3.8e-6, -1.526)):
        n = int(rate * secs); t = np.arange(n) / rate
        # a receiver whose clock is fast by eps and whose tune landed `tune` Hz ABOVE the request, in its own units:
        # a true tone at f appears at  f/(1+eps) - (fc + tune)  from its centre
        x = sum(np.exp(2j * np.pi * (k * COMB / (1 + eps) - (fc + tune)) * t + 1j * k) for k in range(1, 2000, 2)
                if abs(k * COMB - fc) < 0.42 * rate).astype(np.complex64) * 0.003
        x += (rng.standard_normal(n) + 1j * rng.standard_normal(n)).astype(np.complex64) * 0.02
        x += 0.2 * np.exp(2j * np.pi * (10.0e6 - fc + 11.0) * t)                    # a strong carrier, not on the comb
        r = harmonic_fit(x, rate, fc)
        good = r and abs(r["eps_ppm"] - eps * 1e6) < 0.02 and abs(-r["intercept_hz"] - tune) < 0.05
        ok &= bool(good)
        print(f"  rate {rate / 1e6:.3f} MS/s {secs:g} s: eps {r['eps_ppm']:+.4f} ppm (truth {eps * 1e6:+.4f}), tune {-r['intercept_hz']:+.3f} Hz "
              f"(truth {tune:+.3f}), {r['n_lines']}/{r['n_pos']} lines, resid {r['resid_hz']:.4f} Hz   {'OK' if good else 'FAIL'}")
    x = ((rng.standard_normal(1 << 21) + 1j * rng.standard_normal(1 << 21)) * 0.02).astype(np.complex64)
    r = harmonic_fit(x, 2e6, 10.3e6); print(f"  noise only: {'no fit' if r is None else r}   {'OK' if r is None else 'FAIL'}"); ok &= r is None
    print("selftest", "PASSED" if ok else "FAILED"); return ok


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("run_dir", nargs="?"); ap.add_argument("--csv"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest: sys.exit(0 if _selftest() else 1)
    rows = []
    for f in sorted(glob.glob(os.path.join(a.run_dir, "b*.json"))):
        s = json.load(open(f))
        for rx, v in s["rx"].items():
            if not v.get("file"): continue
            c = v.get("conditions", {}); rate = c.get("rate_hz") or v.get("rate_hz"); fc = v.get("fc_readback_hz") or v.get("freq_hz")
            x = load(os.path.join(a.run_dir, v["file"]), v["format"]); r = harmonic_fit(x, rate, fc)
            row = {"i": s["i"], "block": s["block"], "x310_clock": s["x310_clock"], "carrier_mhz": s["carrier_hz"] / 1e6, "rep": s["rep"], "rx": rx,
                   "T_unix": s["T_unix"], "applied_ppb": (s.get("bbgld") or {}).get("applied_ppb"), "adc_peak": v.get("adc_peak"), "clip_frac": v.get("clip_frac")}
            row.update(r or {"eps_ppm": None}); rows.append(row)
    if a.csv:
        keys = ["i", "block", "x310_clock", "carrier_mhz", "rep", "rx", "T_unix", "applied_ppb", "adc_peak", "clip_frac", "eps_ppm", "intercept_hz", "n_lines", "n_pos", "resid_hz", "snr_med_db", "bin_hz"]
        with open(a.csv, "w") as fh:
            fh.write(",".join(keys) + "\n")
            for r in rows: fh.write(",".join("" if r.get(k) is None else str(r[k]) for k in keys) + "\n")
    import collections
    g = collections.defaultdict(list)
    for r in rows:
        if r.get("eps_ppm") is not None: g[(r["rx"], r["block"], r["x310_clock"], r["carrier_mhz"])].append(r)
    print(f"  {'rx':5s} {'blk':>3s} {'clock':8s} {'carrier':>8s} {'n':>3s} {'eps ppm (median, sd)':>24s} {'tune error Hz (median, sd)':>28s} {'lines':>6s} {'resid Hz':>9s} {'ADC pk':>7s}")
    for k in sorted(g):
        v = g[k]; e = np.array([r["eps_ppm"] for r in v]); t = -np.array([r["intercept_hz"] for r in v])
        print(f"  {k[0]:5s} {k[1]:3d} {k[2]:8s} {k[3]:8.3f} {len(v):3d} {np.median(e):+13.4f} {np.std(e):9.4f} {np.median(t):+16.3f} {np.std(t):10.3f} "
              f"{int(np.median([r['n_lines'] for r in v])):6d} {np.median([r['resid_hz'] for r in v]):9.4f} {np.median([r['adc_peak'] for r in v]):7.3f}")


if __name__ == "__main__":
    main()
