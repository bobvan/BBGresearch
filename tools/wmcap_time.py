#!/usr/bin/env python3
"""wmcap_time -- step 2 of the offline analysis of a wmcap run: WATERMARK TIMESTAMPS AGAINST HARDWARE TIMESTAMPS on the
X310's own samples (FIGURE 4 of the calibration paper).  Caleb, 2026-11-16; the method is September's x3way.py (archived
beside the 2026-09-12 run), re-derived for a tuned complex capture and for two GNSS receivers.

WHAT IS COMPARED, per capture, on ONE set of samples:
  hardware   the X310 stamps sample 0 with its own time (set from the GNSSDO+ PPS).  wmcap commands the start at
             T - pre, so the whole second T falls at  t_hw = (T - t0)  after sample 0.
  watermark  the same second as the samples themselves say it:
             1. the COMB: every line is a harmonic of one edge train, so the line phases, against RF frequency, have a
                slope equal to the time tau_c of an edge after sample 0 -- to picoseconds, but only modulo one comb cell
                (15.625 us for the odd harmonics of 32 kHz);
             2. the PULSE: notch the comb's lines out, take the envelope, and the PPS edge is the one transient left.
                Its position t_p need only be right to half a cell;
             3. t_wm = the comb edge nearest the pulse:  t_p - wrap(t_p - tau_c).
  D = t_wm - t_hw.  It is NOT zero and is not meant to be: it holds the receiver's delay from input to timestamp, the
  injection path, and the comb edge's fixed place relative to the PHC's second.  Its CONSTANCY is the result.

THE TWO-RECEIVER TERM.  The watermark is on the PHC's time (bbgld steers it to the X20P); the X310 is on the GNSSDO+.
bbgld timestamps the GNSSDO+ PPS with the PHC every second (SDP2 EXTTS, extts-gnssdo-pps.csv, class pps):
offset = PHC time of the GNSSDO+ pulse.  A positive offset means the PHC's second came EARLIER than the GNSSDO+'s by that
much, so the watermark's second arrives that much earlier in the X310's time and D is smaller by it:
      D_corr = D + offset.                     (sign DERIVED here, and CHECKED by the data: see the printed correlation)
EXTTS is quantised at 8 ns, so offset is averaged over +-avg_s seconds around T.

No hardware; read-only.  usage: wmcap_time.py RUN_DIR --extts FILE [--csv out.csv]   |   wmcap_time.py --selftest
"""
import argparse, glob, json, os, sys
import numpy as np

COMB = 32000.0
CELL = 1.0 / (2 * COMB)                   # odd harmonics only: the edge train repeats, up to a common sign, every half period


def wrap(v, p=CELL):
    return (v + p / 2) % p - p / 2


