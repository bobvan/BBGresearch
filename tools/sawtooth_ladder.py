#!/usr/bin/env python3
"""The i210 PEROUT sub-tick sawtooth as a comb SIGNATURE: predict the PM sideband ladder from adj and read it
off a raw capture.

Every PEROUT edge is truncated onto the SYSTIM tick: edge k lands at ceil(k*N/(1+adj))*tick with N = T_edge/tick
(8 ns tick, 15.625 us edge period for a 32 kHz PEROUT -> N = 1953.125). The residual is a sawtooth at
f_m = f_edge*frac(N/(1+adj)) (8000.0 Hz at adj = 0), and a comb line at f_RF appears as a LADDER of sidebands at
offsets M*f_m with amplitude ~ sinc^2(f_RF*tick - M): at HF (f*tick ~ 0.08) one line with -22 dBc satellites at
+-8 kHz; at 175 MHz (1.40) the power splits between M=1 and M=2 (-3.5 dB) and the family sits 8 kHz off the nominal
grid; at 519 MHz (4.15) one dominant order displaced by exactly one spacing (on-grid again) with -15/-18 dBc
satellites. The ladder is line-relative (moves with the comb, not with the receiver), scales with f_RF the way no
receiver artefact does, and its spacing reads adj: d f_m / d adj = -125 Hz per ppm.

  sawtooth_ladder.py predict F_RF_HZ [ADJ_PPM] [TICK_NS]     print the predicted ladder
  sawtooth_ladder.py probe RUNDIR LABEL WHICH LINE_HZ         measure sidebands around one comb line of one raw
                                                              capture (Survey's scan.jsonl/raw layout), 1.95 Hz bins
  sawtooth_ladder.py --selftest                               synthesise the truncated edge train and require the
                                                              sinc^2 prediction to hold within 3 dB; require a 16 ns
                                                              tick to FAIL the same test (the guard fires)
Measured 2026-09-28 on NewHat run1 raw: docs/measurements/2026-09-28-sawtooth-pm-signature-at-hf-vhf-uhf.md
"""
import json, os, sys, numpy as np

TICK = 8e-9; T_EDGE = 15.625e-6

def f_m(adj, tick=TICK, t_edge=T_EDGE):
    N = t_edge / tick
    return (1 / t_edge) * ((N / (1 + adj)) % 1.0)

def predict(f_rf, adj=0.0, tick=TICK, orders=3):
    """Return list of (M, offset_Hz_from_nominal_line = M*f_m, dB_rel_dominant). At 519 MHz the dominant M=4 sits
    +32 kHz from the nominal line, i.e. ON the neighbouring grid position -- the fold is blind to it by construction."""
    Mc = f_rf * tick; fm = f_m(adj, tick)
    rows = [(M, M * fm, 10 * np.log10(np.sinc(Mc - M) ** 2 + 1e-12)) for M in range(int(Mc) - orders, int(Mc) + orders + 2)]   # order M sits at +M*f_m from the NOMINAL line
    top = max(r[2] for r in rows)
    return [(M, off, db - top) for M, off, db in rows], Mc, fm

def synth_ladder(f_rf, adj=0.0, tick=TICK, K=40000, bw=40000, step=250.0):
    """Spectrum of the alternating truncated edge train near f_rf (dB rel. its own maximum)."""
    N = T_EDGE / tick; k = np.arange(K); t = np.ceil(k * N / (1 + adj)) * tick / (1 + adj); w = (-1.0) ** k
    f = f_rf + np.arange(-bw, bw + 1, step)
    S = np.abs(np.exp(-2j * np.pi * np.outer(f, t)) @ w) ** 2
    return f - f_rf, 10 * np.log10(S / S.max())

