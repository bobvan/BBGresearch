#!/usr/bin/env python3
"""Pluto passband shape with a broadband noise input: per (rate, tune, gain) an averaged periodogram, RF bandwidth = rate, manual
gain, TX LO off.  Reports the in-capture shape in fractions of Nyquist, the -3 dB point, tilt, centre level and peak; saves the PSDs.
Usage: plutopassband.py <label> [--rates Hz ...] [--tunes Hz ...] [--gains dB ...]"""
import sys, os, time, json, math, argparse
ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("label")
ap.add_argument("--rates", type=float, nargs="+", default=[3.072e6, 10e6, 20e6])
ap.add_argument("--tunes", type=float, nargs="+", default=[100e6, 161.55e6, 301e6, 521e6, 915e6, 2.4e9])
ap.add_argument("--gains", type=float, nargs="+", default=[30, 45]); a = ap.parse_args()
if any(t < 1e5 for t in a.tunes): sys.exit("tunes are Hz")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, iio
from radiolock import radio
NS = 4096; out = {"label": a.label, "runs": []}
fn = os.path.expanduser("~/combprove/plutopassband-%s-%s.json" % (a.label, time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())))
with radio("caleb", "Pluto passband: " + a.label, device="pluto-03df67c2"):
    ctx = iio.Context("usb:"); phy = ctx.find_device("ad9361-phy"); rxd = ctx.find_device("cf-ad9361-lpc")
    rxlo = phy.find_channel("altvoltage0", True); rx = phy.find_channel("voltage0", False)
    phy.find_channel("altvoltage1", True).attrs["powerdown"].value = "1"; rx.attrs["gain_control_mode"].value = "manual"
    for c in ("voltage0", "voltage1"): rxd.find_channel(c, False).enabled = True
    print("  rate MS/s  tune MHz  gain | 50-70%  70-80%  80-90%  90-100% | -3dB  tilt  centre dBFS/bin  peak", flush=True)
    for rate in a.rates:
        rx.attrs["sampling_frequency"].value = str(int(rate)); rx.attrs["rf_bandwidth"].value = str(int(rate)); time.sleep(0.3)
        fs = float(rx.attrs["sampling_frequency"].value); bw = float(rx.attrs["rf_bandwidth"].value)
        f = np.fft.fftshift(np.fft.fftfreq(NS, 1 / fs)); w = np.hanning(NS)
        for t in a.tunes:
            rxlo.attrs["frequency"].value = str(int(t)); time.sleep(0.2)
            for g in a.gains:
                rx.attrs["hardwaregain"].value = str(g); time.sleep(0.15)
                buf = iio.Buffer(rxd, 1 << 16, False); [buf.refill() for _ in range(2)]; xs = []
                for _ in range(max(8, int(1.0 * fs / 65536))): buf.refill(); d = np.frombuffer(buf.read(), dtype=np.int16).astype(np.float32); xs.append((d[0::2] + 1j * d[1::2]) / 2048)
                del buf; x = np.concatenate(xs); k = len(x) // NS
                P = np.fft.fftshift(np.mean(np.abs(np.fft.fft(x[:k * NS].reshape(k, NS) * w, axis=1)) ** 2, axis=0)) / (w ** 2).sum() / NS; s = 10 * np.log10(P)
                ref = float(np.median(s[(np.abs(f) > 0.02 * fs / 2) & (np.abs(f) < 0.12 * fs / 2)]))
                bands = [float(np.median(s[(np.abs(f) >= lo * fs / 2) & (np.abs(f) < hi * fs / 2)]) - ref) for lo, hi in ((0.5, 0.7), (0.7, 0.8), (0.8, 0.9), (0.9, 0.99))]
                e3 = next((fr for fr in np.arange(0.3, 1.0, 0.01) if np.median(s[np.abs(np.abs(f) - fr * fs / 2) < 0.01 * fs / 2]) - ref < -3), None)
                tilt = float(np.median(s[(f > 0.12 * fs / 2) & (f < 0.6 * fs / 2)]) - np.median(s[(f < -0.12 * fs / 2) & (f > -0.6 * fs / 2)]))
                pk = float(np.max(np.abs(x)))
                out["runs"].append({"rate": fs, "rf_bw": bw, "tune": t, "gain": g, "centre": ref, "bands": bands, "e3": e3, "tilt": tilt, "peak": pk, "psd": [round(float(v), 2) for v in s]})
                print("  %8.3f %9.2f %5.0f | %+6.2f  %+6.2f  %+6.2f  %+6.2f  | %s %+5.2f  %8.2f  %.3f" % (fs / 1e6, t / 1e6, g, *bands, ("%.2f" % e3) if e3 else ">.99", tilt, ref, pk), flush=True)
                json.dump(out, open(fn, "w"))
    rx.attrs["gain_control_mode"].value = "slow_attack"
print("  saved", fn)