def comb_epoch(x, rate, fc, n_use=None, min_db=12.0):
    """tau_c: time after sample 0 of a comb edge, modulo CELL.  Returns (tau_c, coherence, n_lines) or None.
    Lines are the ABSOLUTE odd harmonics; each line's complex amplitude is taken by direct correlation at its nominal
    baseband frequency (the capture's clock is the reference's, so nominal is exact to parts per billion); the delay is
    the peak of |sum a_n exp(+2 pi i f_n tau)| over tau, f_n the RF frequency, refined by a parabola."""
    n = len(x) if n_use is None else min(len(x), n_use)
    t = np.arange(n) / rate; seg = x[:n]
    lo, hi = fc - 0.42 * rate, fc + 0.42 * rate
    f_rf = np.array([k * COMB for k in range(max(1, int(lo // COMB)), int(hi // COMB) + 1) if k % 2 and abs(k * COMB - fc) > 6e3])
    z = np.empty(len(f_rf), complex)
    for i in range(0, len(f_rf), 8):
        z[i:i + 8] = np.exp(-2j * np.pi * np.outer(f_rf[i:i + 8] - fc, t)) @ seg
    amp = np.abs(z); floor = np.median(np.abs(np.fft.fft(seg[:1 << int(np.log2(n))]))) * np.sqrt(n / (1 << int(np.log2(n))))
    good = 20 * np.log10(amp / floor) > min_db
    if good.sum() < 8: return None
    f, z = f_rf[good], z[good]
    w = z / np.abs(z)                                                   # unit weights: a strong line must not own the slope
    grid = np.linspace(-CELL / 2, CELL / 2, 4001)
    sc = np.abs(np.exp(2j * np.pi * np.outer(grid, f)) @ w) / len(f)
    k = int(np.argmax(sc)); g0 = grid[k]
    fine = np.linspace(g0 - 2 * (grid[1] - grid[0]), g0 + 2 * (grid[1] - grid[0]), 2001)       # 3.9 ns steps -> 7.8 ps
    sf = np.abs(np.exp(2j * np.pi * np.outer(fine, f)) @ w) / len(f); j = int(np.argmax(sf))
    if 0 < j < len(fine) - 1:
        y0, y1, y2 = sf[j - 1], sf[j], sf[j + 1]; den = y0 - 2 * y1 + y2
        tau = fine[j] + (0.5 * (y0 - y2) / den if den else 0.0) * (fine[1] - fine[0])
    else: tau = fine[j]
    return float(tau), float(sf[j]), int(len(f))


def pulse_edge(x, rate, fc, window_s=400e-6, notch_hz=60.0):
    """t_p: position of the PPS transient after sample 0, within the first window_s.  Every multiple of 32 kHz is notched
    (so the periodic comb is gone and the one-off edge is not), then the envelope's peak, by a parabola.
    Returns (t_p, peak over the window's median)."""
    n = len(x); X = np.fft.fft(x); df = rate / n; h = max(1, int(notch_hz / df))
    for k in range(int((fc - rate / 2) // COMB), int((fc + rate / 2) // COMB) + 2):
        j = int(round((k * COMB - fc) / df)) % n
        X[np.arange(j - h, j + h + 1) % n] = 0
    env = np.abs(np.fft.ifft(X)); m = int(window_s * rate); e = env[:m]; k = int(np.argmax(e))
    if 0 < k < m - 1:
        y0, y1, y2 = e[k - 1], e[k], e[k + 1]; den = y0 - 2 * y1 + y2; kk = k + (0.5 * (y0 - y2) / den if den else 0.0)
    else: kk = float(k)
    return kk / rate, float(e[k] / np.median(e))


def watermark_second(x, rate, fc):
    ce = comb_epoch(x, rate, fc)
    if ce is None: return None
    tau, coh, nl = ce; tp, psnr = pulse_edge(x, rate, fc)
    return {"t_wm": tp - wrap(tp - tau), "tau_c": tau, "t_pulse": tp, "snap": -wrap(tp - tau), "coh": coh, "n_lines": nl, "pulse_ratio": psnr}


def extts_offsets(path):
    """{utc second: offset_ns} for class pps rows.  sec is the PHC's TAI second; UTC = TAI - 37."""
    out = {}
    for ln in open(path):
        f = ln.strip().split(",")
        if len(f) >= 5 and f[4] == "pps":
            try: out[int(f[1]) - 37] = float(f[3])
            except ValueError: pass
    return out


def _selftest():
    rng = np.random.default_rng(11); ok = True; rate = 6.25e6; n = int(rate * 0.12)
    for fc, tau_edge, t_pps in ((10.3e6, 3.2117e-6, 63.70e-6), (2.8e6, 11.0453e-6, 63.70e-6 ), (15.3e6, 7.5004e-6, 70.0e-6)):
        # a comb whose edges fall at tau_edge + m*31.25 us after sample 0, and a PPS step at t_pps that coincides with a comb
        # edge to within 2 us (the watermark's two parts come from one clock); band-limited by synthesis in the frequency domain
        t = np.arange(n) / rate
        k_edge = round((t_pps - tau_edge) / (2 * CELL)); t_true = tau_edge + k_edge * 2 * CELL       # the comb edge nearest the pulse
        x = np.zeros(n, complex)
        for k in range(1, 1200, 2):
            f = k * COMB
            if abs(f - fc) < 0.48 * rate: x += (0.004 / 1.0) * np.exp(2j * np.pi * ((f - fc) * t - f * tau_edge) - 0.5j * np.pi)
        F = np.fft.fftfreq(n, 1 / rate); S = np.exp(-2j * np.pi * (F + fc) * t_true) / (1 + np.abs(F + fc) / 2e6)   # an edge: a transient at t_true
        x += 0.02 * np.fft.ifft(S) * n / 4000
        x += (rng.standard_normal(n) + 1j * rng.standard_normal(n)) * 0.002
        r = watermark_second(x.astype(np.complex64), rate, fc); err = (r["t_wm"] - t_true) * 1e9
        good = abs(err) < 0.5 and abs(r["t_pulse"] - t_true) < 1e-6
        ok &= bool(good)
        print(f"  fc {fc / 1e6:5.1f} MHz: t_wm error {err:+.3f} ns, pulse found {(r['t_pulse'] - t_true) * 1e9:+.0f} ns from truth, coh {r['coh']:.3f}, "
              f"{r['n_lines']} lines   {'OK' if good else 'FAIL'}")
    x = ((rng.standard_normal(n) + 1j * rng.standard_normal(n)) * 0.002).astype(np.complex64)
    r = comb_epoch(x, rate, 10.3e6); print(f"  noise only: {'no comb' if r is None else r}   {'OK' if r is None else 'FAIL'}"); ok &= r is None
    print("selftest", "PASSED" if ok else "FAILED"); return ok


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("run_dir", nargs="?"); ap.add_argument("--extts"); ap.add_argument("--csv")
    ap.add_argument("--avg-s", type=int, default=10); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest: sys.exit(0 if _selftest() else 1)
    from wmcap_reduce import load
    ext = extts_offsets(a.extts) if a.extts else {}
    rows = []
    for f in sorted(glob.glob(os.path.join(a.run_dir, "b*.json"))):
        s = json.load(open(f)); v = s["rx"].get("x310")
        if not v or not v.get("file"): continue
        rate = v["conditions"]["rate_hz"]; fc = v["fc_readback_hz"]; T = int(s["T_unix"])
        x = load(os.path.join(a.run_dir, v["file"]), v["format"]); r = watermark_second(x, rate, fc)
        if r is None: continue
        t_hw = (T - v["t0_full_secs"]) - v["t0_frac_secs"]                              # the second T, after sample 0, by the hardware timestamp
        near = [ext[u] for u in range(T - a.avg_s, T + a.avg_s + 1) if u in ext]
        off = float(np.mean(near)) if len(near) >= a.avg_s else None
        row = {"i": s["i"], "block": s["block"], "x310_clock": s["x310_clock"], "carrier_mhz": s["carrier_hz"] / 1e6, "rep": s["rep"], "T_unix": T,
               "D_ns": (r["t_wm"] - t_hw) * 1e9, "extts_offset_ns": off, "extts_n": len(near), "extts_at_T_ns": ext.get(T),
               "tau_c_us": r["tau_c"] * 1e6, "t_pulse_us": r["t_pulse"] * 1e6, "snap_ns": r["snap"] * 1e9, "coh": r["coh"], "n_lines": r["n_lines"],
               "pulse_ratio": r["pulse_ratio"], "applied_ppb": (s.get("bbgld") or {}).get("applied_ppb")}
        row["D_corr_ns"] = None if off is None else row["D_ns"] + off
        rows.append(row)
    if a.csv:
        keys = list(rows[0].keys())
        with open(a.csv, "w") as fh:
            fh.write(",".join(keys) + "\n")
            for r in rows: fh.write(",".join("" if r[k] is None else str(r[k]) for k in keys) + "\n")
    E = [r for r in rows if r["x310_clock"] == "external" and r["D_corr_ns"] is not None]
    print(f"  {len(rows)} X310 captures analysed; {len(E)} on the external reference with an EXTTS offset")
    print(f"  {'blk':>3s} {'carrier':>8s} {'n':>3s} {'D mean ns':>11s} {'sd':>6s} {'D_corr mean ns':>15s} {'sd':>6s} {'offset ns':>10s} {'pulse-comb snap ns (sd)':>24s} {'coh':>6s}")
    import collections
    g = collections.defaultdict(list)
    for r in E: g[(r["block"], r["carrier_mhz"])].append(r)
    res = []
    for k in sorted(g):
        v = g[k]; D = np.array([r["D_ns"] for r in v]); Dc = np.array([r["D_corr_ns"] for r in v]); res += list(Dc - Dc.mean())
        print(f"  {k[0]:3d} {k[1]:8.3f} {len(v):3d} {D.mean():11.2f} {D.std(ddof=1):6.2f} {Dc.mean():15.2f} {Dc.std(ddof=1):6.2f} {np.mean([r['extts_offset_ns'] for r in v]):10.2f} "
              f"{np.mean([r['snap_ns'] for r in v]):14.0f} ({np.std([r['snap_ns'] for r in v]):.0f}) {np.mean([r['coh'] for r in v]):6.3f}")
    if E:
        D = np.array([r["D_ns"] for r in E]); o = np.array([r["extts_offset_ns"] for r in E])
        print(f"  pooled within tune and block, D_corr residual sd: {np.std(res, ddof=len(g)):.2f} ns (n = {len(res)})")
        print(f"  sign check: correlation of D with the EXTTS offset over all external captures {np.corrcoef(D - D.mean(), o - o.mean())[0, 1]:+.2f} "
              f"(the derivation expects NEGATIVE; offset moved {o.min():.1f} to {o.max():.1f} ns)")
    I = [r for r in rows if r["x310_clock"] == "internal"]
    if I: print(f"  internal block: {len(I)} captures analysed, NOT used (device time is not GPS time; the pulse leaves the window)")


if __name__ == "__main__":
    main()
