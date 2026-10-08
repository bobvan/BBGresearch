#!/usr/bin/env python3
"""⚠ KNOWN: the printed floor subtracts the Hann ENBW twice -- add 1.76 dB (2026-10-05).
(A) BBG1 direct-sampling (Q) noise floor in dBm/Hz, referenced to a known tone in the SAME capture, at two tone levels
(floor that rises with the tone = generator noise, not the receiver).  (B) BBG1 tuner-mode gain table: 50 MHz tone at fixed
level, every set_tuner_gain step, measured tone dBFS vs nominal; plus AGC on vs off."""
import sys, os, time, json, math, ctypes
sys.path.insert(0, os.path.expanduser("~/bbg/dev/tools"))
import numpy as np
from radiolock import radio
from jds8000 import JDS8000
from rtldirect import Rtl, serial_of, _lib
RATE, PAD = 2.048e6, 29.84
found = {serial_of(i): i for i in range(_lib.rtlsdr_get_device_count())}
def dbm_at_dut(m): return 10 * math.log10((m / 1000 / 4) ** 2 / 2 / 50 * 1000) - PAD
def cap(tune, direct, gain=None, agc=0, secs=0.6):
    RX = Rtl(index=found["BBG1"], rate=RATE, freq=tune, direct=direct, gain=gain, agc=agc)
    try: x = RX.capture(int(RATE * secs))[0]; g = RX.gain
    finally: RX.close()
    return x[int(RATE * 0.08):], g
def analyse(x, f_off):
    n = 1 << 18; w = np.hanning(n); X = np.fft.fftshift(np.fft.fft(x[:n] * w)); P = np.abs(X) ** 2
    f = np.fft.fftshift(np.fft.fftfreq(n, 1 / RATE)); win = np.abs(f - f_off) < 20e3                                                    # crystal error moves the tone by 10s-1000s of Hz
    k = int(np.flatnonzero(win)[np.argmax(P[win])]); ptone = P[k - 3:k + 4].sum()      # tone power incl. window spread
    mask = (np.abs(f - f[k]) > 30e3) & (np.abs(f) > 10e3) & (np.abs(f) < 0.8 * RATE / 2)
    pnoise_bin = np.median(P[mask]) * 1.443                                          # median -> mean of chi2(2): x 1/ln2
    enbw_hz = RATE * (w ** 2).sum() / w.sum() ** 2
    tone_dbfs = 10 * math.log10(ptone / (w.sum() ** 2))                               # vs complex FS 1.0
    return tone_dbfs, 10 * math.log10(ptone / pnoise_bin), enbw_hz, float(np.max(np.abs(x))), float(f[k] - f_off)
out = {"A": [], "B": []}
with radio("caleb", "BBG1 floor + tuner gain table", device="rtl-BBG1"), JDS8000(who="caleb", what="BBG1 floor/gain: CH1 settings", allow_writes=True) as g:
    print("== A. direct sampling (Q) noise floor, tone 5 MHz, tune 5.25 MHz ==", flush=True)
    g.write(11, 0); g.write(13, "005000000000,1")
    for m in (500, 50):
        g.write(15, m); assert int(g.read(15)) == m; time.sleep(0.3)
        x, _ = cap(5.25e6, 2); tdb, snr_bin, enbw, pk, foff = analyse(x, -0.25e6)
        p_in = dbm_at_dut(m); n0 = p_in - snr_bin + 10 * math.log10(RATE * 1.0 / (1 << 18)) - 10 * math.log10(enbw / (RATE / (1 << 18)) * (RATE / (1 << 18)))
        n0 = p_in - snr_bin - 10 * math.log10(enbw / 1.5 * 1.5) if False else p_in - (snr_bin - 10 * math.log10(1.0)) - 10 * math.log10(RATE / (1 << 18) * 1.5)
        print("  tone %.2f dBm (%d mVpp): tone %.2f dBFS (found %+.0f Hz off nominal), peak %.3f, tone/bin-noise %.1f dB  ->  floor %.1f dBm/Hz" % (p_in, m, tdb, foff, pk, snr_bin, n0), flush=True)
        out["A"].append({"mvpp": m, "dbm": p_in, "tone_dbfs": tdb, "snr_bin_db": snr_bin, "floor_dbm_hz": n0, "peak": pk})
    print("\n== B. tuner mode gain table, tone 50 MHz, tune 50.25 MHz ==", flush=True)
    g.write(13, "050000000000,1"); m = 20; g.write(15, m); assert int(g.read(15)) == m; time.sleep(0.3)
    p_in = dbm_at_dut(m); print("  tone level %.2f dBm at BBG1 (%d mVpp)" % (p_in, m), flush=True)
    RX = Rtl(index=found["BBG1"], rate=RATE, freq=50.25e6, direct=0, gain=0.0)
    nb = _lib.rtlsdr_get_tuner_gains(RX.dev, None); arr = (ctypes.c_int * nb)(); _lib.rtlsdr_get_tuner_gains(RX.dev, arr); RX.close()
    gains = [v / 10 for v in arr]; print("  nominal gain table (%d steps): %s" % (nb, gains), flush=True)
    print("  %7s %7s %10s %9s %7s %8s" % ("nominal", "readback", "tone dBFS", "measured", "peak", "dev"), flush=True)
    ref = None
    for gn in gains:
        x, grb = cap(50.25e6, 0, gain=gn); tdb, snr_bin, enbw, pk, foff = analyse(x, -0.25e6)
        if ref is None: ref = (gn, tdb)
        meas = tdb - ref[1]; dev = meas - (gn - ref[0])
        print("  %7.1f %7.1f %10.2f %9.2f %7.3f %+8.2f   (tone %+.0f Hz)" % (gn, grb, tdb, meas, pk, dev, foff), flush=True)
        out["B"].append({"gain_nom": gn, "gain_readback": grb, "tone_dbfs": tdb, "rel_db": meas, "dev_db": dev, "peak": pk, "snr_bin_db": snr_bin})
    for agc in (0, 1):
        x, grb = cap(50.25e6, 0, gain=None, agc=agc); tdb, snr_bin, enbw, pk, foff = analyse(x, -0.25e6)
        print("  gain=None agc=%d: tone %.2f dBFS, peak %.3f" % (agc, tdb, pk), flush=True); out["B"].append({"gain_nom": None, "agc": agc, "tone_dbfs": tdb, "peak": pk})
    g.write(13, "005000000000,1"); g.write(15, 500); print("  generator restored: 5 MHz", g.read(15), "mVpp", flush=True)
fn = os.path.expanduser("~/combprove/bbg1-floor-gain-%s.json" % time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()))
json.dump(out, open(fn, "w"), indent=1); print("  saved", fn)
