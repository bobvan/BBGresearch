#!/usr/bin/env python3
"""wmcap_carrier -- step 3 of the offline analysis of a wmcap run: ONE CARRIER TIMED BY TWO RECEIVERS (FIGURE 5 of the
calibration paper).  Caleb, 2026-11-17.

Both receivers take the same carrier and the same watermark from one splitter, at the same moment.  In each receiver,
on its own samples, the carrier's phase is read AT THE WATERMARK'S SECOND and AGAINST THE COMB:
  1. harmonic fit (RTL only): sample rate error eps and intercept a, so that line n appears at a + n*32000/(1+eps);
     the X310 is on the reference and takes eps = 0, a = 0.
  2. find the PPS pulse of the second T (RTL: the pulse nearest T by the host's clock; X310: wmcap put it at the start).
  3. on a window starting just before that pulse: the comb lines' complex amplitudes z_n at sample 0, the comb edge
     nearest the pulse t_wm, and the comb's common phase there,  b = arg sum_n (z_n/|z_n|) exp(+2 pi i f_n t_wm).
     b holds the receiver's own oscillator phase, which the carrier's phase holds too.
  4. the carrier's amplitude z_c at sample 0, by correlation at its frequency (measured on the RTL's long capture,
     corrected by step 1, and used for both receivers).
  5. Q = wrap(arg z_c + 2 pi f_c t_wm - b) / (2 pi f_c): the carrier's time against the watermark's second, modulo one
     carrier cycle (100 ns at 10 MHz), free of either receiver's oscillator phase and start time.
  Q_rtl - Q_x310 is the disagreement between a watermark timestamp in a hobbyist receiver and the same in the X310; it
  holds the two receivers' constant delay difference, and its SCATTER is the result.
No hardware; read-only.   usage: wmcap_carrier.py RUN_DIR [--window-s 0.12] [--csv out.csv]
"""
import argparse, glob, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wmcap_reduce import load, harmonic_fit
from wmcap_time import pulse_edge, wrap, CELL, COMB