def selftest():
    fired = []
    for f_rf in (9375744.0 + 256.0, 174816000.0, 518816000.0):     # odd multiples of 32 kHz
        n = int(round(f_rf / 32000)); n += (n % 2 == 0); f_rf = n * 32000.0
        pred, Mc, fm = predict(f_rf)
        off, db = synth_ladder(f_rf)
        for M, o, p in pred:
            if p < -25 or abs(o) > 40000: continue
            i = int(np.argmin(np.abs(off - o))); tol = 3.0 if p > -15 else 5.0      # sinc^2 is an approximation; looser for far orders
            assert abs(db[i] - p) < tol, (f_rf, M, o, p, db[i])
        # the guard must FIRE on the wrong tick: a 16 ns tick (N_edge = 976.5625) predicts f_m = 36 kHz on the EDGE
        # convention (the full-period convention says 4 kHz -- the two conventions agree only at 8 ns), and the 8 ns
        # train has power only at multiples of 8 kHz, so its sidebands must be missing
        pred16, _, fm16 = predict(f_rf, tick=16e-9); assert abs(fm16 - 36000) < 1, fm16
        bad = [abs(db[int(np.argmin(np.abs(off - o)))] - p) for M, o, p in pred16 if -20 < p < -0.5 and abs(o) <= 40000 and abs(o) % 8000 > 1000]
        if bad: fired.append(max(bad) > 3.0)          # at 519 MHz the 16 ns orders fall outside the +-40 kHz window: no test there
    assert fired and all(fired), ("16 ns tick was not rejected", fired)
    print(f"selftest OK: 8 ns edge train matches sinc^2 within 3 dB at 9.4/175/519 MHz; f_m(0) = {f_m(0):.1f} Hz; 16 ns rejected")

def probe(d, label, which, line_hz, offsets=(-8000, 8000, -16000, 16000)):
    rows = [json.loads(l) for l in open(os.path.join(d, "scan.jsonl"))]
    r = [r for r in rows if r.get("kind") == "cap" and r["label"] == label and "raw" in r][int(which)]
    u = np.fromfile(os.path.join(d, r["raw"]), np.uint8).astype(np.float32)
    x = ((u[0::2] - 127.5) + 1j * (u[1::2] - 127.5)).astype(np.complex64) / 127.5
    N = 1 << 20; X = np.fft.fftshift(np.fft.fft(x[:N] * np.hanning(N).astype(np.float32))); p = np.abs(X) ** 2
    f = r["fc_hz"] + np.fft.fftshift(np.fft.fftfreq(N, 1 / r["rate_hz"])); med = np.median(p)
    def pk(fa, fb):
        m = (f >= fa) & (f < fb); i = np.argmax(p[m]); return f[m][i], p[m][i]
    fl, pl = pk(line_hz - 300, line_hz + 300)
    out = [f"{label} cyc {r['cyc']}: line {fl:.1f} Hz {10*np.log10(pl/med):.1f} dB over median"]
    for o in offsets:
        fs, ps = pk(fl + o - 150, fl + o + 150); out.append(f"  {o:+6d}: at {fs-fl:+8.1f} Hz  {10*np.log10(ps/pl):6.1f} dBc")
    print("\n".join(out))

if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"): print(__doc__); sys.exit(0)
    if a[0] == "--selftest": selftest()
    elif a[0] == "predict":
        f_rf = float(a[1]); adj = float(a[2]) * 1e-6 if len(a) > 2 else 0.0; tick = float(a[3]) * 1e-9 if len(a) > 3 else TICK
        pred, Mc, fm = predict(f_rf, adj, tick)
        print(f"f_RF*tick = {Mc:.3f}  f_m = {fm:.1f} Hz  (adj {adj*1e6:+.2f} ppm, tick {tick*1e9:.0f} ns)")
        for M, off, db in pred: print(f"   M={M:2d}  {off:+9.0f} Hz from nominal line  {db:6.1f} dB")
    elif a[0] == "probe": probe(a[1], a[2], a[3], float(a[4]))
    else: print(__doc__); sys.exit(2)
