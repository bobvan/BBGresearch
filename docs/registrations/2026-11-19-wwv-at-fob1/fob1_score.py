#!/usr/bin/env python3
"""Scores REGISTRATION-fob1.md + AMENDMENT-fob1-1.md on FoB1 dongle pieces (Survey, 2026-11-19; written before any FoB1 HF sample was read).
The tone measure, tone table and thresholds are Caleb's v2 rule (score_wwv_identity_v2.py, PREREGISTERED_wwv_identity_v2.md),
copied, with two adaptations forced by the receiver and stated in the registration's terms: the reduced rate is 5,000 S/s
(250 kS/s / 50; his is 4,000), so the 0.5 s, 2 Hz tone measure uses 2,500 samples; and a piece's start time comes from the
host's clock around the capture call (uncertain by about half a second: one USB buffer), not from a sample count alone.
usage: fob1_score.py --look PIECE.json        (step 1: saturation, comb lines, strongest line near 10 MHz; nothing else)
       fob1_score.py --noon PIECE.json ...    (verdict for the noon set)
       fob1_score.py --series PIECE.json ...  (carrier offset per piece)
       fob1_score.py --selftest"""
import sys, json, os, numpy as np
DEC = 50; ON_DB = 5.0; PIECE_S = 2.5; COMB = 32000.0
WWV = {**{m: 500 for m in (4,6,12,14,16,20,22,24,26,28,32,34,36,38,40,42,52,54,56,58)}, **{m: 600 for m in (1,3,5,7,11,13,15,17,19,21,23,25,27,31,33,35,37,39,41,53,55,57)}, 2: 440}
def load(jf):
    s = json.load(open(jf)); u = np.fromfile(os.path.join(os.path.dirname(os.path.abspath(jf)), s["file"]), np.uint8).astype(np.float32)
    x = ((u[0::2] - 127.5) + 1j * (u[1::2] - 127.5)) / 127.5; fs = float(s["conditions"]["rate_hz"]); fc = float(s["conditions"]["freq_hz"])
    n = len(x); ta = s["t_call"] + 0.25; tb = s["t_return"] - n / fs                 # two host-clock estimates of sample 0
    return s, x, fs, fc, 0.5 * (ta + tb) if abs(ta - tb) < 2.0 else ta, (ta, tb)
def narrow(x, fs, fb):
    t = np.arange(len(x)) / fs; y = x * np.exp(-2j * np.pi * fb * t); m = len(y) // DEC * DEC; return y[:m].reshape(-1, DEC).mean(1), fs / DEC
def spec(z, rate, pad=8):
    n = len(z); w = np.hanning(n); Z = np.fft.fftshift(np.fft.fft(z * w, pad * n)) / w.sum(); return np.fft.fftshift(np.fft.fftfreq(pad * n, 1 / rate)), 20 * np.log10(np.abs(Z) + 1e-20)
def thr_db(half_hz, T):                                                             # AMENDMENT 1: the threshold knows how many bins were searched
    N = max(2.0, 2.0 * half_hz * T); return 10 * np.log10((np.log(N) + 0.577) / np.log(2)) + 6.0
def line(x, fs, fc, f_rf, half, med_half):
    """Comb line near f_rf: (offset Hz, level dB, dB over the +-med_half median).  Presence is judged on the AVERAGE of the piece's
    one-second periodograms (1 Hz resolution); the offset is then refined coherently within +-1.5 Hz of that peak."""
    z, rate = narrow(x, fs, f_rf - fc); B = int(rate); k = len(z) // B; w = np.hanning(B)
    P = (np.abs(np.fft.fftshift(np.fft.fft(z[:k * B].reshape(k, B) * w, axis=1), axes=1)) ** 2).mean(0); f = np.fft.fftshift(np.fft.fftfreq(B, 1 / rate))
    m = np.abs(f) <= half; i = np.argmax(P[m]); med = np.median(P[np.abs(f) <= med_half]); f0 = float(f[m][i]); over = float(10 * np.log10(P[m][i] / med))
    ff, PP = spec(z, rate, 4); mm = np.abs(ff - f0) <= 1.5; j = np.argmax(PP[mm])
    return float(ff[mm][j]), float(PP[mm][j]), over
