#!/usr/bin/env python3
"""Confirm a time station by its TICK STRUCTURE, not its level -- RSPduo dwells.

WHAT THIS ADDS TO THE SURVEY. `hf_timestation_survey.py` measures carrier SNR and offset, so
its "DETECTED" means *a stable carrier exists here*, not *this is WWV*. That distinction is not
academic: on 2026-09-24 a 41 dB carrier at exactly the right frequency turned out to be our own
comb, after three weeks ranked third in the viability ledger. Identity comes from the
MODULATION, and `wwvtick` already implements the test -- this file is the capture path it
lacked.

THE CASE IT WAS BUILT FOR. The cycling survey found WWV 2.5 MHz holding a *stable* carrier at
-129.54 Hz, repeating to 0.44 Hz -- but that is -52 ppm, where 5/10/15 MHz all agree near
+0.1 ppm. Either it is not WWV or there is a second signal on 2.5 MHz, and no carrier
measurement can say which. One minute of modulation can.

WHY THE CYCLING RUN CANNOT DO THIS. Availability sampling wants short dwells revisited often;
identity wants one long continuous dwell. 2 s catches two ticks but cannot see a 60-second
omission pattern or a minute-to-minute tone alternation. They are different captures.

MEMORY IS THE CONSTRAINT, SO CAPTURE IS CHUNKED. 100 s at 2 MS/s is 1.6 GB of complex64. Each
chunk is demodulated to a 4 kHz envelope immediately and only the envelope is kept -- 100 s of
envelope is 400 k samples. The raw block never exceeds one chunk.

WHAT IS REPORTED, and the second line is the one that matters:
  * tick fold    -- is there 1 Hz periodic structure at all (presence with periodicity)
  * minute code  -- does the per-second amplitude match WWV's 29/59 OMISSION under circular
                    correlation, scored against the median of the 59 rival rotations. A 60-bit
                    pattern nothing else has a reason to produce. Selftested at +24.9 dB for
                    real WWV against +10.8 for noise and +7.3 for ticks with no omission.
  * discovery    -- with >= 3 minutes, the omitted seconds are found WITHOUT being told, which
                    is how CHU can be identified: its code differs from WWV's and is a lookup
                    we do not have. A discovered repeatable minute code is stronger evidence
                    than a matched one, because it cannot be an artefact of the template.
"""
import sys, os, json, time, argparse
import numpy as np

sys.path.insert(0, "/home/bob")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

DEFAULT_BANDS = ["WWV10", "WWV2.5", "WWV20", "WWV15"]      # strongest first: fail fast if broken
FREQ = {"WWV2.5": 2.500e6, "WWV5": 5.000e6, "WWV10": 10.000e6, "WWV15": 15.000e6,
        "WWV20": 20.000e6, "CHU3.33": 3.330e6, "CHU7.85": 7.850e6, "CHU14.67": 14.670e6}


