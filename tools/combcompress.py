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
# VALIDITY: the grid fit's own residual, as a FRACTION of the spacing.
#
# An absolute threshold was wrong. Calibrated on strong spectra the residual is 0.6 Hz, but
# in the pad arm -- where the comb is 30 dB down -- line positions are noisier and good
# fits sit at 350-1200 Hz while still producing coherent, monotone, tightly repeating
# discriminants. The number that matters is not the residual itself but the residual
# against the +/-10% window the on/mid split uses: scatter beyond about 4% of a spacing
# starts pushing a meaningful share of lines out of their own windows.
#
# It separates the real failures cleanly: rows with no comb at all fit 15-23 lines with
# 9-10% residuals and absurd spacings (34656 Hz, 33756 Hz), and 190 MHz -- where off-air
# signals capture the line picker -- sits at 4.7-6.1% on every row.
RESID_MAX_FRAC = 0.04
# MEASURED, not guessed. 40 was set alongside the residual criterion on measured data and
# was far too conservative -- it would have capped the PCB's comb frequency at 60 kHz for
# no reason. Synthetic combs in matched noise at 25 dB per line, 20 trials each: the fit
# recovers spacing to 0.05 Hz and lands the phase correctly 100% of the time down to
# 23 lines (100 kHz in a 2.4 MHz window); it degrades to 60% at 11 lines and fails
# entirely at 5. 20 is the honest floor.
MIN_LINES = 20
REPS = 3


def fit_ok(r):
    """Is this row's grid fit good enough to measure against? Applied at run AND at
    analysis time, so a stored row can be re-judged without re-taking it."""
    sp = r.get("spacing_hz") or 0.0
    return (sp > 0 and r.get("n_lines", 0) >= MIN_LINES
            and r.get("resid_hz", 9e9) < RESID_MAX_FRAC * sp)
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


def pick_lines(P, med, minsep, thr=12.0, nmax=400):
    """Strongest local maxima, each at least `minsep` bins from an already accepted one.

    The separation is what makes this find the comb rather than the noise. At minsep =
    0.45*spacing the picker returns a median gap of 0.517 spacings -- it accepts a noise
    peak, or the interleaved half-spacing structure, between every pair of real lines. At
    0.8*spacing it returns exactly 75 lines across a 75.0-spacing band with every gap
    within 10% of 1.000."""
    cand = np.where((P[1:-1] > P[:-2]) & (P[1:-1] > P[2:]) & (P[1:-1] > med + thr))[0] + 1
    if len(cand) == 0:
        return np.zeros(0, int)
    cand = cand[np.argsort(P[cand])[::-1]]
    out = np.zeros(0, int)
    for i in cand:
        if out.size == 0 or np.abs(out - i).min() >= minsep:
            out = np.append(out, i)
            if out.size >= nmax:
                break
    return np.sort(out)


def fit_grid(P, fc, rate, nfft, comb=COMB):
    """Fit the comb grid IN BIN INDEX RELATIVE TO BAND CENTRE -- never in absolute frequency.

    This is the whole fix. Referencing the grid phase to absolute frequency means
    phase = frac(f/sp), whose derivative is -f/sp^2: at 521 MHz that is 0.51 cycles per Hz
    of spacing error, so the spacing must be known to 0.98 Hz just to get the phase within
    half a cycle. It was not, and the grid landed on the MIDPOINTS -- reported as a -20 dB
    discriminant that looked like a result.

    Referencing to band centre removes the amplification: (f - fc) spans +/-1.2 MHz, about
    +/-37 lines, so a spacing good to ~85 Hz suffices. Four hundred times looser, and the
    fit delivers 0.6 Hz.

    Returns (spacing_bins, phase_bins, n_lines, residual_bins)."""
    binhz = rate / nfft
    med = float(np.median(P))
    S0 = comb / binhz
    hi = pick_lines(P, med, minsep=0.8 * S0)
    if len(hi) < 12:
        return None
    b = hi.astype(float) - nfft / 2.0
    gaps = np.diff(b)
    near = gaps[(gaps > 0.8 * S0) & (gaps < 1.25 * S0)]
    if len(near) < 8:
        return None
    S = float(np.median(near))
    b0 = float(np.median(b - np.round(b / S) * S))
    keep = None
    for _ in range(4):
        k = np.round((b - b0) / S)
        keep = np.abs(b - (k * S + b0)) < 0.20 * S
        if keep.sum() < 8:
            break
        A = np.vstack([k[keep], np.ones(keep.sum())]).T
        S, b0 = np.linalg.lstsq(A, b[keep], rcond=None)[0]
    k = np.round((b - b0) / S)
    rms = float(np.std((b - (k * S + b0))[keep]))
    return float(S), float(b0), int(keep.sum()), rms


