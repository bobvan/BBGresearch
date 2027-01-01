#!/usr/bin/env python3
"""Prove the watermark FROM THE RF on a receiver -- never from the pins (RULE 1), and without
re-arming anything (RULE 2's caveat: a re-arm moves the epoch for every other user).

Three independent statistics per tune, each with its own failure mode already measured:
  * comb on/mid       require_signals.comb_grid_db  -- notch the 8 strongest carriers, fold at
                      the declared spacing, MEDIAN across periods, on-grid vs mid-grid in dB.
  * rival grids       combverify.verify             -- the same fold scored against 8/12.5/16/25/
                      32/50/64/100 kHz on a fixed phase-bin count; a real comb wins its own
                      grid by >= 6 dB AND the losers score the pattern a comb at the true
                      spacing produces on theirs (flat spread = a carrier masquerading).
  * PPS parity        require_signals.pps_parity_db -- odd-over-even split of the 1 Hz family
                      of the ENVELOPE; armed +37..+47 dB, disarmed +1..+5; needs >= 5 s.
Raw IQ is kept as int8 beside every result (1-in-1: the questions a result raises are rarely
answerable from the summary).

Hazard noted 2026-10-04: 28.8 MHz = 900 x 32 kHz, so the dongle's own crystal harmonics sit
EXACTLY on the comb grid (518.400 MHz = n 16,200, +47..+56 dB on NANO1). The carrier notch
removes the strongest 8 lines before scoring, so a crystal line is treated as a carrier here;
a harmonic FIT must exclude n = 0 (mod 900) by construction.  This tool proves presence; it
does not fit.
"""
import sys, os, json, time, argparse

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--serial", required=True)
ap.add_argument("--mode", choices=["tuner", "direct"], default="tuner")
ap.add_argument("--direct", type=int, choices=[1, 2], help="direct-sampling branch (direct mode only; must be the MEASURED one)")
ap.add_argument("--gain", type=float, default=29.7, help="tuner gain dB (tuner mode)")
ap.add_argument("--tunes", type=float, nargs="+", required=True, help="Hz")
ap.add_argument("--rate", type=float, default=2.4e6, help="must be an integer multiple of --comb")
ap.add_argument("--secs", type=float, default=6.0, help=">= 5 s for the PPS parity test")
ap.add_argument("--comb", type=float, default=32000.0, help="declared PEROUT frequency")
ap.add_argument("--holder", default="caleb-combprove")
ap.add_argument("--store", default=os.path.expanduser("~/combprove"))
ap.add_argument("--note", default="", help="chain / bench-state description, recorded verbatim (what is on the antenna port, pads)")
args = ap.parse_args()
# Sanity gate on the tunes BEFORE any hardware is touched (the lead, 2026-10-05): a tune given in MHz to this Hz argument
# tuned BBG3 to 0 Hz, clipped 86 % of samples, and still printed "COMB AT DECLARED SPACING" -- the rival-grid verdict does
# not catch a garbage capture.  No receiver here tunes below 100 kHz, so anything below that is a unit error, not a tune.
_bad = [t for t in args.tunes if t < 1e5]
if _bad:
    sys.exit(f"combprove: refusing tunes {_bad} -- below 100 kHz, almost certainly MHz given to a Hz argument (use e.g. 162.55e6)")
if args.mode == "direct" and not args.direct:
    ap.error("--mode direct needs --direct {1,2}, the measured branch")
if args.secs < 5.0:
    ap.error("--secs must be >= 5 for the PPS parity test")

sys.path.insert(0, "/home/bob/tools")   # tools ONLY: /home/bob holds stale fossils of these modules
import numpy as np
import rtldirect as rd
from radiolock import radio
import require_signals as RS
import combverify as CV

def pins():
    try:
        return [open(f"/sys/class/ptp/ptp0/pins/SDP{i}").read().split() for i in range(2)]
    except Exception:
        return "n/a"

def index_of(serial):
    for i in range(rd._lib.rtlsdr_get_device_count()):
        if rd.serial_of(i) == serial:
            return i
    raise RuntimeError(f"no dongle with serial {serial!r} on the bus")

name = f"rtl-{args.serial}"
os.makedirs(args.store, exist_ok=True)
utc = time.strftime("%Y-%m-%dT%H%M%SZ", time.gmtime())
rec = {"receiver": name, "mode": args.mode, "branch": (args.direct or 0), "gain_db": (args.gain if args.mode == "tuner" else None),
       "rate": args.rate, "secs": args.secs, "comb_hz": args.comb, "utc": utc, "note": args.note,
       "pins_before": pins(), "tunes": {}}
