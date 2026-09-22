#!/usr/bin/env python3
"""wwvtone -- identify WWV by its MINUTE-ALTERNATING tones, not by its seconds ticks.

Same idea as the tick gate -- gate on the signal's intelligence, not its level -- applied
to the feature with the most energy instead of the least. WWV alternates 500 Hz and 600 Hz
on alternate minutes. A full-minute tone carries about 12,000x the energy of a 5 ms tick,
and the alternation is just as unforgeable: noise has no reason to prefer one tone on even
minutes and the other on odd.

WHY THE TICKS WERE THE WRONG TARGET FIRST. Measured on both receivers, with our own PPS
disarmed so it could not masquerade: 1 Hz gating of the 1 kHz band reads +7.6 dB on the
dongle and +8.6 dB on the RSPduo, both the floor. Meanwhile 500 Hz reads +20.0 and 600 Hz
+21.8 dB in the same captures. The energy is in the tones.

THE STATISTIC IS DIFFERENTIAL, WHICH IS THE POINT. We score P(600) - P(500) per minute,
so anything that lifts both -- a propagation fade, a gain change, broadband interference,
an AGC excursion -- cancels. Only a source that moves them in OPPOSITE directions on a
minute cadence can produce a signal. That is the same argument as the odd/even parity
split used for the PPS, and it is why this is an identity test rather than a level test.

AND IT IS UNSUPERVISED ABOUT THE SCHEDULE. WWV's exact tone calendar has minutes with no
tone at all, and WWVH uses the opposite assignment so the two can be told apart -- so a
supervised template needs a primary source I have not checked. This asks only whether the
DIFFERENCE is consistent with the parity of the UTC minute, which is a property of any
alternating schedule whichever way round it runs. The SIGN then says which station.

CONTROL BUILT IN: a third band between the two (550 Hz by default) must NOT alternate. If
it does, something is wrong with the demodulation or the minute alignment rather than
right with the detection.
"""
import argparse, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from wwvtick import coherent_demod


def band_power(a, rate, hz, bw=25.0):
    """Power in a narrow band, per second, so a minute can be summarised robustly."""
    n = a.size
    A = np.fft.rfft(a)
    f = np.fft.rfftfreq(n, 1.0 / rate)
    A[(f < hz - bw) | (f > hz + bw)] = 0.0
    y = np.abs(np.fft.irfft(A, n)) ** 2
    k = int(rate)                      # one second
    m = (y.size // k) * k
    return y[:m].reshape(-1, k).mean(axis=1)


def minute_table(a, rate, t0, tones):
    """-> {utc_minute: {tone: median per-second power}} for whole minutes only."""
    per_sec = {hz: band_power(a, rate, hz) for hz in tones}
    nsec = min(len(v) for v in per_sec.values())
    start = int(np.ceil(t0))
    out = {}
    for s in range(nsec):
        utc = start + s
        out.setdefault(utc // 60, {hz: [] for hz in tones})
        for hz in tones:
            out[utc // 60][hz].append(per_sec[hz][s])
    # keep only minutes we saw most of, so a partial minute cannot masquerade
    return {m: {hz: float(np.median(v)) for hz, v in d.items()}
            for m, d in out.items() if len(next(iter(d.values()))) >= 45}


def alternation(table, hi=600.0, lo=500.0):
    """Split P(hi)-P(lo) by the PARITY of the UTC minute and test the difference.

    Returns (t_stat, n_even, n_odd, mean_even, mean_odd). A real alternation gives a
    large |t|; the sign says which parity carries the high tone, i.e. which station.
    """
    ev, od = [], []
    for m, d in sorted(table.items()):
        v = 10 * np.log10(d[hi] / (d[lo] + 1e-30))
        (ev if m % 2 == 0 else od).append(v)
    ev, od = np.array(ev), np.array(od)
    if ev.size < 2 or od.size < 2:
        return float("nan"), ev.size, od.size, float("nan"), float("nan")
    sp = np.sqrt(ev.var(ddof=1) / ev.size + od.var(ddof=1) / od.size)
    t = (ev.mean() - od.mean()) / (sp + 1e-30)
    return t, ev.size, od.size, float(ev.mean()), float(od.mean())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--station", type=float, default=10e6)
    ap.add_argument("--offset", type=float, default=25e3)
    ap.add_argument("--rate", type=float, default=250e3)
    ap.add_argument("--bandwidth", type=float, default=200e3)
    ap.add_argument("--secs", type=float, default=180.0,
                    help="per capture; above ~45M samples the RSPduo drops the device")
    ap.add_argument("--blocks", type=int, default=6)
    ap.add_argument("--ifgr", type=float, default=40.0)
    ap.add_argument("--antenna", default="Tuner 1 50 ohm")
    ap.add_argument("--control", type=float, default=550.0)
    a = ap.parse_args()

    import rspcap
    from radiolock import radio
    tones = (500.0, 600.0, a.control)
    table = {}

    with radio("wwvtone", what=f"500/600 alternation at {a.station/1e6:.3f} MHz",
               device="rspduo"):
        r = rspcap.Rsp(devargs="driver=sdrplay,mode=ST", rate=a.rate,
                       freq=a.station - a.offset, bandwidth=a.bandwidth,
                       antenna=a.antenna, ifgr=a.ifgr, rfgr=0.0, agc=False)
        print(f"  {a.antenna}  {r.rate/1e3:.0f} kS/s  tuned {r.freq/1e6:.6f} MHz  "
              f"ifgr {r.ifgr}   station +{a.offset/1e3:.0f} kHz from DC", flush=True)
        for b in range(a.blocks):
            t0 = time.time()
            x, rep = r.capture(int(r.rate * a.secs))
            if x is None or not rep.get("clean"):
                print(f"  block {b+1}: NOT CLEAN, discarded", flush=True); continue
            aud, foff = coherent_demod(x, r.rate, a.offset, bw_hz=1200.0)
            t = minute_table(aud, r.rate, t0, tones)
            table.update(t)
            print(f"  block {b+1}/{a.blocks}: carrier {foff-a.offset:+.2f} Hz, "
                  f"{len(t)} whole minutes  (total {len(table)})", flush=True)

    if len(table) < 4:
        sys.exit(f"  only {len(table)} whole minutes -- need at least 4")
    print(f"\n  {'utc min':>9} {'parity':>7} {'600-500':>9} {'ctrl-500':>9}")
    for m, d in sorted(table.items()):
        print(f"  {m:>9} {'even' if m%2==0 else 'odd':>7} "
              f"{10*np.log10(d[600.]/d[500.]):+9.2f} "
              f"{10*np.log10(d[a.control]/d[500.]):+9.2f}")
    t, ne, no, me, mo = alternation(table)
    tc, _, _, mce, mco = alternation(table, hi=a.control, lo=500.0)
    print(f"\n  600 vs 500 by minute parity: even {me:+.2f} dB (n={ne}), "
          f"odd {mo:+.2f} dB (n={no})   t = {t:+.2f}")
    print(f"  CONTROL {a.control:.0f} vs 500:        even {mce:+.2f}, odd {mco:+.2f}   "
          f"t = {tc:+.2f}   (must be small)")
    print(f"\n  -> {'ALTERNATION DETECTED' if abs(t) > 4 and abs(tc) < abs(t)/2 else 'not detected'}"
          f"   {'(high tone on EVEN minutes)' if t > 0 else '(high tone on ODD minutes)' if abs(t)>4 else ''}")


if __name__ == "__main__":
    main()