def scale(x, fs, fc):
    L = {n: line(x, fs, fc, n * COMB, 300.0, 2000.0) for n in (309, 311, 313, 315)}; ok = {n: v for n, v in L.items() if v[2] >= 10.0}
    if len(ok) < 2: return None, None, L
    ns = np.array(sorted(ok)); fa = np.array([n * COMB + ok[n][0] for n in ns]); sl, ic = np.polyfit(ns * COMB, fa, 1)   # apparent = sl * true + ic
    return sl, ic, L
def bandpow(z, rate, tt, off, seg):
    B = int(0.5 * rate); zz = z[seg] * np.exp(-2j * np.pi * off * tt[seg]); n = len(zz) // B * B; zc = zz[:n].reshape(-1, B); w = np.hanning(B)
    return 10 * np.log10(np.mean(np.abs(np.fft.fft(zc * w, axis=1)[:, [0, 1, -1]]).max(1) ** 2) / w.sum() ** 2)
def carrier(x, fs, fc):
    """-> dict: frame ('comb' or 'dongle'), apparent RF of the carrier, its offset from 10 MHz in that frame, dB over the +-50 Hz median, comb lines."""
    sl, ic, L = scale(x, fs, fc); frame = "comb" if sl is not None else "dongle"; f10 = sl * 10e6 + ic if sl is not None else 10e6; half = 2.0 if sl is not None else 100.0
    z, rate = narrow(x, fs, f10 - fc); f, P = spec(z, rate, 4); m = np.abs(f) <= half; i = np.argmax(P[m]); med = np.median(P[np.abs(f) <= 50.0]); need = thr_db(half, len(x) / fs)
    return dict(frame=frame, f10_apparent=f10, off_hz=float(f[m][i]) / (sl or 1.0), level_db=float(P[m][i]), over_db=float(P[m][i] - med), comb={n: [round(v, 2) for v in L[n]] for n in L},
                scale_ppm=None if sl is None else (sl - 1) * 1e6, present=bool(P[m][i] - med >= need), need_db=float(need), _z=(f10 + float(f[m][i])))
