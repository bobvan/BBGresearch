#!/usr/bin/env python3
"""The Figure 2 statistic on an x310track 4 kS/s carrier file, as registered in GENERATOR-FLOOR-TEST.md with Amendment A.
Per 1 s segment: average to 1 ms (4 samples), phase, first differences, a straight line removed (a frequency drift ramps the step), sigma = 1.4826 x MAD / sqrt(2), as
time at the carrier.  Reported: the MEDIAN of the per-second sigmas with their 10th-90th percentiles; the carrier-to-noise
density from the same file (carrier = total power minus noise; noise density = median of the 1 Hz spectrum 500-1800 Hz from
the carrier); the white-noise prediction 1 / sqrt(2 x C/N0 x 1 ms); and the excess sqrt(measured^2 - predicted^2).
CAUTION: the noise density is read 500-1800 Hz from the carrier, so it INCLUDES any phase noise there (the source's or the
receiver's).  The prediction therefore cannot separate additive from multiplicative noise; only a second track at a higher
level can (additive noise falls as the carrier rises, phase noise does not).  The clearance test is the MEASURED sigma.
usage: floor_stat.py STEM NAME   |   floor_stat.py --selftest"""
import sys, json
import numpy as np
FS = 4000.0


def stat(z, f_carrier):
    z = z[int(FS):]; n = len(z) // int(FS) * int(FS); seg = z[:n].reshape(-1, int(FS)); sig = []
    for s in seg:
        v = s.reshape(-1, 4).mean(axis=1); d = np.angle(v[1:] * np.conj(v[:-1])); i = np.arange(len(d)); d = d - np.polyval(np.polyfit(i, d, 1), i)   # a straight line removed: a drifting source ramps the step within the second
        sig.append(1.4826 * np.median(np.abs(d)) / np.sqrt(2))
    sig = np.array(sig) / (2 * np.pi * f_carrier) * 1e12
    P = np.mean(np.abs(np.fft.fft(seg * np.hanning(int(FS)), axis=1)) ** 2, axis=0) / (np.hanning(int(FS)) ** 2).sum() / FS   # power per Hz
    f = np.fft.fftfreq(int(FS), 1 / FS); k = np.argmax(P); off = np.abs(f - f[k]); N0 = np.median(P[(off >= 500) & (off <= 1800)])
    C = np.mean(np.abs(seg) ** 2) - N0 * FS; cn0 = 10 * np.log10(C / N0)
    pred = 1 / np.sqrt(2 * (C / N0) * 1e-3) / (2 * np.pi * f_carrier) * 1e12; med = float(np.median(sig))
    return dict(seconds=int(len(sig)), sigma_1ms_ps=round(med, 3), p10_ps=round(float(np.percentile(sig, 10)), 3), p90_ps=round(float(np.percentile(sig, 90)), 3),
                cn0_dbhz=round(float(cn0), 2), predicted_ps=round(float(pred), 3), excess_ps=round(float(np.sqrt(max(med ** 2 - pred ** 2, 0.0))), 3))


def selftest():
    rng = np.random.default_rng(2); T = 120; n = int(FS * T); t = np.arange(n) / FS; fc = 540e6
    for cn0_db, extra_ps in ((72.0, 0.0), (90.0, 0.0), (90.0, 3.0)):
        cn0 = 10 ** (cn0_db / 10); nz = np.sqrt(FS / cn0 / 2)                                   # per-quadrature noise sd for unit carrier
        drift = 2 * np.pi * (5.0 * t + 0.3 * t ** 2)                                           # a carrier 5 Hz off and drifting 0.6 Hz/s
        wn = np.repeat(rng.standard_normal(n // 4), 4) * extra_ps * 1e-12 * 2 * np.pi * fc     # extra white phase noise at the 1 ms scale
        z = (np.exp(1j * (drift + wn)) + nz * (rng.standard_normal(n) + 1j * rng.standard_normal(n))).astype(np.complex64)
        r = stat(z, fc); print("selftest C/N0 %.0f dB-Hz, extra %.1f ps:" % (cn0_db, extra_ps), r)
        if extra_ps == 0: assert abs(r["cn0_dbhz"] - cn0_db) < 1.0, r       # with phase noise added, the measured C/N0 falls: phase noise IS noise at these offsets
        want = np.hypot(r["predicted_ps"], extra_ps)
        assert 0.85 < r["sigma_1ms_ps"] / want < 1.15, (r, want)
    print("selftest: the statistic returns the noise prediction with no excess, survives a 0.6 Hz/s drift, and shows a 3 ps excess   PASS")


if __name__ == "__main__":
    if sys.argv[1] == "--selftest": selftest(); sys.exit(0)
    stem, name = sys.argv[1], sys.argv[2]; side = json.load(open(stem + ".json")); z = np.fromfile(f"{stem}_{name}_4k.c64", np.complex64)
    r = stat(z, side["carriers_hz"][name]); r.update(stem=stem.split("/")[-1], name=name, carrier_hz=side["carriers_hz"][name], gain_verified=side.get("gain_verified"), clean=side["report"]["clean"])
    json.dump(r, open(f"{stem}_{name}_floor.json", "w"), indent=1); print(r)
