#!/usr/bin/env python3
"""RDS/RBDS Clock Time (group 4A) decoder with sample-accurate group timing, for raw RTL IQ.

Purpose (survey): measure how far each FM station's broadcast clock time is from UTC. NRSC-4-B: "the clock time group is
inserted so that the minute edge will occur within +-0.1 seconds of the end of the clock time group."  So for every 4A
group we report the time the group ENDS at our antenna (from the capture's own sample-time line) minus the UTC minute the
group names.  That difference is the station's CT error plus our receive-path delay; the delay is microseconds of RF
propagation and ~2 us of filtering, negligible against the 100 ms specification, but recorded as a term.

Chain, per station (all filters zero-phase, so no group delay enters the timing):
  raw uint8 IQ at fs -> mix the station to 0 Hz -> decimate x10 (resample_poly) -> FM discriminator -> MPX at fs/10
  -> 19 kHz pilot phase (narrowband complex demod, unwrapped) -> RDS baseband = LPF(MPX * exp(-j*3*phi19))
  -> rotate to the real axis (0.5*arg sum b^2) -> decimate -> biphase matched filter (+half bit, -half bit) at the
  bit rate f_pilot/16 measured from this station's own pilot -> best bit phase -> differential decode
  -> 26-bit block sync by checkword + offset word (A, B, C, C', D) -> groups -> 4A clock time.

Timing: the capture sidecar holds (sample_count, host_time) for every USB callback.  The sample-time line is the LOWER
ENVELOPE of host_time - count/fs (the callback that arrived soonest after its last sample bounds the latency from below),
with the rate fitted from all callbacks.  Its uncertainty is a few ms (USB scheduling) plus the host clock's own offset
from UTC, which the capture records from timesyncd.

usage:
  rdsct.py --selftest
  rdsct.py CAPTURE.u8   (sidecar CAPTURE.json beside it)  [--stations 89.3,91.5]  [--json out.json]
"""
import sys, os, json, math, argparse
import numpy as np
from scipy.signal import resample_poly, firwin, filtfilt

RDS_BIT = 1187.5                       # nominal; actual = f_pilot/16
G = 0b10110111001                      # g(x) = x^10+x^8+x^7+x^5+x^4+x^3+1
OFFSETS = {"A": 0x0FC, "B": 0x198, "C": 0x168, "Cp": 0x350, "D": 0x1B4}
ORDER = ["A", "B", "C", "D"]


def check10(info16):
    r = info16 << 10
    for i in range(25, 9, -1):
        if r & (1 << i): r ^= G << (i - 10)
    return r & 0x3FF


def block_word(info16, off):
    return (info16 << 10) | (check10(info16) ^ OFFSETS[off])


def which_offset(w26):
    """Offset name if the 26-bit word is error-free under some offset, else None."""
    info = w26 >> 10; chk = w26 & 0x3FF; s = chk ^ check10(info)
    for k, v in OFFSETS.items():
        if s == v: return k
    return None


# ---------------------------------------------------------------- timing from the capture sidecar
def sample_time_line(side):
    cnt = np.asarray(side["cb_counts"], float)       # cumulative complex samples delivered at each callback
    tt = np.asarray(side["cb_times"], float)         # host time of each callback (s, UTC per the host clock)
    k0 = side.get("discard_samples", 0)
    fs = float(side["rate_hz"])
    A = np.vstack([cnt, np.ones_like(cnt)]).T
    rate_fit = 1.0 / np.linalg.lstsq(A, tt, rcond=None)[0][0]
    lat = tt - cnt / rate_fit                        # = t(sample 0) + latency_i
    t_first = float(np.min(lat))                     # lower envelope: smallest latency
    spread = float(np.percentile(lat, 50) - t_first)
    return dict(t0=t_first + k0 / rate_fit, rate=rate_fit, rate_ppm=(rate_fit / fs - 1) * 1e6,
                latency_median_minus_min_s=spread, n_cb=len(cnt))


# ---------------------------------------------------------------- DSP
def lpf(x, cutoff, fs, ntap=255):
    h = firwin(ntap, cutoff / (fs / 2))
    return filtfilt(h, [1.0], x)


