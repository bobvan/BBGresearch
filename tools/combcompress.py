#!/usr/bin/env python3
"""Does the front end stay linear with the comb pad removed and the high-pass fitted?

The VNA settled the FILTER: -3 dB at 89.8 MHz, passband 450-700 MHz at -0.29 dB, and
-38.90 dB of total comb power against the 30 dB pad's -30.00 -- 8.9 dB LESS into the front
end while lifting UHF lines +29.7 dB. What it cannot settle is a property of the real
chain: whether the receiver COMPRESSES.

THE OBSERVABLE, and why it is trustworthy. A 50% square carries ONLY ODD harmonics, so
the even positions between them are empty by construction. Anything appearing there is
made by the receiver. That gives a control which cannot be faked by a strong signal --
the failure mode every other indicator here has had.

    odd lines UP, even control at noise      -> linear
    odd lines DOWN, even control UP          -> COMPRESSION

The second is not hypothetical. At 190 MHz, changing only the pad, odd lines went
+26.42 -> +20.79 dB while the even control went +14.73 -> +23.44, with ADC peak at 0.78 of
full scale: 24 dB more drive made the WANTED lines weaker and the CONTROL stronger.

ONLY THE SEPARATION IS USED, NEVER THE RATIO. `2026-09-08-comb-reach.md` prohibits
quantitative even/odd readings in this fixture -- it measured evens STRONGER than odds at
400 MHz, which exceeds the bound for both duty asymmetry (|cos pi*d| <= 1) and edge
asymmetry (|A+ - A-|/(A+ + A-) <= 1), so only unmatched-path ripple can produce it. What
survives is that no off-air signal preferentially lands on odd multiples of 32 kHz, so a
consistent odd-over-even SEPARATION is real evidence of a square-wave comb.

PRE-REGISTERED PREDICTIONS, written before any data:

  LINEAR (expected)   filter/no-pad raises the odd-line discriminant at 521 and 545 MHz
                      from the recorded -0.12/-0.14/-0.18 dB (at 20/30/40 dB gain, 30 dB
                      pad) to clearly positive; the even control stays within a dB or two
                      of the noise; ADC peak FALLS, since total power is 8.9 dB lower.
  COMPRESSED          the even control rises with the odd lines, or the odd lines fall as
                      gain increases. ADC peak approaches 1.0.
  NO CHANGE           discriminant stays near zero at UHF -> the deficit was never drive,
                      and the edge is the remaining suspect.

TWO FREE RIDERS, same run, no extra setup:
  * 521 vs 545 MHz. If the edge is ~9 ns, the trapezoid null at 555.6 MHz should make 521
    read about 9.4 dB stronger than 545. First real data on the drive-versus-edges fork.
  * 80 MHz with the antenna terminated, which collapses the lead's 24 dB-wide bound on
    comb reach -- see the FREQS comment. Note their caution: "excess over the 1/f
    envelope" is comb-frequency-independent but NOT receiver-gain-independent, which is
    why 521-vs-545 is a clean pair (G(f) barely moves) where 80-vs-545 is not.
  * the gain sweep. Usable gain was frequency-DEPENDENT before (190 MHz wanted 6-12 dB,
    545 wanted 24, no single gain both linear and detected). Whether that resolves says
    whether the filter fixed the actual problem.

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


def lines(fc_actual, rate, nfft):
    """Baseband bins of the odd comb lines and of the even control positions."""
    half = 0.45 * rate
    odd, even = [], []
    n0 = int((fc_actual - half) / COMB)
    n1 = int((fc_actual + half) / COMB)
    for n in range(max(n0, 1), n1 + 1):
        off = n * COMB - fc_actual
        if abs(off) > half or abs(off) < 25e3:      # skip DC: the RTL-SDR spike lives there
            continue
        b = int(round(off / rate * nfft)) % nfft
        (odd if n % 2 else even).append(b)
    return odd, even


def one(dev, fc, gain):
    from rtldirect import Rtl
    r = Rtl(0, rate=RATE, freq=fc, direct=0, gain=gain)
    try:
        x, rep = r.capture(NSAMP)
        fc_a, rate_a = float(r.freq), float(r.rate)
    finally:
        r.close()
    if x is None or not rep.get("clean"):
        return None, rep
    # ADC health -- capture() returns (raw-127.5)/127.5, so |.| >= 1.0 is a rail
    pk = float(max(np.abs(x.real).max(), np.abs(x.imag).max()))
    clip = float(np.mean((np.abs(x.real) >= 1.0) | (np.abs(x.imag) >= 1.0)))

    nfft = 1 << 20
    w = np.hanning(nfft).astype(np.float32)
    X = np.fft.fft(x[:nfft] * w)
    P = 20 * np.log10(np.abs(X) + 1e-20)
    odd_b, even_b = lines(fc_a, rate_a, nfft)
    if len(odd_b) < 8 or len(even_b) < 8:
        return None, {"clean": False, "why": "too few comb lines in band"}

    def peak(b, w_=3):
        return max(P[(b + d) % nfft] for d in range(-w_, w_ + 1))
    floor = float(np.median(P))
    o = [peak(b) - floor for b in odd_b]
    e = [peak(b) - floor for b in even_b]
    return {
        "fc": fc_a, "gain": gain, "rate": rate_a,
        "odd_db": float(np.median(o)), "even_db": float(np.median(e)),
        # absolute floor, same arbitrary FFT units at every tune and gain. With the
        # antenna terminated this IS the receiver's own noise, which is what makes
        # line-over-floor comparable across frequency.
        "floor_db": floor,
        "discriminant_db": float(np.median(o) - np.median(e)),
        "n_odd": len(o), "n_even": len(e),
        "adc_peak": pk, "clip_frac": clip,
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
    print(f"\n  {'freq MHz':>9} {'gain dB':>8} {'odd':>8} {'even':>8} {'discrim':>9} "
          f"{'floor':>8} {'ADC pk':>7} {'clip%':>7}")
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
            print(f"  {fc/1e6:9.1f} {g:8.1f} {res['odd_db']:8.2f} {res['even_db']:8.2f} "
                  f"{res['discriminant_db']:9.2f} {res['floor_db']:8.1f} "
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
          f"{'even A':>7} {'even B':>7} {'d even':>7} | {'discr A':>8} {'discr B':>8} | verdict")
    for fc in FREQS:
        for g in GAINS:
            ra = next((r for r in A if abs(r["fc"] - fc) < 2e6 and abs(r["gain"] - g) < .5), None)
            rb = next((r for r in B if abs(r["fc"] - fc) < 2e6 and abs(r["gain"] - g) < .5), None)
            if not ra or not rb:
                continue
            do = rb["odd_db"] - ra["odd_db"]
            de = rb["even_db"] - ra["even_db"]
            # compression = wanted lines gain less than the control does
            v = "COMPRESSING" if de > do + 3 else ("linear" if de < 3 else "marginal")
            print(f"  {fc/1e6:8.1f} {g:6.1f} | {ra['odd_db']:7.2f} {rb['odd_db']:7.2f} "
                  f"{do:+7.2f} | {ra['even_db']:7.2f} {rb['even_db']:7.2f} {de:+7.2f} | "
                  f"{ra['discriminant_db']:8.2f} {rb['discriminant_db']:8.2f} | {v}")
    print("\n  'COMPRESSING' = the EVEN control gained more than the ODD lines did.")
    print("  That is the signature: drive making the wanted lines relatively weaker.")
    # the free rider
    print("\n  === edge test: 521 vs 545 MHz (a ~9 ns edge predicts 521 stronger by ~9.4 dB) ===")
    for name, S in (("A/" + ca, A), ("B/" + cb, B)):
        for g in GAINS:
            r521 = next((r for r in S if abs(r["fc"] - 521e6) < 2e6 and abs(r["gain"] - g) < .5), None)
            r545 = next((r for r in S if abs(r["fc"] - 545e6) < 2e6 and abs(r["gain"] - g) < .5), None)
            if r521 and r545:
                print(f"    {name:<12} gain {g:5.1f}: 521 - 545 = "
                      f"{r521['odd_db'] - r545['odd_db']:+6.2f} dB")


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
