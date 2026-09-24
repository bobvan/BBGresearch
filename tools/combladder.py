#!/usr/bin/env python3
"""Print the MEASURED harmonic ladder: which comb lines are actually there, and how strong.

WHY THIS EXISTS.  `comb_grid_db` answers "is a comb present on this grid" with one number,
and one number cannot distinguish the several waveforms that all score positive on the
32 kHz grid.  A PEROUT period cannot be read back from the i210, so the ladder is the only
way to learn the SPACING and the PARITY from the hardware rather than from a constant in a
script -- which is RULE 1 applied to the question "at what frequency is SDP1 armed?".

WHAT TO READ OFF IT
  * SPACING -- the interval between lines that are present.  A 50% square at f has ODD
    harmonics only, so its line SPACING is 2f: a 32 kHz PEROUT gives lines 64 kHz apart
    at 32k, 96k, 160k...  Analysing that on the 32 kHz grid is not wasteful but WRONG,
    because every even window is empty and its argmax grabs a neighbour's PM sideband.
  * PARITY -- odd-vs-even strength.  A clean 50% duty suppresses the even harmonics; a
    duty ERROR brings them back at |tan(pi*n*e)|, growing with n.  So the even ladder is
    a duty measurement, not a defect.
  * THE ENVELOPE -- the 1/f roll-off, measured, and where the comb runs out.

Each line is reported against the LOCAL median of nearby bins, not a global floor: a
global median is a different quantity at the band edge than at the centre, and the comb's
own lines bias any floor that includes them.
"""
import argparse, json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np


def ladder(x, rate, step_hz, kmax=48, guard_bins=4, tune_hz=None):
    """Per-harmonic power of the comb, in dB over a LOCAL floor.  Returns (rows, meta).

    THE OFFSET IS FITTED, NOT ASSUMED -- this is the whole correctness of the tool.  The
    receiver and the comb run on different clocks and the DDC has its own offset, so the
    lines are NOT on the nominal grid: at 10 MHz on the Cloud-IQ they sit tens of bins off.
    A first version of this searched +-3 bins around nominal and returned a table of pure
    noise, which looked exactly like "the comb is absent" while `comb_grid_db` was reading
    +28 dB on the same samples.

    HOW THE OFFSET IS FOUND.  Fold the periodogram into (per, spb) -- row k is the
    frequency slice [k*step, (k+1)*step), column c is the same sub-step position in every
    slice.  Every line k*step + f0 lands in the SAME column, c = round(f0/binhz) mod spb,
    so ONE argmax over the median-across-rows locates all of them jointly.  That is the
    same construction `require_signals.comb_grid_db` uses, and the reason it survived what
    the nominal-bin search did not.

    AND IT AVOIDS THE EXTREME-VALUE TRAP.  Because c is fitted once from all rows together,
    each harmonic is read at a KNOWN column rather than as a max over a searched window.
    A window maximum against a median is an extreme-value test wearing an SNR test's
    clothes -- the max of m exponential bins already sits H_m/ln2 above the median, which
    is +5.7 dB at m=7, so the first version's "+4 to +9 dB" table was noise scoring like
    signal.  `noise_max_db` below is that correction, reported so the reader can see the
    level a ladder of nothing would reach.
    """
    per = int(round(rate / step_hz))
    if abs(rate / step_hz - per) > 1e-9:
        raise ValueError(f"rate/step = {rate/step_hz} must be an integer for an exact fold")
    spb = 1 << int(np.floor(np.log2(x.size / per)))
    n = per * spb
    X = np.fft.fft(x[:n] * np.hanning(n))
    P = X.real.astype(np.float64) ** 2 + X.imag.astype(np.float64) ** 2
    rows2d = P[:n].reshape(per, spb)

    # MEDIAN across rows, never mean: one strong carrier lands in ONE row, so a mean
    # spreads 1/per of its power into that column and fabricates a comb.
    fold = np.median(rows2d, axis=0)
    c = int(np.argmax(fold))
    binhz = rate / n
    # Report the offset in the shorter direction, so a line just below the grid reads as
    # a small negative rather than as (step - small).
    off_bins = c if c <= spb // 2 else c - spb

    keep = np.ones(spb, bool)
    keep[(np.arange(c - guard_bins, c + guard_bins + 1)) % spb] = False

    out = []
    for k in range(min(per, kmax + 1)):
        row = rows2d[k]
        line = float(row[(np.arange(c - guard_bins, c + guard_bins + 1)) % spb].max())
        floor = float(np.median(row[keep]))
        # ROW INDEX IS NOT HARMONIC NUMBER, and the parity of the difference is not always
        # even.  Rows past per/2 are NEGATIVE baseband frequencies, and the grid origin
        # sits at whatever absolute harmonic the tune lands near -- at 10 MHz with a
        # 32 kHz comb that is 313, which is ODD, so row-parity and harmonic-parity are
        # OPPOSITE there.  Reporting row parity as harmonic parity inverts the answer to
        # the duty-error question, whose whole content is which family is suppressed.
        f_bb = (k if k < per / 2 else k - per) * step_hz + c * binhz
        out.append({"k": k, "f_bb_hz": f_bb,
                    "db_over_floor": float(10 * np.log10(line / (floor + 1e-30)))})
    # TWO noise levels, because they answer two different questions and confusing them is
    # how an extreme value gets read as a line.  `noise_max_db` is what ONE rung of pure
    # noise reads (max of m exponential bins over their median = H_m/ln2).  But a LADDER is
    # scanned, so the question "is any rung high?" faces the max over all of them, which is
    # higher again -- H_(m*rungs)/ln2.  Quote the first for "is THIS rung real" and the
    # second for "does this ladder contain anything".  Measured on synthetic noise: per-rung
    # +6.1 dB, ladder-wide +9.3 dB predicted, +10.4 dB observed over 24 rungs.
    if tune_hz is not None:
        for q in out:
            q["n_abs"] = int(round((float(tune_hz) + q["f_bb_hz"]) / step_hz))
    m = 2 * guard_bins + 1
    rungs = max(1, min(per, kmax + 1) - 1)
    H = lambda q: sum(1.0 / i for i in range(1, int(q) + 1))
    meta = {"per": per, "spb": spb, "nfft": n, "binhz": binhz,
            "offset_bins": off_bins, "offset_hz": off_bins * binhz,
            "guard_bins": guard_bins, "searched_bins": m, "rungs": rungs,
            "noise_max_db": float(10 * np.log10(H(m) / np.log(2.0))),
            "noise_ladder_max_db": float(10 * np.log10(H(m * rungs) / np.log(2.0))),
            "tune_hz": (float(tune_hz) if tune_hz is not None else None)}
    return out, meta



