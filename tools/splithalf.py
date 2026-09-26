#!/usr/bin/env python3
r"""Measure the comb estimator's OWN noise, with no reference in the loop.

THE PROBLEM THIS SOLVES.  On 2026-09-21 the comb estimate's block-to-block
scatter was 19.97 ppb and I called that the estimator's precision.  It is not:
r = 0.979 against the dongle's true wander, so ~96% of it IS the thing being
measured.  Scatter in an OUTPUT is not noise in the INSTRUMENT.  Every number
we have for the estimator is therefore an upper BOUND (<= 0.0042 ppm), not a
measurement.

THE METHOD.  Fit two comb grids to DISJOINT HALVES of one capture and difference
them.  The dongle's true clock wander is common to both halves and cancels; what
survives is sqrt(2) x the estimator's own noise.  No reference, no servo, no
second instrument -- so nothing else can contaminate it.

    sigma_est(T_half) = sd(ppm_A - ppm_B) / sqrt(2)

PRE-REGISTERED PREDICTION (Survey, 2026-09-21, BEFORE any data).  Their
within-snapshot segment study fits sigma = 0.0039 * T^-1.69 ppm over 0.032-0.256 s.
Extrapolated to a 1.748 s half:

    sigma_est(1.748 s) = 0.0015 ppm   ->   sd(difference) = 0.0021 ppm

  * ~0.002 ppm  -> the law still holds at 1.75 s; the break is between 1.75 and 3.5 s.
  * >=0.006 ppm -> the law broke BELOW 1.75 s and the 0.032-0.256 s fit does not
                   extrapolate.  This is the more interesting answer.

Survey's caveat, recorded because it is the right first suspicion if the number
comes out large: differencing halves cancels wander only to the extent the source
is stable across the ~1.75 s separation.  A suspiciously large residual means
"rule out real wander over the half-block separation" BEFORE blaming the estimator.

THE RESIDUAL GATE IS RELATIVE, DELIBERATELY.  MEASURED 2026-09-21: the comb fit
residual is 0.137 Hz at 0.218 s blocks and 0.00024 Hz at 3.495 s -- a 570x range.
A FIXED threshold has been wrong in both directions within two days: 0.002 Hz
discarded all 11,273 short blocks, and 0.5 Hz passed 11 of 12 wild blocks whose
corrected error reached 1e6 ppb.  On that run good blocks topped out at 0.00067 Hz
and bad ones started at 0.00148 Hz, so a cut placed by the run's OWN median
separates them perfectly while a constant cannot.  Hence: gate at
`RESID_MULT x median(resid)`, computed after the fact, never a constant.
"""
import argparse, json, os, statistics as st, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from radiolock import radio
from rspclock import analyse
from wwvrun import tune_for, arm_and_verify, read_sdp_pins, null_stamp

RESID_MULT = 6.0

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
          # gate at 6x the run's own median residual