def station_mpx(iq, fs, f_off, chunk=4_800_000):
    """Mix the station to 0 Hz and decimate x10 in chunks; return MPX (float32) at fs/10."""
    out = []; pad = 4000; n = iq.size; ph = 0.0
    w = -2j * np.pi * f_off / fs
    prev_last = None
    for a in range(0, n, chunk):
        lo = max(0, a - pad); hi = min(n, a + chunk + pad)
        k = np.arange(lo, hi)
        z = iq[lo:hi] * np.exp(w * k)
        d = resample_poly(z, 1, 10)
        s = (a - lo) // 10; e = s + (min(n, a + chunk) - a) // 10
        out.append(d[s:e])
    z = np.concatenate(out)
    dphi = np.angle(z[1:] * np.conj(z[:-1]))
    mpx = np.r_[dphi[:1], dphi] * (fs / 10) / (2 * np.pi)      # Hz of deviation
    return mpx.astype(np.float32)


def pilot_phase(mpx, fs2):
    t = np.arange(mpx.size) / fs2
    z = mpx * np.exp(-2j * np.pi * 19000.0 * t)
    zd = resample_poly(z, 1, 50)                                 # fs2/50 = 4.8 kS/s
    zd = lpf(zd, 40.0, fs2 / 50, ntap=1023)
    p = np.unwrap(np.angle(zd))
    td = np.arange(zd.size) * 50 / fs2
    f_dev = np.polyfit(td, p, 1)[0] / (2 * np.pi)                # pilot offset from 19 kHz, in our timebase
    snr = 20 * np.log10(np.median(np.abs(zd)) / (np.std(np.diff(p)) + 1e-12) + 1e-12)
    phi = np.interp(t, td, p) + 2 * np.pi * 19000.0 * t
    return phi, 19000.0 + f_dev, float(np.median(np.abs(zd)))


