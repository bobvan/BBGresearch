#!/usr/bin/env python3
r"""One capture, one band, one implementation: the estimator's noise vs integration time.

WHY A SINGLE CAPTURE.  The sigma-vs-T table we assembled on 2026-09-21 crossed
BAND (519 vs 10 MHz), IMPLEMENTATION (comb_scale vs clock_ratio) and METHOD
(within- vs between-capture) at the same step we then interpreted as a change in
slope.  Three confounds in one step, and we spent an afternoon modelling the
residue as a floor.  Segmenting ONE capture removes all three at once.

It also fixes the statistical problem: two points with n=40 give a slope with a
95% CI of [-0.98, +0.02], which contains BOTH white (-0.5) and zero (a floor).
Six or seven points from one capture give a fitted slope with a real error bar.

WHAT ELSE THIS CAPTURE IS FOR.  `clock_ratio(nlines=41)` considers only |k|<=20
of the 67 comb lines inside 0.45*rate, and its parity selection then keeps a
half-size subset -- measured `lines_used` EXACTLY 20 on all 460 blocks of the WWV
run.  Re-fitting the SAME samples at several line counts measures what that costs
without any bench time and with nothing else varying.
"""
import argparse, json, os, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from radiolock import radio
from wwvrun import (tune_for, arm_and_verify, read_sdp_pins, null_stamp,
                    rtl_ddc_intercept_hz)

def device_for(index, declared=None):
    """Derive the radiolock device name from the dongle's SERIAL, never from a default.

    MEASURED HAZARD, 2026-09-21: BBG0 failed to enumerate in the morning, so USB
    index 0 WAS BBG1 and every tool here defaulted to `--index 0 --device rtl-BBG1`.
    When Bob's PSU fix brought BBG0 back, index 0 became BBG0 and those defaults
    began locking rtl-BBG1 while opening BBG0 -- the exact case radiolock documents
    as silently unprotected, because the lock is advisory and protects whatever
    string you hand it, not the hardware you actually opened.

    Nothing errors in that state.  Two agents can hold "different" radios and drive
    the same dongle.  So the device name is DERIVED and a declared name that
    disagrees is a refusal, not a warning.
    """
    from rtldirect import serial_of
    ser = serial_of(index)
    if not ser:
        raise SystemExit(f"no dongle at index {index} (serial empty) -- refusing")

    # ⚠ GENERIC SERIALS CANNOT BE DISAMBIGUATED, SO REFUSE RATHER THAN GUESS.
    #
    # `00000001` is the serial every unmodified RTL2832 ships with, so two stock
    # dongles produce the SAME derived name and the lock cannot tell them apart --
    # two agents would hold "the same" radio while driving different hardware, or
    # one would believe itself protected while another drove its board.  An explicit
    # --device does not help: the collision is in the name, not in how it is chosen.
    #
    # So this refuses when the chosen index's serial is shared, and names the fix.
    # Raised by the lead on registering the NooElec as rtl-00000001, which is what
    # this derivation yields and therefore what the registry must call it.
    _seen = []
    for _i in range(8):
        try:
            _s = serial_of(_i)
        except Exception:
            break
        if not _s:
            break
        _seen.append(_s)
    if _seen.count(ser) > 1:
        raise SystemExit(
            f"SERIAL {ser!r} IS SHARED by {_seen.count(ser)} connected devices "
            f"{_seen} -- refusing.\n"
            f"  The lock name is derived from the serial, so it cannot distinguish "
            f"them and would protect the wrong board.\n"
            f"  Fix: disconnect all but one, or give each a unique serial with "
            f"`rtl_eeprom -d <index> -s <serial>`.")
    dev = f"rtl-{ser}"
    if declared and declared != dev:
        raise SystemExit(
            f"DEVICE MISMATCH: index {index} is {dev!r} but --device says "
            f"{declared!r}.\n  Refusing: the lock would protect {declared!r} while "
            f"the capture drives {dev!r}, which is silently unprotected.\n"
            f"  Pass --device {dev} or a different --index.")
    return dev



