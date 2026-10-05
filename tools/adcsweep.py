#!/usr/bin/env python3
"""Where does NESDR1's direct-sampling path die -- and is "dead constant" what UNWIRED looks like?

STAGE A of the NooElec test. Needs NO comb and NO antenna, because the observation to explain is a
DEAD CONSTANT (rms = peak = envelope median = +-0.5 LSB on every sample), and a working
direct-sampling front end produces NOISE regardless of what is on the connector. A quiet band is
still many distinct ADC codes; a stuck converter is one.

⚠ THE CONTROL THAT MAKES THIS DECISIVE, and it is free:
BBG0's I branch (direct=1) is KNOWN UNWIRED -- measured at +1.29 dB against a between-bins control
of +3.00, i.e. below its own empty-spectrum control (docs/design/lo-free-hf-timestamping.md). So
BBG0 direct=1 tells us what UNWIRED looks like in code counts:
  * if an unwired pin gives NOISE (many codes), then a dead constant is NOT unwired, and NESDR1's
    behaviour above ~1 MHz is a FAULT.
  * if an unwired pin ALSO gives a dead constant, the signature cannot distinguish the two, and
    this whole test is inconclusive -- which it will say rather than imply.
Without that control, "dead constant" is an interpretation. With it, it is a comparison.

PRE-REGISTERED (vendor claim, doclib nesdr-smart-sdr): the SMArt v5 does "HF reception below 25MHz
... with direct sampling", range "down to 100kHz", and "HF SNR improved by up to 15dB" vs an
RTL-SDR v3. So NESDR1 direct=1 should be LIVE across 0.5-14 MHz. Dying above ~1 MHz contradicts the
vendor, which is what makes it a fault rather than a limit.

⚠ METHOD LIMIT, MEASURED 2026-10-05 (Caleb, BBG1 on TimeHat): ON A 50 OHM LOAD THIS TEST CANNOT SEPARATE WIRED FROM
UNWIRED.  Direct sampling has no gain stage, so a terminated input's thermal noise is far below 1 LSB of the 8-bit
converter: BBG1 read 1 code / 0.71 LSB / peak 0.0055 at every tune 1-14 MHz on BOTH branches -- bit-identical to BBG0's
known-UNWIRED branch.  The 2026-09-27 sweeps that worked had a WHIP on (an antenna always supplies signal).  So a
liveness verdict needs a STIMULUS: an antenna, or the generator through a known pad.  A 'STUCK' on a load is a null, not
a negative; the summary line's 'NONE' must not be recorded as the branch.
"""
import sys, argparse

# ---- CLI FIRST: --help must not touch hardware. ----
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--serial", nargs="+", default=["BBG0", "NESDR1"],
                help="dongle serials to sweep (EEPROM serial, not index). Include a KNOWN-wired dongle as the "
                     "positive control and a known-unwired branch as the negative control where you can")
ap.add_argument("--branches", nargs="+", type=int, choices=[1, 2], default=[1, 2])
ap.add_argument("--tunes", type=float, nargs="*", help="Hz; default 0.5-14 MHz, nine points")
ap.add_argument("--holder", default="caleb-adcsweep")
ap.add_argument("--control", default="BBG0:1",
                help="serial:branch of a KNOWN-UNWIRED pin, for the 'what does unwired look like' comparison; "
                     "'none' to skip")
args = ap.parse_args()
# Same gate as combprove (2026-10-05): tunes are Hz; anything below 100 kHz is MHz given by mistake.  Caleb walked into
# this here an hour after fixing it in combprove for the lead -- the hazard is the CONVENTION, so every tool needs the gate.
if args.tunes and any(t < 1e5 for t in args.tunes):
    sys.exit(f"adcsweep: refusing tunes {[t for t in args.tunes if t < 1e5]} -- below 100 kHz, almost certainly MHz given to a Hz argument (use e.g. 5e6)")

import time, statistics as st
sys.path.insert(0, "/home/bob/tools")   # tools FIRST and ONLY: /home/bob holds stale fossils of these modules
import numpy as np
import require_signals as RS
from radiolock import radio as _radio
from rtldirect import Rtl, serial_of, _lib

RATE = 2.048e6
TUNES = args.tunes if args.tunes else [0.5e6, 1.0e6, 2.0e6, 3.0e6, 5.0e6, 7.0e6, 10.0e6, 12.0e6, 14.0e6]
found = {serial_of(i): i for i in range(_lib.rtlsdr_get_device_count())}

