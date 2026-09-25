#!/usr/bin/env python3
"""Does SDP0's logic state move the comb's EPOCH? -- the <=89 ps systematic inside the headline.

WHY THIS MATTERS. A duty offset delta shifts EVERY odd harmonic's phase by exactly delta/2 as a
COMMON group delay: for a pulse of width T/2 + delta the harmonic phase is -pi*n/2 - pi*f_n*delta,
and the second term is a pure time delay independent of harmonic number. SDP0's logic state is
known to change the comb's even/odd ratio by 7.4 dB, so if the GENUINE duty component differs
between its two states, the comb's apparent epoch moves -- locked to the PPS's 50% duty cycle, i.e.
half of every second. Bounded at <= 89 ps by treating the whole SDP0-HIGH even/odd ratio as duty.
That is ~3% of the 2.6-3.3 ns comb-versus-GNSS agreement, so the claim survives either way, but it
is an unmeasured systematic sitting inside the headline number.

THREE THINGS MAKE THIS HARDER THAN IT LOOKS, and all three were found by working the design rather
than by running it -- which is why it was deferred rather than rushed in ten minutes.

1. A NAIVE HIGH-MINUS-LOW COMPARISON MEASURES THE CLOCK, NOT THE DRIVER. The comb (PHC, ts2phc
   steered) and the receiver (GNSSDO 10 MHz) are two GNSS-derived clocks that are NOT phase-locked
   to each other, so over the 500 ms between a HIGH window and a LOW one their relative phase slips
   of order 0.5 ns -- TEN TIMES the effect. The fix is a THREE-POINT combination: with windows
   alternating H,L,H, the quantity (phi(H_k) + phi(H_k+1) - 2*phi(L_k))/2 cancels any drift that is
   linear in time while adding the state term coherently. Nothing about the clock needs to be
   known or modelled, only that it is smooth over one second.

2. ABSOLUTE PHASE-VERSUS-FREQUENCY CANNOT BE UNWRAPPED HERE, so it is never used. The comb epoch
   sits anywhere within a 31.25 us period, which at 64 kHz harmonic spacing is up to 12.6 rad of
   phase step BETWEEN ADJACENT HARMONICS -- more than 2*pi, so unwrapping is ambiguous by
   construction and no amount of care fixes it. Only phase DIFFERENCES between windows are used;
   those are ~1.4 mrad at 5 MHz and need no unwrapping at all.

3. WINDOW PLACEMENT MUST BE EXACT IN SAMPLES, NOT DERIVED FROM EACH EDGE. Edge detection is 1 ms
   granular, and 1 ms of placement error is 5000 cycles of phase at 5 MHz. So ONE edge is detected
   and every window is then placed at an exact multiple of 6,250,000 samples from it (0.5 s at
   12.5 MS/s). The comb is exactly 1 s periodic (1e9 mod 31250 == 0) and 0.5 s is 16000 whole comb
   periods, so correctly placed windows share a common nominal phase and the differences are clean.

Reports Delta_tau (the epoch shift between SDP0's states) and Delta_delta = 2*Delta_tau.
"""
import argparse, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.expanduser("~/tools"))
import numpy as np

RATE, COMB = 12.5e6, 32000.0
HALF_SEC = 6_250_000          # samples in 0.5 s at 12.5 MS/s -- exact, and 16000 comb periods


def line_phases(x, rate, comb_hz, n_lo, n_hi, search_hz=25.0):
    """Amplitude and BIN-OFFSET-CORRECTED phase of each ODD harmonic.

    A line almost never sits on a bin centre, and for a window symmetric about (N-1)/2 the sampled
    bin's argument carries an extra pi*d*(N-1)/N where d is the fractional offset. Omitting it cost
    0.26 samples once before, and because d is a SAWTOOTH in line index it looks like scatter and
    never averages out.
    """
    nfft = 1 << int(np.floor(np.log2(x.size)))
    w = np.asarray(x[:nfft], np.complex128) * np.hanning(nfft)
    X = np.fft.fft(w)
    P = np.abs(X) ** 2
    L = np.log(P + 1e-300)
    binhz = rate / nfft
    k = max(2, int(search_hz / binhz))
    out = []
    for n in range(n_lo, n_hi + 1):
        if n % 2 == 0:
            continue
        i0 = int(round(n * comb_hz / binhz))
        win = (np.arange(i0 - k, i0 + k + 1)) % nfft
        j = int(np.argmax(P[win]))
        a, b, c = L[win[max(j-1, 0)]], L[win[j]], L[win[min(j+1, len(win)-1)]]
        den = a - 2*b + c
        d = 0.5 * (a - c) / den if den != 0 else 0.0
        idx = win[j]
        ph = float(np.angle(X[idx])) - np.pi * d * (nfft - 1) / nfft
        out.append({"n": n, "f_hz": n * comb_hz, "amp_db": float(10*np.log10(P[idx] + 1e-300)),
                    "phase": ph, "bin_offset": float(d)})
    return out, nfft


