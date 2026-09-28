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
"""
import sys, time, statistics as st
sys.path.insert(0, "/home/bob/tools"); sys.path.insert(0, "/home/bob")
import numpy as np
import require_signals as RS
from radiolock import radio as _radio
from rtldirect import Rtl, serial_of, _lib

RATE = 2.048e6
TUNES = [0.5e6, 1.0e6, 2.0e6, 3.0e6, 5.0e6, 7.0e6, 10.0e6, 12.0e6, 14.0e6]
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

LEGS = [("BBG0",   2, "Blog V3 Q  -- POSITIVE control, known wired"),
        ("BBG0",   1, "Blog V3 I  -- NEGATIVE control, known UNWIRED"),
        ("NESDR1", 1, "SMArt v5 I -- the branch the vendor says does HF"),
        ("NESDR1", 2, "SMArt v5 Q -- the other one")]

print("== direct-sampling ADC liveness sweep, 2.048 MS/s, 1 s per point ==")
print("   codes = distinct ADC codes (min of I,Q). 1-2 = stuck converter. Many = a live front end.")
print("   RULE 2: pins established and recorded below; no comb or antenna is required for this test.")
with _radio("bbgresearch-caleb-b6", "ADC liveness sweep, both dongles, both branches", device="comb"), \
     _radio("bbgresearch-caleb-b6", "ADC sweep", resource="rtl=BBG0"), \
     _radio("bbgresearch-caleb-b6", "ADC sweep", resource="rtl=NESDR1"):
    est = RS.establish("/dev/ptp0", 32000.0, 1.0, sdpout="/home/bob/tools/sdpout.py")
    print(f"   pins: {est['pins_readback']}")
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
bc = [res[("BBG0", 1, t)][0] for t in TUNES if ("BBG0", 1, t) in res]
nc = [res[("NESDR1", 1, t)][0] for t in TUNES if ("NESDR1", 1, t) in res]
gc = [res[("BBG0", 2, t)][0] for t in TUNES if ("BBG0", 2, t) in res]
if bc and nc and gc:
    print(f"   BBG0 Q  (wired)    codes {min(gc)}..{max(gc)}")
    print(f"   BBG0 I  (UNWIRED)  codes {min(bc)}..{max(bc)}")
    print(f"   NESDR1 I           codes {min(nc)}..{max(nc)}")
    if min(bc) >= 8:
        print("   -> an UNWIRED pin still returns NOISE, so a dead constant is NOT 'unwired'.")
        print("      Any NESDR1 tune showing 1-2 codes is a FAULT, per the vendor's own HF claim.")
    else:
        print("   -> an unwired pin ALSO reads near-constant, so the signature CANNOT separate")
        print("      'unwired' from 'faulty'. INCONCLUSIVE -- do not call NESDR1 faulty on this.")