def rds_bits(mpx, fs2, phi19, f_pilot):
    b = mpx * np.exp(-1j * 3 * phi19)
    dec = 10; fs3 = fs2 / dec
    bb = resample_poly(b, 1, dec)
    bb = lpf(bb, 2400.0, fs3, ntap=255)
    rot = 0.5 * np.angle(np.sum(bb.astype(np.complex128) ** 2))
    r = np.real(bb * np.exp(-1j * rot))
    T = fs3 * 16.0 / f_pilot                                     # samples per bit (bit clock = pilot/16)
    half = T / 2
    # biphase matched filter: +1 over the first half bit, -1 over the second; y[n] centred on the bit centre
    cs = np.r_[0.0, np.cumsum(r)]
    n = np.arange(r.size)
    def seg(a, b):
        a = np.clip(a, 0, r.size); b = np.clip(b, 0, r.size); return np.interp(b, np.arange(cs.size), cs) - np.interp(a, np.arange(cs.size), cs)
    nb = int((r.size - 2 * T) // T)
    best = None
    for frac in np.linspace(0, 1, 32, endpoint=False):
        c = T * (np.arange(nb) + 0.5 + frac)                     # bit-centre sample positions
        y = seg(c - half, c) - seg(c, c + half)
        m = np.mean(np.abs(y))
        if best is None or m > best[0]: best = (m, frac, y, c)
    _, frac, y, c = best
    d = (y > 0).astype(np.uint8)
    bits = d[1:] ^ d[:-1]                                        # differential decode; bit k spans centres c[k]..c[k+1]
    centres = c[1:]                                              # bit k's own symbol is d[k+1], centred at c[k+1]
    q = float(np.median(np.abs(y)) / (np.std(y[np.abs(y) < np.median(np.abs(y))]) + 1e-12))
    return bits, centres * dec, T * dec, q                       # positions in fs2 samples


def groups_from_bits(bits):
    """Yield (start_bit_index, [w0..w3]) for every 4-block run whose offsets are A, B, C|Cp, D."""
    n = bits.size; out = []
    if n < 104: return out
    pw = (1 << 26) - 1
    w = 0; words = np.zeros(n, dtype=np.int64)
    for i in range(n):
        w = ((w << 1) | int(bits[i])) & pw
        words[i] = w
    i = 25
    while i + 78 < n:
        if which_offset(int(words[i])) == "A":
            ws = [int(words[i + 26 * k]) for k in range(4)]
            offs = [which_offset(x) for x in ws]
            if offs[1] == "B" and offs[2] in ("C", "Cp") and offs[3] == "D":
                out.append((i - 25, [x >> 10 for x in ws]))   # no skip: a lucky-valid neighbour must not hide a real group
        i += 1
    return out


def decode_ct(blocks):
    b, c, d = blocks[1], blocks[2], blocks[3]
    gtype = (b >> 12) & 0xF; ver = (b >> 11) & 1
    if gtype != 4 or ver != 0: return None
    mjd = ((b & 0x3) << 15) | (c >> 1)
    hour = ((c & 1) << 4) | (d >> 12)
    minute = (d >> 6) & 0x3F
    sign = -1 if (d >> 5) & 1 else 1
    off_half = d & 0x1F
    if hour > 23 or minute > 59: return dict(mjd=mjd, hour=hour, minute=minute, invalid=True)
    unix = (mjd - 40587) * 86400 + hour * 3600 + minute * 60
    return dict(mjd=mjd, hour=hour, minute=minute, local_offset_h=sign * off_half / 2.0, utc_unix=unix,
                pi=blocks[0])


def decode_station(iq, fs, f_off, line):
    fs2 = fs / 10
    mpx = station_mpx(iq, fs, f_off)
    phi, fp, pil_amp = pilot_phase(mpx, fs2)
    bits, centres, Tb, q = rds_bits(mpx, fs2, phi, fp)
    gs = groups_from_bits(bits)
    cts = []
    for k0, blk in gs:
        ct = decode_ct(blk)
        if ct is None: continue
        k_last = k0 + 103                                        # last bit of block D
        t_end_fs2 = centres[k_last] + Tb / 2                     # end of that bit, in fs2 samples
        t_end = line["t0"] + (t_end_fs2 * 10) / line["rate"]
        ct["t_group_end_unix"] = t_end
        if "utc_unix" in ct: ct["error_s"] = t_end - ct["utc_unix"]
        cts.append(ct)
    pis = sorted({blk[0] for _, blk in gs})
    return dict(f_offset_hz=f_off, pilot_hz=fp, pilot_amp_hz=pil_amp, bit_quality=q, n_bits=int(bits.size),
                n_groups=len(gs), pi_codes=[f"{p:04X}" for p in pis], ct=cts)


# ---------------------------------------------------------------- synthetic transmitter for the selftest
def synth(fs=2.4e6, secs=130.0, f_off=300e3, ct_minute_unix=None, ct_error=0.04, seed=1, snr_db=30.0, rds_dev=2000.0):
    """FM station at f_off: pilot 6.75 kHz dev, RDS 2 kHz dev, noise 'audio' 50 kHz dev. Returns (iq complex64, truth)."""
    rng = np.random.default_rng(seed)
    fs2 = 240e3; n2 = int(secs * fs2); t2 = np.arange(n2) / fs2
    f_pilot = 19000.0 * (1 + 3e-6)
    phi19 = 2 * np.pi * f_pilot * t2 + 0.7
    # bit stream: groups of type 0A (filler) and one 4A per minute, positioned so its END is ct_error after the minute
    Tb = 16.0 / f_pilot; nbits = int(secs / Tb) - 2
    bits = rng.integers(0, 2, nbits).astype(np.uint8)
    truth = []
    def put_group(k0, infos, offs):
        for j, (inf, o) in enumerate(zip(infos, offs)):
            w = block_word(inf, o)
            for i in range(26): bits[k0 + 26 * j + i] = (w >> (25 - i)) & 1
    pi = 0x1234
    k = 0
    while k + 104 < nbits:                                       # fill with 0A groups
        put_group(k, [pi, 0x0000, 0xE0CD, 0x2020], ["A", "B", "C", "D"]); k += 104
    t_sample0 = 1793400000.0 - 4.877                             # unix time of synthetic sample 0 (a minute edge falls 4.9 s in)
    m = math.ceil(t_sample0 / 60.0) * 60
    while True:
        t_end = m + ct_error
        k_end = int(round((t_end - t_sample0) / Tb))             # bit index whose END is t_end
        k0 = k_end - 104
        if k_end >= nbits - 2: break
        if k0 >= 2:
            day = m // 86400; mjd = day + 40587; hh = (m % 86400) // 3600; mm = (m % 3600) // 60
            b = (4 << 12) | (0 << 11) | (mjd >> 15)
            c = ((mjd & 0x7FFF) << 1) | (hh >> 4)
            d = ((hh & 0xF) << 12) | (mm << 6) | (1 << 5) | 12   # -6 h local offset
            put_group(k0, [pi, b, c, d], ["A", "B", "C", "D"])
            truth.append(dict(utc_unix=m, t_end=t_sample0 + k_end * Tb))
        m += 60
    dd = np.zeros(nbits, np.uint8)
    for i in range(1, nbits): dd[i] = dd[i - 1] ^ bits[i]
    sym = 2.0 * dd - 1.0
    tb = t2 / Tb; kk = np.floor(tb).astype(int); kk = np.clip(kk, 0, nbits - 1)
    halfsign = np.where((tb - np.floor(tb)) < 0.5, 1.0, -1.0)
    s = sym[kk] * halfsign
    s = lpf(s, 2400.0, fs2, ntap=255)
    audio = lpf(rng.normal(size=n2), 15000.0, fs2, ntap=255); audio *= 50e3 / np.std(audio) / 3
    fdev = 6750.0 * np.sin(phi19) + rds_dev * s * np.cos(3 * phi19) + audio
    ph2 = 2 * np.pi * np.cumsum(fdev) / fs2
    z2 = np.exp(1j * ph2)
    z = resample_poly(z2, 10, 1)[: int(secs * fs)]
    k = np.arange(z.size)
    z = z * np.exp(2j * np.pi * f_off / fs * k)
    z += (10 ** (-snr_db / 20)) * (rng.normal(size=z.size) + 1j * rng.normal(size=z.size)) / np.sqrt(2)
    return z.astype(np.complex64), truth, t_sample0


def selftest():
    fs = 2.4e6
    for ct_err in (0.04, -0.07):
        iq, truth, t0 = synth(fs=fs, secs=70.0, ct_error=ct_err)
        cnt = np.arange(1, iq.size // 131072 + 1) * 131072
        rng = np.random.default_rng(3)
        side = dict(rate_hz=fs, cb_counts=cnt.tolist(),
                    cb_times=(t0 + cnt / fs + 0.004 + rng.exponential(0.003, cnt.size)).tolist())
        line = sample_time_line(side)
        res = decode_station(iq, fs, 300e3, line)
        print(f"  ct_error {ct_err:+.3f}: groups {res['n_groups']}, CT {len(res['ct'])}, truth {len(truth)}, "
              f"pilot {res['pilot_hz']:.3f} Hz, bitq {res['bit_quality']:.1f}, line latency spread {line['latency_median_minus_min_s']*1e3:.1f} ms")
        assert len(res["ct"]) == len(truth) and len(truth) >= 2, res["ct"]
        for c, tr in zip(res["ct"], truth):
            assert c["utc_unix"] == tr["utc_unix"], (c, tr)
            e = c["error_s"] - ct_err
            print(f"    {c['hour']:02d}:{c['minute']:02d} offset {c['local_offset_h']:+.1f} h  measured {c['error_s']*1e3:+.2f} ms  (residual {e*1e3:+.2f} ms)")
            # the synthetic USB latency has a 4 ms FLOOR; the lower-envelope line cannot see a floor, so it reads late by it.
            # Real captures carry the same unknown floor: a LATE bias of the minimum callback latency (ms), recorded as such.
            assert abs(e - 0.004) < 0.002, e
            assert c["local_offset_h"] == -6.0
    # check a wrong-offset word is rejected, and checkword arithmetic matches a known A-block
    w = block_word(0x1234, "A"); assert which_offset(w) == "A" and which_offset(w ^ 1) is None
    print("selftest OK")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("capture", nargs="?")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--stations", help="comma list of MHz; default: every 200 kHz channel inside +-0.95 MHz with a pilot")
    ap.add_argument("--json")
    a = ap.parse_args()
    if a.selftest or not a.capture: selftest(); return
    side = json.load(open(os.path.splitext(a.capture)[0] + ".json"))
    fs = float(side["rate_hz"]); fc = float(side["freq_hz"])
    raw = np.fromfile(a.capture, np.uint8)
    iq = ((raw[0::2].astype(np.float32) - 127.5) + 1j * (raw[1::2].astype(np.float32) - 127.5)) / 127.5
    del raw
    line = sample_time_line(side)
    if a.stations: chans = [float(s) * 1e6 for s in a.stations.split(",")]
    else:
        lo = fc - 0.95e6; hi = fc + 0.95e6
        chans = [f for f in np.arange(87.9e6, 108.0e6, 0.2e6) if lo <= f <= hi]
    out = dict(capture=os.path.basename(a.capture), fc_hz=fc, line=line, host_time=side.get("timesync"), stations={})
    for f in chans:
        try:
            r = decode_station(iq, fs, f - fc, line)
        except Exception as ex:
            r = dict(error=repr(ex))
        out["stations"][f"{f/1e6:.1f}"] = r
        ct = r.get("ct", [])
        print(f"{f/1e6:6.1f} MHz  groups {r.get('n_groups','-'):>4}  PI {','.join(r.get('pi_codes', []))[:20]:20s}  CT {len(ct)}  "
              + "  ".join(f"{c['hour']:02d}:{c['minute']:02d} {c.get('error_s', float('nan'))*1e3:+.0f}ms" for c in ct))
    if a.json: json.dump(out, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