def on_and_mid(P, nfft, S, b0, tol=0.10):
    """Median line level ON the comb grid and at the MIDPOINTS between lines.

    Midpoints are empty for ANY duty cycle, which is what makes them a control. Even
    positions are empty only for a duty of exactly 0.5, which is what made them not one.

    Both are medians over ~75 grid points across the band -- this folds across FREQUENCY,
    not across time. A single capture gives one periodogram; replication across captures
    is what supplies the error bar, and is done by the caller."""
    med = float(np.median(P))
    x = (np.arange(nfft) - nfft / 2.0 - b0) / S
    k = np.round(x)
    def take(mask, key):
        idx = np.where(mask)[0]
        if len(idx) < 20:
            return None, 0
        best = {}
        for i in idx:
            kk = key[i]
            if kk not in best or P[i] > best[kk]:
                best[kk] = P[i]
        return float(np.median(list(best.values()))) - med, len(best)
    on, non = take(np.abs(x - k) < tol, k.astype(np.int64))
    mid, nmid = take(np.abs(x - np.floor(x) - 0.5) < tol, np.floor(x).astype(np.int64))
    return on, mid, non, nmid, med


def once(fc, gain):
    """One capture -> one periodogram -> one (on, mid) pair. No averaging here."""
    from rtldirect import Rtl
    r = Rtl(0, rate=RATE, freq=fc, direct=0, gain=gain)
    try:
        x, rep = r.capture(NSAMP)
        fc_a, rate_a, gain_a = float(r.freq), float(r.rate), r.gain
    finally:
        r.close()
    if x is None or not rep.get("clean"):
        return None, rep
    pk = float(max(np.abs(x.real).max(), np.abs(x.imag).max()))
    clip = float(np.mean((np.abs(x.real) >= 1.0) | (np.abs(x.imag) >= 1.0)))
    nfft = 1 << 20
    X = np.fft.fftshift(np.fft.fft(x[:nfft] * np.hanning(nfft).astype(np.float32)))
    P = 20 * np.log10(np.abs(X) + 1e-20)
    g = fit_grid(P, fc_a, rate_a, nfft)
    if g is None:
        return None, {"clean": False, "why": "no comb grid found"}
    S, b0, nline, rms = g
    binhz = rate_a / nfft
    on, mid, non, nmid, floor = on_and_mid(P, nfft, S, b0)
    if on is None or mid is None:
        return None, {"clean": False, "why": "too few grid points in band"}
    return {
        "fc": fc_a, "gain": gain_a, "gain_req": gain, "rate": rate_a,
        "spacing_hz": S * binhz, "resid_hz": rms * binhz, "n_lines": nline,
        "on_db": on, "mid_db": mid, "discriminant_db": on - mid,
        "n_on": non, "n_mid": nmid, "floor_db": floor,
        "adc_peak": pk, "clip_frac": clip,
    }, rep