def dwell(r, wwvtick, f_hz, offset, rate, secs, chunk_s=None):
    """ONE CONTINUOUS capture, then demodulate and score it.

    ⚠ IT MUST BE CONTINUOUS, AND THE FIRST VERSION WAS NOT. `second_profile` folds the
    envelope at 1 Hz, which requires unbroken timing. Capturing in chunks and concatenating
    the envelopes inserts an unknown gap at every boundary -- retune, FFT, allocation -- so the
    tick phase slips between chunks and the 1 Hz fold smears away. Measured: WWV 10 MHz with a
    57 dB carrier returned fold 1.48 dB, i.e. no periodic structure at all, purely because the
    record was stitched.

    The selftest cannot catch this: it hands `second_profile` a synthetic CONTINUOUS envelope,
    so the defect sits upstream of where the control begins. `wwvtick.envelope` records the
    same lesson one layer down -- ask which branch has never executed.

    Continuity is bought with SAMPLE RATE instead of chunking: 100 s at 2 MS/s is 1.6 GB, at
    250 kS/s it is 200 MB, and the demodulator only needs +-2 kHz around the carrier anyway.
    """
    # ⚠ THE DECIMATED RATE MUST BE AN INTEGER NUMBER OF SAMPLES PER SECOND.
    # `second_profile` does `spb = int(round(arate))` and folds on that, so a fractional
    # arate accumulates phase error across the record: at 250 kS/s, envelope() picks
    # k = int(250000//4000) = 62 and arate = 4032.2581 Hz -- 64 ppm, which slips the fold
    # 12.8 ms over 200 s against a 5 ms tick and smears it to nothing. It is invisible at
    # short dwells and gets WORSE the longer you look, which is the opposite of how a
    # detection is supposed to behave, and is why 12 s scored 7.7 dB and 200 s scored 1.2.
    k = max(1, int(rate // 4000.0))
    arate_pred = rate / k
    if abs(arate_pred - round(arate_pred)) > 1e-9:
        raise SystemExit(
            f"rate {rate:.0f} gives a fractional audio rate {arate_pred:.4f} Hz "
            f"({abs(arate_pred-round(arate_pred))/arate_pred*1e6:.0f} ppm). The 1 Hz fold "
            f"would smear. Use a rate where rate/int(rate//4000) is integral -- "
            f"500000 gives exactly 4000.")
    lo = r.set_freq(f_hz - offset)
    x, _ = r.capture(int(rate * secs))
    if x is None:
        return None
    peak = float(np.abs(x).max())
    e, arate = wwvtick.envelope(x, rate)
    del x
    secs_have = e.size / arate
    amp, phase, fold = wwvtick.second_profile(e, arate, int(secs_have))
    best, code_db = wwvtick.minute_code_score(amp)
    out = dict(lo=lo, secs=float(secs_have), arate=float(arate), adc_peak=peak,
               tick_phase_ms=float(phase * 1000.0),
               fold_db=float(10 * np.log10(float(np.max(fold)) / float(np.median(fold)) + 1e-30)),
               minute_rotation=int(best), minute_code_db=float(code_db))
    if secs_have >= 180:
        try:
            found, *_ = wwvtick.discover_pattern(amp)
            out["discovered"] = list(found)
        except Exception as ex:
            out["discovered_err"] = repr(ex)[:120]
    return out


def install_unwind_handlers():
    """Make SIGTERM/SIGHUP unwind the stack so `finally` blocks actually run.

    ⚠ THIS EXISTS BECAUSE A `finally` IS NOT ENOUGH, AND I LEARNED THAT THE EXPENSIVE WAY.
    Python's default SIGTERM disposition terminates the process WITHOUT unwinding, so a restore
    written in a `finally` specifically to survive a kill does not survive `kill`. On
    2026-09-24 the HF survey was stopped with SIGTERM, its SDP1 restore never ran, and the
    next tool then read the comb as "already off" and skipped its own restore in turn -- the
    comb would have been left disarmed overnight with nothing erroring anywhere.

    Raising from the handler converts the signal into an ordinary exception, which unwinds
    normally. SIGINT already behaves this way; SIGTERM and SIGHUP do not until told to.

    Note the one limit: if the process is inside a long C call (a SoapySDR capture, say) the
    handler runs when Python next regains control, so the unwind is prompt but not instant.
    """
    import signal

    def _unwind(signum, _frame):
        raise KeyboardInterrupt(f"signal {signal.Signals(signum).name}")

    for s in (signal.SIGTERM, signal.SIGHUP):
        try:
            signal.signal(s, _unwind)
        except (ValueError, OSError):
            pass        # not the main thread, or the platform will not allow it

def main():
    install_unwind_handlers()
    ap = argparse.ArgumentParser()
    ap.add_argument("--bands", default=",".join(DEFAULT_BANDS))
    ap.add_argument("--secs", type=float, default=100.0, help=">=60 for the minute code")
    ap.add_argument("--rate", type=float, default=500e3,
                    help="one continuous capture, and rate/int(rate//4000) MUST be integral")
    ap.add_argument("--offset", type=float, default=25e3)
    ap.add_argument("--ifgr", type=float, default=50.0)
    ap.add_argument("--rfgr", type=float, default=0.0)
    ap.add_argument("--gains", default=None, help="JSON {band:[ifgr,rfgr]} from the survey header")
    ap.add_argument("--comb-off", action="store_true",
                    help="disarm SDP1 for the dwells and restore it in a finally")
    ap.add_argument("--ptp-dev", dest="dev", default="/dev/ptp0")
    ap.add_argument("--out", default="/home/bob/hfidentity.json")
    A = ap.parse_args()

    import rspcap, wwvtick, glob
    import require_signals as RS
    from radiolock import radio
    sd_ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sdpout.py")

    def pins():
        return {os.path.basename(q): open(q).read().strip()
                for q in sorted(glob.glob("/sys/class/ptp/ptp0/pins/SDP*"))}

    gains = {}
    if A.gains:
        gains = {k: tuple(v) for k, v in json.loads(A.gains).items()}
    bands = [b.strip() for b in A.bands.split(",") if b.strip()]
    for b in bands:
        if b not in FREQ:
            raise SystemExit(f"unknown band {b!r}; known: {sorted(FREQ)}")

    print(f"identity dwells, {A.secs:.0f} s each, minute code needs >= 60 s "
          f"(>=180 s also discovers the pattern)")
    res = {}
    # The comb must be OFF for these too. WWV 20 MHz is exactly comb harmonic 625, and a strong
    # unmodulated line in the passband does not add 1 Hz structure -- it DILUTES the AM envelope
    # the tick test reads, so it hides the modulation rather than faking it. Failing toward
    # absence is the invisible direction, which is why this is not left to chance.
    with radio("bbgresearch-survey-11", "HF identity dwells: SDP1 OFF", device="comb"), \
         radio("bbgresearch-survey-11", "HF identity dwells", device="rspduo"):
      p0 = pins()
      comb_was = p0.get("SDP1", "0 0").split()[0] == "2"
      try:
        if A.comb_off and comb_was:
            RS.off(A.dev, 1, 1, sdpout=sd_)
            time.sleep(1.5)
            assert pins().get("SDP1", "0 0").split()[0] != "2", "SDP1 did not go off"
            print(f"  SDP1 disarmed for the dwells; will restore to {p0['SDP1']!r}")
        r = rspcap.Rsp(rate=A.rate, freq=FREQ[bands[0]] - A.offset,
                       ifgr=A.ifgr, rfgr=A.rfgr)
        for b in bands:
              gi, gr = gains.get(b, (A.ifgr, A.rfgr))
              r.set_ifgr(gi)
              r.set_rfgr(gr)
              t0 = time.time()
              try:
                  d = dwell(r, wwvtick, FREQ[b], A.offset, A.rate, A.secs)
              except Exception as ex:
                  d = {"err": repr(ex)[:160]}
              if d is None:
                  d = {"err": "no samples"}
              d.update(band=b, f=FREQ[b], ifgr=gi, rfgr=gr, t=t0)
              res[b] = d
              if "err" in d:
                  print(f"  {b:10s} FAILED: {d['err']}", flush=True)
              else:
                  verdict = ("*** WWV CONFIRMED by its 29/59 omission ***" if d["minute_code_db"] > 20
                             else "structure present, code NOT matched" if d["fold_db"] > 10
                             else "no tick structure -- not a time station")
                  print(f"  {b:10s} fold {d['fold_db']:6.2f} dB   minute-code "
                        f"{d['minute_code_db']:6.2f} dB   rot {d['minute_rotation']:2d}   "
                        f"tick {d['tick_phase_ms']:6.1f} ms   adc {d['adc_peak']:.2f}\n"
                        f"             -> {verdict}"
                        + (f"   discovered {d['discovered']}" if "discovered" in d else ""),
                        flush=True)
      finally:
        if A.comb_off and comb_was:
            RS.arm(A.dev, 1, 1, 32000.0, sdpout=sd_)
            time.sleep(1.0)
            p1 = pins()
            print(f"RESTORED pins: {p1}  " + ("matches as-found" if p1 == p0
                  else "*** MISMATCH -- CHECK SDP1 BY HAND ***"), flush=True)
    json.dump(res, open(A.out, "w"), indent=1)
    print(f"wrote {A.out}")


if __name__ == "__main__":
    main()
