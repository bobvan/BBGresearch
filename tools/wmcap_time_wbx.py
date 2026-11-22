#!/usr/bin/env python3
"""wmcap_time_wbx -- FINE time of the watermark against the X310's hardware timestamp at a tune where the comb's lines are
SIDEBANDS and the PPS edge may not be resolvable (Caleb, 2026-11-22; written and hashed BEFORE the WBX data of that day).

Why wmcap_time.py is not enough above HF: the card places each comb edge on an 8 ns grid, so the edges carry a sawtooth
phase modulation at f_m = 64 kHz x frac(1953.125 / (1 + adj)).  At harmonic n the line at n x 32 kHz is then weak or
absent and the energy sits in sidebands at n x 32 kHz + m f_m.  But EACH sideband order m is itself a comb: its lines are
32 kHz apart (odd n: 64 kHz), and across n their phases have the same slope, the time tau of an edge after sample 0; the
order contributes one phase common to all its lines, which a slope does not see.  So tau is fitted per order, on the
lines of that order alone, exactly as comb_epoch does for order 0.

Per capture:  for each order m in -M..M: tau_m (modulo CELL = 15.625 us), coherence, number of lines over min_db.
  tau = the tau_m of the order with the most lines (ties: highest coherence); the spread of tau_m over orders with >= 8
  lines is reported, wrapped about tau: it is the internal check that the orders agree.
  F = wrap(tau - t_hw): the comb edge nearest the hardware's whole second, i.e. FINE time only.  F_corr = F + offset.
  The PPS edge is looked for as in wmcap_time, with the sidebands notched as well as the harmonics; its ratio is
  reported and it is NOT used.  With --full (30.048 MHz), D = t_wm - t_hw is also given, t_wm chosen by the PPS edge.
No hardware; read-only.  usage: wmcap_time_wbx.py RUN_DIR --extts FILE [--csv out.csv] [--orders 8] [--full] | --selftest"""
import argparse, glob, json, os, sys
import numpy as np
COMB = 32000.0; CELL = 1.0 / (2 * COMB)
def wrap(v, p=CELL): return (v + p / 2) % p - p / 2
def f_m(adj_ppb): return 64000.0 * ((1953.125 / (1 + adj_ppb * 1e-9)) % 1.0)
class Spec:
    """one windowed FFT of the capture; a line at a KNOWN frequency is read from its nearest bin, with the phase
    corrected for the bin offset (arg X[j] = phi + pi delta (n-1)/n for a window symmetric about (n-1)/2)."""
    def __init__(self, x, rate):
        self.n = len(x); self.rate = rate; w = np.hanning(self.n); self.X = np.fft.fft(x * w) / w.sum(); self.df = rate / self.n
        self.floor = np.median(np.abs(self.X))
    def line(self, f_bb):
        b = np.asarray(f_bb) / self.df; j = np.round(b).astype(int); d = b - j
        return self.X[j % self.n] * np.exp(-1j * np.pi * d * (self.n - 1) / self.n) / np.maximum(np.sinc(d) / (1 - d * d + 1e-12), 1e-3)
