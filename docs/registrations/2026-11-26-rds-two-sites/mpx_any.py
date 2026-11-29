#!/usr/bin/env python3
"""mpx_any.py <capture.u8> <station MHz> <out.s16>: FM multiplex at 240 kS/s (S16LE) for redsea, from either a wide 2.4 MS/s
window (rdsct.station_mpx: mix and decimate by 10) or a single-station 240 kS/s capture (discriminator only). Sidecar
<out>.json carries the sample-time line and the factor from MPX samples to capture samples."""
import sys, json, numpy as np
import rdsct as R
w, mhz, out = sys.argv[1], float(sys.argv[2]), sys.argv[3]; side = json.load(open(w[:-3] + ".json")); fs = float(side["rate_hz"]); fc = float(side["freq_hz"])
raw = np.fromfile(w, np.uint8); iq = ((raw[0::2].astype(np.float32) - 127.5) + 1j * (raw[1::2].astype(np.float32) - 127.5)) / 127.5; del raw
if fs > 1e6: mpx = R.station_mpx(iq, fs, mhz * 1e6 - fc); k = 10; fm = fs / 10
else:
    assert abs(fc - mhz * 1e6) < 1 and abs(fs - 240000) < 1, (fc, fs); d = np.angle(iq[1:] * np.conj(iq[:-1])); mpx = (np.r_[d[:1], d] * fs / (2 * np.pi)).astype(np.float32); k = 1; fm = fs
(np.clip(mpx / 150e3, -1, 1) * 32000).astype("<i2").tofile(out); phi, fp, amp = R.pilot_phase(mpx, fm)
json.dump(dict(source=w, station_mhz=mhz, fs_mpx=fm, k=k, n=int(mpx.size), pilot_hz=float(fp), pilot_amp_hz=float(amp), clip=side.get("adc_clip_fraction"), line=R.sample_time_line(side), host_time=side.get("timesync")), open(out + ".json", "w"))