def tone_test(x, fs, fc, f_car, t_start):
    z, rate = narrow(x, fs, f_car - fc); tt = np.arange(len(z)) / rate; K = int(PIECE_S * rate); rows = []
    ctl = np.median([bandpow(z, rate, tt, s_ * o, slice(k, k + K)) for k in range(0, len(z) - K + 1, K) for o in (550.0, 650.0) for s_ in (1, -1)])
    for k in range(0, len(z) - K + 1, K):
        seg = slice(k, k + K); t0 = t_start + k / rate; minute = int(t0 % 3600 // 60); s0 = t0 % 60; s1 = s0 + PIECE_S
        v = {T: (bandpow(z, rate, tt, T, seg), bandpow(z, rate, tt, -T, seg)) for T in (500.0, 600.0, 440.0)}
        pres = {T: min(v[T]) >= ctl + ON_DB for T in v}; kind = "on" if (s0 >= 2.5 and s1 <= 45.0) else ("off" if (s0 >= 47.5 and s1 <= 60.0) else "edge")
        rows.append((minute, s0, kind, v, pres))
    on = [r for r in rows if r[2] == "on" and WWV.get(r[0])]; off = [r for r in rows if r[2] == "off"]
    if len(on) < 4 or len(off) < 2: return "NOT TESTABLE", rows, ctl, None, None
    f_on = sum(r[4][float(WWV[r[0]])] for r in on) / len(on); f_off = sum(any(r[4].values()) for r in off) / len(off)
    return ("PASS" if (f_on >= 0.7 and f_off <= 0.1) else "FAIL"), rows, ctl, f_on, f_off
def look(jf):
    s, x, fs, fc, t0, est = load(jf); a = np.abs(x.view(np.float32)); clip = float((a >= 0.99).mean()); c = carrier(x, fs, fc)
    print(f"{os.path.basename(jf)}: {len(x)/fs:.1f} s, clean={s['report'].get('clean')}, peak {s['adc_peak']:.3f}, rms {s['rms']:.4f}, codes {s['codes_i']}/{s['codes_q']}, at or above 0.99: {clip:.2%} -> {'SATURATED: STOP' if clip > 0.01 else 'not saturated'}")
    for n, v in c["comb"].items(): print(f"   comb line {n} ({n*COMB/1e6:.3f} MHz): strongest within +-300 Hz at {v[0]:+.1f} Hz, {v[2]:.1f} dB over the +-2 kHz median -> {'PRESENT' if v[2] >= 10 else 'absent'}")
    print(f"   frame: {c['frame']}" + (f", receiver scale {c['scale_ppm']:+.2f} ppm" if c['scale_ppm'] is not None else " (fewer than two comb lines: no scale)"))
    print(f"   strongest line near 10 MHz: {c['off_hz']:+.3f} Hz in the {c['frame']} frame, {c['over_db']:.1f} dB over the +-50 Hz median (needs {c['need_db']:.1f}) -> carrier {'PRESENT' if c['present'] else 'absent'}")
    print(f"   start-time estimates (host clock): {est[0] % 60:.2f} and {est[1] % 60:.2f} s of the minute")
def noon(files):
    res = []
    for jf in files:
        s, x, fs, fc, t0, est = load(jf); c = carrier(x, fs, fc); v, rows, ctl, f_on, f_off = tone_test(x, fs, fc, c["_z"], t0)
        res.append(dict(piece=os.path.basename(jf), start_sec=t0 % 60, minute=int(t0 % 3600 // 60), frame=c["frame"], carrier_off_hz=c["off_hz"], carrier_over_db=c["over_db"], carrier_present=c["present"],
                        scale_ppm=c["scale_ppm"], tone=v, f_on=f_on, f_off=f_off, control_db=float(ctl), comb=c["comb"], adc_peak=s["adc_peak"], clean=s["report"].get("clean")))
        print(f"{os.path.basename(jf)}: start :{t0 % 60:05.2f} of minute {int(t0 % 3600 // 60):02d}; carrier {c['off_hz']:+.3f} Hz ({c['frame']} frame) {c['over_db']:.1f} dB over -> {'PRESENT' if c['present'] else 'absent'}; TONE {v}" + ("" if f_on is None else f" (scheduled tone in {f_on:.0%} of on-pieces, any pair in {f_off:.0%} of off-pieces)"))
        for r in rows: print(f"     min {r[0]:02d} s {r[1]:5.1f} [{r[2]:4s}] WWV {WWV.get(r[0], 0):3d} | " + " | ".join(f"{int(T)}: {r[3][T][0]:6.1f} {r[3][T][1]:6.1f} {'P' if r[4][T] else '.'}" for T in (500.0, 600.0, 440.0)))
    npass = sum(r["tone"] == "PASS" for r in res); ncar = sum(r["carrier_present"] for r in res)
    verdict = "RECEIVED AT FoB1" if npass >= 4 else ("CARRIER ONLY (a carrier at 10 MHz, not identified)" if ncar >= 4 else "NOT RECEIVED")
    print(f"VERDICT: {verdict}   (tone PASS in {npass} of {len(res)}; carrier present in {ncar} of {len(res)}; weakest carrier margin {min(r['carrier_over_db'] for r in res):.1f} dB; needed: see AMENDMENT-fob1-1)")
    json.dump(dict(verdict=verdict, pieces=res), open("fob1_noon_score.json", "w"), indent=1)
def series(files):
    out = []
    for jf in files:
        s, x, fs, fc, t0, est = load(jf); c = carrier(x, fs, fc)
        out.append(dict(piece=os.path.basename(jf), t_start=t0, minute=int(t0 // 60), frame=c["frame"], off_hz=c["off_hz"], over_db=c["over_db"], present=c["present"], scale_ppm=c["scale_ppm"], adc_peak=s["adc_peak"]))
        print(f"{os.path.basename(jf)}: {c['off_hz']:+.3f} Hz ({c['frame']}) {c['over_db']:.1f} dB over {'PRESENT' if c['present'] else 'absent'}")
    json.dump(out, open("fob1_series_score.json", "w"), indent=1)
def selftest():
    rng = np.random.default_rng(3); fs = 250000.0; fc = 9.99e6; T = 35.0; n = int(fs * T); t = np.arange(n) / fs; eps = 3.0e-6; t_call = 1795111888.0 - 0.25   # stream starts at second 28.0
    def tone(f_true, amp): return amp * np.exp(2j * np.pi * (f_true * (1 + eps) - fc) * t)
    sec = (28.0 + t) % 60; am = 1 + 0.5 * np.cos(2 * np.pi * 600 * t) * ((sec >= 0) & (sec < 45) & (28.0 + t < 60))     # minute 11 -> 600 Hz; the next minute (12) has 500 but is 'edge'
    x = tone(10e6 + 0.30, 0.02) * am + sum(tone(k * COMB, 0.01) for k in (309, 311, 313, 315)) + 0.03 * (rng.standard_normal(n) + 1j * rng.standard_normal(n))
    u = np.empty(2 * n, np.uint8); u[0::2] = np.clip(np.round(x.real * 127.5 + 127.5), 0, 255); u[1::2] = np.clip(np.round(x.imag * 127.5 + 127.5), 0, 255); u.tofile("/tmp/_st.u8") if False else u.tofile(os.path.join(os.environ.get("SCR", "."), "_st.u8"))
    jf = os.path.join(os.environ.get("SCR", "."), "_st.json"); json.dump(dict(file="_st.u8", conditions=dict(rate_hz=fs, freq_hz=fc), t_call=t_call, t_return=t_call + 0.25 + T, report=dict(clean=True), adc_peak=0.2, rms=0.05, codes_i=30, codes_q=30), open(jf, "w"))
    s, xx, fs_, fc_, t0, est = load(jf); c = carrier(xx, fs_, fc_); v, rows, ctl, f_on, f_off = tone_test(xx, fs_, fc_, c["_z"], t0)
    assert c["frame"] == "comb" and abs(c["scale_ppm"] - 3.0) < 0.05 and abs(c["off_hz"] - 0.30) < 0.03 and c["present"], c
    assert v == "PASS" and f_on == 1.0 and f_off == 0.0, (v, f_on, f_off)
    # no tone at all -> FAIL; no comb -> dongle frame
    x2 = tone(10e6 + 0.30, 0.02) + 0.03 * (rng.standard_normal(n) + 1j * rng.standard_normal(n)); u[0::2] = np.clip(np.round(x2.real * 127.5 + 127.5), 0, 255); u[1::2] = np.clip(np.round(x2.imag * 127.5 + 127.5), 0, 255); u.tofile(os.path.join(os.environ.get("SCR", "."), "_st.u8"))
    s, xx, fs_, fc_, t0, est = load(jf); c2 = carrier(xx, fs_, fc_); v2, *_ = tone_test(xx, fs_, fc_, c2["_z"], t0)
    assert c2["frame"] == "dongle" and c2["present"] and abs(c2["off_hz"] - (0.30 + 30.0)) < 0.1 and v2 == "FAIL", (c2, v2)
    # noise only -> carrier absent
    x3 = 0.03 * (rng.standard_normal(n) + 1j * rng.standard_normal(n)); u[0::2] = np.clip(np.round(x3.real * 127.5 + 127.5), 0, 255); u[1::2] = np.clip(np.round(x3.imag * 127.5 + 127.5), 0, 255); u.tofile(os.path.join(os.environ.get("SCR", "."), "_st.u8"))
    s, xx, fs_, fc_, t0, est = load(jf); c3 = carrier(xx, fs_, fc_); assert not c3["present"], c3
    print(f"selftest: (a) comb frame, scale {c['scale_ppm']:+.2f} ppm (truth +3.00), carrier {c['off_hz']:+.3f} Hz (truth +0.300), tone PASS  (b) no tone, no comb: dongle frame, carrier {c2['off_hz']:+.2f} Hz (truth +30.30), tone FAIL  (c) noise: carrier absent ({c3['over_db']:.1f} dB)")
if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"): print(__doc__); sys.exit(0)
    {"--look": lambda: look(sys.argv[2]), "--noon": lambda: noon(sys.argv[2:]), "--series": lambda: series(sys.argv[2:]), "--selftest": selftest}[sys.argv[1]]()
