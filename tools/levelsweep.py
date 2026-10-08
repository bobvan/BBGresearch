#!/usr/bin/env python3
"""BBG1 direct-sampling (Q) level sweep: generator 5 MHz sine stepped 3 dB, via pad B (29.84 dB), tune 5.25 MHz so the tone
sits at -250 kHz (off the DC spike).  Per step: tone power in dBFS (FFT peak, Hann, coherent-gain corrected), total rms,
peak, fraction of I/Q samples at the int8 rails."""
import sys, os, time, json, math
sys.path.insert(0, os.path.expanduser("~/bbg/dev/tools"))
import numpy as np
from radiolock import radio
from jds8000 import JDS8000
from rtldirect import Rtl, serial_of, _lib
RATE, TUNE, PAD = 2.048e6, 5.25e6, 29.84
found = {serial_of(i): i for i in range(_lib.rtlsdr_get_device_count())}
mvpp = [50 * 10 ** (k * 3 / 20) for k in range(0, 21)]
mvpp = [round(m) for m in mvpp if m <= 5000.5] + ([5000] if mvpp[-1] < 5000 else [])
mvpp = sorted(set(min(m, 5000) for m in mvpp))
def dbm_at_dut(m): vpk = m / 1000 / 4; return 10 * math.log10(vpk ** 2 / 2 / 50 * 1000) - PAD
out = []; fn = os.path.expanduser("~/combprove/levelsweep-BBG1-q-5MHz-%s.json" % time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()))
with radio("caleb", "BBG1 Q level sweep 5 MHz", device="rtl-BBG1"), JDS8000(who="caleb", what="BBG1 level sweep: CH1 amplitude steps", allow_writes=True) as g:
    g.write(11, 0); g.write(13, "005000000000,1")
    print("  generator", g.read(11), g.read(13), "| tune %.2f MHz, direct=2, pad B %.2f dB" % (TUNE / 1e6, PAD), flush=True)
    print("  %6s %9s %10s %8s %7s %9s %7s" % ("mVpp", "dBm@DUT", "tone dBFS", "rms LSB", "peak", "rail frac", "dTone"), flush=True)
    prev = None
    for m in mvpp:
        g.write(15, int(m)); rb = int(g.read(15))
        time.sleep(0.3)
        RX = Rtl(index=found["BBG1"], rate=RATE, freq=TUNE, direct=2, gain=None)
        try: x = RX.capture(int(RATE * 0.5))[0]
        finally: RX.close()
        x = x[int(RATE * 0.05):]
        n = 1 << 18; seg = x[:n] * np.hanning(n)
        sp = np.abs(np.fft.fft(seg)) / (n * 0.5)
        tone = 20 * np.log10(sp.max() + 1e-12)
        i8 = np.round(np.concatenate([x.real, x.imag]) * 127.5)
        rail = float(np.mean(np.abs(i8) >= 127))
        rms = float(np.sqrt(np.mean(np.abs(x) ** 2))) * 127.5; pk = float(np.max(np.abs(x)))
        d = "" if prev is None else "%+6.2f" % (tone - prev); prev = tone
        row = {"mvpp_set": m, "mvpp_readback": rb, "dbm_at_dut": dbm_at_dut(m), "tone_dbfs": tone, "rms_lsb": rms, "peak": pk, "rail_frac": rail}
        out.append(row)
        print("  %6d %9.2f %10.2f %8.2f %7.4f %9.2e %7s" % (m, dbm_at_dut(m), tone, rms, pk, rail, d), flush=True)
    g.write(15, 500); print("  generator restored to", g.read(15), "mVpp", flush=True)
json.dump({"conditions": {"dut": "rtl-BBG1 direct=2", "host": "TimeHat", "tune_hz": TUNE, "rate": RATE, "tone_hz": 5e6, "pad": "B 29.84 dB", "source": "JDS8000 CH1 sine, open-circuit Vpp"}, "rows": out}, open(fn, "w"), indent=1)
print("  saved", fn)
