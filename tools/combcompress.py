#!/usr/bin/env python3
"""Does the front end stay linear with the comb pad removed and the high-pass fitted?

THE ODD/EVEN CONTROL THIS SCRIPT ORIGINALLY USED IS INVALID, AND IS REPLACED. The
original argument was that a 50% square carries only ODD harmonics, so even positions are
empty by construction and anything appearing there is made by the receiver. Measured
2026-09-16: the comb lines are spaced **32 kHz, not 64 kHz** -- both odd and even
harmonics are present at the source, so the "control" was measuring comb power.

The reason is quantitative and unfixable here. For a pulse train of duty 0.5 + e, even
harmonic n has amplitude proportional to |sin(pi*n*e)|, so evens stay suppressed only
while n*e << 1. At 545 MHz the harmonic number is n = 17031, which demands a duty cycle
correct to 3e-5. The i210 cannot set PEROUT duty at all -- it returns EOPNOTSUPP -- so we
get whatever igb emits, and no un-settable duty is going to land within 3e-5 of 50% by
luck. The method cannot work at these harmonic numbers even in principle.

This also explains, without appeal to path ripple, the 2026-09-08 observation of evens
STRONGER than odds at 400 MHz: at n ~ 12000 the odd/even distinction is simply washed out.

THE REPLACEMENT CONTROL: ON-GRID versus MID-GRID. A comb has energy only at multiples of
its spacing, whatever its duty cycle, so the positions that are empty by construction are
the MIDPOINTS -- n*32 kHz + 16 kHz. Those stay empty for any duty. Validated on the same
captures where odd/even gave ~1 dB: on-grid vs mid-grid separates by 24.9 dB at 521 MHz
and 19.5 dB at 545 MHz.

AND THE GRID IS FITTED, NEVER ASSUMED. The first version computed bin positions as
n*COMB - fc_reported, trusting the dongle's reported centre frequency and sample rate to
be exact. They are not, and the displacement is thousands of bins against a search window
of +/-3 -- so every reading was noise at both positions, which is exactly why the
discriminants came out near zero with no consistent sign. The spacing and phase of the
grid are now fitted from the spectrum itself.

WHAT THE A/B STILL TESTS. With a real control, the question stands: does removing the pad
and fitting the high-pass drive the front end into compression?

    on-grid lines UP, mid-grid at noise      -> linear
    on-grid DOWN, or mid-grid rising         -> COMPRESSION (intermodulation fills the gaps)

ADC headroom is recorded alongside, and it is the independent witness: compression with
falling ADC peak would be incoherent.

THE CONFIG IS OPERATOR-DECLARED AND THE SCRIPT CANNOT CHECK IT. It is recorded in every
row and confirmed at the prompt, because this project has twice attributed a result to the
wrong configuration.

Usage:
    combcompress.py --config pad     -o pad.jsonl
    combcompress.py --config filter  -o filter.jsonl
    combcompress.py --compare pad.jsonl filter.jsonl
"""
import argparse, json, math, sys, time
sys.path.insert(0, "/home/bob")
sys.path.insert(0, "/home/bob/tools")   # radiolock lives here on the bench host
import numpy as np
from radiolock import radio as _radio

# The dongle lock vocabulary is keyed by SERIAL, not USB index. `rtl=0` used to map to
# BBG2 and index 0 is now BBG0, so a lock taken the old way is taken under the WRONG NAME
# with no error at all.
DEVSTR = "rtl=BBG0"

COMB = 32e3
# How far the cepstral peak at the comb period must stand above the cepstral background
# before a comb counts as detected. Calibrated on measured captures: 35.8 at 521 MHz and
# 22.8 at 545 MHz with the comb plainly present; rows with no visible comb sit near 1.
FIT_Q_MIN = 4.0
RATE = 2.4e6
NSAMP = 1 << 20
# 80 MHz is carried for the lead: with the antenna terminated the floor is the receiver's
# own kTB*NF, which passes through the same G(f) as the comb line, so line-over-floor at
# two frequencies gives the comb roll-off with conversion gain CANCELLED. Their 545 MHz
# reach number is currently bounded only to +1.2..+25.6 dB because the 80 and 545 floors
# differ by 24.4 dB and conversion gain cannot be separated from input noise. One extra
# tune collapses that.
FREQS = [80e6, 190e6, 521e6, 545e6]
# ASK THE TUNER WHICH GAINS IT HAS, and snap to those, rather than naming round numbers.
# 24.0 dB is NOT an R820T2 step -- the ones either side are 22.9 and 25.4 -- and the
# hardware silently used one of those while every row recorded "24.0". The readback cannot
# catch it: rtlsdr_get_tuner_gain returns a CACHED COPY of the request (librtlsdr sets
# dev->gain = gain on success, and dev->gain = 0 on failure), so it echoes rather than
# measures. Snapping here is what makes the recorded condition true.
GAINS_WANTED = [0.0, 8.7, 16.6, 24.0, 32.8, 40.2]