def op(x):
    i = np.round(np.real(x) * 127.5).astype(np.int16)
    q = np.round(np.imag(x) * 127.5).astype(np.int16)
    codes = int(min(np.unique(i).size, np.unique(q).size))
    rms = float(np.sqrt(np.mean(np.abs(x) ** 2)))
    return codes, rms * 127.5, float(np.max(np.abs(x)))

def cap(serial, direct, tune):
    RX = Rtl(index=found[serial], rate=RATE, freq=tune, direct=direct, gain=None)
    try: return RX.capture(int(RATE * 1.0))[0]
    finally: RX.close()

LEGS = [(s, b, f"{s} direct={b}") for s in args.serial for b in args.branches]

print("== direct-sampling ADC liveness sweep, 2.048 MS/s, 1 s per point ==")
print("   codes = distinct ADC codes (min of I,Q). 1-2 = stuck converter. Many = a live front end.")
print("   No comb and no antenna are required; pins are read, not re-armed (re-arming moves the epoch).")
import contextlib
with contextlib.ExitStack() as stack:
    for s in args.serial:
        stack.enter_context(_radio(args.holder, "ADC liveness sweep", device=f"rtl-{s}"))
    try:
        pins = open("/sys/class/ptp/ptp0/pins/SDP0").read().split() + open("/sys/class/ptp/ptp0/pins/SDP1").read().split()
    except Exception:
        pins = "n/a"
    print(f"   pins (READ-ONLY, not established -- this test needs no comb): {pins}")
    res = {}
    for serial, direct, label in LEGS:
        if serial not in found:
            print(f"\n   {label}: {serial} NOT ATTACHED"); continue
        print(f"\n   {serial} direct={direct}  ({label})")
        print(f"      {'tune MHz':>9}  {'codes':>5}  {'rms LSB':>8}  {'peak':>7}  verdict")
        for t in TUNES:
            c, rl, pk = op(cap(serial, direct, t))
            v = "LIVE" if c >= 8 else ("** STUCK" if c <= 2 else "marginal")
            res[(serial, direct, t)] = (c, rl, pk)
            print(f"      {t/1e6:9.1f}  {c:5d}  {rl:8.2f}  {pk:7.4f}  {v}")

print("\n   == what does UNWIRED look like?  (the control) ==")
if args.control != "none":
    cs, cb = args.control.split(":"); cb = int(cb)
    bc = [res[(cs, cb, t)][0] for t in TUNES if (cs, cb, t) in res]
    if bc:
        print(f"   {cs} direct={cb} (declared UNWIRED control)  codes {min(bc)}..{max(bc)}")
        print("   -> " + ("an UNWIRED pin still returns NOISE: a dead constant elsewhere is a FAULT, not unwired."
                          if min(bc) >= 8 else
                          "an unwired pin reads a near-constant (MEASURED 2026-09-27: 1 code, 0.71 LSB at every tune).\n"
                          "      A dead constant on another dongle therefore means UNWIRED *or* faulty; only the\n"
                          "      FREQUENCY DEPENDENCE separates them (uniformly stuck = unwired; live-then-cut = fault)."))
    else:
        print(f"   control {args.control} not swept (not attached or not in --serial/--branches)")
for s in args.serial:
    # A branch is WIRED if it is live at ANY tune: with a stimulus (a tone, or an antenna) a live branch lights up only where
    # the DDC passband covers signal, so 'live at EVERY tune' (the old rule) failed a correctly wired branch under a single
    # tone (BBG1, 2026-10-05).  A branch stuck at every tune is UNWIRED *only if a stimulus was present* -- on a 50 ohm load a
    # wired branch is stuck too (see the method limit in the docstring).
    swept = [b for b in args.branches if any((s, b, t) in res for t in TUNES)]
    wired = [b for b in swept if any(res.get((s, b, t), (0,))[0] >= 8 for t in TUNES)]
    quiet = [b for b in swept if b not in wired]
    print(f"   {s}: WIRED (live at some tune) -> {wired if wired else 'none'};  stuck everywhere -> {quiet if quiet else 'none'}"
          + ("  [stuck-everywhere means UNWIRED only if a stimulus was on the input]" if quiet else ""))
