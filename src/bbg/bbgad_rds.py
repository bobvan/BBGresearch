#!/usr/bin/env python3
"""bbgad@rds -- RDS clock-time GROUP ARRIVALS for common view (Survey, 2026-12-21; design: docs/design/rds-common-view-anchor.md).

For every FM-band excursion (role X) of a capture that carries a PASSING watermark solution, find the FM stations in the band,
demodulate each one's RDS, and write ONE observation per clock-time (group 4A) group decoded:
  mark      the END of the group (the last bit of block D) as a PHC time from the watermark (wms.t_of), never from a host clock;
  identity  the station's PI, the group's stated MJD / hour / minute / local offset, and its copy index (a station may send
            the same minute twice, about 10 s apart: the 11-25/26 track's "second copies");
  quality   bits and groups decoded, the bit-quality figure, the pilot's level and frequency, the station's level;
  provenance capture_id, wms_id and verdict, chain id, core_version, the receiver serial.
The stated time is an IDENTIFIER, not a time: Chicago stations were measured 0.25 s to hours wrong (2026-11-06 RDS page).  What
the observation is FOR is common view: another receiver in the metro times the SAME group, and the difference of the two marks
is the difference of the two clocks plus the difference of the two propagation paths (under 0.1 ms within about 30 km).  The
station's error, its encoder's sawtooth and its late single groups are in the EMISSION and cancel (2026-11-26 two-site run:
16 pairs, robust sd 1.05 ms on two host clocks).  Why per group and not a fitted offset and rate: the design page.

NOT ON THE WIRE YET.  Observations go to a LOCAL log (--obs-log) that bbgad@exchange does not read, and to bbgld only as a
counted mark (bbgld lists string-named arms as mark producers, never KF arms).  bbgnd's desk tracks marks at the ns level and
would read a 9 ms-per-minute encoder sawtooth as a step every minute; RDS goes on the wire only when bbgnd has a common-view
path for it (design page, step 3).

    bbgad_rds.py --sock /run/bbgld/bbgad.sock --producer <host> --obs-log /var/lib/bbgld/rds-obs.jsonl [--items rds]
    bbgad_rds.py --selftest
"""
import argparse, json, math, os, socket, sys, tempfile, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
for p in (HERE, os.path.join(ROOT, "tools")):
    if p not in sys.path: sys.path.append(p)
import wms as _wms
from bbgad_hdradio import core_version_tag, site_const_version, shared_wms_record, mem_gate, WMS_SOLVE_GB

# VERSION bump rule (the lead, 2026-12-18): bump when the TIME an observation receives or its IDENTITY could change.
VERSION = "2026-12-21-cv2"   # cv2: marks 20 us earlier (the cumsum half sample); pilot chain
ARM_NAME = "rds"
CORE_VERSION = core_version_tag("rd", VERSION, _wms.VERSION)
CHAIN_ID = "rdsch1"                 # integer decimation to ~300 kS/s, discriminator, pilot x3 mix, biphase matched filter
TAI_UTC_S = 37                      # TAI - UTC since 2017-01-01; the PHC runs on TAI (PHC - REALTIME = +37 s).  Used ONLY for the
                                    # recorded lateness (a diagnostic of the station), never for the mark
CH_RATE_HZ = 300e3                  # channel rate target: an FM station needs about 2 x (75 + 57) kHz
BAND_MARGIN_HZ = 150e3              # a station's centre must sit this far inside the excursion's Nyquist band
MIN_LEVEL_DB = 15.0                 # station power in +-80 kHz over the band's median, per bin, before a decode is tried
GRID = {"us": (88.1e6, 107.9e6, 0.2e6)}   # US FM channels: odd tenths
MEM_NEED_GB = float(os.environ.get("BBGAD_RDS_MEM_NEED_GB", "0.5"))   # per station: the channel (complex64), the MPX
                                    # (float32) and the chunk temporaries, at 62 s and 300 kS/s [estimate; the validation measures it]
BIT_PHASES = 64                     # bit-phase grid: 1/64 bit = 13 us, ONE phase per station per capture (it is common to
                                    # every group of that station in the capture, so it moves all its marks together)