print(f"  {name} mode={args.mode} gain={rec['gain_db']} rate={args.rate:g} secs={args.secs:g}  comb declared {args.comb:g} Hz")
print(f"  pins READ (not armed): SDP0 {rec['pins_before'][0]}  SDP1 {rec['pins_before'][1]}")
nsamp = int(args.rate * args.secs)
with radio(args.holder, "combprove: comb+PPS proof from the RF", device="comb"), \
     radio(args.holder, "combprove", device=name):
    idx = index_of(args.serial)
    for tune in args.tunes:
        r = rd.Rtl(idx, rate=args.rate, freq=tune, direct=(args.direct if args.mode == "direct" else 0),
                   gain=(args.gain if args.mode == "tuner" else None))
        try:
            x, rep = r.capture(nsamp)
        finally:
            r.close()
        x = np.asarray(x, dtype=np.complex64)
        pk = float(np.abs(x).max()); rms = float(np.sqrt(np.mean(np.abs(x) ** 2)))
        clip = float(np.mean((np.abs(x.real) >= 0.99) | (np.abs(x.imag) >= 0.99)))
        on_mid = RS.comb_grid_db(x, args.rate, args.comb)
        rows, best, dec, _ok_old = CV.verify(x, args.rate, args.comb)
        # VERDICT RULE (corrected 2026-10-04, measured on NANO1 at five tunes): every rival whose spacing
        # DIVIDES the declared one, and every integer MULTIPLE of it, puts all the comb's lines into ONE
        # phase bin of its fold and therefore TIES the declared grid by construction (8/16/32/64 kHz
        # within 2 dB at every tune). A real comb is proven by the NON-divisor rivals (12.5/25/50/100 kHz)
        # scoring far below (measured 11-13 dB), while a lone carrier scores EVERY rival alike (the 1 Hz
        # off-arm: 32k +8.3 vs 50k/100k +11.7, flat). combverify.verify's own rule, "declared beats ALL
        # rivals by 6 dB", can never pass on a real comb and is not used here.
        # 2027-01-01: combverify's own rule is corrected to the same idea (unrelated rivals beaten by 6 dB, no
        # divisor more than 1.5 dB over declared). This tool keeps the rule below, which is the one its records
        # were made with; the two differ only in how the related grids are bounded.
        def _related(c):
            a, b = sorted((c, args.comb)); return abs(b / a - round(b / a)) < 1e-9
        nd = [sc for c, sc in rows if np.isfinite(sc) and not _related(c)]
        dv = [sc for c, sc in rows if np.isfinite(sc) and _related(c)]
        ok = bool(nd) and (dec - max(nd) >= 6.0) and (max(dv) - min(dv) <= 4.0)
        try:
            parity = RS.pps_parity_db(x, args.rate)
            square = bool(RS.duty_is_square(x, args.rate))
        except Exception as e:
            parity, square = None, f"{e}"
        raw = os.path.join(args.store, f"{name}-{args.mode}-{tune/1e6:g}MHz-{utc}.int8")
        iq = np.empty(x.size * 2, dtype=np.int8); iq[0::2] = np.round(x.real * 127.5); iq[1::2] = np.round(x.imag * 127.5); iq.tofile(raw)
        t = rec["tunes"][f"{tune/1e6:g}"] = {
            "adc_peak": pk, "adc_rms": rms, "clip_frac": clip,
            "comb_on_mid_db": on_mid,
            "rival_grids_db": {f"{c/1e3:g}k": (None if not np.isfinite(s) else s) for c, s in rows},
            "rival_winner_hz": best[0], "declared_db": dec, "comb_ok_by_rivals": bool(ok),
            "pps_parity_db": parity, "pps_duty_square": square,
            "raw_int8": raw, "report": {k: (v if isinstance(v, (int, float, str, bool)) else str(v)) for k, v in (rep or {}).items()} if isinstance(rep, dict) else str(rep)}
        others = sorted(((s, c) for c, s in rows if c != args.comb and np.isfinite(s)), reverse=True)[:3]
        print(f"\n  tune {tune/1e6:8.3f} MHz   ADC peak {pk:.4f} rms {rms:.4f} clip {clip*100:.3f}%")
        print(f"     comb on/mid (median fold, notched)  {on_mid:+6.2f} dB")
        print(f"     rival grids: declared {args.comb/1e3:g}k {dec:+6.2f} dB ; next " +
              ", ".join(f"{c/1e3:g}k {s:+.2f}" for s, c in others) + f"   -> {'COMB AT DECLARED SPACING' if ok else 'NOT PROVEN'}")
        print(f"     PPS parity (odd-even, 1 Hz family) {parity if parity is None else f'{parity:+6.2f} dB'}   square={square}")
rec["pins_after"] = pins()
path = os.path.join(args.store, f"{name}-{args.mode}-{utc}.json")
with open(path, "w") as fh:
    json.dump(rec, fh, indent=1)
print(f"\n  pins after: SDP0 {rec['pins_after'][0]}  SDP1 {rec['pins_after'][1]}  (unchanged = nothing re-armed)")
print(f"  persisted {path}")
