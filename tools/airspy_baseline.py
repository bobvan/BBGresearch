#!/usr/bin/env python3
"""Baseline of an Airspy R2 with its input on a 50 ohm load: converter level, floor and spurs at a set of tunes.
Caleb, 2026-12-02.  The receiver alone: no antenna, no comb.  Captures go to /dev/shm and are deleted unless --keep.

  airspy_baseline.py --serial 0x637862DC2E596AD7 --device airspy-2E596AD7 [--rate 10e6] [--tunes 30e6,91e6,...]
  airspy_baseline.py --selftest          (no hardware)
What it records per tune: the gains SET (the tool cannot read them back), samples asked for and received, converter rms
and peak in counts and as a fraction of full scale, the fraction of samples at the rails, DC, the median floor in dBFS
per Hz, and every spur over a threshold that knows its bins (tinysa_look.line_threshold).
NOT tested here: sample loss (a terminated input cannot show a gap), gain accuracy, anything absolute in dBm."""
import argparse, json, math, os, subprocess, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

FS_COUNTS = 2048.0          # a 12-bit converter; airspy_rx INT16_IQ is checked against this, not assumed (see adc_max below)

def spectrum(x, rate, nfft=1 << 16):
    """Welch power spectrum of complex x, dBFS per bin (full scale = FS_COUNTS), frequencies in Hz from the tune."""
    w = np.hanning(nfft); acc = np.zeros(nfft); n = 0
    for i in range(0, len(x) - nfft + 1, nfft):
        acc += np.abs(np.fft.fftshift(np.fft.fft(x[i:i + nfft] * w))) ** 2; n += 1
    p = acc / max(n, 1) / (np.sum(w) ** 2) / FS_COUNTS ** 2
    return np.fft.fftshift(np.fft.fftfreq(nfft, 1 / rate)), 10 * np.log10(p + 1e-30), n

def analyse(raw, rate):
    """raw: int16 array, I and Q interleaved."""
    from tinysa_look import line_threshold
    i, q = raw[0::2].astype(np.float32), raw[1::2].astype(np.float32); x = i + 1j * q
    r = dict(n_samples=int(len(x)), adc_max=float(max(np.abs(i).max(), np.abs(q).max())), rms_counts=float(np.sqrt(np.mean(np.abs(x) ** 2) / 2)),
             dc_i=float(i.mean()), dc_q=float(q.mean()))
    r["peak_frac"] = r["adc_max"] / FS_COUNTS; r["clip_frac"] = float(np.mean((np.abs(i) >= FS_COUNTS - 1) | (np.abs(q) >= FS_COUNTS - 1)))
    f, p, nseg = spectrum(x - x.mean(), rate); keep = np.abs(f) < 0.45 * rate; f, p = f[keep], p[keep]
    thr, how = line_threshold(p); rbw = rate / (1 << 16) * 1.5
    pk = [k for k in range(1, len(p) - 1) if p[k] > thr and p[k] >= p[k - 1] and p[k] >= p[k + 1]]
    pk = sorted(pk, key=lambda k: -p[k])[:12]
    r.update(floor_dbfs_bin=float(np.median(p)), floor_dbfs_hz=float(np.median(p) - 10 * math.log10(rbw)), rbw_hz=rbw, n_segments=nseg,
             threshold_rule=how, spurs=[(float(f[k]), float(p[k])) for k in pk], n_spurs_over=int(sum(p > thr)))
    return r