def _selftest(seed=11):
    """Make the ladder FIRE on the cases it must reject, and RECOVER the offset it must fit.

    Case 2 is the one that matters: the first version of `ladder` searched +-3 bins around
    the NOMINAL grid and returned noise on a capture where the comb was 28 dB up, because
    the real lines sat tens of bins away.  A selftest with a zero offset would have passed
    that version.  So the comb here is deliberately placed OFF the grid by a non-integer
    number of bins, and the test asserts the offset is recovered as well as the parity.
    """
    rng = np.random.default_rng(seed)
    rate, secs, step = 1024000.0, 1.0, 32000.0
    nsamp = int(rate * secs)
    t = np.arange(nsamp) / rate
    ok = True

    def noise():
        return (rng.standard_normal(nsamp) + 1j * rng.standard_normal(nsamp)).astype(np.complex64)

    # --- 1: pure noise.  Every rung must sit near noise_max_db, and parity must be flat.
    rows, meta = ladder(noise(), rate, step, kmax=24)
    v = [q["db_over_floor"] for q in rows if q["k"] > 0]
    worst = max(v)
    print(f"  noise only      -> max rung {worst:+.2f} dB vs noise_max "
          f"{meta['noise_max_db']:+.2f}   {'OK' if worst < meta['noise_max_db'] + 6 else 'FAIL'}")
    ok &= worst < meta["noise_max_db"] + 6

    # --- 2: a 50% square's comb, DELIBERATELY OFF THE NOMINAL GRID by 37.5 Hz.
    off = 37.5
    y = noise() * 0.05
    for k in range(1, 40, 2):                 # ODD harmonics only, 1/k envelope
        y += (30.0 / k) * np.exp(2j * np.pi * (k * step + off) * t).astype(np.complex64)
    rows, meta = ladder(y, rate, step, kmax=24)
    got_off = meta["offset_hz"]
    odd = np.median([q["db_over_floor"] for q in rows if q["k"] % 2 == 1])
    eve = np.median([q["db_over_floor"] for q in rows if q["k"] % 2 == 0 and q["k"] > 0])
    off_ok = abs(got_off - off) < 2 * meta["binhz"] + 1.0
    par_ok = (odd - eve) > 20 and eve < meta["noise_max_db"] + 6
    print(f"  50% square comb -> offset fitted {got_off:+.3f} Hz (true {off:+.1f})  "
          f"{'OK' if off_ok else 'FAIL'};  ODD {odd:+.1f} EVEN {eve:+.1f} dB, "
          f"split {odd-eve:+.1f}   {'OK' if par_ok else 'FAIL'}")
    ok &= off_ok and par_ok

    # --- 3: ONE strong carrier, no comb.  Must NOT read as a ladder.
    y = noise() * 0.05 + 300.0 * np.exp(2j * np.pi * 123456.7 * t).astype(np.complex64)
    rows, meta = ladder(y, rate, step, kmax=24)
    v = [q["db_over_floor"] for q in rows if q["k"] > 0]
    nhi = sum(1 for q in v if q > meta["noise_max_db"] + 6)
    print(f"  one carrier     -> {nhi} of {len(v)} rungs above noise+6 dB   "
          f"{'OK' if nhi <= 1 else 'FAIL'}  (the carrier itself may claim one)")
    ok &= nhi <= 1

    print("  selftest " + ("OK -- arms nothing, no hardware touched" if ok else "FAILED"))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--devargs", default=None, help="default: the Cloud-IQ")
    ap.add_argument("--freq", type=float, default=10e6)
    ap.add_argument("--rate", type=float, default=1024000.0)
    ap.add_argument("--att", type=float, default=0.0)
    ap.add_argument("--secs", type=float, default=5.0)
    ap.add_argument("--step", type=float, default=16000.0,
                    help="ladder step Hz -- use HALF the spacing you expect, so the "
                         "absent rungs are visible as absent")
    ap.add_argument("--kmax", type=int, default=32)
    ap.add_argument("--who", default="caleb")
    ap.add_argument("--what", default="measured comb ladder")
    ap.add_argument("--json", default=None,
                    help="append the ladder AND its conditions as one JSON line")
    ap.add_argument("--ptp", default="/dev/ptp0")
    ap.add_argument("--selftest", action="store_true",
                    help="synthetic only -- touches no hardware, takes no lock")
    a = ap.parse_args()          # -h returns here, before ANY hardware is touched
    if a.selftest:
        return _selftest()

    import cloudiq
    from radiolock import radio
    from wwvrun import null_stamp, read_sdp_pins

    devargs = a.devargs or cloudiq.DEFAULT_DEVARGS
    with radio(a.who, a.what, resource=devargs), \
         radio(a.who, f"comb for: {a.what}", device="comb"):
        r = cloudiq.CloudIQ(devargs, rate=a.rate, freq=a.freq, att=a.att)
        try:
            # Hold the stream: cycling it per capture cost 65,536 lost UDP packets each
            # time, with overflows 0, timeouts 0 and a wall-clock error of 1 ppm -- i.e.
            # invisible to every check except the module's own stderr.
            r.activate()
            x, rep = r.capture(int(round(a.secs * r.rate)))
            if x is None:
                print(f"CAPTURE FAILED {json.dumps(rep)}"); return 1
            pk, over = cloudiq.adc_peak(x)
            print(f"  {a.freq/1e6:.3f} MHz  {r.rate:.0f} S/s  ATT {r.att:+.0f} dB  "
                  f"clean={rep['clean']}  ADC peak {pk:.4f}")
            rows, meta = ladder(x, r.rate, a.step, kmax=a.kmax, tune_hz=r.freq)
            print(f"  fold {meta['per']} x {meta['spb']}, bin {meta['binhz']:.4f} Hz, "
                  f"fitted grid offset {meta['offset_hz']:+.3f} Hz "
                  f"({meta['offset_bins']:+d} bins) -- lines are NOT on the nominal grid")
            print(f"  PURE NOISE reads +{meta['noise_max_db']:.1f} dB per rung and up to "
                  f"+{meta['noise_ladder_max_db']:.1f} dB somewhere across all "
                  f"{meta['rungs']} rungs (max of {meta['searched_bins']} bins vs their "
                  f"median); treat anything near those as ABSENT:")
            for i in range(0, len(rows), 8):
                print("    " + "  ".join(f"n{q['n_abs']:4d}:{q['db_over_floor']:+6.1f}"
                                         for q in rows[i:i + 8]))
            odd = [q["db_over_floor"] for q in rows if q["n_abs"] % 2 == 1]
            eve = [q["db_over_floor"] for q in rows if q["n_abs"] % 2 == 0]
            mo, me = float(np.median(odd)), float(np.median(eve))
            print(f"    by HARMONIC NUMBER n (not row index): median ODD n {mo:+6.2f} dB, "
                  f"median EVEN n {me:+6.2f} dB, odd-minus-even {mo - me:+6.2f} dB")
            # DUTY ERROR.  For a near-50% square the even harmonics are suppressed as
            # |tan(pi*n*e)|, so the split plus the harmonic number gives e.  n is the
            # lever and it is LARGE here -- at 10 MHz the comb lines are harmonics ~313
            # of 32 kHz, not ~16 -- which is the only reason this is measurable at all
            # on a comb sitting 40 dB over its floor.
            n_sup = float(np.median([abs(q["n_abs"]) for q in rows
                                     if q["n_abs"] % 2 == (0 if mo > me else 1)]))
            ratio = 10 ** (-abs(mo - me) / 20.0)
            e_ppm = float(np.arctan(ratio) / (np.pi * n_sup) * 1e6) if n_sup else float("nan")
            print(f"    suppressed family is {'EVEN' if mo > me else 'ODD'} n, median "
                  f"|n| = {n_sup:.0f}; |tan(pi*n*e)| = {ratio:.6f} -> duty error "
                  f"e = {e_ppm:.2f} ppm")
            print(f"    CAVEAT: this assumes the weaker family IS duty error. Vary ATT and "
                  f"the TUNE before believing it -- a receiver even-order nonlinearity "
                  f"moves with LEVEL, and real duty error scales with n (so the split must "
                  f"track the tune).")
            print(f"    => LINE SPACING is {a.step/1000:g} kHz if BOTH parities are above "
                  f"+{meta['noise_max_db']:.1f}, and {2*a.step/1000:g} kHz if only the odd "
                  f"ones are. A 50%% square at f gives ODD harmonics only, so spacing 2f.")

            # `adj` IS A CONDITION OF THE PARITY RATIO, NOT A FOOTNOTE.  The duty error
            # rides the PEROUT tick, D = 8*(1+adj) ns, with d(duty)/d(adj) = 0.5002 and a
            # ceil boundary at adj = +64.0 ppm -- so an even/odd ratio recorded WITHOUT the
            # adj it was taken at is not reusable, and that gap is what forced five
            # exclusions and a bracket on the 14-vs-238 ppm question.  Requested by the
            # lead; they were right that this file did not have it.
            stamp = null_stamp(a.step, a.secs, ptp_dev=a.ptp)
            pins = read_sdp_pins()
            print(f"    adj {stamp.get('adj_ppm')} ppm, null verdict "
                  f"{stamp.get('verdict')}, dist to null "
                  f"{stamp.get('dist_to_null_ppm')} ppm;  pins {pins}")
            # NO CRYSTAL DEFAULT.  The RTL-SDR path reads its crystal over USB; this part
            # exposes none, so the field is None and says so.  A plausible default here
            # would hide a broken data path behind a correct-looking number -- the reason
            # the 28.8 MHz default came out of rtl_ddc_offset_hz.
            xtal = getattr(r, "xtal_hz", None)

            if a.json:
                row = dict(r.conditions())
                row.update({"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                            "secs": a.secs, "clean": rep["clean"],
                            "adc_peak": pk, "clip_frac": over,
                            "ladder_step_hz": a.step, "ladder": rows, "ladder_meta": meta,
                            "median_odd_n_db": mo, "median_even_n_db": me,
                            "odd_minus_even_db": mo - me,
                            "suppressed_parity": ("even" if mo > me else "odd"),
                            "n_suppressed_median": n_sup, "duty_error_ppm": e_ppm,
                            "comb_null": stamp, "sdp_pins": pins,
                            "xtal_hz": xtal,
                            "capture_report": {k: v for k, v in rep.items()
                                               if k != "errors"}})
                with open(a.json, "a") as fh:
                    fh.write(json.dumps(row, sort_keys=True, default=str) + "\n")
                print(f"    appended to {a.json}")
        finally:
            r.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
