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

# libairspy (airspy.c, convert_samples_int16) writes INT16 samples as (adc - 2048) << 4: the 12-bit converter's full scale
# is +-32768 in these units, one ADC step is 16 counts, and the IQ conversion after it is a filter, not a gain.  This
# constant was 2048 until 2026-12-03, which put every "dBFS" 24.1 dB too high and every "fraction of full scale" 16 times
# too high, and made the old "railed" count a count of samples above 1/16 of full scale.  A clip is now read where it
# happens: from the converter's own samples (adc_clip below), never from the IQ stream.
FS_COUNTS = 32768.0

NFFT = 1 << 16

def analyse(raw, rate, chunk_segments=4, skip=0):
    """raw: int16, I and Q interleaved: an ndarray or an np.memmap of the capture file.  Everything ACCUMULATES over chunks
    of chunk_segments x NFFT samples, so peak memory is a few chunks (about 25 MB), never a multiple of the file: a
    whole-file float conversion needs 8 to 10 times the file, which is what took MadHat down on 2026-11-19."""
    from tinysa_look import line_threshold
    raw = raw[2 * skip:]; n = len(raw) // 2; w = np.hanning(NFFT).astype(np.float32); acc = np.zeros(NFFT); nseg = 0
    amax = 0.0; s2 = 0.0; si = 0.0; sq = 0.0; railed = 0; used = 0; step = chunk_segments * NFFT; s4 = 0.0; ms = max(1, int(rate / 1000)); blocks = []
    for a in range(0, n, step):
        blk = np.asarray(raw[2 * a:2 * min(a + step, n)]); i = blk[0::2].astype(np.float32); q = blk[1::2].astype(np.float32)
        amax = max(amax, float(np.abs(i).max()), float(np.abs(q).max())); s2 += float(np.sum(i * i) + np.sum(q * q)); si += float(i.sum()); sq += float(q.sum())
        s4 += float(np.sum((i - i.mean()) ** 4)); m = len(i) // ms * ms
        if m: blocks.append(np.sqrt((i[:m] ** 2 + q[:m] ** 2).reshape(-1, ms).mean(axis=1) / 2))
        used += len(i)
        x = (i - i.mean()) + 1j * (q - q.mean())                                          # the DC bin only; per chunk
        for k in range(0, len(x) - NFFT + 1, NFFT):
            acc += np.abs(np.fft.fftshift(np.fft.fft(x[k:k + NFFT] * w))) ** 2; nseg += 1
        del blk, i, q, x
    r = dict(n_samples=int(used), adc_max=amax, rms_counts=math.sqrt(s2 / max(used, 1) / 2), dc_i=si / max(used, 1), dc_q=sq / max(used, 1))
    # Is the noise Gaussian and steady?  On 2026-12-03 this receiver on a load read kurtosis 10 with 1 ms blocks from 6 to 19
    # counts rms: a floor that is not stationary noise changes what a "level" means, so both are recorded.
    var_i = s2 / max(used, 1) / 2; b = np.concatenate(blocks) if blocks else np.array([0.0])
    r.update(kurtosis_i_approx=s4 / max(used, 1) / max(var_i, 1e-9) ** 2, rms_1ms_min=float(b.min()), rms_1ms_median=float(np.median(b)), rms_1ms_max=float(b.max()), skipped=skip)
    r["peak_frac_iq"] = amax / FS_COUNTS
    f = np.fft.fftshift(np.fft.fftfreq(NFFT, 1 / rate)); p = 10 * np.log10(acc / max(nseg, 1) / (float(np.sum(w)) ** 2) / FS_COUNTS ** 2 + 1e-30)
    keep = np.abs(f) < 0.45 * rate; f, p = f[keep], p[keep]
    thr, how = line_threshold(p); rbw = rate / NFFT * 1.5
    pk = [k for k in range(1, len(p) - 1) if p[k] > thr and p[k] >= p[k - 1] and p[k] >= p[k + 1]]
    pk = sorted(pk, key=lambda k: -p[k])[:12]
    r.update(floor_dbfs_bin=float(np.median(p)), floor_dbfs_hz=float(np.median(p) - 10 * math.log10(rbw)), rbw_hz=rbw, n_segments=nseg,
             threshold_rule=how, spurs=[(float(f[k]), float(p[k])) for k in pk], n_spurs_over=int(sum(p > thr)))
    return r