def delay_from_diff(rows_a, rows_b, rows_c=None):
    """Common delay from a phase DIFFERENCE, drift-cancelled when rows_c is given.

    Two-point:   phi(a) - phi(b)                  -- contains the clock drift over the gap.
    Three-point: (phi(a) + phi(c))/2 - phi(b)     -- cancels any drift linear in time.

    The differences are milliradians, so they are wrapped into (-pi, pi] and fitted against
    frequency with no unwrapping; the slope is 2*pi*tau.
    """
    pa = {q["n"]: q["phase"] for q in rows_a}
    pb = {q["n"]: q["phase"] for q in rows_b}
    pc = {q["n"]: q["phase"] for q in rows_c} if rows_c else None
    f, dphi = [], []
    for n in sorted(pa):
        if n not in pb or (pc is not None and n not in pc):
            continue
        if pc is None:
            v = pa[n] - pb[n]
        else:
            v = 0.5 * (pa[n] + pc[n]) - pb[n]
        v = (v + np.pi) % (2 * np.pi) - np.pi          # wrap; the true value is ~mrad
        f.append(n * COMB); dphi.append(v)
    f = np.array(f); dphi = np.array(dphi)
    if f.size < 8:
        return None
    A = np.vstack([f, np.ones_like(f)]).T
    sol, *_ = np.linalg.lstsq(A, dphi, rcond=None)
    slope, icept = sol
    resid = dphi - A @ sol
    # A DELAY tau gives phase -2*pi*f*tau, so the slope carries a MINUS. The first version of
    # this line omitted it, and the selftest recovered every injected delta at exactly the right
    # magnitude with the WRONG SIGN -- 90 ps read as -90, 45 as -45. No self-consistency check can
    # see that: the fit residual, the line count and the scatter are all identical either way. It
    # is only visible against synthetic truth, which is why the selftest injects known values
    # rather than comparing the instrument to itself.
    tau = -slope / (2 * np.pi)
    se = (np.sqrt(np.sum(resid**2) / max(1, f.size - 2))
          / (np.sqrt(np.sum((f - f.mean())**2)) * 2 * np.pi))
    return {"tau_s": float(tau), "tau_se_s": float(se), "n_lines": int(f.size),
            "intercept_rad": float(icept),
            "resid_rms_rad": float(np.sqrt(np.mean(resid**2)))}