def one(dev, fc, gain, reps=None):
    """REPS independent captures at one setting, so the number carries an error bar.

    The on/mid medians already fold across ~75 comb lines, but that is frequency
    averaging within a single 0.437 s periodogram -- it says nothing about how much the
    answer moves from capture to capture. Replication is the only thing that does, and a
    discriminant quoted without one is a point estimate of unknown precision."""
    reps = reps or REPS
    got = []
    last = {}
    for _ in range(reps):
        res, rep = once(fc, gain)
        last = rep
        if res is not None:
            got.append(res)
    if not got:
        return None, last
    out = dict(got[-1])
    for key in ("on_db", "mid_db", "discriminant_db", "spacing_hz", "resid_hz",
                "floor_db", "adc_peak"):
        vals = [r[key] for r in got]
        out[key] = float(np.median(vals))
        out[key + "_spread"] = float(max(vals) - min(vals))
    out["reps"] = len(got)
    out["clip_frac"] = max(r["clip_frac"] for r in got)
    # A fit that does not describe the lines cannot measure them.
    out["fit_bad"] = not fit_ok(out)
    return out, last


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
    print(f"\n  {'freq MHz':>9} {'gain':>6} {'on-grid':>8} {'mid':>8} {'discrim':>9} "
          f"{'+/-':>6} {'spacing':>10} {'resid':>7} {'ADC pk':>7} {'clip%':>7}")
    print(f"  ('+/-' is the full spread of {REPS} independent captures, not a std error)")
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
            if res["fit_bad"]:
                flag += (f"  <- GRID FIT BAD (resid {100*res['resid_hz']/res['spacing_hz']:.1f}%"
                         f" of spacing, {res['n_lines']} lines), row not usable")
            print(f"  {fc/1e6:9.1f} {g:6.1f} {res['on_db']:8.2f} {res['mid_db']:8.2f} "
                  f"{res['discriminant_db']:9.2f} {res['discriminant_db_spread']:6.2f} "
                  f"{res['spacing_hz']:9.2f}H {res['resid_hz']:6.1f}H "
                  f"{res['adc_peak']:7.3f} {res['clip_frac']*100:7.3f}{flag}")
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
            if not fit_ok(ra) or not fit_ok(rb):
                print(f"  {fc/1e6:8.1f} {g:6.1f} | grid fit railed in one arm -- skipped")
                continue
            do = rb["on_db"] - ra["on_db"]
            de = rb["mid_db"] - ra["mid_db"]
            # COMPRESSION IS A RACE BETWEEN THE TWO, not a threshold on the control.
            # The old rule ("linear" only if the control moved less than 3 dB) was written
            # when the control was supposed to be empty by construction. It is not: the
            # comb carries its own broadband pedestal, measured by switching the comb off,
            # so the control moves whenever the comb does. Judging that as "marginal"
            # labelled a clean linear result marginal in 18 of 20 rows.
            v = ("COMPRESSING" if de > do else
                 "linear" if do - de > 3 else "marginal")
            print(f"  {fc/1e6:8.1f} {g:6.1f} | {ra['on_db']:7.2f} {rb['on_db']:7.2f} "
                  f"{do:+7.2f} | {ra['mid_db']:7.2f} {rb['mid_db']:7.2f} {de:+7.2f} | "
                  f"{ra['discriminant_db']:8.2f} {rb['discriminant_db']:8.2f} | {v}")
    print("\n  'COMPRESSING' = the MID-GRID control gained MORE than the comb lines did.")
    print("  The control is not expected to stay put: the comb carries its own pedestal")
    print("  (confirmed by switching the comb off), so it rises with the comb. What must")
    print("  not happen is the control gaining FASTER than the lines.")
    # the free rider
    print("\n  === edge test: 521 vs 545 MHz ===")
    print("  A trapezoid envelope |sinc(pi*t_r*f)| makes this ratio depend on the edge")
    print("  rate alone. A ~9 ns edge predicts 521 stronger by ~9.4 dB. NOTE the ratio is")
    print("  NON-MONOTONIC in t_r -- it swings through nulls -- so one frequency pair can")
    print("  refute a value but cannot determine one. That needs a sweep.")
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