def adc_clip(u16):
    """u16: the converter's own samples (airspy_rx -t 4, 12-bit values 0..4095).  The clip check lives here because a clip
    happens AHEAD of the conversion to I and Q, which smooths it out of sight (the DC-tune lesson of 2026-09-24)."""
    x = np.asarray(u16, dtype=np.int32)
    return dict(adc_n=int(len(x)), adc_min=int(x.min()), adc_max=int(x.max()), adc_peak_frac=float(np.abs(x - 2048).max()) / 2048.0,
                adc_clip_frac=float(np.count_nonzero((x <= 0) | (x >= 4095))) / max(len(x), 1), adc_mean=float(x.mean()))

def selftest():
    rng = np.random.default_rng(1); n = 1 << 20; rate = 10e6; t = np.arange(n) / rate
    x = 20 * (rng.normal(size=n) + 1j * rng.normal(size=n)) + 200 * np.exp(2j * np.pi * 1.234e6 * t)
    raw = np.empty(2 * n, np.int16); raw[0::2] = np.round(x.real); raw[1::2] = np.round(x.imag)
    r = analyse(raw, rate); assert r["spurs"] and abs(r["spurs"][0][0] - 1.234e6) < 400, "a planted tone was not found"
    assert abs(r["spurs"][0][1] - 20 * math.log10(200 / FS_COUNTS)) < 1.5, "a planted tone's level is wrong: %r" % (r["spurs"][0],)
    assert abs(r["rms_counts"] - math.sqrt(20 ** 2 + 200 ** 2 / 2)) < 3
    raw2 = np.empty(2 * n, np.int16); y = 20 * (rng.normal(size=n) + 1j * rng.normal(size=n)); raw2[0::2] = np.round(y.real); raw2[1::2] = np.round(y.imag)
    assert not analyse(raw2, rate)["spurs"], "noise alone was called a spur"
    a = adc_clip(np.r_[np.full(10, 4095), np.full(990, 2100)]); assert abs(a["adc_clip_frac"] - 0.01) < 1e-9 and a["adc_peak_frac"] > 0.99, "a railed converter not seen"
    a = adc_clip(np.full(1000, 2100)); assert a["adc_clip_frac"] == 0 and abs(a["adc_peak_frac"] - 52 / 2048) < 1e-9, "an unclipped converter read as clipped"
    raw4 = raw2.copy(); raw4[16:20] = 13000; a = analyse(raw4, rate, skip=4096); assert a["adc_max"] < 200 and 2.5 < a["kurtosis_i_approx"] < 3.5, "start-up samples not skipped, or Gaussian noise not read as Gaussian"
    print("SELFTEST PASS: a planted tone found at its frequency and level; noise alone gives no spur; a railed converter seen and an unclipped one not")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--serial"); ap.add_argument("--device"); ap.add_argument("--rate", type=float, default=10e6); ap.add_argument("--seconds", type=float, default=1.0)
    ap.add_argument("--tunes", default="30e6,91e6,151e6,251e6,351e6,519e6,900e6"); ap.add_argument("--lna", type=int, default=5); ap.add_argument("--mixer", type=int, default=5)
    ap.add_argument("--vga", type=int, default=5); ap.add_argument("--out", default=os.path.expanduser("~/airspy-look")); ap.add_argument("--who", default="caleb")
    ap.add_argument("--keep", action="store_true"); ap.add_argument("--skip", type=int, default=65536, help="samples dropped from the start: the first dozen carry the IQ filter's start-up (two Q samples near 13,000 counts seen 2026-12-03)")
    ap.add_argument("--label", default="load"); ap.add_argument("--selftest", action="store_true")
    g = ap.parse_args()                                                                    # --help ends HERE, before any hardware
    if g.selftest: selftest(); sys.exit(0)
    if not (g.serial and g.device): ap.error("--serial and --device are required")
    n = int(g.rate * g.seconds) + g.skip; need = 4 * n; avail = int(open("/proc/meminfo").read().split("MemAvailable:")[1].split()[0]) * 1024
    # The file sits in /dev/shm, which IS memory.  The analysis is chunked and needs little more, but the margin is kept
    # at ten times the file (the lead, 2026-12-03): this host has under 1 GB and other things run on it.
    if need * 10 > avail: ap.error(f"a capture of {need/1e6:.0f} MB wants {need*10/1e6:.0f} MB available; only {avail/1e6:.0f} MB: shorten --seconds or lower --rate")
    from radiolock import radio
    os.makedirs(g.out, exist_ok=True); rec = dict(label=g.label, serial=g.serial, rate=g.rate, gains_set=dict(lna=g.lna, mixer=g.mixer, vga=g.vga), bias_tee_set="off (-b 0), not readable back",
                                                  t_host_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), mem_available_bytes_at_start=avail,
                                                  capture_bytes=need, tunes=[])
    with radio(g.who, f"airspy baseline: {g.label}", device=g.device):
        rec["info"] = subprocess.run(["airspy_info"], capture_output=True, text=True, timeout=20).stdout
        for tune in [float(x) for x in g.tunes.split(",")]:
            fn = f"/dev/shm/airspy-{g.label}-{int(tune)}.iq"; t0 = time.time()
            # "-b 0" on EVERY capture: the bias tee would put DC on whatever is connected, its state cannot be read back,
            # and a default is not a setting (RULE 2: set what you depend on).
            cp = subprocess.run(["airspy_rx", "-s", g.serial, "-r", fn, "-f", f"{tune/1e6:.6f}", "-a", str(int(g.rate)), "-t", "2", "-b", "0", "-l", str(g.lna), "-m", str(g.mixer),
                                 "-v", str(g.vga), "-n", str(n)], capture_output=True, text=True, timeout=60 + 10 * g.seconds)
            dt = time.time() - t0; alltext = (cp.stdout + cp.stderr).strip().splitlines(); tail = alltext[-3:]
            loss = [l for l in alltext if any(w in l.lower() for w in ("drop", "lost", "overrun", "overflow", "underrun"))]   # what the tool SAYS about loss, kept whole
            if cp.returncode or not os.path.exists(fn): print(f"  {tune/1e6:.3f} MHz: airspy_rx FAILED rc={cp.returncode}: {tail}"); rec["tunes"].append(dict(tune=tune, error=tail)); continue
            raw = np.memmap(fn, np.int16, mode="r"); r = analyse(raw, g.rate, skip=g.skip); del raw
            if not g.keep: os.remove(fn)                                                   # before anything else is built
            r.update(tune=tune, asked=n, wall_s=dt, tool_output=alltext[-12:], tool_loss_lines=loss)
            # The CLIP CHECK, from the converter itself, at the same tune and gains: 0.2 s of its own 12-bit samples.
            fa = f"/dev/shm/airspy-{g.label}-{int(tune)}.adc"; na = int(0.2 * 2 * g.rate)
            ca = subprocess.run(["airspy_rx", "-s", g.serial, "-r", fa, "-f", f"{tune/1e6:.6f}", "-a", str(int(g.rate)), "-t", "4", "-b", "0", "-l", str(g.lna),
                                 "-m", str(g.mixer), "-v", str(g.vga), "-n", str(na)], capture_output=True, text=True, timeout=60)
            if ca.returncode == 0 and os.path.exists(fa):
                u = np.fromfile(fa, np.uint16); r.update(adc_clip(u[len(u) // 10:]))       # skip the start, as for IQ
                os.remove(fa)
            else:
                r["adc_check_error"] = (ca.stdout + ca.stderr).strip().splitlines()[-3:]
            rec["tunes"].append(r)
            print(f"  {tune/1e6:8.3f} MHz: {r['n_samples']}/{n} samples; rms {r['rms_counts']:.1f} counts (1 ms blocks {r['rms_1ms_min']:.1f} to {r['rms_1ms_max']:.1f}, kurtosis {r['kurtosis_i_approx']:.1f}); CONVERTER peak {r.get('adc_peak_frac', float('nan')):.3f} of full scale, at the rails {r.get('adc_clip_frac', float('nan')):.1e}; "
                  f"DC {r['dc_i']:+.1f}/{r['dc_q']:+.1f}; floor {r['floor_dbfs_hz']:.1f} dBFS/Hz; {len(r['spurs'])} spur(s) over the threshold; tool says of loss: {loss if loss else 'nothing'}"
                  + ("".join(f"; {f/1e6:+.3f} MHz {p:.1f} dBFS" for f, p in r["spurs"][:4])))
    p = os.path.join(g.out, f"airspy-{g.label}-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.json"); json.dump(rec, open(p, "w")); print("  saved", p)