def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--index", type=int, default=0)
    ap.add_argument("--device", default=None,
                    help="optional cross-check; derived from the serial if omitted")
    ap.add_argument("--rate", type=float, default=2.4e6)
    ap.add_argument("--gain", type=float, default=40.2)
    ap.add_argument("--carrier", type=float, default=10e6)
    ap.add_argument("--comb", type=float, default=32000.0)
    ap.add_argument("--nsamp", type=int, default=1 << 24)   # 6.99 s at 2.4 MS/s
    # 2026-11-06 (SD write budget, docs/design/sd-write-budget.md): this is a DELIBERATE retained-raw capture, 128 MiB
    # of complex64 in one write, and the old default (~/) put it on the host's SD card -- ~1 min of saturated writes on
    # the 2020 cards, starving bbgld. Default to RAM; copy it off to gt yourself, then delete it from /dev/shm.
    ap.add_argument("--out", default="/dev/shm/combcurve.npy")
    ap.add_argument("--meta", default="/dev/shm/combcurve.json")
    a = ap.parse_args()

    from rtlbands import RtlAdapter, tuner_steps
    with radio("caleb", "one capture for the sigma-vs-T curve",
               device=device_for(a.index, a.device)):
        r = RtlAdapter(a.index, a.rate, tune_for(a.carrier, a.comb),
                       tuner_steps(a.index), direct=2)
        r.set_ifgr(r.gmax - a.gain)
        # RULE 1 -- arm, then prove from the RF.  A saved capture that others will
        # analyse must carry the proof WITH it, not in a log nobody kept.
        #
        # KEEP THE SCORES, NOT JUST THE VERDICT.  `arm_and_verify` RETURNS the
        # rival-grid score dict; the first version of this file did
        # `ok = bool(arm_and_verify(...))`, which threw the evidence away and kept
        # its truthiness.  Measured cost, same day: the 15:02 capture's +24.11 dB
        # could not be verified from disk when a sibling checked it, because only
        # `comb_verified: true` was persisted.  wwvrun says this in its own
        # comments -- "a gate whose result lives only in a log cannot be checked
        # against the data afterwards" -- and this file imports its verifier.
        scores = arm_and_verify(a.comb, r)
        ok = bool(scores)
        pins = read_sdp_pins()
        x, rep = r.capture(a.nsamp)
        if x is None or len(x) < a.nsamp:
            raise SystemExit(f"capture failed/short: {0 if x is None else len(x)}")
        x = np.asarray(x[:a.nsamp], dtype=np.complex64)
        np.save(a.out, x)
        meta = {"t": time.time(), "file": a.out, "nsamp": int(a.nsamp),
                "rate": float(r.rate), "fc": float(r.freq), "carrier_hz": a.carrier,
                "comb_hz": a.comb, "gain_db": a.gain, "direct": 2,
                "dtype": "complex64", "clean": bool(rep.get("clean")),
                "comb_verified": ok, "sdp_pins": pins,
                # THE PHC's adj AND THE BOARD's CRYSTAL ARE CONDITIONS OF THE CAPTURE.
                #
                # MEASURED COST, 2026-09-24: two captures of the same 32 kHz comb gave
                # duty errors 17x apart (238 vs ~14 ppm).  Five mechanisms were excluded
                # and `adj` had to be BRACKETED from neighbouring runs' gate records
                # rather than read, because this tool recorded the pins and the comb
                # frequency and not the timebase they were generated against.  `wwvrun`
                # stamps comb_null (which carries adj_ppm) on every block; the capture
                # tool did not -- the same "the observable exists and the tool didn't
                # take it" shape as adc_peak and xtal_hz.
                #
                # A saved capture is analysed by people who were not there.  Everything
                # needed to interpret it has to be IN it.
                "comb_null": null_stamp(a.comb, a.nsamp / r.rate),
                "xtal_hz": getattr(r, "xtal_hz", None),
                "tuner_xtal_hz": getattr(r, "tuner_xtal_hz", None),
                "ddc_intercept_hz": rtl_ddc_intercept_hz(getattr(r, "freq", None),
                                                         getattr(r, "xtal_hz", None)),
                "comb_scores": {str(k): float(v) for k, v in (scores or {}).items()},
                "comb_spread_db": (float(max(scores.values()) - min(scores.values()))
                                   if scores else None),
                "duration_s": a.nsamp / r.rate}
        with open(a.meta, "w") as fh:
            json.dump(meta, fh, indent=2, default=float)
        print(json.dumps(meta, indent=2, default=float))
        print(f"\n  saved {os.path.getsize(a.out)/1e6:.0f} MB to {a.out}")
        if a.out.startswith("/dev/shm/") or a.meta.startswith("/dev/shm/"):
            print(f"  ⚠ {a.out} and {a.meta} are in RAM (tmpfs): copy them off to gt now, then delete them here, or "
                  f"they hold {os.path.getsize(a.out)/2**20:.0f} MiB of the host's memory until reboot (and are lost at it)")


if __name__ == "__main__":
    main()
