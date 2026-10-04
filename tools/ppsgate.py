#!/usr/bin/env python3
"""Set the PPS parity gate FOR A RECEIVER AND MODE from its own armed/disarmed pair -- never borrow a gate
measured in another regime.  pps_parity_db's 12 dB gate came from direct sampling on BBG0 (armed +37.7/+42.8,
disarmed +5.2/+5.5); through a TUNER the PPS is intrinsically fainter (NANO1 read +2.8 / +11.6 dB with an
antenna, +20.8 / +12.7 terminated), so the direct-sampling number applied there reports 'weakly present' on
a pulse that may be perfectly good, or passes one that is not.

Sequence per tune, all DRIVEN (never func=NONE, which latches an undefined load):
    SDP0 at 1 Hz (armed, as found)     x REPS   -> the ARMED distribution
    SDP0 at 0.5 Hz (off-arm)           x REPS   -> the NULL distribution: a 0.5 Hz square's harmonics are at
                                                  0.5, 1.5, 2.5 ... Hz, so NOTHING lands in the 1 Hz family the
                                                  parity test scores -- the receiver, the comb and the antenna
                                                  stay exactly as they were, only the pulse leaves the family
    SDP0 at 1 Hz (re-armed, --align)   x 1      -> restores the PPS to the second boundary; proves the restore
The gate proposed is the midpoint between the armed minimum and the null maximum, reported WITH both
distributions; a gate is data, not a turnstile.  SDP0's epoch moves twice (re-arm times recorded).
"""
import sys, os, json, time, argparse
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--serial", required=True)
ap.add_argument("--mode", choices=["tuner", "direct"], default="tuner")
ap.add_argument("--direct", type=int, choices=[1, 2])
ap.add_argument("--gain", type=float, default=29.7)
ap.add_argument("--tunes", type=float, nargs="+", required=True)
ap.add_argument("--rate", type=float, default=2.4e6)
ap.add_argument("--secs", type=float, default=6.0)
ap.add_argument("--reps", type=int, default=3)
ap.add_argument("--off-hz", type=float, default=0.5, help="driven off-arm frequency for SDP0")
ap.add_argument("--holder", default="caleb-ppsgate")
ap.add_argument("--store", default=os.path.expanduser("~/combprove"))
ap.add_argument("--note", default="")
ap.add_argument("--wait-for-locks", action="store_true", help="poll radiolock until comb and the dongle are FREE before starting")
args = ap.parse_args()
if args.mode == "direct" and not args.direct: ap.error("--mode direct needs --direct")
if args.secs < 5.0: ap.error("--secs >= 5 for the parity test")

sys.path.insert(0, "/home/bob/tools")
import subprocess, numpy as np, rtldirect as rd, require_signals as RS
from radiolock import radio
DEV, SDPOUT = "/dev/ptp0", "/home/bob/tools/sdpout.py"
name = f"rtl-{args.serial}"
def pins(): return [open(f"/sys/class/ptp/ptp0/pins/SDP{i}").read().split() for i in range(2)]
def idx():
    for i in range(rd._lib.rtlsdr_get_device_count()):
        if rd.serial_of(i) == args.serial: return i
    raise RuntimeError(f"no dongle {args.serial}")
def held():
    out = subprocess.run([sys.executable, "/home/bob/tools/radiolock.py", "--status"], capture_output=True, text=True).stdout
    return [l.split()[0] for l in out.splitlines() if "HELD" in l and (l.split()[0] in ("comb", name))]
if args.wait_for_locks:
    while held():
        print(f"  {time.strftime('%H:%M:%SZ', time.gmtime())} waiting: HELD {held()}"); sys.stdout.flush(); time.sleep(60)
def cap(tune):
    r = rd.Rtl(idx(), rate=args.rate, freq=tune, direct=(args.direct if args.mode == "direct" else 0), gain=(args.gain if args.mode == "tuner" else None))
    try: x, _ = r.capture(int(args.rate * args.secs))
    finally: r.close()
    x = np.asarray(x, dtype=np.complex64)
    return float(RS.pps_parity_db(x, args.rate)), float(np.abs(x).max()), float(RS.comb_grid_db(x, args.rate, 32000.0))
rec = {"receiver": name, "mode": args.mode, "gain": args.gain, "rate": args.rate, "secs": args.secs, "reps": args.reps, "off_hz": args.off_hz,
       "note": args.note, "utc": time.strftime("%Y-%m-%dT%H%M%SZ", time.gmtime()), "pins_before": pins(), "tunes": {}, "rearms": []}
print(f"  {name} {args.mode} gain {args.gain}  pins {rec['pins_before']}  note: {args.note}")
with radio(args.holder, "ppsgate: PPS parity armed/off-arm pair", device="comb"), radio(args.holder, "ppsgate", device=name):
  try:
    for tune in args.tunes:
          t = rec["tunes"][f"{tune/1e6:g}"] = {"armed": [], "null": [], "rearmed": None}
          for _ in range(args.reps): t["armed"].append(cap(tune))
          rec["rearms"].append((time.strftime("%H:%M:%SZ", time.gmtime()), f"SDP0 -> {args.off_hz} Hz")); RS.arm(DEV, 0, 0, args.off_hz, sdpout=SDPOUT); time.sleep(3.0)
          for _ in range(args.reps): t["null"].append(cap(tune))
          rec["rearms"].append((time.strftime("%H:%M:%SZ", time.gmtime()), "SDP0 -> 1 Hz --align")); RS.arm(DEV, 0, 0, 1.0, sdpout=SDPOUT); time.sleep(3.0)
          t["rearmed"] = cap(tune)
          a = [v[0] for v in t["armed"]]; n = [v[0] for v in t["null"]]
          gate = (min(a) + max(n)) / 2.0
          t["proposed_gate_db"] = gate; t["margin_db"] = min(a) - max(n)
          print(f"  {tune/1e6:8.3f} MHz  ADCpk {t['armed'][0][1]:.3f} comb {t['armed'][0][2]:+5.1f} dB |  PPS parity armed {['%+.1f'%v for v in a]}  null(0.5 Hz) {['%+.1f'%v for v in n]}  re-armed {t['rearmed'][0]:+.1f}"
                f"  -> margin {min(a)-max(n):+.1f} dB, proposed gate {gate:+.1f} dB" + ("" if min(a) - max(n) > 3 else "   ** NO SEPARATION: PPS not resolvable here at this gain/level"))
          sys.stdout.flush()
  finally:
    # NEVER leave the PPS off-armed: whatever failed, SDP0 goes back to 1 Hz aligned to the second boundary.
    try:
        RS.arm(DEV, 0, 0, 1.0, sdpout=SDPOUT); rec["rearms"].append((time.strftime("%H:%M:%SZ", time.gmtime()), "SDP0 -> 1 Hz --align (finally)"))
    except Exception as e:
        print(f"  ** RESTORE FAILED: {e} -- SDP0 state must be checked by hand")
rec["pins_after"] = pins()
os.makedirs(args.store, exist_ok=True)
p = os.path.join(args.store, f"{name}-ppsgate-{args.mode}-{rec['utc']}.json"); json.dump(rec, open(p, "w"), indent=1)
print(f"  pins after {rec['pins_after']}  SDP0 re-armed at: {rec['rearms']}\n  persisted {p}")