def halves(x, fc, rate, nhalf, comb_hz):
    """Fit the comb on each disjoint half.  Returns (A, B) comb dicts or None."""
    out = []
    for seg in (x[:nhalf], x[nhalf:2 * nhalf]):
        try:
            c = (analyse(seg, fc, rate, nhalf, comb_hz) or {}).get("comb")
        except Exception:
            c = None
        out.append(c if (c and c.get("ppm") is not None) else None)
    return out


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
    ap.add_argument("--nhalf", type=int, default=1 << 22)   # 1.748 s at 2.4 MS/s
    ap.add_argument("--blocks", type=int, default=40)
    ap.add_argument("--out", default="splithalf.jsonl")
    ap.add_argument("--who", default="caleb")
    ap.add_argument("--what", default="split-half comb estimator noise")
    a = ap.parse_args()

    nsamp = 2 * a.nhalf
    from rtlbands import RtlAdapter, tuner_steps
    print(f"  split-half: {a.blocks} blocks of {nsamp} samples "
          f"({nsamp/a.rate:.3f} s), halves {a.nhalf/a.rate:.3f} s each")
    print(f"  Survey's registered prediction: sd(diff) = 0.0021 ppm\n")

    with radio(a.who, a.what, device=device_for(a.index, a.device)), open(a.out, "a") as fh:
        r = RtlAdapter(a.index, a.rate, tune_for(a.carrier, a.comb),
                       tuner_steps(a.index), direct=2)
        r.set_ifgr(r.gmax - a.gain)
        # RULE 1: arm the pins, then PROVE the comb from the RF.  A declared
        # comb frequency is a claim about hardware state; an unarmed comb does
        # not error, it fits noise and returns a plausible spacing.
        gate = {"kind": "gate", "t": time.time(), "comb_hz": a.comb,
                "tool": "splithalf.py", "sdp_pins": None}
        try:
            gate["verified"] = bool(arm_and_verify(a.comb, r))
        except SystemExit as e:
            print(f"  REFUSING: {e}")
            return
        gate["sdp_pins"] = read_sdp_pins()
        gate["comb_null"] = null_stamp(a.comb, nsamp / a.rate)
        fh.write(json.dumps(gate, default=float) + "\n"); fh.flush()
        print(f"  pins {gate['sdp_pins']}  null {(gate.get('comb_null') or {}).get('verdict')}\n")

        rows = []
        for i in range(a.blocks):
            x, rep = r.capture(nsamp)
            if x is None or len(x) < nsamp:
                print(f"   blk {i:3d}  capture short/failed"); continue
            A, B = halves(x, r.freq, r.rate, a.nhalf, a.comb)
            del x
            rec = {"t": time.time(), "i": i, "clean": bool(rep.get("clean"))}
            if A and B:
                rec.update({"ppm_a": A["ppm"], "ppm_b": B["ppm"],
                            "diff_ppm": A["ppm"] - B["ppm"],
                            "resid_a": A.get("fit_resid_hz"),
                            "resid_b": B.get("fit_resid_hz"),
                            "lines_a": A.get("lines_used"),
                            "lines_b": B.get("lines_used")})
                rows.append(rec)
                print(f"   blk {i:3d}  A {A['ppm']:+9.5f}  B {B['ppm']:+9.5f}  "
                      f"diff {rec['diff_ppm']:+9.6f} ppm  "
                      f"resid {A.get('fit_resid_hz'):.5f}/{B.get('fit_resid_hz'):.5f}"
                      f"{'' if rec['clean'] else '  [not clean]'}")
            else:
                rec["why"] = f"comb fit failed on {'A' if not A else ''}{'B' if not B else ''}"
                print(f"   blk {i:3d}  {rec['why']}")
            fh.write(json.dumps(rec, default=float) + "\n"); fh.flush()

    if len(rows) < 8:
        print(f"\n  only {len(rows)} usable blocks -- not enough to quote a sd")
        return
    # relative residual gate, computed from the run's own distribution
    med = st.median([max(r["resid_a"], r["resid_b"]) for r in rows])
    cut = RESID_MULT * med
    keep = [r for r in rows if max(r["resid_a"], r["resid_b"]) <= cut]
    d = [r["diff_ppm"] for r in keep]
    sd = st.pstdev(d)
    print(f"\n  median residual {med:.6f} Hz -> gate {cut:.6f} Hz "
          f"({len(rows)-len(keep)} of {len(rows)} blocks rejected)")
    print(f"  sd(A-B)      = {sd:.6f} ppm   (median {st.median(d):+.6f}, n={len(keep)})")
    print(f"  SIGMA_EST    = {sd/np.sqrt(2):.6f} ppm at {a.nhalf/a.rate:.3f} s")
    print(f"  Survey predicted sd(diff) = 0.0021 ppm  ->  "
          f"ratio {sd/0.0021:.2f}x")
    print("  VERDICT: " + ("law holds at 1.75 s" if sd < 0.004 else
                           "law BROKE below 1.75 s -- the 0.032-0.256 s fit does not extrapolate"))


if __name__ == "__main__":
    main()