def selftest():
    """Recover a KNOWN injected state-dependent delta, against a clock drift 10x larger.

    Synthetic windows are built from the analytic harmonic model -- amplitude sinc(n*w/T), phase
    -pi*n*w/T - 2*pi*f_n*t0 -- one window at a time, which is all the estimator ever sees. The comb
    frequency is deliberately offset 1 ppm so no line sits on a bin centre and the bin-offset
    correction is exercised rather than bypassed.
    """
    fails = []

    def chk(name, cond, detail=""):
        print(f"  {'PASS' if cond else 'FAIL'}  {name}" + (f"  -- {detail}" if detail else ""))
        if not cond:
            fails.append(name)

    rate = RATE
    comb_true = COMB * (1 + 1e-6)          # off the bin grid on purpose
    T = 1.0 / comb_true
    # 2^19 = 524288 samples = 42 ms at 12.5 MS/s. THE SELFTEST DOES NOT NEED THE FIELD WINDOW
    # LENGTH: the estimator's precision comes from the number of lines and the frequency span, not
    # from the window duration, and 42 ms already gives 24 Hz bins against 64 kHz line spacing. A
    # first version used 2^22 to mirror the real 400 ms window and took minutes to synthesise --
    # a selftest nobody will wait for is a selftest that stops being run.
    nwin, nsamp = 7, 1 << 19
    n_lo, n_hi = int(np.ceil(0.6e6 / COMB)), int(5.0e6 / COMB)

    def make(delta, t0):
        t = np.arange(nsamp) / rate
        x = np.zeros(nsamp, np.complex128)
        w = T / 2 + delta
        for n in range(n_lo, n_hi + 1):
            if n % 2 == 0:
                continue
            f = n * comb_true
            amp = abs(np.sinc(n * w / T)) * (w / T)
            ph = -np.pi * n * w / T - 2 * np.pi * f * t0
            x += amp * np.exp(1j * (2 * np.pi * f * t + ph))
        return x.astype(np.complex64)

    for truth_ps, drift_ns_per_s in ((90.0, 1.0), (45.0, 1.0), (45.0, -3.0), (0.0, 2.0)):
        d_lo, d_hi = 200e-12, 200e-12 + truth_ps * 1e-12
        rows, taus = [], []
        for k in range(nwin):
            state_hi = (k % 2 == 0)
            t0 = drift_ns_per_s * 1e-9 * (k * 0.5)      # clock drift, linear in time
            rows.append((state_hi, line_phases(make(d_hi if state_hi else d_lo, t0),
                                               rate, COMB, n_lo, n_hi)[0]))
        # three-point, drift-cancelled: H,L,H triplets
        est = []
        for k in range(len(rows) - 2):
            if rows[k][0] and not rows[k+1][0] and rows[k+2][0]:
                r = delay_from_diff(rows[k][1], rows[k+1][1], rows[k+2][1])
                if r:
                    est.append(r["tau_s"])
        got_ps = float(np.median(est)) * 1e12 * 2 if est else float("nan")   # delta = 2*tau
        err = abs(got_ps - truth_ps)
        chk(f"three-point recovers delta_HIGH-delta_LOW = {truth_ps:g} ps "
            f"(drift {drift_ns_per_s:+g} ns/s)",
            err < max(5.0, 0.10 * truth_ps),
            f"got {got_ps:+.1f} ps from {len(est)} triplets")
        # and the two-point version must FAIL on the same data -- that is why three points exist
        two = []
        for k in range(len(rows) - 1):
            if rows[k][0] and not rows[k+1][0]:
                r = delay_from_diff(rows[k][1], rows[k+1][1])
                if r:
                    two.append(r["tau_s"])
        if two and abs(drift_ns_per_s) > 0:
            two_ps = float(np.median(two)) * 1e12 * 2
            chk(f"    two-point is CORRUPTED by the {drift_ns_per_s:+g} ns/s drift, as designed",
                abs(two_ps - truth_ps) > max(5.0, 0.10 * max(truth_ps, 1.0)),
                f"two-point {two_ps:+.1f} ps vs truth {truth_ps:g}")

    # a zero-length guard
    chk("delay_from_diff refuses too few lines",
        delay_from_diff([{"n": 41, "phase": 0.0}], [{"n": 41, "phase": 0.0}]) is None)
    print(f"\n  {'ALL PASS' if not fails else 'FAILURES: ' + ', '.join(fails)}")
    return 1 if fails else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--captures", type=int, default=6)
    ap.add_argument("--secs", type=float, default=4.0)
    ap.add_argument("--win-secs", type=float, default=0.40)
    ap.add_argument("--offset-ms", type=float, default=50.0,
                    help="where inside each 500 ms state interval the window starts")
    ap.add_argument("--search-hz", type=float, default=25.0)
    ap.add_argument("--gain", type=float, default=0.0)
    ap.add_argument("--pad-comb-db", type=float, default=13.0, help="DECLARED")
    ap.add_argument("--pad-pps-db", type=float, default=3.0, help="DECLARED")
    ap.add_argument("--who", default="caleb")
    ap.add_argument("--json", default=None)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    from radiolock import radio
    from x310cap import X310
    from wwvrun import null_stamp, read_sdp_pins
    from combstateavg import signed_edges

    what = f"comb epoch vs SDP0 logic state, comb pad {a.pad_comb_db} dB DECLARED"
    with radio(a.who, what, device="usrp"), radio(a.who, f"comb for: {what}", device="comb"):
        pins = read_sdp_pins()
        print(f"  pins: {pins}   adj {null_stamp(COMB, a.secs).get('adj_ppm')} ppm")
        for q in ("SDP0", "SDP1"):
            if pins.get(q, "").split()[:1] != ["2"]:
                raise SystemExit(f"RULE 1: {q} is not PEROUT (pins {pins}); this measurement "
                                 f"compares SDP0's two DRIVEN states and is meaningless if it "
                                 f"is not driving.")
        n_lo, n_hi = int(np.ceil(0.6e6 / COMB)), int(5.0e6 / COMB)
        L = int(a.win_secs * RATE)
        off = int(a.offset_ms * 1e-3 * RATE)
        out = {"pad_comb_db_declared": a.pad_comb_db, "pad_pps_db_declared": a.pad_pps_db,
               "win_secs": a.win_secs, "search_hz": a.search_hz, "gain_db": a.gain,
               "triplets": []}
        est3, est2 = [], []
        for cap in range(a.captures):
            r = X310(addr="addr=192.168.10.2", rate=RATE, freq=0.0, subdev_match="LF",
                     antenna="A", clock_source="external", time_source="external")
            try:
                r.u.set_rx_gain(a.gain, r.ch)
                x, rep = r.capture(int(a.secs * RATE))
                if x is None:
                    print(f"  capture {cap}: FAILED {rep.get('errors')}"); continue
                pk = float(np.abs(x).max()); cf = float(np.mean(np.abs(x) > 0.95))
                E, gaps, ok = signed_edges(np.real(x), r.rate)
                if not ok:
                    print(f"  capture {cap}: SDP0 edges not clean "
                          f"{[round(g,4) for g in gaps]} -- skipped"); del x; continue
                # ANCHOR ON ONE EDGE, then step in EXACT samples. 1 ms of placement error is
                # 5000 cycles of phase at 5 MHz, so a per-edge placement is not an option.
                i_anchor = int(round(E[0]["t"] * r.rate))
                state0_hi = E[0]["s"] > 0
                wins = []
                k = 0
                while True:
                    s0 = i_anchor + k * HALF_SEC + off
                    if s0 + L > x.size:
                        break
                    rows, nfft = line_phases(x[s0:s0+L], r.rate, COMB, n_lo, n_hi, a.search_hz)
                    wins.append({"k": k, "hi": bool(state0_hi ^ (k % 2 == 1)),
                                 "start": s0, "rows": rows})
                    k += 1
                print(f"  capture {cap}: peak {pk:.5f} clip {cf*100:.4f}% clean={rep['clean']}  "
                      f"{len(E)} edges, anchor at {E[0]['t']*1e3:.0f} ms "
                      f"({'HIGH' if state0_hi else 'LOW'} first), {len(wins)} windows")
                for k in range(len(wins) - 2):
                    a_, b_, c_ = wins[k], wins[k+1], wins[k+2]
                    if not (a_["hi"] and not b_["hi"] and c_["hi"]):
                        continue
                    r3 = delay_from_diff(a_["rows"], b_["rows"], c_["rows"])
                    r2 = delay_from_diff(a_["rows"], b_["rows"])
                    if r3:
                        est3.append(r3); out["triplets"].append(
                            {"capture": cap, "k": k, "three": r3, "two": r2})
                    if r2:
                        est2.append(r2)
                del x
            finally:
                r.close()

        if not est3:
            raise SystemExit("no usable H,L,H triplets; nothing reported.")
        t3 = np.array([q["tau_s"] for q in est3])
        t2 = np.array([q["tau_s"] for q in est2]) if est2 else np.array([np.nan])
        res = np.median([q["resid_rms_rad"] for q in est3])
        nl = int(np.median([q["n_lines"] for q in est3]))
        print(f"\n  {len(est3)} drift-cancelled triplets, {nl} odd lines each, "
              f"fit residual {res*1e3:.2f} mrad rms")
        print(f"  THREE-POINT (drift-cancelled):  Delta_tau = {np.median(t3)*1e12:+.1f} "
              f"+- {np.std(t3, ddof=1)*1e12 if t3.size > 1 else float('nan'):.1f} ps"
              f"   -> Delta_delta = {2*np.median(t3)*1e12:+.1f} ps")
        print(f"  two-point (drift-contaminated): Delta_tau = {np.median(t2)*1e12:+.1f} ps "
              f"-- reported ONLY to show the drift it contains, never as the result")
        print(f"\n  Bound to beat: the epoch shift was bounded at <= 89 ps by treating the whole")
        print(f"  SDP0-HIGH even/odd ratio as duty. Delta_tau above is the measured value.")
        out["three_point"] = {"delta_tau_ps": float(np.median(t3)*1e12),
                              "delta_tau_sd_ps": float(np.std(t3, ddof=1)) * 1e12
                              if t3.size > 1 else None,
                              "delta_delta_ps": float(2*np.median(t3)*1e12), "n": len(est3)}
        out["two_point_contaminated"] = {"delta_tau_ps": float(np.median(t2)*1e12)}
        if a.json:
            with open(a.json, "a") as fh:
                fh.write(json.dumps(out, default=str) + "\n")
            print(f"\n  appended to {a.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
