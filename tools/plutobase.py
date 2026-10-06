#!/usr/bin/env python3
"""Terminated-input baseline for an AD936x Pluto (Bob's terminator-first method, as birdies.py is for RTL dongles).

Sets EVERY condition it depends on (RULE 2) and records it: manual gain (the Pluto boots in slow_attack AGC), TX LO powered
down, sample rate and RF bandwidth set and READ BACK, xo_correction read back.  Per (tune, gain): floor in dBFS/Hz (full scale
= complex amplitude 1.0 = 2048 counts), ADC rms in LSB, peak, the DC term over the floor, and spurs found by a gate that knows
how many bins it searched.  Persists one JSON per run and diffs against the newest prior record for the same serial.

Usage: plutobase.py [--uri usb:] [--tunes Hz ...] [--gains dB ...] [--rate Hz] [--input "50 ohm load on RX, TX loaded"]
"""
import sys, os, time, json, math, glob, argparse
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--uri", default="usb:")
ap.add_argument("--tunes", type=float, nargs="+", default=[70e6, 100e6, 161e6, 301e6, 521e6, 915e6, 2.4e9])
ap.add_argument("--gains", type=float, nargs="+", default=[0, 30, 50, 71])
ap.add_argument("--rate", type=float, default=3.072e6)
ap.add_argument("--secs", type=float, default=0.5)
ap.add_argument("--input", required=True, help="what is on RX (and TX), recorded verbatim")
ap.add_argument("--lock", default="pluto-03df67c2")
ap.add_argument("--store", default=os.path.expanduser("~/combprove"))
a = ap.parse_args()
if any(t < 1e5 for t in a.tunes): sys.exit("plutobase: tunes are Hz; refusing values below 100 kHz (MHz given?)")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, iio
from radiolock import radio

def attr(ch, name, val=None):
    if val is not None: ch.attrs[name].value = str(val)
    return ch.attrs[name].value

with radio("caleb", "Pluto terminated baseline", device=a.lock):
    ctx = iio.Context(a.uri); phy = ctx.find_device("ad9361-phy"); rxd = ctx.find_device("cf-ad9361-lpc")
    rxlo = phy.find_channel("altvoltage0", True); txlo = phy.find_channel("altvoltage1", True)
    rx = phy.find_channel("voltage0", False)
    attr(txlo, "powerdown", 1)
    attr(rx, "sampling_frequency", int(a.rate)); attr(rx, "rf_bandwidth", int(a.rate))
    attr(rx, "gain_control_mode", "manual")
    cond = {"uri": a.uri, "input": a.input, "serial": ctx.attrs.get("hw_serial", "?"),
            "fw": ctx.attrs.get("fw_version", "?"), "rate_readback": float(attr(rx, "sampling_frequency")),
            "rf_bw_readback": float(attr(rx, "rf_bandwidth")), "gain_mode_readback": attr(rx, "gain_control_mode"),
            "tx_lo_powerdown_readback": attr(txlo, "powerdown"), "xo_correction": phy.attrs["xo_correction"].value,
            "lo_range": attr(rxlo, "frequency_available"), "t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    print("  conditions:", json.dumps(cond), flush=True)
    for c in ("voltage0", "voltage1"): rxd.find_channel(c, False).enabled = True
    N = 1 << 16; fs = cond["rate_readback"]; rows = []
    print("  %10s %5s %14s %8s %7s %9s %6s  spurs (MHz, dB over floor)" % ("tune MHz", "gain", "floor dBFS/Hz", "rms LSB", "peak", "DC dB", "gainRB"), flush=True)
    for t in a.tunes:
        attr(rxlo, "frequency", int(t)); time.sleep(0.15)
        for g in a.gains:
            attr(rx, "hardwaregain", g); time.sleep(0.15); grb = attr(rx, "hardwaregain")
            buf = iio.Buffer(rxd, N, False)
            for _ in range(2): buf.refill()                                  # discard the settling buffer
            blocks = []
            for _ in range(max(1, int(a.secs * fs / N))):
                buf.refill(); d = np.frombuffer(buf.read(), dtype=np.int16).astype(np.float32)
                blocks.append((d[0::2] + 1j * d[1::2]) / 2048.0)
            del buf
            x = np.concatenate(blocks); w = np.hanning(4096); k = len(x) // 4096
            P = np.fft.fftshift(np.mean(np.abs(np.fft.fft(x[:k * 4096].reshape(k, 4096) * w, axis=1)) ** 2, axis=0)) / (w ** 2).sum() / fs
            f = np.fft.fftshift(np.fft.fftfreq(4096, 1 / fs)); band = (np.abs(f) < 0.8 * fs / 2)
            mid = band & (np.abs(f) > 10e3); floor = float(np.median(10 * np.log10(P[mid]))) + 10 * math.log10(1 / math.log(2))
            dc = float(10 * np.log10(P[np.abs(f) < 2e3].max()) - floor)
            gate = 10 * math.log10(math.log(mid.sum()) + 6.0) + 6.0          # extreme-value gate for the bins searched
            pdb = 10 * np.log10(P) - floor; spurs = [(round((t + f[i]) / 1e6, 4), round(float(pdb[i]), 1)) for i in np.flatnonzero(mid & (pdb > gate)) if pdb[i] >= pdb[max(i - 1, 0)] and pdb[i] >= pdb[min(i + 1, len(pdb) - 1)]]
            rms = float(np.sqrt(np.mean(np.abs(x) ** 2)) * 2048); pk = float(np.max(np.abs(x)))
            rows.append({"tune": t, "gain": g, "gain_readback": grb, "floor_dbfs_hz": floor, "rms_lsb": rms, "peak": pk, "dc_db": dc, "spurs": spurs[:8], "gate_db": gate})
            print("  %10.3f %5.0f %14.1f %8.2f %7.4f %+9.1f %6s  %s" % (t / 1e6, g, floor, rms, pk, dc, grb.split()[0], spurs[:5]), flush=True)
    attr(rx, "gain_control_mode", "slow_attack")                            # leave it as found
os.makedirs(a.store, exist_ok=True)
prior = sorted(glob.glob(os.path.join(a.store, "plutobase-*.json")))
fn = os.path.join(a.store, "plutobase-%s.json" % time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()))
json.dump({"conditions": cond, "rows": rows}, open(fn, "w"), indent=1); print("  persisted", fn)
if prior:
    old = {(r["tune"], r["gain"]): r for r in json.load(open(prior[-1]))["rows"]}
    print("  diff vs", os.path.basename(prior[-1]), "(floor dB):", ", ".join("%.0f/%g %+.1f" % (r["tune"] / 1e6, r["gain"], r["floor_dbfs_hz"] - old[(r["tune"], r["gain"])]["floor_dbfs_hz"]) for r in rows if (r["tune"], r["gain"]) in old))
else:
    print("  no prior record -- this IS the baseline")
