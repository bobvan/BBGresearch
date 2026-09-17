#!/usr/bin/env python3
"""Is the comb still phase-locked to the PPS? Bob's scope observation, measured in the present.

WHY THIS AND NOT THE RECOLLECTION. Bob saw PPS and comb edge-aligned on a scope early in the
project, which would mean the comb has an exact whole number of cycles per second and is
therefore carried by the PHC's disciplined second. But the injector chain, the filter, the
combiner and the SDP configuration have all changed since, and `--align` turned out to
matter, so that is a statement about a configuration we no longer run. This measures it now,
through the actual RF chain, with no hardware change.

THE OBSERVABLE. Both PPS and comb arrive in the same capture. Find the PPS pulse, then ask
where it falls within a comb cycle. If both are generated from the PHC counter and
1e9 mod 31250 == 0, that phase is EXACTLY constant and stays constant however hard ts2phc
steers -- steering stretches both identically. If the comb ran on a different timebase from
the pulse, the phase would WALK at their fractional difference.

WHAT IT CAN AND CANNOT SETTLE. It tests comb-against-PULSE, which is the thing Bob saw. It
does not by itself prove either is right against GNSS -- ts2phc's own offset does that, and
it held 2-9 ns all day. Together they close the argument: the pulse is on the true second,
and the comb is locked to the pulse.

Sensitivity: the phase walk rate for a fractional difference e is e * 32000 cycles per
second of wall time, so over a 10 minute span even 1e-9 moves the phase by 0.019 cycles.
"""
import sys, time, math, json
import numpy as np
sys.path.insert(0, "/home/bob"); sys.path.insert(0, "/home/bob/tools")
from radiolock import radio
from rtldirect import Rtl
import combcompress as cc

RATE, NSAMP, TUNE, GAIN = 2.4e6, 1 << 22, 519.0e6, 22.9   # 1.75 s guarantees a PPS
COMB_HZ = 32000.0


def one():
    r = Rtl(0, rate=RATE, freq=TUNE, direct=0, gain=GAIN)
    try:
        x, rep = r.capture(NSAMP); rate_a = float(r.rate); fc_a = float(r.freq)
    finally:
        r.close()
    if x is None or not rep.get("clean"):
        return None
    # --- the PPS pulse: a brief wideband burst, so the envelope's peak finds it ---
    env = np.abs(np.asarray(x, dtype=np.complex64))
    # smooth lightly so a single noisy sample cannot win
    k = 9
    sm = np.convolve(env, np.ones(k)/k, mode="same")
    idx = int(np.argmax(sm))
    pk_db = 20*math.log10(sm[idx]/np.median(sm))
    # --- the comb period in dongle samples, from the grid fit in this same capture ---
    nfft = 1 << 20
    seg = np.asarray(x[:nfft], dtype=np.complex128) * np.hanning(nfft)
    P = 20*np.log10(np.abs(np.fft.fftshift(np.fft.fft(seg))) + 1e-20)
    g = cc.fit_grid(P, fc_a, rate_a, nfft)
    if g is None:
        return None
    S, b0, nline, rms = g
    spacing_hz = S * rate_a/nfft
    period_samples = rate_a / spacing_hz          # comb period in DONGLE samples
    phase = (idx % period_samples) / period_samples
    return {"t": time.time(), "pps_idx": idx, "pps_peak_db": pk_db,
            "spacing_hz": spacing_hz, "period_samples": period_samples,
            "phase": phase, "n_lines": nline}


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    gap = float(sys.argv[2]) if len(sys.argv) > 2 else 45.0
    out = []
    print(f"  {n} captures, {gap:.0f} s apart -> {n*gap/60:.1f} min of lever arm")
    print(f"  comb period at nominal rate: {RATE/COMB_HZ:.4f} samples\n")
    print(f"  {'#':>3} {'PPS idx':>9} {'pulse dB':>9} {'period smp':>11} "
          f"{'phase':>8} {'d phase':>9}")
    with radio("caleb", "comblock.py -- is the comb still locked to the PPS?",
               resource="rtl=BBG0"):
        prev = None
        for i in range(n):
            t0 = time.time()
            r = one()
            if r is None:
                print(f"  {i:3d}   capture or fit not usable")
            else:
                out.append(r)
                d = "" if prev is None else f"{(r['phase']-prev)%1.0:+9.4f}"
                print(f"  {i:3d} {r['pps_idx']:9d} {r['pps_peak_db']:9.1f} "
                      f"{r['period_samples']:11.5f} {r['phase']:8.4f} {d}")
                prev = r["phase"]
            s = gap - (time.time()-t0)
            if s > 0 and i < n-1:
                time.sleep(s)
    if len(out) < 4:
        print("\n  too few usable captures to judge"); return
    ph = np.array([o["phase"] for o in out]); t = np.array([o["t"] for o in out]); t -= t[0]
    # unwrap the phase so a slow walk is visible rather than aliased
    u = np.unwrap(ph*2*np.pi)/(2*np.pi)
    A = np.vstack([t, np.ones(len(t))]).T
    slope, icpt = np.linalg.lstsq(A, u, rcond=None)[0]
    resid = u - (slope*t + icpt)
    print(f"\n  === RESULT over {t[-1]/60:.1f} min ===")
    print(f"  phase scatter about a straight line: {resid.std():.4f} cycles")
    print(f"  phase walk rate: {slope:+.3e} cycles/s")
    print(f"  implied fractional difference comb-vs-pulse: {slope/COMB_HZ:+.3e}")
    print(f"  ... i.e. {slope/COMB_HZ*1e9:+.2f} ppb")
    lim = 3*resid.std()/max(t[-1], 1)
    print(f"  detection limit at this scatter and span: {lim/COMB_HZ*1e9:.2f} ppb")
    print()
    if abs(slope)/COMB_HZ*1e9 < max(lim/COMB_HZ*1e9, 1.0):
        print("  LOCKED: no walk above the noise. The comb and the pulse share a timebase,")
        print("  which with ts2phc holding PHC time to a few ns means the comb is carried")
        print("  by the disciplined second -- Bob's scope observation, still true.")
    else:
        print("  WALKING: the comb is NOT locked to the pulse at this level. That would")
        print("  overturn the divisor-rule argument and needs explaining before any comb")
        print("  calibration is trusted.")
    with open("/home/bob/comblock.json", "w") as fh:
        json.dump(out, fh)
    print(f"\n  wrote /home/bob/comblock.json")


if __name__ == "__main__":
    main()