def tuner_steps(index=0):
    import ctypes
    lib = ctypes.CDLL("librtlsdr.so.0")
    lib.rtlsdr_open.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_uint32]
    lib.rtlsdr_get_tuner_gains.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_int)]
    lib.rtlsdr_get_tuner_gains.restype = ctypes.c_int
    dev = ctypes.c_void_p()
    if lib.rtlsdr_open(ctypes.byref(dev), index) != 0:
        raise RuntimeError("rtlsdr_open failed while reading the gain steps")
    try:
        n = lib.rtlsdr_get_tuner_gains(dev, None)
        buf = (ctypes.c_int * n)()
        lib.rtlsdr_get_tuner_gains(dev, buf)
        return [g / 10.0 for g in buf[:n]]
    finally:
        lib.rtlsdr_close(dev)


def snap(wanted, steps):
    out = []
    for w in wanted:
        g = min(steps, key=lambda s: abs(s - w))
        if abs(g - w) > 0.05:
            print(f"  gain {w:.1f} dB is not a tuner step -- using {g:.1f} dB")
        if g not in out:
            out.append(g)
    return out


def fit_grid(P, fc, rate, nfft, spacing=None, tol=0.2):
    """Spacing and phase from DETECTED LINE POSITIONS, not from a scan of trial grids.

    A phase-coherent scan over trial spacings looks like the obvious method and is not
    usable here: in absolute frequency the grid realigns whenever the spacing changes by
    sp^2/fc -- about 2 Hz at 521 MHz -- so the scan is a picket fence of ~50 equally good
    aliases and argmax lands on an arbitrary one, frequently at the scan boundary. A grid
    on the wrong alias still aligns across the band, but the phase that comes with it does
    not, and the on/mid split then reads the midpoints as lines.

    Taking the median gap between consecutive detected lines has no alias to be confused
    by: it measures the spacing directly, and averaging many gaps sharpens it.
    """
    binhz = rate / nfft
    f = fc + (np.arange(nfft) - nfft // 2) * binhz
    med = float(np.median(P))
    # local maxima well clear of the floor
    hi = np.where((P[1:-1] > P[:-2]) & (P[1:-1] > P[2:]) & (P[1:-1] > med + 15))[0] + 1
    if len(hi) < 20:
        return f, med, float(spacing or COMB), 0.0, 0
    lf = f[hi]
    g = np.diff(lf)
    tgt = spacing or COMB
    near = g[(g > (1 - tol) * tgt) & (g < (1 + tol) * tgt)]
    if len(near) < 10:
        return f, med, float(tgt), 0.0, len(near)
    sp = float(np.median(near))
    # phase: energy-weighted circular mean of each line's position modulo the spacing
    w = np.clip(P[hi] - med, 0, None)
    z = (w * np.exp(2j * np.pi * lf / sp)).sum()
    ph0 = float(np.angle(z) / (2 * np.pi) % 1.0)
    return f, med, sp, ph0, len(near)


def comb_q(P, rate, nfft, spacing=COMB, width=0.15):
    """Is a comb of roughly this spacing present at all?

    A comb is a PERIODIC structure in the spectrum, so the magnitude spectrum of the
    power spectrum has a peak at the comb's period. Unlike the spacing scan this has one
    peak, not an alias comb, so peak-over-background is a meaningful detection statistic.
    Measured on real captures: 22-36x with the comb plainly present."""
    x = (P - P.mean()) * np.hanning(len(P))
    C = np.abs(np.fft.rfft(x))
    q_idx = np.arange(len(C))
    binhz = rate / nfft
    with np.errstate(divide="ignore"):
        period = np.where(q_idx > 0, nfft * binhz / np.maximum(q_idx, 1), np.inf)
    near = np.abs(period - spacing) < width * spacing
    back = (period > 5e3) & (period < 400e3)
    if not near.any() or not back.any():
        return 0.0
    return float(C[near].max() / np.median(C[back]))


def on_and_mid(P, f, med, sp, ph0, tol=0.10):
    """Median line level ON the comb grid and at the MIDPOINTS between lines.

    Midpoints are empty for ANY duty cycle, which is what makes them a control. Even
    positions are empty only for a duty of exactly 0.5, which is what made them not one."""
    x = f / sp - ph0
    k = np.round(x)
    def collapse(mask, key):
        idx = np.where(mask)[0]
        if len(idx) < 50:
            return None, 0
        best = {}
        for i in idx:
            kk = key[i]
            if kk not in best or P[i] > best[kk]:
                best[kk] = P[i]
        return float(np.median(list(best.values()))) - med, len(best)
    onk = k.astype(np.int64)
    midk = np.floor(x).astype(np.int64)
    on, non = collapse(np.abs(x - k) < tol, onk)
    mid, nmid = collapse(np.abs(x - np.floor(x) - 0.5) < tol, midk)
    return on, mid, non, nmid


def one(dev, fc, gain):
    from rtldirect import Rtl
    r = Rtl(0, rate=RATE, freq=fc, direct=0, gain=gain)
    try:
        x, rep = r.capture(NSAMP)
        fc_a, rate_a, gain_a = float(r.freq), float(r.rate), r.gain
    finally:
        r.close()
    if x is None or not rep.get("clean"):
        return None, rep
    # ADC health -- capture() returns (raw-127.5)/127.5, so |.| >= 1.0 is a rail
    pk = float(max(np.abs(x.real).max(), np.abs(x.imag).max()))
    clip = float(np.mean((np.abs(x.real) >= 1.0) | (np.abs(x.imag) >= 1.0)))

    nfft = 1 << 20
    X = np.fft.fftshift(np.fft.fft(x[:nfft] * np.hanning(nfft).astype(np.float32)))
    P = 20 * np.log10(np.abs(X) + 1e-20)
    f, floor, sp, ph0, ngap = fit_grid(P, fc_a, rate_a, nfft)
    q = comb_q(P, rate_a, nfft)
    on, mid, non, nmid = on_and_mid(P, f, floor, sp, ph0)
    if on is None or mid is None:
        return None, {"clean": False, "why": "too few grid points in band"}
    # NO COMB FOUND IS NOT A MEASUREMENT OF ZERO COMB. When the comb is under the noise,
    # or when strong off-air signals dominate the energy-weighted scan (190 MHz is a busy
    # VHF band and does this reliably), the scan still returns a best spacing and
    # everything after it still looks like a number. Q below the bar means the grid was
    # not found, so the row says nothing about drive or compression either way.
    railed = q < FIT_Q_MIN
    return {
        "fc": fc_a, "gain": gain_a, "gain_req": gain, "rate": rate_a,
        "spacing_hz": sp, "grid_phase": ph0, "n_gaps": ngap,
        "on_db": on, "mid_db": mid, "discriminant_db": on - mid, "fit_q": q,
        "line_abs_db": on + floor,
        "n_on": non, "n_mid": nmid,
        "floor_db": floor,
        "adc_peak": pk, "clip_frac": clip, "fit_railed": bool(railed),
    }, rep


def run(cfg, out):
    global GAINS
    GAINS = snap(GAINS_WANTED, tuner_steps(0))
    print(f"\n  gains (snapped to this tuner's own steps): "
          + ", ".join(f"{g:.1f}" for g in GAINS))
    print(f"\n  CONFIG DECLARED: {cfg!r}")
    print("  The script cannot verify what is physically in the chain. Everything below")
    print("  is labelled with what you type here, and a wrong label is indistinguishable")
    print("  from a wrong result.")
    if input(f"  type '{cfg}' again to confirm: ").strip() != cfg:
        sys.exit("  mismatch -- nothing run.")
    lk = _radio("caleb", f"combcompress.py --config {cfg}", resource=DEVSTR).__enter__()
    import atexit; atexit.register(lambda: lk.__exit__(None, None, None))
    fh = open(out, "a")
    fh.write(json.dumps({"cond": "_meta", "config": cfg, "comb_hz": COMB,
                         "rate": RATE, "nsamp": NSAMP, "t": time.time()}) + "\n")
    print(f"\n  {'freq MHz':>9} {'gain dB':>8} {'on-grid':>8} {'mid':>8} {'discrim':>9} "
          f"{'spacing':>10} {'Q':>6} {'floor':>7} {'ADC pk':>7} {'clip%':>7}")
    for fc in FREQS:
        for g in GAINS:
            res, rep = one(0, fc, g)
            if res is None:
                print(f"  {fc/1e6:9.1f} {g:8.1f}   capture not clean: "
                      f"{rep.get('why', rep.get('short_buffers'))}")
                continue
            res.update(cond="m", config=cfg, t=time.time())
            fh.write(json.dumps(res) + "\n"); fh.flush()
            flag = "  <- CLIPPING" if res["clip_frac"] > 1e-4 else ""
            if res["fit_railed"]:
                flag += f"  <- NO GRID FOUND (Q={res['fit_q']:.1f}), row not usable"
            print(f"  {fc/1e6:9.1f} {g:8.1f} {res['on_db']:8.2f} {res['mid_db']:8.2f} "
                  f"{res['discriminant_db']:9.2f} {res['spacing_hz']:9.1f}H "
                  f"{res['fit_q']:6.1f} {res['floor_db']:7.1f} {res['adc_peak']:7.3f} "
                  f"{res['clip_frac']*100:7.3f}{flag}")
    fh.close()
    print(f"\n  wrote {out}")


def compare(a_path, b_path):
    global GAINS
    def rd(p):
        return [json.loads(l) for l in open(p) if json.loads(l).get("cond") == "m"]
    A, B = rd(a_path), rd(b_path)
    GAINS = sorted({round(r["gain"], 1) for r in A} & {round(r["gain"], 1) for r in B})
    if not GAINS:
        sys.exit("  the two files share no gain setting -- nothing is comparable.")
    ca = A[0]["config"] if A else "?"
    cb = B[0]["config"] if B else "?"
    print(f"\n  A = {ca!r} ({a_path})    B = {cb!r} ({b_path})\n")
    print(f"  {'freq':>8} {'gain':>6} | {'odd A':>7} {'odd B':>7} {'d odd':>7} | "
          f"{'mid A':>7} {'mid B':>7} {'d mid':>7} | {'discr A':>8} {'discr B':>8} | verdict")
    for fc in FREQS:
        for g in GAINS:
            ra = next((r for r in A if abs(r["fc"] - fc) < 2e6 and abs(r["gain"] - g) < .5), None)
            rb = next((r for r in B if abs(r["fc"] - fc) < 2e6 and abs(r["gain"] - g) < .5), None)
            if not ra or not rb:
                continue
            if ra.get("fit_railed") or rb.get("fit_railed"):
                print(f"  {fc/1e6:8.1f} {g:6.1f} | grid fit railed in one arm -- skipped")
                continue
            do = rb["on_db"] - ra["on_db"]
            de = rb["mid_db"] - ra["mid_db"]
            # compression = wanted lines gain less than the control does
            v = "COMPRESSING" if de > do + 3 else ("linear" if de < 3 else "marginal")
            print(f"  {fc/1e6:8.1f} {g:6.1f} | {ra['on_db']:7.2f} {rb['on_db']:7.2f} "
                  f"{do:+7.2f} | {ra['mid_db']:7.2f} {rb['mid_db']:7.2f} {de:+7.2f} | "
                  f"{ra['discriminant_db']:8.2f} {rb['discriminant_db']:8.2f} | {v}")
    print("\n  'COMPRESSING' = the MID-GRID control gained more than the comb lines did.")
    print("  That is the signature: drive making the wanted lines relatively weaker.")
    # the free rider
    print("\n  === edge test: 521 vs 545 MHz (a ~9 ns edge predicts 521 stronger by ~9.4 dB) ===")
    for name, S in (("A/" + ca, A), ("B/" + cb, B)):
        for g in GAINS:
            r521 = next((r for r in S if abs(r["fc"] - 521e6) < 2e6 and abs(r["gain"] - g) < .5), None)
            r545 = next((r for r in S if abs(r["fc"] - 545e6) < 2e6 and abs(r["gain"] - g) < .5), None)
            if r521 and r545:
                print(f"    {name:<12} gain {g:5.1f}: 521 - 545 = "
                      f"{r521['on_db'] - r545['on_db']:+6.2f} dB")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", choices=["pad", "filter"])
    ap.add_argument("-o", "--out")
    ap.add_argument("--compare", nargs=2, metavar=("PAD", "FILTER"))
    a = ap.parse_args()
    if a.compare:
        compare(*a.compare)
    elif a.config:
        run(a.config, a.out or f"{a.config}.jsonl")
    else:
        ap.error("give --config pad|filter, or --compare A B")