def selftest():
    rng = np.random.default_rng(1); n = 1 << 20; rate = 10e6; t = np.arange(n) / rate
    x = 20 * (rng.normal(size=n) + 1j * rng.normal(size=n)) + 200 * np.exp(2j * np.pi * 1.234e6 * t)
    raw = np.empty(2 * n, np.int16); raw[0::2] = np.round(x.real); raw[1::2] = np.round(x.imag)
    r = analyse(raw, rate); assert r["spurs"] and abs(r["spurs"][0][0] - 1.234e6) < 400, "a planted tone was not found"
    assert abs(r["spurs"][0][1] - 20 * math.log10(200 / FS_COUNTS)) < 1.5, "a planted tone's level is wrong: %r" % (r["spurs"][0],)
    assert abs(r["rms_counts"] - math.sqrt(20 ** 2 + 200 ** 2 / 2)) < 3 and r["clip_frac"] == 0
    raw2 = np.empty(2 * n, np.int16); y = 20 * (rng.normal(size=n) + 1j * rng.normal(size=n)); raw2[0::2] = np.round(y.real); raw2[1::2] = np.round(y.imag)
    assert not analyse(raw2, rate)["spurs"], "noise alone was called a spur"
    raw3 = raw.copy(); raw3[:2000] = 2047; assert analyse(raw3, rate)["clip_frac"] > 0, "railed samples not counted"
    print("SELFTEST PASS: a planted tone found at its frequency and level; noise alone gives no spur; railed samples counted")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--serial"); ap.add_argument("--device"); ap.add_argument("--rate", type=float, default=10e6); ap.add_argument("--seconds", type=float, default=1.0)
    ap.add_argument("--tunes", default="30e6,91e6,151e6,251e6,351e6,519e6,900e6"); ap.add_argument("--lna", type=int, default=5); ap.add_argument("--mixer", type=int, default=5)
    ap.add_argument("--vga", type=int, default=5); ap.add_argument("--out", default=os.path.expanduser("~/airspy-look")); ap.add_argument("--who", default="caleb")
    ap.add_argument("--keep", action="store_true"); ap.add_argument("--label", default="load"); ap.add_argument("--selftest", action="store_true")
    g = ap.parse_args()                                                                    # --help ends HERE, before any hardware
    if g.selftest: selftest(); sys.exit(0)
    if not (g.serial and g.device): ap.error("--serial and --device are required")
    n = int(g.rate * g.seconds); need = 4 * n; avail = int(open("/proc/meminfo").read().split("MemAvailable:")[1].split()[0]) * 1024
    if need * 4 > avail: ap.error(f"capture of {need/1e6:.0f} MB needs about {need*4/1e6:.0f} MB to analyse; only {avail/1e6:.0f} MB available: shorten --seconds")
    from radiolock import radio
    os.makedirs(g.out, exist_ok=True); rec = dict(label=g.label, serial=g.serial, rate=g.rate, gains_set=dict(lna=g.lna, mixer=g.mixer, vga=g.vga),
                                                  t_host_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), tunes=[])
    with radio(g.who, f"airspy baseline: {g.label}", device=g.device):
        rec["info"] = subprocess.run(["airspy_info"], capture_output=True, text=True, timeout=20).stdout
        for tune in [float(x) for x in g.tunes.split(",")]:
            fn = f"/dev/shm/airspy-{g.label}-{int(tune)}.iq"; t0 = time.time()
            cp = subprocess.run(["airspy_rx", "-s", g.serial, "-r", fn, "-f", f"{tune/1e6:.6f}", "-a", str(int(g.rate)), "-t", "2", "-l", str(g.lna), "-m", str(g.mixer),
                                 "-v", str(g.vga), "-n", str(n)], capture_output=True, text=True, timeout=60 + 10 * g.seconds)
            dt = time.time() - t0; tail = (cp.stdout + cp.stderr).strip().splitlines()[-3:]
            if cp.returncode or not os.path.exists(fn): print(f"  {tune/1e6:.3f} MHz: airspy_rx FAILED rc={cp.returncode}: {tail}"); rec["tunes"].append(dict(tune=tune, error=tail)); continue
            raw = np.fromfile(fn, np.int16); r = analyse(raw, g.rate); r.update(tune=tune, asked=n, wall_s=dt, tool_tail=tail); rec["tunes"].append(r)
            if not g.keep: os.remove(fn)
            print(f"  {tune/1e6:8.3f} MHz: {r['n_samples']}/{n} samples; rms {r['rms_counts']:.1f} counts, peak {r['peak_frac']:.3f} of full scale, railed {r['clip_frac']:.2e}, "
                  f"DC {r['dc_i']:+.1f}/{r['dc_q']:+.1f}; floor {r['floor_dbfs_hz']:.1f} dBFS/Hz; {len(r['spurs'])} spur(s) over the threshold"
                  + ("".join(f"; {f/1e6:+.3f} MHz {p:.1f} dBFS" for f, p in r["spurs"][:4])))
    p = os.path.join(g.out, f"airspy-{g.label}-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.json"); json.dump(rec, open(p, "w")); print("  saved", p)
