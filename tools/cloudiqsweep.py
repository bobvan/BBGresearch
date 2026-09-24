#!/usr/bin/env python3
"""Sweep the Cloud-IQ across HF and read the comb ladder at each tune.

TWO MEASUREMENTS, ONE SWEEP, and the second is why this tool exists.

1. THE RECEIVER'S FREQUENCY AXIS.  The fitted grid offset at each tune separates a CLOCK
   error from a FIXED path offset without any second instrument: a clock error is a
   constant ppm, so it grows linearly in Hz with the tune, while an LO/DDC offset is a
   constant number of Hz.  Fit offset-vs-tune and the slope is the clock, the intercept is
   the path.  Same logic as the two-parameter comb fit, one level up.

2. THE DECISIVE TEST OF THE DUTY-ERROR MODEL.  A near-50%% square suppresses its even
   harmonics as |tan(pi*n*e)|, so the even/odd split depends on the HARMONIC NUMBER n --
   and n is set by the tune, n ~ f_tune / f_comb.  From 2 MHz to 50 MHz n runs ~62 to
   ~1560, a 25x lever, and the model makes a sharp prediction: the SPLIT must shrink by
   20*log10(25) = 28 dB across that range while the EXTRACTED e stays CONSTANT.

   Nothing else in the candidate list does that.  A receiver even-order nonlinearity was
   already excluded on level (split flat to 0.54 dB across 24.4 dB of ADC drive,
   2026-09-24), but a nonlinearity would also be indifferent to n, so this separates the
   remaining families rather than re-testing the one already killed.  **A constant e over
   25x in n is a much stronger claim than any single number, and it is the thing the
   14-vs-238 ppm standoff has been missing** -- two single numbers from two receivers
   cannot be reconciled, but a law can be tested.

   WHY THIS RECEIVER.  Direct sampling, 0-56 MHz, nothing retunes but a digital NCO, so
   the whole sweep is ONE analogue configuration.  On a tuner-based receiver the band
   switching would change the chain under the measurement, which is exactly the confound
   that makes a per-band comparison mean compression rather than response.

READ THE ANTENNA INTO EVERY LEVEL HERE.  The feed is a VOR dipole cut for ~108-118 MHz
being used across 2-50 MHz, so absolute levels and their shape across the sweep are a
property of THAT antenna far below resonance.  The SPLIT is a ratio taken within one
capture at one tune, so it is immune to the antenna; the raw dB columns are not.
"""
import argparse, json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np

