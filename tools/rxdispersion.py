#!/usr/bin/env python3
"""rxdispersion -- does the receiver delay vary with frequency?

WHY IT MATTERS. `docs/design/network-observability.md` models an observation as
`z_ij = tx_i + path_ij + rx_j`, with rx_j ONE unknown per observer shared across every
transmitter it watches. That row structure is what makes the bipartite network solve work.
If rx varies with frequency, an observer watching an AM carrier and a UHF pilot has TWO
receiver delays, the row collapses, and the solve loses rank. The assumption was stated and
never tested; this tests it.

HOW. Every comb line is a Fourier component of the SAME PEROUT edge, so their phases are
aligned at the pulse. Measured at the receiver, phase advances linearly with frequency at a
rate equal to the chain's GROUP DELAY. Fit the slope across ~60 lines inside one capture
and you have the group delay in that band, with no absolute phase reference needed.

Compare that slope BETWEEN bands and you have the dispersion. Group delay is a local
derivative, so bands do not need phase continuity with each other -- which is what makes
this measurable at all across a 100:1 frequency range on a receiver that retunes.

WHAT IT COVERS AND WHAT IT DOES NOT. The comb reaches the receiver through the injector, so
this measures INJECTOR + RECEIVER together. A deployed clock's signal arrives through the
antenna instead. The receiver half is common to both and is the dominant suspect (filters,
ADC, decimation); the injector half is not, and a separate antenna-path measurement would
be needed to close that. Reported as a bound on rx dispersion, not as rx itself.
"""
import argparse, os, subprocess, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SD = os.path.join(HERE, "sdpout.py")


def arm_comb(on, hz=32000):
    a = ["sudo", "python3", SD, "/dev/ptp0"] + (
        ["perout", "--pin", "1", "--chan", "1", "--freq", str(int(hz)), "--align"]
        if on else ["off", "--pin", "1", "--chan", "1"])
    subprocess.run(a, capture_output=True)
    time.sleep(1.0)


def group_delay(x, rate, fc, comb_hz, offset_hz, min_snr_db=10.0):
    """Fit comb-line phase vs frequency; the slope is the group delay."""
    n = x.size
    X = np.fft.fft(np.asarray(x, dtype=np.complex128) * np.hanning(n))
    df = rate / n
    P = np.abs(X) ** 2
    med = float(np.median(P))
    # comb lines sit at absolute multiples of comb_hz; in baseband that is offset by
    # (fc mod comb_hz). Walk out from there in both directions.
    # FIND THE LINES, DO NOT COMPUTE THEM. The RSPduo's LO offset was measured at
    # +0.9 Hz to -14.4 kHz (rspduo-clock-and-lo) -- up to HALF a comb spacing -- so line
    # positions derived from the REQUESTED tune frequency can be a whole bin family out.
    # The first version of this did exactly that and fitted phase to the wrong bins,
    # giving 5-radian residuals and group delays from -1484 to +4404 ns. Anchor on the
    # strongest line actually present, then step by comb_hz and take a local max.
    half = max(1, int(0.45 * comb_hz / df))
    lo_i, hi_i = int(0.05 * rate / df), int(0.42 * rate / df)
    anchor = lo_i + int(np.argmax(P[lo_i:hi_i]))
    step = comb_hz / df
    fr, ph, sn = [], [], []
    k0 = -int((anchor - lo_i) / step)
    for k in range(k0, int((hi_i - anchor) / step) + 1):
        idx = int(round(anchor + k * step))
        a_, b_ = max(idx - half, 1), min(idx + half + 1, P.size)
        if b_ - a_ < 3:
            continue
        j = a_ + int(np.argmax(P[a_:b_]))
        if 10 * np.log10(P[j] / med) > min_snr_db:
            fr.append(j * df); ph.append(np.angle(X[j])); sn.append(10 * np.log10(P[j] / med))
    if len(fr) < 8:
        return None
    fr = np.array(fr); ph = np.unwrap(np.array(ph))
    A = np.vstack([fr, np.ones_like(fr)]).T
    sol = np.linalg.lstsq(A, ph, rcond=None)[0]
    resid = ph - A @ sol
    tau_ns = -sol[0] / (2 * np.pi) * 1e9
    return {"n_lines": len(fr), "tau_ns": tau_ns,
            "resid_rad": float(np.std(resid)), "median_snr": float(np.median(sn))}