# ------------------------------------------------------------------------------------------------------ the chain
def mix_decimate(get, n, f_off, fs, D, chunk=1 << 21, overlap=4096):
    """sum over chunks of resample_poly(get(lo, hi) * exp(-2j pi f_off k / fs), 1, D), k the ABSOLUTE index 0..n-1, so the mix is
    phase-continuous and output sample j is input sample j * D exactly (resample_poly is delay-compensated).  Memory: one chunk
    plus the output.  get(lo, hi) -> complex64 or float32 samples lo..hi."""
    from scipy.signal import resample_poly
    out = np.empty((n + D - 1) // D, np.complex64); L = max(D, (chunk // D) * D); s = 0
    while s < n:
        e = min(n, s + L); lo = max(0, s - overlap); lo -= lo % D; hi = min(n, e + overlap)
        k = np.arange(lo, hi, dtype=np.float64)
        y = (get(lo, hi) * np.exp(-2j * np.pi * f_off * k / fs)).astype(np.complex64)
        y = resample_poly(y, 1, D).astype(np.complex64) if D > 1 else y
        a = (s - lo) // D; m = (e - s + D - 1) // D
        out[s // D: s // D + m] = y[a: a + m]; s = e
    return out


def decim_for(fs, target=CH_RATE_HZ):
    return max(1, int(round(float(fs) / target)))


def channel_levels(x, fs, fc, grid="us", chans=None):
    """[(f_hz, level_db)] for every grid channel (or each of `chans`) inside the band: the MEDIAN bin within +-60 kHz over the
    band's median bin.  A MEDIAN, not a mean (2026-12-21): a strong comb puts narrow lines every 64 kHz, and a window MEAN over
    them read +27 dB at every empty channel of a simulated capture; an FM station fills the window and a comb does not
    (CLAUDE.md: score a grid with a median)."""
    from scipy.signal import welch
    f, p = welch(x, fs=fs, nperseg=4096, return_onesided=False, detrend=False)
    f = np.fft.fftshift(f) + fc; p = np.fft.fftshift(p); med = np.median(p); lo, hi, st = GRID[grid]; out = []
    for ch in (np.arange(lo, hi + st / 2, st) if chans is None else chans):
        if abs(ch - fc) > fs / 2 - BAND_MARGIN_HZ: continue
        m = np.abs(f - ch) <= 60e3
        if not m.any(): continue
        out.append((float(round(ch)), round(float(10 * np.log10(np.median(p[m]) / med + 1e-30)), 1)))
    return out


def fm_stations(x, fs, fc, grid="us", min_db=MIN_LEVEL_DB):
    """The grid channels at or above min_db (channel_levels).  For exploration only: from a 0.44 s look, stations 15-20 dB up
    come and go (MEASURED 2026-12-21 on six kept track captures: 91.5 missed in one of three, by the mean finder as by this
    one), so a deployment names its stations (--stations), which are decoded whatever their level."""
    return [(f, l) for f, l in channel_levels(x, fs, fc, grid) if l >= min_db]


def lpf(x, cutoff, fs, ntap=255):
    from scipy.signal import firwin, filtfilt
    return filtfilt(firwin(ntap, cutoff / (fs / 2)), [1.0], x)


def decode_rds(y, fs_ch):
    """The station's channel (complex64 at fs_ch) -> dict(bits, groups [(start_bit, [4 infos])], bit_end_ch(k) -> channel-sample
    position of the END of bit k, pilot_hz, pilot_amp_hz, bit_quality).  rdsct.py's chain, rewritten to stay in float32 and
    complex64 and to mix at a constant 57 kHz before decimating (the pilot's slow residual phase is applied after, which
    commutes with the decimation because it is slow), so a 62 s channel fits a 2 GB host."""
    import rdsct
    from scipy.signal import resample_poly
    dphi = np.angle(y[1:] * np.conj(y[:-1])).astype(np.float32)
    mpx = np.empty(y.size, np.float32); mpx[:-1] = dphi * np.float32(fs_ch / (2 * np.pi)); mpx[-1] = mpx[-2]
    del dphi                                     # mpx[k] spans channel samples k..k+1: its time is k + 0.5
    n = mpx.size; get = lambda lo, hi: mpx[lo:hi]
    D2 = max(1, int(round(fs_ch / 4800.0))); fs_p = fs_ch / D2
    zp = mix_decimate(get, n, 19000.0, fs_ch, D2)                     # pilot at 0 Hz, ~4.8 kS/s
    zp = lpf(zp, 40.0, fs_p, ntap=1023)
    p = np.unwrap(np.angle(zp)); tp = (np.arange(zp.size) * D2 + 0.5) / fs_ch
    f_dev = np.polyfit(tp, p, 1)[0] / (2 * np.pi); pil_amp = float(np.median(np.abs(zp)))
    D3 = max(1, int(round(fs_ch / 24000.0))); fs3 = fs_ch / D3
    zb = mix_decimate(get, n, 57000.0, fs_ch, D3)                     # RDS at 0 Hz, ~24 kS/s, constant-frequency mix
    t3 = (np.arange(zb.size) * D3 + 0.5) / fs_ch
    zb = zb * np.exp(-3j * np.interp(t3, tp, p)).astype(np.complex64)  # the pilot's residual phase, x3 (57 kHz = 3 x 19 kHz)
    bb = lpf(zb, 2400.0, fs3, ntap=255)
    rot = 0.5 * np.angle(np.sum(bb.astype(np.complex128) ** 2)); r = np.real(bb * np.exp(-1j * rot))
    f_pilot = 19000.0 + f_dev; T = fs3 * 16.0 / f_pilot; half = T / 2
    cs = np.r_[0.0, np.cumsum(r)]; ax = np.arange(cs.size)
    def seg(a, b): return np.interp(np.clip(b, 0, r.size), ax, cs) - np.interp(np.clip(a, 0, r.size), ax, cs)
    nb = int((r.size - 2 * T) // T); best = None
    for frac in np.arange(BIT_PHASES) / BIT_PHASES:
        c = T * (np.arange(nb) + 0.5 + frac); yv = seg(c - half, c) - seg(c, c + half); mm = float(np.mean(np.abs(yv)))
        if best is None or mm > best[0]: best = (mm, frac, yv, c)
    _, frac, yv, c = best
    d = (yv > 0).astype(np.uint8); bits = d[1:] ^ d[:-1]; centres = c[1:]
    q = float(np.median(np.abs(yv)) / (np.std(yv[np.abs(yv) < np.median(np.abs(yv))]) + 1e-12))
    groups = rdsct.groups_from_bits(bits)
    # bit k's END in fs3 samples is centres[k] + T/2; a fs3 sample j is channel time j * D3 + 0.5 (the MPX half sample).
    # CORRECTED 2026-12-21 (cv2): the matched filter integrates r through its cumulative sum, which spreads sample j over
    # [j, j+1), so a position x on that axis is fs3 time x - 0.5.  Without the -0.5 every mark was half an fs3 sample late
    # (D3/2 channel samples, 20 us at 2.4 MS/s): the +15 us the e2e selftest showed and the +27 us through a real wms solve,
    # first read as the 1/64-bit phase grid.  Found by the pilot chain's known-truth test (Psi 0.38 pilot cycles off).
    bit_end_ch = lambda k: (centres[k] + half - 0.5) * D3 + 0.5
    return {"bits": bits, "groups": groups, "bit_end_ch": bit_end_ch, "pilot_hz": f_pilot, "pilot_amp_hz": pil_amp,
            "bit_quality": q, "bit_phase": float(frac), "T_bit_ch": T * D3,
            # for pilot_chain: the pilot's residual phase at mpx index j*D2, and the demodulated RDS (complex, pilot-corrected; r is
            # its real part after `rot`) at fs3 sample j = channel time j*D3 + 0.5
            "pilot_p": p.astype(np.float64), "D2": D2, "bb": bb.astype(np.complex64), "rot": float(rot), "D3": D3, "fs_ch": fs_ch,
            # for the data-aided bit timing: r's cumulative sum, every grid bit centre (fs3 samples) and its decided symbol sign
            "r_cs": cs, "c_all": c, "a_all": np.sign(yv).astype(np.float64), "T3": T}


# ------------------------------------------------------------------------------------------------- the pilot chain [A, to test]
PILOT_BLOCK_S = 0.5


def pilot_phase_cyc(dec, s):
    """The 19 kHz pilot's phase (cycles, COSINE convention: 0 at a positive peak of the pilot in the MPX) at channel sample s
    (continuous; channel sample j = input sample a + j*D).  mpx[k] is timed at channel k + 0.5, and zp[j] was mixed from mpx index
    j*D2 by exp(-2j pi 19000 i / fs_ch), so the full phase at mpx index k is p(k) + 2 pi 19000 k / fs_ch."""
    fs_ch, D2, p = dec["fs_ch"], dec["D2"], dec["pilot_p"]
    k = np.asarray(s, dtype=np.float64) - 0.5
    ph = np.interp(k, np.arange(p.size) * D2, p) + 2 * np.pi * 19000.0 * k / fs_ch
    return np.mod(ph / (2 * np.pi), 1.0)


def bit_boundary_mf(dec, s, half_s=PILOT_BLOCK_S / 2, it_max=8):
    """Data-aided bit timing in a block centred at channel sample s (2026-12-21, after the bit LINE proved too weak on real
    stations: line strength 0.04-0.05 against 0.17 on the synthetic, Psi sd 0.36-0.45 cycles per block on the track).  The
    decided symbols a_k (decode_rds's grid matched filter) weight the biphase matched filter at a continuous offset tau,
    Y(tau) = sum a_k [S(c_k + tau - T/2, c_k + tau) - S(c_k + tau, c_k + tau + T/2)], and tau is refined by a parabola through
    Y at tau and tau +- T/32, re-centred until the vertex stays put, so the three points end symmetric about it (no
    interpolation bias for a pulse symmetric about the bit centre).  -> (psi_b, n_bits, Y_norm): the bit clock's phase at s in
    cycles of f_pilot/16, 0 at a bit BOUNDARY (the matched filter's centre is mid-bit, the boundary half a bit before it)."""
    fs_ch, D3, cs, c, a, T = dec["fs_ch"], dec["D3"], dec["r_cs"], dec["c_all"], dec["a_all"], dec["T3"]
    ax = np.arange(cs.size, dtype=np.float64); h = T / 2
    lo3, hi3 = (s - half_s * fs_ch - 0.5) / D3, (s + half_s * fs_ch - 0.5) / D3
    k = np.nonzero((c - h >= max(lo3, 1.0)) & (c + h <= min(hi3, cs.size - 2.0)))[0]
    if k.size < 64: return None, int(k.size), None
    ck, ak = c[k], a[k]
    def Y(tau):
        x = ck + tau; S = lambda u: np.interp(u, ax, cs)
        return float(np.sum(ak * ((S(x) - S(x - h)) - (S(x + h) - S(x)))))
    tau, d = 0.0, T / 32
    for _ in range(it_max):
        ym, y0, yp = Y(tau - d), Y(tau), Y(tau + d); den = ym - 2 * y0 + yp
        if den >= 0: break                                                    # not a maximum: leave tau
        step = float(np.clip(0.5 * d * (ym - yp) / den, -d, d)); tau += step
        if abs(step) < 1e-4: break
    t_boundary_ch = (ck[0] + tau - h - 0.5) * D3 + 0.5                        # bit k[0]'s START, channel samples (-0.5: the cumsum axis)
    fb0 = dec["pilot_hz"] / 16.0
    psi_b = float(np.mod(fb0 * (s - t_boundary_ch) / fs_ch, 1.0))
    return psi_b, int(k.size), float(Y(tau) / (k.size * T))


def pilot_chain(dec, centres_ch, half_s=PILOT_BLOCK_S / 2):
    """The RDS bit clock against the 19 kHz pilot in blocks centred at channel samples `centres_ch` (2026-12-21, Bob's go to test
    whether the bit clock is locked to the pilot: IEC 62106 derives it as 57 kHz / 48 with 57 kHz locked to 3x the pilot, so a
    bit should be exactly 16 pilot cycles at a fixed pilot phase).  Per block -> dict:
      psi_p   the pilot's phase at the centre (cycles, cosine convention);
      psi_b   the bit line's phase at the centre (cycles of f_pilot/16; 0 = a bit BOUNDARY).  The line is the f_b component of r^2:
              a biphase symbol always dips at mid-bit and only sometimes at a boundary, so the line peaks at boundaries.  Decision-
              free: no bit decisions enter.  r^2 is mean-removed and Hann-windowed before the sum (the mean leaks into a window
              that is not a whole number of bits);
      Psi     frac(psi_p - 16 psi_b): the pilot's phase at a bit boundary (cycles).  At f_b = f_pilot/16 the time terms cancel
              identically, so Psi is CONSTANT over time if and only if the bit clock is locked to the pilot; a rate offset makes
              it drift at 16 x the bit-clock offset;
      line_q  the line's strength, abs(sum) / sum of the windowed r^2 deviations (0..1);
      rot57   the 57 kHz subcarrier's residual phase against 3x the pilot (radians, mod pi): constant if the subcarrier is locked."""
    fs_ch, D3, bb, rot = dec["fs_ch"], dec["D3"], dec["bb"], dec["rot"]
    fb0 = dec["pilot_hz"] / 16.0; r = np.real(bb * np.exp(-1j * rot)).astype(np.float64); r2 = r * r
    tj = (np.arange(r.size) * D3 + 0.5)                                        # channel samples
    out = []
    for s in np.atleast_1d(centres_ch):
        lo = int(np.ceil((s - half_s * fs_ch - 0.5) / D3)); hi = int(np.floor((s + half_s * fs_ch - 0.5) / D3)) + 1
        if lo < 0 or hi > r.size or hi - lo < 64: out.append(None); continue
        seg = r2[lo:hi] - r2[lo:hi].mean(); w = np.hanning(hi - lo); t = (tj[lo:hi] - s) / fs_ch   # seconds from the centre
        X = np.sum(w * seg * np.exp(-2j * np.pi * fb0 * t))
        psi_b = float(np.mod(np.angle(X) / (2 * np.pi), 1.0))                  # the line's phase AT the centre (t = 0)
        psi_p = float(pilot_phase_cyc(dec, s))
        z = bb[lo:hi].astype(np.complex128)
        pb_mf, nb_mf, ymf = bit_boundary_mf(dec, s, half_s)
        out.append({"s": float(s), "psi_p": psi_p, "psi_b_line": psi_b, "Psi_line": float(np.mod(psi_p - 16.0 * psi_b, 1.0)),
                    "psi_b": pb_mf, "Psi": (None if pb_mf is None else float(np.mod(psi_p - 16.0 * pb_mf, 1.0))), "mf_y": ymf, "mf_bits": nb_mf,
                    "line_q": float(abs(X) / (np.sum(w * np.abs(seg)) + 1e-30)), "rot57": float(0.5 * np.angle(np.sum(z * z))),
                    "n_bits": float((hi - lo) * D3 / fs_ch * fb0)})
    return out


def circ(v, period=1.0):
    """(circular mean, circular sd) of values on a circle of `period`, in the same units."""
    v = np.asarray([x for x in v if x is not None], dtype=np.float64)
    if v.size == 0: return None, None
    z = np.exp(2j * np.pi * v / period); m = np.mean(z); R = min(1.0, abs(m))
    return float(np.mod(np.angle(m) / (2 * np.pi) * period, period)), float(np.sqrt(max(0.0, -2 * np.log(max(R, 1e-12)))) * period / (2 * np.pi))


def chain_summary(blocks, fs_ch, fb0):
    """Per station-segment: the bit clock's rate against f_pilot/16 (ppm, from the slope of the bit line's phase across blocks,
    unwrapped), Psi's circular mean and sd (cycles), rot57's sd (radians, on the doubled angle), and the block count."""
    b = [x for x in blocks if x is not None and x.get("psi_b") is not None]
    if len(b) < 3: return {"n": len(b)}
    # psi_b is the line's ABSOLUTE phase at each centre, which advances f_b0 x (block spacing) cycles between blocks (593.75 per
    # 0.5 s); remove that advance before unwrapping, or the residual 0.75 cycle per block reads as a -418 ppm rate (tried 12-21)
    t = np.array([x["s"] for x in b]) / fs_ch
    th = np.unwrap(2 * np.pi * np.mod(np.array([x["psi_b"] for x in b]) - fb0 * t, 1.0))
    slope = np.polyfit(t, th, 1)[0] / (2 * np.pi)                             # Hz: f_b - f_pilot/16
    thl = np.unwrap(2 * np.pi * np.mod(np.array([x["psi_b_line"] for x in b]) - fb0 * t, 1.0))
    slope_l = np.polyfit(t, thl, 1)[0] / (2 * np.pi)
    Pm, Ps = circ([x["Psi"] for x in b]); Plm, Pls = circ([x["Psi_line"] for x in b]); rm, rs = circ([x["rot57"] for x in b], period=np.pi)
    return {"n": len(b), "bit_vs_pilot16_ppm": float(slope / fb0 * 1e6), "Psi_mean": Pm, "Psi_sd": Ps, "rot57_sd_rad": rs,
            "bit_vs_pilot16_ppm_line": float(slope_l / fb0 * 1e6), "Psi_line_mean": Plm, "Psi_line_sd": Pls,
            "line_q_median": float(np.median([x["line_q"] for x in b])), "mf_y_median": float(np.median([x["mf_y"] for x in b]))}




def ct_groups(groups):
    """The 4A groups as (start_bit, ct dict, pi), with copy = how many earlier groups in this capture carried the same PI and stated
    time (0 for the first)."""
    import rdsct
    out = []; seen = {}
    for k0, blk in groups:
        ct = rdsct.decode_ct(blk)
        if ct is None: continue
        key = (blk[0], ct.get("mjd"), ct.get("hour"), ct.get("minute"))
        ct["copy"] = seen.get(key, 0); seen[key] = ct["copy"] + 1
        out.append((k0, ct, blk[0]))
    return out


def verdict_code(rec):
    return {"PASS": 0}.get(rec.get("verdict"), 1)


# ------------------------------------------------------------------------------------------------------ the arm
def process_capture(cap, producer, obs_log, send, t_of=None, grid="us", only=None):
    """-> list of observations written.  t_of is wms.t_of unless a selftest passes its own; only: station frequencies (Hz) to
    decode WHATEVER their level, None for every station the finder reports at >= MIN_LEVEL_DB (a decode is about 15 s per station
    per 25 s of a 2.4 MS/s raw on gt, more on a Pi)."""
    t_of = t_of or _wms.t_of
    mm, side = _wms.load_capture(cap["iq"], cap["meta"])
    rec_local = {"capture_id": side.get("capture_id"), "item": cap.get("item"), "t": time.time(), "versions": {"arm": VERSION, "wms": _wms.VERSION}}
    def record(**kw):
        if obs_log:
            with open(obs_log + ".records.jsonl", "a") as fh: fh.write(json.dumps(dict(rec_local, **kw), default=str) + "\n")
    if cap.get("slewed"):
        print(f"REFUSE {side.get('capture_id')}: capture spans a PHC slew or step", flush=True); record(refused="slewed"); return []
    fsegs = [s for s in side["segments"] if not (s.get("role") or "").upper().startswith("Q") and 87.5e6 <= float(s["fc_hz"]) <= 108.5e6]
    if not fsegs:
        record(refused="no FM-band X segment"); return []
    ok, g = mem_gate(MEM_NEED_GB + (0.0 if side.get("wms") else WMS_SOLVE_GB), "before wms.solve")
    if not ok:
        print(f"REFUSE {side.get('capture_id')}: memory floor ({g})", flush=True); record(refused="memory", mem=g); return []
    rec, how = shared_wms_record(cap, side, mm, arm=ARM_NAME)
    if rec.get("verdict") != "PASS":
        print(f"REFUSE {side.get('capture_id')}: wms {rec.get('verdict')} {rec.get('why')} (record {how})", flush=True)
        record(refused="wms", wms_verdict=rec.get("verdict"), why=rec.get("why"), wms_record=how); return []
    fs = float(side["rate_hz"]); D = decim_for(fs); fs_ch = fs / D; dev = str(rec.get("device") or side.get("device") or ""); out = []
    for seg in fsegs:
        a, b = int(seg["start"]) + int(_wms.SETTLE_S * fs), int(seg["end"]); fc = float(seg["fc_hz"])
        look = _wms.iq(mm, a, min(b, a + (1 << 20)))
        stations = channel_levels(look, fs, fc, grid=grid, chans=only) if only else fm_stations(look, fs, fc, grid=grid)
        del look                                     # named stations are decoded whatever their level: the checkwords guard a decode
        st_recs = []
        for st, lvl in sorted(stations, key=lambda t: -t[1]):
            ok, g = mem_gate(MEM_NEED_GB, f"before {st / 1e6:.1f} MHz")
            if not ok: st_recs.append({"f_hz": st, "level_db": lvl, "skipped": "memory", "mem": g}); continue
            y = mix_decimate(lambda lo, hi: _wms.iq(mm, a + lo, a + hi), b - a, st - fc, fs, D)
            dec = decode_rds(y, fs_ch); del y
            cts = ct_groups(dec["groups"]); pis = sorted({blk[0] for _, blk in dec["groups"]})
            st_recs.append({"f_hz": st, "level_db": lvl, "n_bits": int(dec["bits"].size), "n_groups": len(dec["groups"]), "n_ct": len(cts),
                            "pi": [f"{x:04X}" for x in pis], "bit_quality": round(dec["bit_quality"], 2), "pilot_hz": round(dec["pilot_hz"], 4),
                            "pilot_amp_hz": round(dec["pilot_amp_hz"], 1), "bit_phase": dec["bit_phase"]})
            for k0, ct, pi in cts:
                n_in = a + D * dec["bit_end_ch"](k0 + 103)                       # input-stream sample of the group's END
                whole, frac = t_of(rec, n_in)
                mark_phc_ns = int(whole) * 10 ** 9 + int(round(float(frac) * 1e9))
                stated = ct.get("utc_unix")
                late = None if stated is None else round((mark_phc_ns - (int(stated) + TAI_UTC_S) * 10 ** 9) / 1e9, 6)
                o = {"producer": producer, "arm": ARM_NAME, "sigclock": f"rds:{pi:04X}@{st / 1e6:.1f}", "freq_hz": int(st), "pi": f"{pi:04X}",
                     "ct": {k: ct.get(k) for k in ("mjd", "hour", "minute", "local_offset_h", "utc_unix", "invalid")}, "copy": ct["copy"],
                     "mark_phc_ns": mark_phc_ns, "lateness_s": late, "group_start_bit": int(k0),
                     "sd_ns": 15000.0, "sd_source": "placeholder: the 1/64-bit phase grid (13 us) plus bit-phase noise; not yet measured",
                     "time_scale": "phc (TAI; GPS-traceable only on a LOCKED producer)",
                     "wms_verdict": verdict_code(rec), "wms_id": rec.get("wms_id"), "wms_record": how, "capture_id": side.get("capture_id"),
                     "item": cap.get("item"), "segment": seg.get("i"), "chain": CHAIN_ID, "decim": D, "receiver_serial": dev.split("-", 1)[-1][:12],
                     "device": dev, "core_version": CORE_VERSION, "site_const_version": site_const_version(side),
                     "phc_regime": side.get("phc_regime"), "adj_ppb": side.get("adj_ppb"), "t_capture_start": side.get("t_session_start", side.get("t_start")),   # bbgld's PHC regime (boot:n) and steer at the capture
                     "level_db": lvl, "bit_quality": round(dec["bit_quality"], 2), "pilot_amp_hz": round(dec["pilot_amp_hz"], 1),
                     "input_sample": round(float(n_in), 2), "fine_time_source": (_wms.fine_time_source(rec, n_in) if hasattr(_wms, "fine_time_source") else None),
                     "versions": {"arm": VERSION, "wms": _wms.VERSION}}
                if obs_log:
                    with open(obs_log, "a") as fh: fh.write(json.dumps(o, default=str) + "\n")
                if send: send({"obs": {"arm": ARM_NAME, "sigclock": o["sigclock"], "mark_phc_ns": mark_phc_ns, "sd_ns": o["sd_ns"], "capture_id": o["capture_id"]}})
                out.append(o)
            print(f"  {st / 1e6:.1f} MHz lvl {lvl:+.1f} dB: groups {len(dec['groups'])} CT {len(cts)} PI {','.join(f'{x:04X}' for x in pis) or '-'} bitq {dec['bit_quality']:.1f}", flush=True)
        record(segment=seg.get("i"), fc_hz=fc, stations=st_recs, wms_record=how, n_obs=len(out))
    return out


def wanted(cap, prefixes, seen):
    """A capture event worth processing: ok, from one of the items, with a raw and a sidecar, and not seen (bbgld emits one event
    per segment of a sequence, all naming the same raw)."""
    if not cap or not cap.get("ok") or not cap.get("iq") or not cap.get("meta"): return False
    if not any(str(cap.get("item", "")).startswith(p) for p in prefixes): return False
    if cap["iq"] in seen: return False
    seen.append(cap["iq"]); return True


def run(sock_path, producer, obs_log, prefixes, only=None):
    import collections; seen = collections.deque(maxlen=64)
    while True:
        try:
            c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); c.connect(sock_path); f = c.makefile("r")
            send = lambda m: c.sendall((json.dumps(m) + "\n").encode())
            send({"hello": {"observer": ARM_NAME, "version": VERSION, "core_version": CORE_VERSION, "arms": [ARM_NAME]}})
            send({"subscribe": {"all": True}})
            print(f"connected to {sock_path}; items {prefixes}; core {CORE_VERSION}", flush=True)
            for line in f:
                cap = json.loads(line).get("capture")
                if not wanted(cap, prefixes, seen): continue
                try: process_capture(cap, producer, obs_log, send, only=only)
                except FileNotFoundError: print(f"EXPIRED {cap.get('iq')}", flush=True)
                except Exception as e: print(f"fault on {cap.get('iq')}: {type(e).__name__}: {e}", flush=True)
            print("bbgld closed the connection; retry in 5 s", flush=True); time.sleep(5)      # back off on a clean EOF too
        except Exception as e:
            print(f"bbgld connection fault: {type(e).__name__}: {e}; retry in 5 s", flush=True); time.sleep(5)


# ------------------------------------------------------------------------------------------------------ selftest
def _chain_selftest():
    """mix_decimate in chunks equals one resample_poly over the whole array, and its output sample j is input sample j * D."""
    from scipy.signal import resample_poly
    rng = np.random.default_rng(7); fs = 2.048e6; n = 700_001; D = decim_for(fs)
    x = (rng.normal(size=n) + 1j * rng.normal(size=n)).astype(np.complex64)
    f_off = 123_456.0; k = np.arange(n)
    ref = resample_poly((x * np.exp(-2j * np.pi * f_off * k / fs)).astype(np.complex64), 1, D)
    got = mix_decimate(lambda lo, hi: x[lo:hi], n, f_off, fs, D, chunk=65_536, overlap=4096)
    err = np.max(np.abs(got[2000:-2000] - ref[2000:-2000])) / np.max(np.abs(ref))
    assert err < 1e-4, f"chunked != whole: {err}"
    # timing: a slow tone at exactly f_off has phase 0 at every input sample, so a step in its amplitude at input sample m shows at m / D
    m = 350_123; s = np.where(k >= m, 1.0, 0.0) * np.exp(2j * np.pi * f_off * k / fs)
    y = np.abs(mix_decimate(lambda lo, hi: s[lo:hi].astype(np.complex64), n, f_off, fs, D))
    w0 = m // D - 200; yy = y[w0: w0 + 400]                       # the crossing near the step (resample_poly rings at the array ends)
    j = int(np.flatnonzero((yy[:-1] < 0.5) & (yy[1:] >= 0.5))[0]); jf = w0 + j + (0.5 - yy[j]) / (yy[j + 1] - yy[j])
    assert abs(jf * D - m) < D, (jf * D, m)
    print(f"chain OK: chunked equals whole to {err:.1e}; a step at input sample {m} lands at {jf * D:.1f} (D = {D})", flush=True)


def _e2e_selftest():
    """End to end through a FAKE capture: rdsct's synthetic FM station (RDS, a 4A group per minute whose END is ct_error after the
    minute) as a u8 raw with one X segment, a sidecar whose 'wms' is a PASS, and a linear t_of with a known PHC epoch.  Every
    clock-time group must be found, with its stated minute, its copy index and its group END to within 8 us of the truth (half the 13 us grid step plus margin; 30 us hid a 20 us slip until cv2).  Then the
    refusals: a slewed capture, a failed watermark, no FM-band segment; and the dedupe."""
    import rdsct
    fs = 2.4e6; ct_err = 0.0371
    x, truth, t0 = rdsct.synth(fs=fs, secs=70.0, f_off=-420e3, ct_error=ct_err, snr_db=30.0)
    wd = tempfile.mkdtemp(prefix="rds_selftest_", dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
    u8 = np.empty(2 * x.size, np.uint8)
    u8[0::2] = np.clip(np.round(x.real * 60 + 127.5), 0, 255); u8[1::2] = np.clip(np.round(x.imag * 60 + 127.5), 0, 255)
    iq_path = os.path.join(wd, "cap.iq"); u8.tofile(iq_path); del u8
    fc = 101.5e6
    side = {"capture_id": "selftest:1", "rate_hz": fs, "sample_type": "U8_IQ", "device": "rtl-SELFTEST",
            "segments": [{"i": 0, "role": "X-rds", "fc_hz": fc, "start": 0, "end": int(x.size)}],
            "wms": {"verdict": "PASS", "wms_id": "selftest", "x": [], "q": []}}
    meta = os.path.join(wd, "cap.json"); json.dump(side, open(meta, "w"))
    T0_ns = int(round((t0 + TAI_UTC_S) * 1e9))                       # PHC (TAI) time of input sample 0
    def lin_t_of(rec, n):
        ns = T0_ns + float(n) / fs * 1e9; w = int(ns // 1e9); return w, (ns - w * 1e9) / 1e9
    obs_log = os.path.join(wd, "rds-obs.jsonl"); sent = []
    cap = {"ok": True, "item": "rds-test", "iq": iq_path, "meta": meta}
    # the synthetic station at -420 kHz is not on the US grid at 101.5 MHz centre (101.08 MHz); move the centre so it is
    side["segments"][0]["fc_hz"] = fc = 101.1e6 + 420e3; json.dump(side, open(meta, "w"))
    got = process_capture(cap, "selftest", obs_log, sent.append, t_of=lin_t_of)
    assert len(got) == len(truth) >= 1, (len(got), len(truth))
    for o, tr in zip(got, truth):
        assert o["ct"]["utc_unix"] == tr["utc_unix"] and o["copy"] == 0 and o["pi"] == "1234" and o["freq_hz"] == 101_100_000, o
        # truth is the generator's own group END (rdsct.synth places a group on a WHOLE bit, so the end is ct_error rounded to
        # the bit: comparing with ct_error itself reads up to half a bit, 0.42 ms, which is the generator and not the arm)
        late_true = tr["t_end"] - tr["utc_unix"]; res_us = (o["lateness_s"] - late_true) * 1e6
        print(f"  synthetic CT {time.strftime('%H:%M', time.gmtime(o['ct']['utc_unix']))}: lateness {o['lateness_s'] * 1e3:+.3f} ms "
              f"(true {late_true * 1e3:+.3f}; residual {res_us:+.1f} us), bitq {o['bit_quality']}", flush=True)
        assert abs(res_us) < 8.0, res_us                     # the 1/64-bit phase grid is 13 us: +-6.6 us at worst
    lines = open(obs_log).read().splitlines(); assert len(lines) == len(got) and len(sent) == len(got)
    assert all("mark_phc_ns" in m["obs"] for m in sent), "a counted mark for bbgld carries mark_phc_ns, never z_ns"
    assert process_capture(cap, "selftest", None, None, t_of=lin_t_of, only=[90.1e6]) == [], "--stations did not filter"
    # the pilot chain on the same synthetic station: rdsct.synth makes the bit clock exactly 16 pilot cycles (Tb = 16 / f_pilot)
    # with bit k starting at pilot phase 2 pi 16 k + 0.7 (SINE in the instantaneous frequency, so -pi/2 in the cosine convention),
    # and every filter in both chains is zero-phase: so Psi must be frac((0.7 - pi/2) / 2 pi) = 0.8614 and constant, the rate 0,
    # and the pilot's phase at each block centre must match the synthetic truth at that input sample
    import rdsct as _r
    mm_, side_ = _wms.load_capture(iq_path, meta); seg_ = side_["segments"][0]; a_ = int(seg_["start"]) + int(_wms.SETTLE_S * fs)
    D_ = decim_for(fs); y_ = mix_decimate(lambda lo, hi: _wms.iq(mm_, a_ + lo, a_ + hi), int(seg_["end"]) - a_, 101.1e6 - fc, fs, D_)
    dec_ = decode_rds(y_, fs / D_); del y_
    cen = np.arange(1.0, 68.0, 0.5) * dec_["fs_ch"]
    bl = pilot_chain(dec_, cen); sm = chain_summary(bl, dec_["fs_ch"], dec_["pilot_hz"] / 16)
    psi_true = float(np.mod((0.7 - np.pi / 2) / (2 * np.pi), 1.0))
    dP = (sm["Psi_mean"] - psi_true + 0.5) % 1.0 - 0.5
    fpt = 19000.0 * (1 + 3e-6)
    # rdsct.synth's phase is cumsum(fdev)/fs2 with fdev[m] taken at sample m, so the frequency between samples m-1 and m (time
    # m - 0.5) is fdev(m): the synthetic MPX reads HALF a 240 kHz sample (2.08 us) early, in pilot and RDS alike (Psi unaffected)
    perr = [((x["psi_p"] - np.mod((2 * np.pi * fpt * ((a_ + D_ * x["s"]) / fs + 0.5 / 240e3) + 0.7 - np.pi / 2) / (2 * np.pi), 1.0)) + 0.5) % 1.0 - 0.5
            for x in bl if x is not None]
    perr_ns = max(abs(e) for e in perr) / fpt * 1e9
    # Psi's per-block sd is the bit line's noise x 16 (0.04 cycles = 2.2 us at 0.5 s blocks here): far inside the half pilot
    # cycle (26 us) that choosing a pilot cycle needs; its MEAN over a capture is good to sd / sqrt(n)
    # tight on purpose: Psi is the data-aided estimator's (0.0026 cycles sd here); 0.005 cycles is 0.26 us, so a slip of even a
    # tenth of an fs3 sample (4 us = 0.08 cycles) fails it.  The bit LINE stays as a decision-free cross-check, looser
    dPl = (sm["Psi_line_mean"] - psi_true + 0.5) % 1.0 - 0.5
    assert sm["n"] >= 120 and abs(sm["bit_vs_pilot16_ppm"]) < 0.05 and sm["Psi_sd"] < 0.01 and abs(dP) < 0.005 and perr_ns < 50.0, (sm, dP, perr_ns)
    assert abs(dPl) < 0.03 and abs(sm["bit_vs_pilot16_ppm_line"]) < 0.5, (sm, dPl)
    print(f"  pilot chain: {sm['n']} blocks of {PILOT_BLOCK_S} s, bit clock vs pilot/16 {sm['bit_vs_pilot16_ppm']:+.4f} ppm, Psi "
          f"{sm['Psi_mean']:.4f} (truth {psi_true:.4f}) sd {sm['Psi_sd']:.4f} cycles (bit line: Psi {sm['Psi_line_mean']:.4f} sd "
          f"{sm['Psi_line_sd']:.4f}), line q {sm['line_q_median']:.2f}, pilot phase "
          f"vs truth within {perr_ns:.1f} ns")
    # refusals
    n0 = len(open(obs_log + ".records.jsonl").read().splitlines())
    assert process_capture(dict(cap, slewed=True), "selftest", obs_log, None, t_of=lin_t_of) == []
    json.dump(dict(side, wms={"verdict": "FAIL", "why": "selftest"}), open(meta, "w"))
    assert process_capture(cap, "selftest", obs_log, None, t_of=lin_t_of) == []
    json.dump(dict(side, segments=[dict(side["segments"][0], fc_hz=30.048e6)]), open(meta, "w"))
    assert process_capture(cap, "selftest", obs_log, None, t_of=lin_t_of) == []
    recs = [json.loads(l) for l in open(obs_log + ".records.jsonl").read().splitlines()[n0:]]
    assert [r.get("refused") for r in recs] == ["slewed", "wms", "no FM-band X segment"], recs
    assert len(open(obs_log).read().splitlines()) == len(got), "a refused capture wrote an observation"
    # dedupe and item filter
    import collections; seen = collections.deque(maxlen=4)
    assert wanted(cap, ["rds"], seen) and not wanted(cap, ["rds"], seen) and not wanted(dict(cap, iq="other"), ["hd"], seen)
    for fn in os.listdir(wd): os.remove(os.path.join(wd, fn))
    os.rmdir(wd)
    print(f"e2e OK: {len(got)} clock-time groups through a fake capture, each group end within 8 us of the truth; "
          "refusals slewed / wms / no FM segment each recorded and wrote nothing; dedupe and item filter", flush=True)


def _ct_copy_selftest():
    """copy index: the same PI and stated minute twice -> copies 0 and 1; another minute -> 0."""
    import rdsct
    def grp(pi, mm):
        mjd = 61390; hh = 3; b = (4 << 12) | (mjd >> 15); c = ((mjd & 0x7FFF) << 1) | (hh >> 4); d = ((hh & 0xF) << 12) | (mm << 6)
        return [pi, b, c, d]
    g = [(0, grp(0x1234, 5)), (104, [0x1234, 0, 0, 0]), (500, grp(0x1234, 5)), (900, grp(0x1234, 6)), (1000, grp(0x4321, 5))]
    got = [(c["minute"], c["copy"], pi) for _, c, pi in ct_groups(g)]
    assert got == [(5, 0, 0x1234), (5, 1, 0x1234), (6, 0, 0x1234), (5, 0, 0x4321)], got
    print("copy index OK", flush=True)


def selftest():
    _ct_copy_selftest(); _chain_selftest(); _e2e_selftest(); print("bbgad_rds selftest OK", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sock", default="/run/bbgld/bbgad.sock"); ap.add_argument("--producer", default=socket.gethostname())
    ap.add_argument("--obs-log", default=None); ap.add_argument("--items", default="rds", help="comma-separated item-id prefixes")
    ap.add_argument("--stations", default=None, help="comma-separated MHz to decode whatever their level (default: every station the finder reports)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest: selftest(); sys.exit(0)
    if not a.obs_log: ap.error("--obs-log is required (the observations go nowhere else)")
    run(a.sock, a.producer, a.obs_log, [p for p in a.items.split(",") if p],
        only=([float(x) * 1e6 for x in a.stations.split(",")] if a.stations else None))