def order_epoch(sp, fc, df_off, min_db=12.0):
    """tau for the comb of lines at (odd n) x 32 kHz + df_off; steering uses n x 32 kHz, so df_off adds only a common phase."""
    rate = sp.rate; lo, hi = fc - 0.42 * rate, fc + 0.42 * rate
    ks = [k for k in range(max(1, int(lo // COMB)), int(hi // COMB) + 1) if k % 2 and abs(k * COMB + df_off - fc) > 6e3 and lo < k * COMB + df_off < hi]
    if len(ks) < 8: return None
    f_h = np.array(ks) * COMB; z = sp.line(f_h + df_off - fc)
    good = 20 * np.log10(np.abs(z) / sp.floor + 1e-30) > min_db
    if good.sum() < 8: return None
    f, w = f_h[good], z[good] / np.abs(z[good])
    # the FFT's phases are referred to sample 0, so a line exp(2 pi i (f - fc)(t - tau')) ... the slope against RF frequency is -2 pi tau
    grid = np.linspace(-CELL / 2, CELL / 2, 4001); sc = np.abs(np.exp(2j * np.pi * np.outer(grid, f)) @ w) / len(f); g0 = grid[int(np.argmax(sc))]
    fine = np.linspace(g0 - 2 * (grid[1] - grid[0]), g0 + 2 * (grid[1] - grid[0]), 2001); sf = np.abs(np.exp(2j * np.pi * np.outer(fine, f)) @ w) / len(f); j = int(np.argmax(sf))
    if 0 < j < len(fine) - 1:
        y0, y1, y2 = sf[j - 1], sf[j], sf[j + 1]; den = y0 - 2 * y1 + y2; tau = fine[j] + (0.5 * (y0 - y2) / den if den else 0.0) * (fine[1] - fine[0])
    else: tau = fine[j]
    return float(tau), float(sf[j]), int(len(f)), float(np.median(20 * np.log10(np.abs(z[good]) / sp.floor)))
def pps_edge(x, rate, fc, fm, M, window_s=400e-6, notch_hz=60.0):
    n = len(x); X = np.fft.fft(x); df = rate / n; h = max(1, int(notch_hz / df))
    for k in range(int((fc - rate / 2) // COMB), int((fc + rate / 2) // COMB) + 2):
        for m in range(-M, M + 1):
            j = int(round((k * COMB + m * fm - fc) / df)) % n; X[np.arange(j - h, j + h + 1) % n] = 0
    env = np.abs(np.fft.ifft(X)); mm = int(window_s * rate); e = env[:mm]; k = int(np.argmax(e))
    return k / rate, float(e[k] / np.median(e))
def analyse(x, rate, fc, adj_ppb, M):
    fm = f_m(adj_ppb); per = {}; sp = Spec(x, rate)
    for m in range(-M, M + 1):
        r = order_epoch(sp, fc, m * fm)
        if r: per[m] = r
    if not per: return None
    best = max(per, key=lambda m: (per[m][2], per[m][1])); tau = per[best][0]
    oth = [wrap(per[m][0] - tau) for m in per if m != best]
    tp, pr = pps_edge(x, rate, fc, fm, M)
    return {"tau": tau, "best_order": best, "coh": per[best][1], "n_lines": per[best][2], "line_db": per[best][3], "n_orders": len(per),
            "order_spread_ns": (float(np.std(oth)) * 1e9 if len(oth) > 1 else None), "order0": per.get(0, (None,) * 4)[2], "t_pps": tp, "pps_ratio": pr, "f_m": fm}
def extts_offsets(path):
    out = {}
    for ln in open(path):
        f = ln.strip().split(",")
        if len(f) >= 5 and f[4] == "pps":
            try: out[int(f[1]) - 37] = float(f[3])
            except ValueError: pass
    return out
def _selftest():
    rng = np.random.default_rng(5); ok = True; rate = 12.5e6; n = int(rate * 0.02); t = np.arange(n) / rate
    for fc, adj, tau_true in ((30.348e6, 29371.0, 3.2117e-6), (150.3e6, 29371.0, 11.0453e-6), (500.3e6, 29371.0, 7.5004e-6)):
        # edges of a 32 kHz square wave, each placed on an 8 ns grid (floor), the grid sliding as adj makes the period a
        # non-integer number of ticks: the card's sawtooth.  Synthesised line by line from the edge times.
        fm = f_m(adj); per = 15625e-9; ne = int(n / rate / per) + 2; k = np.arange(ne); ideal = tau_true + k * per
        slip = (k * (fm / 64000.0)) % 1.0; te = ideal - slip * 8e-9 + 4e-9; sgn = np.where(k % 2 == 0, 1.0, -1.0)
        x = np.zeros(n, complex); lo, hi = fc - 0.45 * rate, fc + 0.45 * rate
        F = np.fft.fftfreq(n, 1 / rate) + fc; S = np.zeros(n, complex)
        for j in range(0, ne, 64): S += (sgn[j:j + 64, None] * np.exp(-2j * np.pi * np.outer(te[j:j + 64], F))).sum(0)
        x = np.fft.ifft(S) * 0.02; x += (rng.standard_normal(n) + 1j * rng.standard_normal(n)) * 0.0005
        r = analyse(x.astype(np.complex64), rate, fc, adj, 8); 
        if r is None: print(f"  fc {fc/1e6:.1f}: no fit  FAIL"); ok = False; continue
        err = wrap(r["tau"] - tau_true) * 1e9; good = abs(err) < 6.0      # the sawtooth's own mean places the edge within the 8 ns grid
        ok &= bool(good); print(f"  fc {fc/1e6:6.1f} MHz: tau error {err:+.2f} ns, best order {r['best_order']:+d}, {r['n_lines']} lines, order 0 lines {r['order0']}, "
                                f"{r['n_orders']} orders, spread {r['order_spread_ns']}  {'OK' if good else 'FAIL'}")
    print("selftest", "PASSED" if ok else "FAILED"); return ok
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("run_dir", nargs="?"); ap.add_argument("--extts"); ap.add_argument("--csv"); ap.add_argument("--orders", type=int, default=8)
    ap.add_argument("--avg-s", type=int, default=10); ap.add_argument("--full", action="store_true"); ap.add_argument("--selftest", action="store_true"); a = ap.parse_args()
    if a.selftest: sys.exit(0 if _selftest() else 1)
    from wmcap_reduce import load
    ext = extts_offsets(a.extts) if a.extts else {}; rows = []
    for f in sorted(glob.glob(os.path.join(a.run_dir, "b*.json"))):
        s = json.load(open(f)); v = s["rx"].get("x310")
        if not v or not v.get("file"): continue
        rate = v["conditions"]["rate_hz"]; fc = v["fc_readback_hz"]; T = int(s["T_unix"]); adj = (s.get("bbgld") or {}).get("applied_ppb")
        row = {"i": s["i"], "block": s["block"], "carrier_mhz": s["carrier_hz"] / 1e6, "fc_mhz": fc / 1e6, "rep": s["rep"], "T_unix": T, "clean": v.get("clean"), "pps_latch": json.dumps(v.get("pps_latch")), "applied_ppb": adj}
        r = analyse(load(os.path.join(a.run_dir, v["file"]), v["format"]), rate, fc, adj, a.orders) if adj is not None else None
        near = [ext[u] for u in range(T - a.avg_s, T + a.avg_s + 1) if u in ext]; off = float(np.mean(near)) if len(near) >= a.avg_s else None
        if r:
            t_hw = (T - v["t0_full_secs"]) - v["t0_frac_secs"]; F = wrap(r["tau"] - t_hw) * 1e9
            row.update({"fitted": True, "F_ns": F, "F_corr_ns": None if off is None else F + off, "extts_offset_ns": off, **{k: r[k] for k in ("best_order", "coh", "n_lines", "line_db", "n_orders", "order_spread_ns", "order0", "pps_ratio", "f_m")},
                        "pps_minus_hw_us": (r["t_pps"] - t_hw) * 1e6})
            if a.full:
                D = (r["t_pps"] - wrap(r["t_pps"] - r["tau"]) - t_hw) * 1e9; row.update({"D_ns": D, "D_corr_ns": None if off is None else D + off})
        else: row.update({"fitted": False, "extts_offset_ns": off})
        rows.append(row)
    keys = sorted(set(k for r in rows for k in r))
    if a.csv:
        with open(a.csv, "w") as fh:
            fh.write(",".join(keys) + "\n")
            for r in rows: fh.write(",".join("" if r.get(k) is None else str(r.get(k)) for k in keys) + "\n")
    import collections; g = collections.defaultdict(list)
    for r in rows: g[r["carrier_mhz"]].append(r)
    for c in sorted(g):
        v = g[c]; fit = [r for r in v if r["fitted"] and r.get("F_corr_ns") is not None]
        if not fit: print(f"  {c:9.3f} MHz: {len(v)} captures, 0 fitted"); continue
        Fc = np.array([r["F_corr_ns"] for r in fit]); m = np.angle(np.mean(np.exp(2j * np.pi * Fc / (CELL * 1e9)))) / (2 * np.pi) * CELL * 1e9; res = np.array([wrap((x - m) * 1e-9) * 1e9 for x in Fc])
        print(f"  {c:9.3f} MHz: {len(v)} captures, {len(fit)} fitted; F_corr mean {m:+9.2f} ns, sd {res.std(ddof=1):6.2f} ns; orders used {sorted(set(r['best_order'] for r in fit))}, "
              f"lines {np.median([r['n_lines'] for r in fit]):.0f}, order-0 lines {[r['order0'] for r in fit][0]}, between-order spread {np.nanmedian([r['order_spread_ns'] or np.nan for r in fit]):.2f} ns, PPS ratio {np.median([r['pps_ratio'] for r in fit]):.1f}"
              + (f"; D_corr mean {np.mean([r['D_corr_ns'] for r in fit]):.2f} sd {np.std([r['D_corr_ns'] for r in fit], ddof=1):.2f} ns" if a.full else ""))
if __name__ == "__main__": main()