def _selftest():
    """FAIL FIRST: recover a KNOWN delay from a synthetic comb before trusting a real one.

    Unwrapping caps the measurable delay at half a cycle per line: |2*pi*comb_hz*tau| < pi,
    i.e. tau < 1/(2*comb_hz) = 15.6 us at 32 kHz. Beyond that the fit aliases silently.
    """
    rate, comb, n = 2.048e6, 32000.0, 1 << 21
    t = np.arange(n) / rate
    ok = True
    for tau_ns in (0.0, 120.0, -450.0, 3000.0):
        x = np.zeros(n, dtype=complex)
        for k in range(-27, 28):                      # comb lines around baseband
            f = k * comb + 7000.0                     # 7 kHz LO offset, deliberately
            x += np.exp(2j * np.pi * f * (t - tau_ns * 1e-9))
        g = group_delay(x, rate, 10e6, comb, 0.0, min_snr_db=3.0)
        err = g["tau_ns"] - tau_ns
        good = abs(err) < 1.0 and g["resid_rad"] < 0.05
        ok &= good
        print(f"    injected {tau_ns:+8.1f} ns -> recovered {g['tau_ns']:+8.1f} "
              f"({err:+.2f}), {g['n_lines']} lines, resid {g['resid_rad']:.4f} rad "
              f"{'OK' if good else 'FAIL'}")
    print("  " + ("selftest PASSED" if ok else "selftest FAILED -- do not trust the bench run"))
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bands", default="1e6,3e6,10e6,30e6")
    ap.add_argument("--rate", type=float, default=2.048e6)
    ap.add_argument("--bandwidth", type=float, default=1.536e6)
    ap.add_argument("--secs", type=float, default=1.0)
    ap.add_argument("--comb-hz", type=float, default=32000.0)
    ap.add_argument("--offset", type=float, default=0.0)
    ap.add_argument("--ifgr", type=float, default=40.0)
    ap.add_argument("--antenna", default="Tuner 1 50 ohm")
    ap.add_argument("--min-snr", type=float, default=25.0,
                    help="per-line SNR floor; weak lines carry random phase")
    ap.add_argument("--max-resid", type=float, default=0.5,
                    help="reject a band whose phase-vs-frequency fit is not linear to "
                         "this many radians -- the fit quality IS the result")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        sys.exit(0 if _selftest() else 1)

    import rspcap
    from radiolock import radio
    bands = [float(b) for b in a.bands.split(",")]
    print(f"  comb {a.comb_hz/1000:g} kHz, {a.rate/1e6:.3f} MS/s, {a.secs}s per band")
    print(f"  {'band':>10} {'lines':>6} {'group delay ns':>15} {'fit resid rad':>14} "
          f"{'med SNR dB':>11}")
    with radio("rxdisp", what="receiver dispersion via comb-line phase", device="rspduo"), \
         radio("rxdisp", what="comb on/off", device="comb"):
        arm_comb(True, int(a.comb_hz))
        out = []
        for fc in bands:
            try:
                r = rspcap.Rsp(devargs="driver=sdrplay,mode=ST", rate=a.rate, freq=fc,
                               bandwidth=a.bandwidth, antenna=a.antenna,
                               ifgr=a.ifgr, rfgr=0.0, agc=False)
            except Exception as e:
                print(f"  {fc/1e6:9.3f}M  open failed: {str(e)[:48]}"); continue
            x, rep = r.capture(int(r.rate * a.secs))
            fcr = r.freq
            del r
            if x is None or not rep.get("clean"):
                print(f"  {fc/1e6:9.3f}M  capture not clean"); continue
            g = group_delay(x, a.rate, fcr, a.comb_hz, a.offset,
                            min_snr_db=a.min_snr)
            if g is None:
                print(f"  {fc/1e6:9.3f}M  too few comb lines above threshold"); continue
            # GATE ON THE FIT, NOT ON THE NUMBER. A linear phase-vs-frequency model with a
            # residual of several radians has not measured a group delay -- it has fitted
            # noise and produced a plausible nanosecond figure. Three runs of this tool
            # reported delays from -14868 to +17216 ns with residuals up to 23 rad before
            # this gate existed. The fit quality is the result; tau is only meaningful
            # once the fit is.
            good = g["resid_rad"] < a.max_resid
            if good:
                out.append((fc, g))
            print(f"  {fc/1e6:9.3f}M {g['n_lines']:6d} "
                  f"{g['tau_ns']:15.1f} {g['resid_rad']:14.4f} {g['median_snr']:11.1f}"
                  f"  {'' if good else 'REJECTED: fit is not linear'}")
        arm_comb(True, int(a.comb_hz))
    if len(out) < 2:
        print(f"\n  {len(out)} band(s) produced a valid fit -- NOT ENOUGH TO ANSWER THE")
        print("  QUESTION. rx dispersion is UNMEASURED, not measured-as-zero.")
        return
    if len(out) >= 2:
        taus = [g["tau_ns"] for _, g in out]
        print(f"\n  group delay spread across {len(out)} bands: "
              f"{max(taus)-min(taus):+.1f} ns  (min {min(taus):.1f}, max {max(taus):.1f})")
        print("  rx CONSTANT across frequency -> the bipartite row structure holds.")
        print("  rx VARYING -> an observer has one delay PER BAND and the network solve")
        print("  needs rx_j split per band, which costs rank.")


if __name__ == "__main__":
    main()