DEFAULT_TUNES_MHZ = (2.0, 3.5, 5.0, 7.0, 10.0, 14.0, 20.0, 28.0, 40.0, 50.0)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tunes", default=",".join(str(t) for t in DEFAULT_TUNES_MHZ),
                    help="comma-separated MHz")
    ap.add_argument("--rate", type=float, default=1024000.0)
    ap.add_argument("--att", type=float, default=0.0)
    ap.add_argument("--secs", type=float, default=5.0)
    ap.add_argument("--comb", type=float, default=32000.0, help="PEROUT Hz = ladder step")
    ap.add_argument("--who", default="caleb")
    ap.add_argument("--what", default="Cloud-IQ HF sweep: frequency axis + duty-error law")
    ap.add_argument("--json", default=None)
    ap.add_argument("--pad-db", type=float, default=None,
                    help="the COMB-path pad in dB, as set by hand. DECLARED, not read back: "
                         "no software control of the injector attenuators exists, so this is "
                         "a claim about hardware state and is recorded as such. Getting it "
                         "wrong mislabels the axis of a pad sweep and nothing will complain.")
    a = ap.parse_args()          # -h returns here, before ANY hardware is touched

    import cloudiq, combladder
    from radiolock import radio
    from wwvrun import null_stamp, read_sdp_pins

    tunes = [float(t) * 1e6 for t in a.tunes.split(",")]
    rows = []
    # A FRESH DEVICE PER TUNE, not a retune.  The Cloud-IQ's getFrequency reply pipeline
    # runs behind and the lag GROWS per retune on one connection -- MEASURED 2026-09-24,
    # and it silently invalidated the first version of this sweep, which reported 0.336 MHz
    # for every tune after the first and produced a "clock error" of -5921 ppm from it.
    # A new connection has no accumulated queue. The cost is one open per tune; the
    # alternative is numbers attached to a frequency that was never verified.
    with radio(a.who, a.what, resource=cloudiq.DEFAULT_DEVARGS), \
         radio(a.who, f"comb for: {a.what}", device="comb"):
        print(f"  {a.rate:.0f} S/s  ATT {a.att:+.0f} dB  {a.secs:g} s  "
              f"comb {a.comb/1000:g} kHz  adj {null_stamp(a.comb, a.secs).get('adj_ppm')} ppm"
              f"   COMB PAD {a.pad_db if a.pad_db is not None else '?'} dB (DECLARED)"
              f"   (one FRESH device per tune -- see set_freq)")
        print(f"  {'tune MHz':>9} {'peak':>7} {'lost':>5} {'n':>5} {'oddN':>7} {'evenN':>7} "
              f"{'split':>7} {'e ppm':>7} {'off Hz':>10} {'off ppm':>8}  clean")
        for f in tunes:
            r = cloudiq.CloudIQ(cloudiq.DEFAULT_DEVARGS, rate=a.rate, freq=f, att=a.att)
            try:
                # The constructor's own readback is the FIRST control read on this
                # connection, so it is the one that can be trusted -- but check it anyway.
                if abs(r.freq - f) > 2e3:
                    print(f"  {f/1e6:9.3f}  REFUSED: fresh device reports "
                          f"{r.freq/1e6:.6f} MHz, not the requested tune")
                    continue
                r.activate()
                n = int(round(a.secs * r.rate))
                r.capture(n)              # discard: activation loses ~4000 packets
                x, rep = r.capture(n)
                if x is None:
                    print(f"  {f/1e6:9.3f}  CAPTURE FAILED: {rep.get('why_dirty')}")
                    continue
                pk, over = cloudiq.adc_peak(x)
                lad, meta = combladder.ladder(x, r.rate, a.comb, kmax=31, tune_hz=r.freq)
                odd = [q["db_over_floor"] for q in lad if q["n_abs"] % 2 == 1]
                eve = [q["db_over_floor"] for q in lad if q["n_abs"] % 2 == 0]
                mo, me = float(np.median(odd)), float(np.median(eve))
                sup = 0 if mo > me else 1
                n_sup = float(np.median([abs(q["n_abs"]) for q in lad
                                         if q["n_abs"] % 2 == sup]))
                ratio = 10 ** (-abs(mo - me) / 20.0)
                e_ppm = float(np.arctan(ratio) / (np.pi * n_sup) * 1e6) if n_sup else np.nan
                # SUBTRACT THE TUNE-TO-GRID GEOMETRY before calling this a frequency
                # error.  The fold locates the comb modulo the spacing, so the raw offset
                # is dominated by how far the TUNE happens to sit from the nearest comb
                # line -- which is arithmetic, not a receiver property.  Omitting it gave
                # a "clock error" of +50.9 ppm with a 9436 Hz residual from data that
                # actually carries +1.08 ppm with a 0.36 Hz residual.  At 10 MHz the
                # geometry is -16000 Hz and the receiver's own error is +11.7 Hz: a factor
                # of 1365 between the nuisance term and the signal.
                geom = round(r.freq / a.comb) * a.comb - r.freq
                off = meta["offset_hz"] - geom
                while off > a.comb / 2:  off -= a.comb
                while off < -a.comb / 2: off += a.comb
                off_ppm = off / r.freq * 1e6
                print(f"  {r.freq/1e6:9.3f} {pk:7.4f} {rep.get('packets_lost',0):5d} "
                      f"{n_sup:5.0f} {mo:+7.2f} {me:+7.2f} {mo-me:+7.2f} {e_ppm:7.3f} "
                      f"{off:+10.3f} {off_ppm:+8.3f}  {rep['clean']}", flush=True)
                rows.append({"tune_hz": r.freq, "adc_peak": pk, "clip_frac": over,
                             "clean": rep["clean"],
                             "packets_lost": rep.get("packets_lost", 0),
                             "startup_lost": getattr(r, "startup_lost", None),
                             "median_odd_n_db": mo, "median_even_n_db": me,
                             "split_db": mo - me,
                             "suppressed_parity": ("even" if sup == 0 else "odd"),
                             "n_suppressed": n_sup, "duty_error_ppm": e_ppm,
                             "grid_offset_hz": off, "grid_offset_ppm": off_ppm,
                             "grid_offset_raw_hz": meta["offset_hz"], "geometry_hz": geom,
                             "noise_max_db": meta["noise_max_db"],
                             "noise_ladder_max_db": meta["noise_ladder_max_db"]})
            finally:
                r.close()

    print()
    clean = [q for q in rows if q["clean"] and np.isfinite(q["duty_error_ppm"])]
    if len(clean) >= 3:
        ft = np.array([q["tune_hz"] for q in clean])
        fo = np.array([q["grid_offset_hz"] for q in clean])
        A = np.vstack([ft, np.ones_like(ft)]).T
        (sl, ic), *_ = np.linalg.lstsq(A, fo, rcond=None)
        res = float(np.std(fo - (sl * ft + ic), ddof=2))
        print(f"  FREQUENCY AXIS, {len(clean)} tunes {ft.min()/1e6:g}-{ft.max()/1e6:g} MHz:")
        print(f"    clock error  {sl*1e6:+.4f} ppm   fixed offset {ic:+.4f} Hz   "
              f"residual {res:.4f} Hz over a {fo.max()-fo.min():.1f} Hz span")
        print(f"    (clock = constant ppm, so a SLOPE in Hz vs tune; path = constant Hz. "
              f"Offsets are bin-quantised at {a.rate/ (1<<22):.4f} Hz, so the intercept is "
              f"only marginally resolved -- use combrun's fine fit for precision.)")

        # A DUTY-ERROR VERDICT IS SELECTION-SENSITIVE, so print the variants rather than
        # picking one.  Measured 2026-09-24: the same 10 tunes give e ~ n^-0.060 with every
        # row, n^-0.212 under a defensible floor gate, and n^-0.033 if the lowest tune is
        # also dropped -- and there was no a priori reason to drop it (it was not even the
        # hottest row).  Choosing after seeing e is `selecting-on-a-two-cause-statistic`.
        noise = clean[0]["noise_ladder_max_db"]
        def variant(sel, label):
            if len(sel) < 3:
                print(f"    {label:<44} too few rows ({len(sel)})"); return
            nn = np.array([q["n_suppressed"] for q in sel])
            ee = np.array([q["duty_error_ppm"] for q in sel])
            sp = np.array([q["split_db"] for q in sel])
            slp = np.polyfit(np.log(nn), np.log(ee), 1)[0]
            print(f"    {label:<44} n={len(sel):2d} lever {nn.max()/nn.min():5.1f}x  "
                  f"e = {ee.mean():6.3f} +- {ee.std(ddof=1):5.3f} ppm "
                  f"({100*ee.std(ddof=1)/ee.mean():4.1f}%)  e~n^{slp:+.3f}  "
                  f"split pred {20*np.log10(nn.max()/nn.min()):5.1f} meas {sp.max()-sp.min():5.1f} dB")
        print(f"\n  DUTY ERROR -- the model says e ~ n^0.  Variants, so the cut is visible:")
        variant(clean, "every clean row")
        gated = [q for q in clean if q["median_even_n_db"] >= noise + 6.0]
        variant(gated, f"floor gate: even-n >= noise_ladder+6 = {noise+6:.1f} dB")
        print(f"    the floor gate is a VALIDITY condition set before looking at e; any "
              f"further cut is not, and must be argued on its own evidence.")
    if a.json:
        with open(a.json, "a") as fh:
            fh.write(json.dumps({"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                 "conditions": {"rate_hz": a.rate, "att_db": a.att,
                                                "comb_pad_db_declared": a.pad_db,
                                                "secs": a.secs, "comb_hz": a.comb,
                                                "antenna": "VOR dipole, used below resonance"},
                                 "comb_null": null_stamp(a.comb, a.secs),
                                 "sdp_pins": read_sdp_pins(), "rows": rows},
                                sort_keys=True, default=str) + "\n")
        print(f"  appended to {a.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
