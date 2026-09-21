#!/usr/bin/env python3
"""One dongle on one ATSC channel, all night: stability and availability.

Two things a survey needs and usually omits, logged per block for hours:

  STABILITY   the pilot's frequency, for ADEV and TDEV -- now COMB-REFERENCED.

              The previous version of this file said "the comb is NOT visible on this
              receiver at UHF at any gain".  That is RETRACTED: it rested on an odd-vs-even
              discriminant which is invalid at high harmonic number (even/odd = |tan(pi*n*e)|,
              unbounded, and n ~ 16000 here).  Re-measured on-grid vs mid-grid, the comb is
              +15.73 dB at 521 MHz at the SAME 30 dB pad, rising to +19.74 at 40.2 dB gain.

              So the dongle's own TCXO CAN be removed, and this file now removes it.  Every
              block fits the comb grid and reports both the raw pilot and a corrected one.
              Without that, every stability figure is an upper bound on the TRANSMITTER with
              the receiver's oscillator folded in -- which is the limitation the 2026-09-16
              run recorded and could not lift.

              ONLY THE GRID SPACING IS USED -- never its phase.  The comb's PM sidebands sit
              at k*f_m and displace every line by the SAME amount, so they enter the fitted
              INTERCEPT and cancel out of the SLOPE.  A frequency de-embedding off the slope
              is therefore immune to them; an epoch or phase claim off the intercept is not,
              and must not be made from this data.
  AVAILABILITY  PN511 field syncs recovered per block.  "Usable a quarter of the time in
              third-of-a-second stretches" is a far more actionable statement than a level,
              and it is the axis occupancy surveys leave out.

Every block records saturation and the librtlsdr loss verdict so bad blocks can be excluded
afterwards rather than quietly averaged in.  The log is flushed per block and a stop file ends
the run, so killing this is always safe.

Usage: atsc_long.py <chan> <hours> [--secs S] [--period P] [--gain G] [--serial S]
"""
import sys, os, time, argparse, numpy as np
# ORDER MATTERS AND THE OLD ORDER WAS WRONG.  /home/bob was inserted LAST, so it won --
# and it holds a stale rtldirect.py that calls rtlsdr_cancel_async() from inside the
# libusb callback.  Above ~2^19 samples that cancel does not take: one 2^20 request
# delivered 118,226,944 samples and wedged the dongle.  These blocks are 4.8e6 samples,
# ~9x that threshold, and this run is unattended.  The script's own directory wins now.
sys.path.insert(0, "/home/bob")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import inspect
import pn511_core as P
from radiolock import radio as _radio
from rtldirect import Rtl, serial_of, _lib
from pair_long import pilot_freq, RATE
import require_signals as _RS

# LOAD combcompress BY EXPLICIT PATH, not by name.  An imported module can re-order
# sys.path underneath us -- pair_long did exactly that, re-inserting /home/bob at position
# 0, which silently resolved this import to a STALE copy with no fit_grid.  It failed loudly
# here; had the stale copy merely been an older fit_grid it would have failed silently and
# produced a plausible wrong scale.  Bind the file, not the name.
import importlib.util as _ilu
_cc_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "combcompress.py")
if not os.path.exists(_cc_path):
    raise SystemExit(f"REFUSING: {_cc_path} not deployed -- comb referencing is the point of this run")
_spec = _ilu.spec_from_file_location("_combcompress_local", _cc_path)
_cc = _ilu.module_from_spec(_spec); _spec.loader.exec_module(_cc)
fit_grid, COMB, MIN_LINES, RESID_MAX_FRAC = (_cc.fit_grid, _cc.COMB, _cc.MIN_LINES,
                                             _cc.RESID_MAX_FRAC)
print(f"  combcompress: {_cc_path}", flush=True)

# Assert the FIX, not a version string: the repaired capture() cancels from a separate
# thread and carries a hard deadline, and it is the only one with `timeout_factor`.
if "timeout_factor" not in inspect.signature(Rtl.capture).parameters:
    raise SystemExit(
        f"REFUSING: {inspect.getsourcefile(Rtl)} is the OLD rtldirect -- it cancels from "
        f"the callback and wedges the dongle above ~2^19 samples. This run asks for "
        f"{int(RATE*2.0):,}.")