def lines_at(seg, rate, fc, a=0.0, eps=0.0, min_db=12.0, t=None):
    """(f_n true RF, unit phasors of z_n at the origin of t) for the odd harmonics in band.  t is in NOMINAL seconds."""
    n = len(seg); t = np.arange(n) / rate if t is None else t
    lo, hi = fc - 0.42 * rate, fc + 0.42 * rate
    f_rf = np.array([k * COMB for k in range(max(1, int(lo // COMB)), int(hi // COMB) + 1) if k % 2 and abs(k * COMB - fc) > 6e3])
    f_bb = a + f_rf / (1 + eps) - fc
    z = np.empty(len(f_rf), complex)
    for i in range(0, len(f_rf), 8):
        z[i:i + 8] = np.exp(-2j * np.pi * np.outer(f_bb[i:i + 8], t)) @ seg
    m = 1 << int(np.log2(n)); floor = np.median(np.abs(np.fft.fft(seg[:m]))) * np.sqrt(n / m)
    good = 20 * np.log10(np.abs(z) / floor) > min_db
    return f_rf[good], (z / np.abs(z))[good]


def epoch(f, w):
    grid = np.linspace(-CELL / 2, CELL / 2, 4001)
    sc = np.abs(np.exp(2j * np.pi * np.outer(grid, f)) @ w); g0 = grid[int(np.argmax(sc))]; st = grid[1] - grid[0]
    fine = np.linspace(g0 - 2 * st, g0 + 2 * st, 2001); sf = np.abs(np.exp(2j * np.pi * np.outer(fine, f)) @ w); j = int(np.argmax(sf))
    tau = fine[j]
    if 0 < j < len(fine) - 1:
        y0, y1, y2 = sf[j - 1], sf[j], sf[j + 1]; den = y0 - 2 * y1 + y2
        tau += (0.5 * (y0 - y2) / den if den else 0.0) * (fine[1] - fine[0])
    return float(tau), float(sf[j] / len(f))


def carrier_freq_apparent(x, rate, guess_bb, half=400.0):
    n = 1 << int(np.log2(len(x))); w = np.hanning(n); X = np.abs(np.fft.fft(x[:n] * w)); f = np.fft.fftfreq(n, 1 / rate)
    m = np.where(np.abs(f - guess_bb) < half)[0]; k = m[int(np.argmax(X[m]))]
    y0, y1, y2 = X[k - 1], X[k], X[k + 1]; d = (y2 - y0) / (2 * (2 * y1 - y0 - y2)) * 1.0      # Hann, magnitude parabola (approx)
    return float(f[k] + d * rate / n), float(20 * np.log10(X[k] / np.median(X)))


def one(seg, rate, fc, f_c_true, a=0.0, eps=0.0, refine_hz=30.0, tp_expect=None):
    """Carrier against comb, both read AT THE WINDOW'S CENTRE SAMPLE from the same samples, so a stale sample rate or
    carrier frequency has no lever arm.  Returns the carrier's phase at comb edge j (counted in cells from the watermark
    second), less the comb's common phase there, with the edge's sign taken out."""
    n = len(seg); tn = np.arange(n) / rate; f, w0 = lines_at(seg, rate, fc, a, eps)
    if len(f) < 8: return None
    tau, coh = epoch(f, w0); tp, pr = pulse_edge(seg, rate, fc); tp = float(tp); moved = False
    if tp_expect is not None and abs(tp - tp_expect) > CELL / 2:          # the fine search left the pulse the coarse search found: keep the coarse one
        tp = tp_expect; moved = True
    t_wm = tp - wrap(tp - tau)                                            # after sample 0
    kc = n // 2; tc = tn - tn[kc]                                         # nominal seconds from the centre sample
    f, w = lines_at(seg, rate, fc, a, eps, t=tc)
    tau_c, coh_c = epoch(f, w)                                            # the comb edge nearest the centre, true seconds from it
    b = np.angle(np.sum(w * np.exp(2j * np.pi * f * tau_c)))              # the comb's common phase at that edge
    j = int(round((tn[kc] / (1 + eps) + tau_c - t_wm) / CELL))            # which edge, counted from the watermark second
    h = np.hanning(n); fb0 = a + f_c_true / (1 + eps) - fc                # apparent baseband, nominal-time units
    cand = np.linspace(fb0 - refine_hz, fb0 + refine_hz, 121)
    zc = np.array([np.sum(seg * h * np.exp(-2j * np.pi * c * tc)) for c in cand]); k = int(np.argmax(np.abs(zc))); z0 = zc[k]
    nz = np.array([np.abs(np.sum(seg * h * np.exp(-2j * np.pi * (cand[k] + o) * tc))) for o in (-190, -150, -110, 110, 150, 190.0)])
    ph = np.angle(z0) + 2 * np.pi * f_c_true * tau_c - b + np.pi * (j % 2)  # carrier at the edge, against the comb, edge sign removed
    return {"ph": float(ph), "j": j, "snr_db": float(20 * np.log10(np.abs(z0) / np.median(nz))), "snap_ns": -wrap(tp - tau) * 1e9, "coh": coh_c,
            "n_lines": len(f), "pulse_ratio": float(pr), "t_wm_us": t_wm * 1e6, "tau_c_us": tau_c * 1e6, "pulse_moved": moved}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("run_dir"); ap.add_argument("--window-s", type=float, default=0.12); ap.add_argument("--csv")
    ap.add_argument("--x310-bits", type=int, default=0, help="re-quantise the X310's samples to this many bits before analysis (0: as captured)")
    ap.add_argument("--x310-quant", default="peak", help="peak: the N bits span this capture's own peak (a converter with its gain set for the signal); msb: keep the top N of the 16 bits as captured")
    ap.add_argument("--other", default="rtl", help="the receiver compared with the X310: rtl or rsp (the sidecar's key)")
    ap.add_argument("--edges", default="dominant", help="dominant: one edge of the 1 Hz square wins the chunk search (the RTL); both: either edge may win (MEASURED on the RSPduo), so candidates for T lie every half second and the host clock chooses")
    ap.add_argument("--edge-half", type=int, default=1, help="1: T's edge is the dominant edge family plus half a second (MEASURED for the RTL on MadHat); 0: it is the dominant family")
    ap.add_argument("--host-bias-s", type=float, default=0.5, help="how late the host's estimate of the stream start is (MEASURED 0.5 +- 0.2 s for the RTL on MadHat)")
    ap.add_argument("--rtl-shift-s", type=float, default=0.0, help="place the RTL window this long after the edge it found (a whole number of comb cells), e.g. +-0.5 for the other edge of the 1 Hz square")
    ap.add_argument("--carrier-guess-hz", type=float, default=None, help="true RF guess; default the sidecar's carrier_hz")
    a = ap.parse_args(); rows = []
    for jf in sorted(glob.glob(os.path.join(a.run_dir, "b*.json"))):
        s = json.load(open(jf)); vx, vr = s["rx"].get("x310"), s["rx"].get(a.other)
        if not (vx and vr and vx.get("file") and vr.get("file")): continue
        T = int(s["T_unix"]); guess = a.carrier_guess_hz or s["carrier_hz"]
        xr = load(os.path.join(a.run_dir, vr["file"]), vr["format"]); cr = vr.get("conditions", vr); rr = cr["rate_hz"]; fcr = cr["freq_hz"]
        hf = harmonic_fit(xr, rr, fcr)
        if hf is None: continue
        eps = hf["eps_ppm"] * 1e-6; ai = hf["intercept_hz"]
        fa, snr_long = carrier_freq_apparent(xr, rr, ai + guess / (1 + eps) - fcr)
        f_c = (fa + fcr - ai) * (1 + eps)                                        # true RF of the carrier
        # the pulse of second T in the RTL capture: coarse search in 1 s chunks, then the one nearest T by the host clock
        t_start = vr["t_post_host"] - vr["report"]["received"] / rr; ch = int(rr); cands = []
        for c0 in range(0, len(xr) - ch + 1, ch):
            tp, pr = pulse_edge(xr[c0:c0 + ch], rr, fcr, window_s=1.0); cands.append((float(c0 / rr) + float(tp), float(pr)))   # float(): a float32 here made every host time the same
        # The 1 Hz square has an edge every half second and the 1 s chunks return whichever is stronger, usually the same
        # one.  MEASURED on this run: that dominant edge is the one half a second from the edge the X310 stamps as T (using
        # it leaves a carrier-phase lever of exactly 0.5 s: block means followed 0.5 s x the generator's drift to 0.8 ns).
        # So: the dominant family's fractional position, plus half a second, is where T's edge lies; which second is
        # settled by the host clock, whose estimate of the stream start is LATE by about half a second on this host
        # (edges known to be T - 0.5 s were placed at T - 0.1 to T + 0.2 s), hence the + 0.5 below.
        per_ = 0.5 if a.edges == 'both' else 1.0; fr = np.array([(c[0] % per_) / per_ for c in cands]); zc_ = np.exp(2j * np.pi * fr)
        best = max(range(len(fr)), key=lambda i: np.sum(np.abs(np.angle(zc_ / zc_[i])) < 2 * np.pi * 1e-3)); n_dom = int(np.sum(np.abs(np.angle(zc_ / zc_[best])) < 2 * np.pi * 1e-3))
        if n_dom < 5: continue
        ks = np.arange(-20, 21); posT = cands[best][0] + ((ks * 0.5) if a.edges == 'both' else (ks + 0.5 * a.edge_half)) * (1 + eps)       # one true second is (1 + eps) file seconds
        est = float(t_start) + posT - T; i_ = int(np.argmin(np.abs(est - a.host_bias_s))); host_resid = float(est[i_]); tpT = (float(posT[i_]), n_dom)
        if abs(host_resid - a.host_bias_s) > (0.2 if a.edges == 'both' else 0.45): continue
        xx = load(os.path.join(a.run_dir, vx["file"]), vx["format"]); rx = vx["conditions"]["rate_hz"]; fcx = vx["fc_readback_hz"]
        if a.x310_bits:
            if a.x310_quant == "msb": step = 2.0 ** (16 - a.x310_bits) / 32767.0
            else: step = float(max(np.abs(xx.real).max(), np.abs(xx.imag).max())) / (2 ** (a.x310_bits - 1) - 1)
            xx = (np.round(xx.real / step) + 1j * np.round(xx.imag / step)) * step
        X = one(xx[:int(a.window_s * rx)], rx, fcx, f_c)
        if X is None: continue
        tpe = tpT[0] + a.rtl_shift_s * (1 + eps) / 1.0                               # file seconds (nominal) of the edge to use
        k0 = int(round((tpe - X["t_wm_us"] * 1e-6) * rr)); N = int(a.window_s * rr)      # the RTL window covers the X310's own span
        if k0 < 0 or k0 + N > len(xr): continue
        R = one(xr[k0:k0 + N], rr, fcr, f_c, ai, eps, tp_expect=tpe - k0 / rr)
        if R is None or X is None: continue
        per = 1e9 / f_c; dph = R["ph"] - X["ph"] - 2 * np.pi * f_c * (R["j"] - X["j"]) * CELL      # both brought to one edge
        d = ((dph + np.pi) % (2 * np.pi) - np.pi) / (2 * np.pi) * per
        rows.append({"i": s["i"], "T_unix": T, "f_c_hz": f_c, "eps_ppm": hf["eps_ppm"], "intercept_hz": ai, "snr_long_db": snr_long,
                     "host_resid_s": host_resid, "n_dominant_edges": n_dom, "dQ_ns": d,
                     **{"rtl_" + k: v for k, v in R.items()}, **{"x310_" + k: v for k, v in X.items()}})
        r = rows[-1]
        print(f"  {r['i']:3d} f_c {f_c:.3f} eps {hf['eps_ppm']:+.3f} ppm  rtl snr {R['snr_db']:5.1f} snap {R['snap_ns']:+6.0f} j {R['j']} lines {R['n_lines']}  "
              f"x310 snr {X['snr_db']:5.1f} snap {X['snap_ns']:+6.0f} j {X['j']}  dQ {d:+7.2f} ns  host {host_resid:+.3f} s{'  PULSE KEPT FROM COARSE' if R['pulse_moved'] else ''}", flush=True)
    if not rows: print("  nothing analysed"); return
    d = np.array([r["dQ_ns"] for r in rows]); z = np.exp(2j * np.pi * d / 100.0); mu = np.angle(z.mean()) / (2 * np.pi) * 100; dd = (d - mu + 50) % 100 - 50
    print(f"  n {len(rows)}  dQ circular mean {mu:+.2f} ns  sd {dd.std(ddof=1):.2f} ns  MAD-sd {1.4826*np.median(np.abs(dd-np.median(dd))):.2f} ns  resultant {np.abs(z.mean()):.3f}  "
          f"snr rtl {np.median([r['rtl_snr_db'] for r in rows]):.1f} x310 {np.median([r['x310_snr_db'] for r in rows]):.1f} dB (window {a.window_s} s)")
    if a.csv:
        keys = list(rows[0].keys())
        with open(a.csv, "w") as fh:
            fh.write(",".join(keys) + "\n")
            for r in rows: fh.write(",".join(str(r[k]) for k in keys) + "\n")


if __name__ == "__main__":
    main()
