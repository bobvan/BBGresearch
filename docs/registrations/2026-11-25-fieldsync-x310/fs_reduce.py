#!/usr/bin/env python3
"""fs_reduce -- one X310 field-sync capture -> one JSON row (Survey, 2026-11-25; registration 512df000..., amendment 1).
Usage: fs_reduce.py <capture.sc16> <sidecar.json> <channel>   or   --selftest
Row: per-field arrivals (seconds after the first sample), their robust sigma, and the capture value
     v = median over detected fields of (t_first_frac + arrival) mod FIELD_T   [nominal field period; the station's
     rate is removed later by the scorer's straight line].
Time is carried as (integer second, fraction) and never as a float64 epoch (238 ns quantisation)."""
import sys, json, os, numpy as np
sys.path.insert(0, "/home/bob/git/BBGresearch-survey/tools")
import pn511_core as P
THRESH = 8.0; MINF = 10; UP = 16
def fine_peak(c, k, up=UP, half=8):
    """Band-limited interpolation of the complex correlation about sample k (amendment 1), then a parabola on |c|."""
    seg = c[k - half:k + half]; n = seg.size
    F = np.fft.fft(seg); Z = np.zeros(n * up, complex); h = n // 2
    Z[:h] = F[:h]; Z[-h:] = F[-h:]; m = np.abs(np.fft.ifft(Z)) * up
    j = int(np.argmax(m[(half - 2) * up:(half + 2) * up])) + (half - 2) * up
    a, b, d = m[j - 1], m[j], m[j + 1]; off = 0.5 * (a - d) / (a - 2 * b + d + 1e-30)
    return (k - half) + (j + off) / up
def reduce(x, rate, lo_hz, ch):
    pil = P.channel_edge(ch) + P.PILOT_OFFSET
    ref = P.reference(rate, lo_hz, pil, [(-0.25e6, 5.6e6)])
    c = P.correlate(x, ref); mag = np.abs(c); med = np.median(mag); mad = np.median(np.abs(mag - med)) * 1.4826 + 1e-30
    step = P.FIELD_T * rate; k0 = int(np.argmax(mag)); j = -int(k0 // step); out = []
    while True:
        c0 = k0 + j * step
        if c0 < 12: j += 1; continue
        if c0 > mag.size - 12: break
        lo, hi = max(int(c0 - 0.25 * step), 10), min(int(c0 + 0.25 * step), mag.size - 10)
        kk = lo + int(np.argmax(mag[lo:hi])); sn = (mag[kk] - med) / mad
        if sn >= THRESH: out.append((j, fine_peak(c, kk) / rate, float(sn)))
        j += 1
    return out
def value(fields, t_frac):
    if len(fields) < MINF: return None, None
    a = np.array([t_frac + t for _, t, _ in fields]); f = np.array([j for j, _, _ in fields], float)
    r = a - f * P.FIELD_T; r = r - np.round((r - r[0]) / P.FIELD_T) * P.FIELD_T      # one field's phase, same cycle
    v = float(np.median(r)); sc = float(np.median(np.abs(r - v)) * 1.4826)
    return v % P.FIELD_T, sc
def selftest():
    rng = np.random.default_rng(1); rate = 6.25e6; ch = 33; lo = P.channel_edge(ch) + 3e6
    pil = P.channel_edge(ch) + P.PILOT_OFFSET; ref = P.reference(rate, lo, pil, [(-0.25e6, 5.6e6)])
    n = int(0.5 * rate); errs = []
    for true_off in (1000.37, 20411.81, 77003.5):                 # samples; fractional parts exercise the interpolation
        x = (rng.normal(size=n) + 1j * rng.normal(size=n)) * 0.3
        k = 0
        while True:
            pos = true_off + k * P.FIELD_T * rate
            if pos + ref.size + 2 > n: break
            i0 = int(np.floor(pos)); fr = pos - i0
            F = np.fft.fft(ref, 1 << 15); sh = np.fft.ifft(F * np.exp(-2j * np.pi * np.fft.fftfreq(1 << 15) * fr))[:ref.size + 1]
            x[i0:i0 + ref.size + 1] += sh * 0.2; k += 1
        fl = reduce(x.astype(np.complex64), rate, lo, ch); v, sc = value(fl, 0.25)
        want = (0.25 + true_off / rate) % P.FIELD_T; d = (v - want + P.FIELD_T / 2) % P.FIELD_T - P.FIELD_T / 2
        errs.append(d * 1e9); assert len(fl) >= 18 and abs(d) < 3e-9 and sc < 20e-9, (len(fl), d, sc)
    # a noise-only capture yields no value (the threshold knows nothing passes)
    fl = reduce(((rng.normal(size=n) + 1j * rng.normal(size=n)) * 0.3).astype(np.complex64), rate, lo, ch)
    assert value(fl, 0.0)[0] is None, len(fl)
    print("selftest OK: arrival errors (ns)", [round(e, 2) for e in errs], "; noise-only capture gives no value (%d fields)" % len(fl))
if __name__ == "__main__":
    if sys.argv[1] == "--selftest": selftest(); sys.exit(0)
    raw, side, ch = sys.argv[1], json.load(open(sys.argv[2])), int(sys.argv[3])
    u = np.fromfile(raw, dtype=np.int16); x = (u[0::2].astype(np.float32) + 1j * u[1::2].astype(np.float32)) / 32768.0
    rate = float(side["rate_hz"]); lo = float(side["freq_hz"]); secs = int(side["t0_full_secs"]); frac = float(side["t0_frac_secs"])
    fl = reduce(x, rate, lo, ch); v, sc = value(fl, frac)
    print(json.dumps(dict(file=os.path.basename(raw), ch=ch, t0_full_secs=secs, t0_frac_secs=frac, n=int(x.size), rate=rate, lo=lo,
                          adc_peak=float(np.abs(u).max() / 32768.0), nfields=len(fl), v_s=v, within_ns=None if sc is None else sc * 1e9,
                          sn_med=float(np.median([s for _, _, s in fl])) if fl else None, clean=bool(side.get("clean", True)),
                          fields=[[j, round(t, 12), round(s, 1)] for j, t, s in fl])))
