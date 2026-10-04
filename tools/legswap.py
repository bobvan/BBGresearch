#!/usr/bin/env python3
"""Measure the RELATIVE attenuation of the two watermark legs by swapping the PEROUT roles (Bob, 2026-10-04).

The record says "3 dB PPS pad on SDP0's leg, 13 dB comb pad on SDP1's leg", unstepped, and the bench disagrees
with pad labels regularly.  Rather than touch a pad: drive the SAME signal through each leg in turn and compare
what the receiver gets.  Config A: SDP1 = comb at R, SDP0 = 1 Hz (as the bench normally runs).  Config B: SDP0 =
comb at R, SDP1 = 1 Hz (roles swapped).  Same tune, same gain, same length -> the difference in delivered comb
power IS the difference in leg attenuation (pad + cable + combiner port), independent of the receiver.  Done at
two comb rates: a resistive pad is flat, so the difference must not depend on R; if it does, something other
than a pad differs between the legs.  All arms are DRIVEN (never func=NONE); both pins are restored to the normal
roles with --align in a finally, whatever happens.  Every re-arm moves an epoch: notice after.
Delivered comb level = 10*log10 of the on-grid MEDIAN fold power at R (notched), an absolute per-capture
quantity; on/mid and ADC peak reported beside it.  PPS parity of whichever pin carries 1 Hz is reported too.
"""
import sys, os, json, time, argparse
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--serial", required=True)
ap.add_argument("--gain", type=float, default=29.7)
ap.add_argument("--tunes", type=float, nargs="+", required=True)
ap.add_argument("--rates", type=float, nargs="+", default=[32000.0, 16000.0], help="comb PEROUT rates to drive")
ap.add_argument("--rate", type=float, default=2.4e6)
ap.add_argument("--secs", type=float, default=6.0)
ap.add_argument("--reps", type=int, default=2)
ap.add_argument("--holder", default="caleb-legswap")
ap.add_argument("--store", default=os.path.expanduser("~/combprove"))
ap.add_argument("--note", default="")
args = ap.parse_args()
sys.path.insert(0, "/home/bob/tools")
import numpy as np, rtldirect as rd, require_signals as RS
from radiolock import radio
DEV, SDPOUT = "/dev/ptp0", "/home/bob/tools/sdpout.py"
name = f"rtl-{args.serial}"
def pins(): return [open(f"/sys/class/ptp/ptp0/pins/SDP{i}").read().split() for i in range(2)]
def idx():
    for i in range(rd._lib.rtlsdr_get_device_count()):
        if rd.serial_of(i) == args.serial: return i
    raise RuntimeError(f"no dongle {args.serial}")
def fold_levels(x, rate, comb_hz):
    """absolute on-grid and mid-grid median-fold power (dB), notched -- comb_grid_db's internals, both halves kept"""
    per = int(round(rate / comb_hz)); spb = 1 << int(np.floor(np.log2(x.size / per))); n = per * spb
    X = np.fft.fft(x[:n] * np.hanning(n))
    Pw = RS._notch_carriers(X.real.astype(np.float64) ** 2 + X.imag.astype(np.float64) ** 2, rate, n)
    fold = np.median(Pw[:n].reshape(per, spb), axis=0); on = int(np.argmax(fold))
    return 10 * np.log10(fold[on] / n ** 2 + 1e-30), 10 * np.log10(fold[(on + spb // 2) % spb] / n ** 2 + 1e-30)
def cap(tune, comb_hz):
    r = rd.Rtl(idx(), rate=args.rate, freq=tune, direct=0, gain=args.gain)
    try: x, _ = r.capture(int(args.rate * args.secs))
    finally: r.close()
    x = np.asarray(x, dtype=np.complex64)
    on, mid = fold_levels(x, args.rate, comb_hz)
    return {"on_db": float(on), "mid_db": float(mid), "on_mid": float(on - mid), "adc_peak": float(np.abs(x).max()), "pps_parity": float(RS.pps_parity_db(x, args.rate))}
rearms = []
def arm(pin, chan, f):
    rearms.append((time.strftime("%H:%M:%SZ", time.gmtime()), f"SDP{pin} -> {f:g} Hz")); RS.arm(DEV, pin, chan, f, sdpout=SDPOUT)
rec = {"receiver": name, "gain": args.gain, "rate": args.rate, "secs": args.secs, "reps": args.reps, "note": args.note,
       "utc": time.strftime("%Y-%m-%dT%H%M%SZ", time.gmtime()), "pins_before": pins(), "data": {}}
print(f"  {name} gain {args.gain}  pins {rec['pins_before']}  note: {args.note}")
with radio(args.holder, "legswap: PEROUT role swap for leg attenuation", device="comb"), radio(args.holder, "legswap", device=name):
  try:
    for R in args.rates:
        for cfg, comb_pin in (("A: comb on SDP1 (comb leg), 1 Hz on SDP0", 1), ("B: comb on SDP0 (PPS leg), 1 Hz on SDP1", 0)):
            pps_pin = 1 - comb_pin
            arm(comb_pin, comb_pin, R); arm(pps_pin, pps_pin, 1.0); time.sleep(3.0)
            for tune in args.tunes:
                reps = [cap(tune, R) for _ in range(args.reps)]
                rec["data"][f"{R:g}|{comb_pin}|{tune/1e6:g}"] = {"rate": R, "comb_pin": comb_pin, "tune": tune, "pins": pins(), "reps": reps}
                on = np.median([v["on_db"] for v in reps]); om = np.median([v["on_mid"] for v in reps])
                print(f"  R={R/1e3:g}k {cfg:40s} {tune/1e6:8.3f} MHz  comb level {on:7.2f} dB  on/mid {om:+6.2f}  ADCpk {np.median([v['adc_peak'] for v in reps]):.3f}  PPS parity(SDP{pps_pin}) {np.median([v['pps_parity'] for v in reps]):+5.1f}")
                sys.stdout.flush()
  finally:
    arm(1, 1, 32000.0); arm(0, 0, 1.0)
    rec["pins_after"] = pins(); rec["rearms"] = rearms
print("\n  LEG DIFFERENCE  (comb via SDP0 leg) - (comb via SDP1 leg), dB -- positive = the SDP0/'3 dB PPS' leg delivers MORE:")
for R in args.rates:
    for tune in args.tunes:
        a = rec["data"].get(f"{R:g}|1|{tune/1e6:g}"); b = rec["data"].get(f"{R:g}|0|{tune/1e6:g}")
        if a and b:
            la = np.median([v["on_db"] for v in a["reps"]]); lb = np.median([v["on_db"] for v in b["reps"]])
            print(f"     R={R/1e3:g}k  {tune/1e6:8.3f} MHz   SDP1 leg {la:7.2f}   SDP0 leg {lb:7.2f}   difference {lb-la:+6.2f} dB")
os.makedirs(args.store, exist_ok=True)
p = os.path.join(args.store, f"{name}-legswap-{rec['utc']}.json"); json.dump(rec, open(p, "w"), indent=1)
print(f"\n  pins after {rec['pins_after']} (restored: SDP1 32 kHz, SDP0 1 Hz, both --align); re-arms: {len(rearms)}\n  persisted {p}")