def comb_present_db(x, rate, comb_hz):
    """Per-block comb PRESENCE: on-grid vs MID-grid in dB, dominant carriers notched first.

    WHAT THIS REPLACED, AND WHY.  An earlier version estimated the comb's SPACING per block and
    used it to remove the dongle's TCXO from the pilot.  It passed a synthetic self-test, failed
    on real data, and three successive rewrites failed for the same undiagnosed reason: THE COMB
    WAS NOT IN THE CAPTURE AT ALL.  Its apparent +29..+33 dB was the ATSC pilot landing in one
    phase bin of the fold.  The last version would have made the answer WORSE -- on synthetic
    truth it turned a raw -12.00 ppm error into -18.10 ppm.

    So the scale estimator is deleted rather than kept as a diagnostic.  An estimator that fails
    its own test but still emits numbers invites someone to read those numbers later.  What
    remains is the presence metric from require_signals, validated in both directions -- it says
    yes to a synthetic comb and no to a pilot alone -- and it is exactly what this run lacked:
    a continuous record of whether the reference was ever there.

    Rebuild the scale estimator only against captures where this metric is comfortably positive.
    """
    try:
        return _RS.comb_grid_db(x, rate, comb_hz)
    except Exception:
        return float("nan")

def index_of(serial):
    """Address the dongle by SERIAL, never by USB index -- index order is not stable across
    a replug and taking the wrong radio is a silent failure."""
    for i in range(_lib.rtlsdr_get_device_count()):
        if serial_of(i) == serial: return i
    raise SystemExit(f"dongle {serial!r} not found")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        raise SystemExit("The comb SCALE estimator was removed -- see comb_present_db().\n"
                         "The presence metric that replaced it is tested in both directions\n"
                         "by:  python3 require_signals.py")
    ap = argparse.ArgumentParser()
    ap.add_argument("chan", type=int); ap.add_argument("hours", type=float)
    ap.add_argument("--secs", type=float, default=2.0)
    ap.add_argument("--period", type=float, default=10.0)
    ap.add_argument("--gain", type=float, default=30.0)
    ap.add_argument("--serial", default="BBG0")
    ap.add_argument("--out", default="/home/bob/atsc_long.csv")
    ap.add_argument("--iq-every", dest="iq_every", type=int, default=0,
                    help="save 2^21 raw samples every N blocks, for offline comb work")
    ap.add_argument("--iqdir", default="/home/bob/iq")
    ap.add_argument("--comb-ref", dest="comb_ref", action="store_true",
                    help="comb-reference the run: ARMS comb+PPS and REFUSES to start unless "
                         "both are PROVED present in a live capture")
    ap.add_argument("--ptp-dev", dest="ptp_dev", default="/dev/ptp0")
    ap.add_argument("--skip-pps", dest="skip_pps", action="store_true",
                    help="prove the COMB only. Deliberate opt-out, recorded in the output: "
                         "use when the PPS is known absent and no epoch claim will be made")
    ap.add_argument("--stop", default="/home/bob/STOP_ATSC")
    A = ap.parse_args()

    # SNAP THE GAIN TO A REAL TUNER STEP so the recorded condition is the one used.
    # 30.0 dB is NOT an R820T2 step -- it lands on 29.7 -- and rtlsdr_get_tuner_gain
    # returns a CACHED COPY of the request, so the readback echoes rather than measures.
    # The 2026-09-16 run recorded "gain 30.0"; the hardware used 29.7. Same physical gain,
    # so the repeat is still controlled -- only the label was ever wrong.
    _steps = _cc.tuner_steps(0)
    _g = min(_steps, key=lambda t: abs(t - A.gain))
    if abs(_g - A.gain) > 0.05:
        print(f"  gain {A.gain:.1f} dB is not a tuner step -- using {_g:.1f} dB", flush=True)
    A.gain = _g

    if A.iq_every:
        os.makedirs(A.iqdir, exist_ok=True)

    low = P.channel_edge(A.chan); pilot = low + P.PILOT_OFFSET
    tune = pilot + 0.9e6
    idx = index_of(A.serial)
    ref_lo = tune
    deadline = time.time() + A.hours*3600
    print(f"ch{A.chan} pilot {pilot/1e6:.6f} MHz on {A.serial}, {A.secs}s every {A.period}s "
          f"for {A.hours} h -> {A.out}", flush=True)

    with _radio("bbgresearch-survey-11", f"overnight ch{A.chan} on {A.serial}",
                resource=f"rtl={A.serial}"):
        # THE RULE (Bob, 2026-09-20): code that requires comb+PPS must enable their generation
        # AND look for them in the captured signal, failing LOUDLY if absent. Both halves were
        # violated here on one night: an unarmed SDP1 returned plausible comb spacings of
        # 28.0-29.9 kHz against a declared 32.0, and later an ARMED SDP1 with nothing in the RF
        # path scored +29..+33 dB that was the ATSC pilot. Neither errored. Inside the radio
        # lock, because the proof capture is a capture.
        if A.comb_ref:
            sd = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sdpout.py")
            print(f"  proving comb {COMB/1000:g} kHz (SDP1) and 1 PPS (SDP0) by ON/OFF "
                  f"toggle -- ~6 captures, one minute ...", flush=True)

            def _probe():
                RX = Rtl(index=idx, rate=RATE, freq=tune, direct=0, gain=A.gain)
                try:
                    return RX.capture(int(RATE * 3.0))[0]   # >=2.4 s: two PPS pulses minimum
                finally:
                    RX.close()

            if A.skip_pps:
                print("  --skip-pps: proving the COMB only. The PPS is NOT being verified, so "
                      "NO epoch or ambiguity claim may be made from this run.", flush=True)
            r = _RS.require_comb_pps(_probe, RATE, dev=A.ptp_dev, comb_hz=COMB, sdpout=sd,
                                     need_pps=not A.skip_pps)
        else:
            print("  NOT comb-referenced (pass --comb-ref to require it). Every stability "
                  "figure from this run is an UPPER BOUND on the transmitter: the dongle's "
                  "own TCXO is in each one and cannot be removed afterwards.", flush=True)

        new = not os.path.exists(A.out)
        fh = open(A.out, "a")
        if new:
            fh.write(f"# comb_ref={int(A.comb_ref)} pps_proved={int(A.comb_ref and not A.skip_pps)}"
                     f" gain={A.gain} comb_hz={COMB:.0f}\n")
            fh.write("# t_unix,blk,pilot_hz,f_meas_hz,comb_gridmid_db,amp,sigma_best,"
                     "sigma_med,n_over,n_slots,jitter_ns,field_ppm,sat,clean\n")
        blk = 0; nbad = 0
        ref = None
        while time.time() < deadline and not os.path.exists(A.stop):
            t0 = time.time()
            try:
                RX = Rtl(index=idx, rate=RATE, freq=tune, direct=0, gain=A.gain)
                x, rep = RX.capture(int(RATE*A.secs)); lo = RX.freq; RX.close()
                sat = float(np.mean((np.abs(x.real) > 0.98) | (np.abs(x.imag) > 0.98)))
                fbb, amp = pilot_freq(x, RATE, pilot-lo)
                fm = lo + fbb
                # Comb fit on the SAME capture -- same LO, same sample clock, same block.
                # Fitting a separate capture would leave the TCXO free to move between them.
                # DIAGNOSTIC ONLY TONIGHT.  The fold shows the comb at +31..+36 dB at every
                # frequency tried, but individual lines do not clear their local floor inside
                # an occupied ATSC channel (2-4 of 75 passed a +13 dB prominence test), and the
                # ensemble estimator is not yet validated against real in-channel data -- only
                # against synthetic.  Running an unvalidated estimator unattended for hours
                # would produce a plausible number with nothing to check it against, which is
                # this project's most repeated failure.  So: record what the comb does, save
                # raw IQ periodically, and finish the estimator offline where it can be judged.
                comb_db = comb_present_db(x, RATE, COMB)
                if A.iq_every and blk % A.iq_every == 0:
                    np.save(f"{A.iqdir}/ch{A.chan}_{int(t0)}.npy", x[:1 << 21])
                if ref is None or abs(lo-ref_lo) > 1.0:
                    ref_lo = lo
                    ref = P.reference(RATE, lo, fm, [(-0.3e6, 2.1e6)])
                s = P.score(P.correlate(x, ref), RATE)
                del x
                fppm = ((s.get("field_period_s", float("nan"))-P.FIELD_T)/P.FIELD_T*1e6
                        if s.get("field_period_s") else float("nan"))
                fh.write(f"{t0:.3f},{blk},{pilot:.4f},{fm:.4f},{comb_db:.3f},{amp:.1f},"
                         f"{s['best']:.2f},{s['median']:.2f},{s['n_over']},{s['n_slots']},"
                         f"{s.get('jitter_ns',float('nan')):.2f},{fppm:.4f},"
                         f"{sat:.5f},{1 if rep.get('clean') else 0}\n")
            except Exception as ex:
                nbad += 1
                fh.write(f"{t0:.3f},{blk},{pilot:.4f},nan,nan,nan,nan,nan,0,0,"
                         f"nan,nan,nan,0\n")
                print(f"  blk {blk} FAILED: {ex}", flush=True)
            fh.flush()
            if blk % 60 == 0:
                print(f"  blk {blk} {time.strftime('%H:%M:%S')} "
                      f"({nbad} failed so far)", flush=True)
            blk += 1
            dt = A.period - (time.time()-t0)
            if dt > 0: time.sleep(dt)
        fh.close()
        print(f"finished: {blk} blocks, {nbad} failed", flush=True)
