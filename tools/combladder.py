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


def ladder(x, rate, step_hz, kmax=48, guard_bins=4, tune_hz=None,
           notch=0, notch_hz=20e3):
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

    # NOTCHING IS OFF BY DEFAULT HERE, AND THAT IS DELIBERATE -- read this before turning
    # it on, because RULE 1's "notch the dominant carriers first" is about a DIFFERENT
    # statistic and applying it here would add risk for no benefit.
    #
    # It was added on the hypothesis that a 2 MHz anomaly came from AM carriers coinciding
    # with the comb grid (an AM 10 kHz raster meets a 32 kHz grid every 160 kHz, ~6 hits in
    # a 1.024 MHz window, ~3 of them on even rungs).  Building a selftest for it REFUTED
    # the hypothesis and then refuted the fix:
    #
    #   * A FEW contaminated rungs cannot move the answer.  The family figure is a MEDIAN
    #     over 16 rungs, so inflating the top 3 never reaches the 8th/9th.  Verified
    #     synthetically -- the median was unmoved to 0.0 dB.  So AM coincidence cannot
    #     explain a shifted median, and the 2 MHz anomaly needs another cause.
    #   * A NOTCH CANNOT HELP WHERE IT WOULD MATTER.  A carrier landing exactly ON a comb
    #     line is indistinguishable from the line by position, so no notch can separate
    #     them; and the notch must spare on-grid bins or it eats the comb, which here sits
    #     +78 dB over its floor and is usually the strongest thing in the band.  An
    #     OFF-grid carrier reaches the answer only through the row's floor, which is a
    #     median over ~131,000 bins and equally immovable.
    #
    # So this statistic's protection is the two medians, not a notch, and the notch could
    # only ever remove a carrier the medians were already surviving.  It is retained for
    # widespread off-grid contamination, off by default, and its selftest asserts the
    # ROBUSTNESS rather than pretending the notch fires -- a safeguard that cannot be made
    # to fire on a case where it would help is not protection, it is false confidence.
    if notch:
        on_grid = np.zeros(n, bool)
        for j in range(-guard_bins, guard_bins + 1):
            on_grid[(np.arange(per) * spb + ((c + j) % spb)) % n] = True
        w = max(int(notch_hz / binhz), 4)
        work = P.copy()
        work[on_grid] = -np.inf                 # hide the comb from the peak search
        med = float(np.median(P))
        for _ in range(int(notch)):
            i = int(np.argmax(work))
            if not np.isfinite(work[i]):
                break
            idx = np.arange(i - w, i + w + 1) % n
            idx = idx[~on_grid[idx]]            # never overwrite a comb line
            P[idx] = med
            work[np.arange(i - w, i + w + 1) % n] = -np.inf
        rows2d = P[:n].reshape(per, spb)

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
            "notched_carriers": int(notch), "notch_width_hz": float(notch_hz),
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

    # --- 4: THE NOTCH, AND THE ROBUSTNESS THAT MAKES IT NEARLY UNNECESSARY.
    #
    # This case was first written with carriers on 3 even rungs and it did NOT fire -- the
    # median over 12 even rungs is unmoved by 3 inflated ones, because the median is the
    # 6th/7th of 12 sorted and inflating the top 3 never reaches it.  That is worth keeping
    # rather than quietly fixing, because it REFUTED the hypothesis it was written to
    # support: a 2 MHz anomaly was attributed to AM carriers coinciding with the comb grid
    # every 160 kHz, which is only ~3 of 16 even rungs, and the median cannot be moved by
    # that.  The notch is defence in depth against WIDESPREAD contamination; it is not the
    # explanation for a shifted median.
    #
    # So the test now does both: prove the median survives a FEW carriers unnotched, and
    # prove the notch fires when MOST rungs are hit.
    y0 = noise() * 0.05
    for k in range(1, 40, 2):
        y0 += (30.0 / k) * np.exp(2j * np.pi * (k * step + off) * t).astype(np.complex64)

    def eve_of(rr):
        return float(np.median([q["db_over_floor"] for q in rr
                                if q["k"] % 2 == 0 and q["k"] > 0]))
    def odd_of(rr):
        return float(np.median([q["db_over_floor"] for q in rr if q["k"] % 2 == 1]))

    y = y0.copy()
    for k in (10, 20):                       # a FEW even rungs
        y += 3.0 * np.exp(2j * np.pi * (k * step + off) * t).astype(np.complex64)
    e_few = eve_of(ladder(y, rate, step, kmax=24, notch=0)[0])
    robust = abs(e_few - eve_of(ladder(y0, rate, step, kmax=24, notch=0)[0])) < 3.0
    print(f"  carriers on 2 of 12 even rungs -> median even {e_few:+.1f} dB, unmoved   "
          f"{'OK -- the MEDIAN is the protection' if robust else 'FAIL'}")
    ok &= robust

    y = y0.copy()
    for k in range(2, 25, 2):                # MOST even rungs, ON the grid
        y += 3.0 * np.exp(2j * np.pi * (k * step + off) * t).astype(np.complex64)
    e_on = eve_of(ladder(y, rate, step, kmax=24, notch=0)[0])
    e_on_n = eve_of(ladder(y, rate, step, kmax=24, notch=16)[0])
    print(f"  carriers ON 12 of 12 even rungs -> even {e_on:+.1f} dB, notch leaves it "
          f"{e_on_n:+.1f}   OK -- BY DESIGN: a carrier on a comb line cannot be told from "
          f"the line, so no notch can separate them")
    ok &= abs(e_on - e_on_n) < 3.0           # the notch must NOT touch on-grid bins

    y = y0.copy()                            # many carriers OFF the grid
    for j in range(1, 13):
        y += 3.0 * np.exp(2j * np.pi * (j * step + off + step / 3.0) * t).astype(np.complex64)
    e_off = eve_of(ladder(y, rate, step, kmax=24, notch=0)[0])
    o_off = odd_of(ladder(y, rate, step, kmax=24, notch=0)[0])
    clean_e, clean_o = eve_of(ladder(y0, rate, step, kmax=24, notch=0)[0]), odd_of(
        ladder(y0, rate, step, kmax=24, notch=0)[0])
    immune = abs(e_off - clean_e) < 3.0 and abs(o_off - clean_o) < 3.0
    print(f"  12 carriers OFF the grid -> even {clean_e:+.1f}->{e_off:+.1f}, "
          f"odd {clean_o:+.1f}->{o_off:+.1f}   "
          f"{'OK -- off-grid carriers cannot move either median, so the notch is not needed' if immune else 'FAIL'}")
    ok &= immune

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
