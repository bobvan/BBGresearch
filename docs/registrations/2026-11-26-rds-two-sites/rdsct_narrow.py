#!/usr/bin/env python3
"""rdsct_narrow -- RDS clock time from a SINGLE-STATION capture at 240 kS/s centred on the station (Survey, 2026-11-25).
For FoB1, where NESDR2 must stay at or under 300 kS/s. Everything after the FM demodulator is rdsct.py UNCHANGED
(pilot_phase, rds_bits, groups_from_bits, decode_ct, sample_time_line): only the front end differs, because the wide
decoder mixes and decimates a 2.4 MS/s window by 10 to reach the same 240 kS/s multiplex rate this capture already has.
usage: rdsct_narrow.py <capture.u8> [--json out.json]      (sidecar <capture>.json as written by rdscap.py)
       rdsct_narrow.py --make-test <wide.u8> <station MHz> <out.u8>   (decimate a 2.4 MS/s window to a 240 kS/s test file)"""
import sys, os, json, argparse, numpy as np
from scipy.signal import resample_poly
import rdsct as R
def decode_narrow(iq, fs, line):
    assert abs(fs - 240000.0) < 1.0, f"this front end is for 240 kS/s captures, got {fs}"
    dphi = np.angle(iq[1:] * np.conj(iq[:-1])); mpx = (np.r_[dphi[:1], dphi] * fs / (2 * np.pi)).astype(np.float32)
    phi, fp, pil_amp = R.pilot_phase(mpx, fs); bits, centres, Tb, q = R.rds_bits(mpx, fs, phi, fp); gs = R.groups_from_bits(bits); cts = []
    for k0, blk in gs:
        ct = R.decode_ct(blk)
        if ct is None: continue
        t_end = line["t0"] + (centres[k0 + 103] + Tb / 2) / line["rate"]            # end of block D's last bit, in capture samples
        ct["t_group_end_unix"] = t_end
        if "utc_unix" in ct: ct["error_s"] = t_end - ct["utc_unix"]
        cts.append(ct)
    return dict(pilot_hz=fp, pilot_amp_hz=pil_amp, bit_quality=q, n_bits=int(bits.size), n_groups=len(gs),
                pi_codes=[f"{p:04X}" for p in sorted({b[0] for _, b in gs})], ct=cts)
def load(path):
    raw = np.fromfile(path, np.uint8); return ((raw[0::2].astype(np.float32) - 127.5) + 1j * (raw[1::2].astype(np.float32) - 127.5)) / 127.5
if __name__ == "__main__":
    if sys.argv[1] == "--make-test":
        wide, mhz, out = sys.argv[2], float(sys.argv[3]), sys.argv[4]; side = json.load(open(os.path.splitext(wide)[0] + ".json"))
        fs = float(side["rate_hz"]); fc = float(side["freq_hz"]); iq = load(wide); f_off = mhz * 1e6 - fc; parts = []
        for a in range(0, iq.size, 4_800_000):                                      # chunked, like station_mpx; chunk is a multiple of 10
            lo = max(0, a - 4000); hi = min(iq.size, a + 4_800_000 + 4000); z = iq[lo:hi] * np.exp(-2j * np.pi * f_off / fs * np.arange(lo, hi))
            d = resample_poly(z, 1, 10); s = (a - lo) // 10; parts.append(d[s:s + (min(iq.size, a + 4_800_000) - a) // 10])
        z = np.concatenate(parts); z = z / (np.abs(z).max() + 1e-9) * 0.9
        u = np.empty(z.size * 2, np.uint8); u[0::2] = np.clip(np.round(z.real * 127.5 + 127.5), 0, 255); u[1::2] = np.clip(np.round(z.imag * 127.5 + 127.5), 0, 255); u.tofile(out)
        s2 = dict(side); s2["rate_hz"] = fs / 10; s2["freq_hz"] = mhz * 1e6; s2["cb_counts"] = [c / 10 for c in side["cb_counts"]]; s2["samples"] = int(z.size); s2["note"] = "TEST FILE decimated from " + os.path.basename(wide)
        json.dump(s2, open(os.path.splitext(out)[0] + ".json", "w")); print("wrote", out, z.size, "samples at", fs / 10); sys.exit(0)
    ap = argparse.ArgumentParser(); ap.add_argument("capture"); ap.add_argument("--json"); a = ap.parse_args()
    side = json.load(open(os.path.splitext(a.capture)[0] + ".json")); fs = float(side["rate_hz"]); line = R.sample_time_line(side)
    r = decode_narrow(load(a.capture), fs, line)
    print(f"{side['freq_hz']/1e6:6.1f} MHz  groups {r['n_groups']:>4}  PI {','.join(r['pi_codes'])[:20]:20s}  pilot amp {r['pilot_amp_hz']:.0f}  CT {len(r['ct'])}  " + "  ".join(f"{c['hour']:02d}:{c['minute']:02d} {c.get('error_s', float('nan'))*1e3:+.1f}ms" for c in r["ct"]))
    if a.json: json.dump(dict(capture=os.path.basename(a.capture), fc_hz=side["freq_hz"], line=line, host_time=side.get("timesync"), station=r), open(a.json, "w"), indent=1)
