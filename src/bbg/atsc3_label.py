#!/usr/bin/env python3
"""ATSC 3.0 LABEL for a bootstrap mark: the L1-Detail emission-time field of the frame (Survey, 2026-12-18; Bob's
decision the same evening: producers decode the station's own timestamps and publish the bias through bbgnd, no
one-off calibration).  GLOSSARY: a MARK is one bootstrap's arrival, timed against the watermark; a LABEL is the signal's own
name for that mark, here the time statement A/322 puts in L1-Detail (TAI seconds, ms, us, ns) for the frame the
bootstrap begins.  The desk forms the station bias B = mark - label from a labelled observation and publishes it whole.

Per frame: a short window around the bootstrap found by the arm is band-limited, resampled to the preamble's 6.912 MS/s,
the carrier offset is estimated from the guard interval, the first preamble symbol is demodulated and equalized on its
pilots, L1-Basic (16K LDPC 3/15, BCH, CRC-32) then L1-Detail (its mode from L1-Basic) are decoded, and the time field is
read.  The label for the ARM'S mark (the fitted A-part start of the first bootstrap, frame k = 0 of the fit) is
field_k - k * P with P the exact frame period, from every frame that decoded; at least NEED frames must decode and agree
to the field's own 1 ns grid, else no label is emitted and the record says why (the station stays mark-only for that
capture).  SCALE: the label is left on TAI, seconds since 1970 as A/331 defines the field, because the MARK is a PHC time and
the PHC is TAI-numbered (PHC - REALTIME = +37 s); the desk's B = mark - label is then the field's lateness plus propagation,
and it reproduces the 12-17 page (15.438 s on the X310 raw, arrival on TAI minus field).  The first deployed version
(a3label1, 22:27Z to 22:5xZ on 2026-12-18) subtracted 19 s 'to GPS' and so published B 19 s large: a scale error the lead
caught against that page at the first labelled mark; the wire key stays label_gps_ns (the HD arm's name), read it as 'the
label on the mark's scale'.

What the label refers to: A/322 defines the L1D time as the time of the first sample of the frame's bootstrap, that is the
C part of symbol 0; the arm's mark convention (boot1) is the A-part start, 520 samples at 6.144 MS/s = 84.635 us later.
The difference is a constant and lives inside B; it is recorded with every label so a reader of B knows the convention.

The chain is the one validated on the 2026-11-11 X310 capture (20 of 20 frames, field stepping exactly one period) and,
as a producer check, on MadHat's 2026-12-18 21:15Z Airspy R2 capture at 10 MS/s (19 of 19); TimeHat's indoor whip at
6 MS/s decoded none (`docs/measurements/2026-12-18-timehat-rf12-l1-signalling-does-not-decode-indoors.md`), so a consumer
there stays mark-only and the label comes from the producers, which is the design."""
from fractions import Fraction as Fr
import numpy as np
from scipy.signal import resample_poly
from math import gcd
import atsc3_preamble as P, atsc3_l1 as L1, atsc3_l1d as L1D
import atsc3_boot as B

LABEL_SCALE = "TAI, seconds since 1970-01-01 (A/331), the PHC's own numbering; NOT shifted to GPS"
FS_BS, FS_PHY = B.FS_BS, P.FS_PHY
P_NS = B.P_RF12 * 10 ** 9                           # exact frame period, ns (Fraction)
C_PART = 520                                        # samples at 6.144 MS/s between the bootstrap's first sample and the A-part start
LABEL_REFERS = "A/322 L1D time: first sample of the frame's bootstrap (C start); the mark (boot1) is the A-part start, 520/6.144 MHz = 84.635 us later; constant, inside B"
# per RF channel: the first preamble symbol's carrier count (Cred) and the L1-Basic mode.  The bootstrap's own bits (symbols
# 1-3) carry these and are not decoded here, so a channel not tabled gets no label (mark-only), never a guessed configuration
L1_CFG = {12: {"ncar": 26113, "l1b_mode": 3}}
NEED, N_TRY, AGREE_NS = 2, 4, 2.0                   # frames that must decode and agree; frames tried (best q first); agreement on the field's 1 ns grid
PRE_OFF_S = 4 * 3072 / FS_BS                        # the first preamble symbol starts 4 bootstrap symbols after the bootstrap's first sample
WIN_PRE_S, WIN_POST_S = 300e-6, 400e-6              # margins around [C start, preamble end] for the FIR and resampler edges


def prep(c, wl):
    """unit-power cells and their per-cell noise variance from the hard-decision residual, weighted by channel gain."""
    c = c / np.sqrt(np.mean(np.abs(c) ** 2)); h = (np.sign(c.real) + 1j * np.sign(c.imag)) / np.sqrt(2)
    nv0 = np.sum(wl * np.abs(c - h) ** 2) / len(wl); return c, nv0 / np.maximum(wl, 1e-3)


def demod_preamble_cells(xp, start, cfo_hz):
    """all data cells of the first preamble symbol in frequency-interleaver order (L1-Basic first, then L1-Detail), and
    their channel-gain weights.  xp at 6.912 MS/s; start = sample index of the symbol's guard interval."""
    i0 = int(round(start)) + P.GI
    seg = xp[i0:i0 + P.FFT] * np.exp(-2j * np.pi * cfo_hz * (np.arange(P.FFT) + i0) / FS_PHY)
    Y = np.fft.fft(seg)[P.BIN]; Hp = Y[P.PIL] / P.PILVAL
    Hr = np.interp(np.arange(P.NCAR), P.PIL, Hp.real) + 1j * np.interp(np.arange(P.NCAR), P.PIL, Hp.imag)
    d = Y[P.DATA] / Hr[P.DATA]; w = np.abs(Hr[P.DATA]) ** 2; w = w / np.mean(w)
    return d[P.HODD0], w[P.HODD0]


def decode_frame(x, fs, t_c_s, cfg, iters_b=50, iters_d=200):
    """x: input-rate IQ window (complex); t_c_s: time (s, from x[0]) of the frame's bootstrap FIRST sample (C start).
    -> dict(l1b_crc, l1d_crc, tai_sec, ns, time_info_flag, cfo_hz, nv_b, nv_d, why)."""
    if P.NCAR != cfg["ncar"]: P.set_ncar(cfg["ncar"])
    g = gcd(int(round(fs)), int(round(FS_PHY)))
    xp = resample_poly(P.bandlimit(x.astype(np.complex64), fs), int(round(FS_PHY)) // g, int(round(fs)) // g)
    s0 = (t_c_s + PRE_OFF_S) * FS_PHY
    if s0 + P.GI + P.FFT + 8 > len(xp) or s0 < P.GI: return {"l1b_crc": False, "l1d_crc": False, "why": "window too short"}
    cfo, _, _ = P.cfo_estimate(xp, s0)
    d, w = demod_preamble_cells(xp, s0, cfo)
    cb, nvb = prep(d[:484], w[:484]); rb = L1.decode_l1basic(cb, nvb, mode=cfg["l1b_mode"], iters=iters_b)
    out = {"cfo_hz": round(float(cfo), 1), "nv_b": round(float(np.median(nvb)), 4), "l1b_crc": bool(rb["crc_ok"]), "l1d_crc": False}
    if not rb["crc_ok"]: out["why"] = "L1-Basic CRC"; return out
    fb = L1.parse_l1basic(rb["content168"]); nc = fb["L1D_total_cells"]
    out.update(time_info_flag=fb["time_info_flag"], l1d_mode=fb["L1D_fec_type"] + 1, l1d_size_bytes=fb["L1D_size_bytes"])
    if fb["time_info_flag"] == 0: out["why"] = "no time field (time_info_flag 0)"; return out
    if 484 + nc > len(d): out["why"] = "L1-Detail spans beyond the first preamble symbol (not implemented)"; return out
    try:
        cd, nvd = prep(d[484:484 + nc], w[484:484 + nc]); rd = L1D.decode_l1detail(cd, nvd, fb["L1D_fec_type"] + 1, fb["L1D_size_bytes"], iters=iters_d)
    except NotImplementedError as e:
        out["why"] = str(e); return out
    out.update(nv_d=round(float(np.median(nvd)), 4), l1d_crc=bool(rd["crc_ok"]))
    if not rd["crc_ok"]: out["why"] = "L1-Detail CRC"; return out
    tf = L1D.time_fields(rd["bits"], fb["time_info_flag"])
    ns = tf["msec"] * 1_000_000 + tf.get("usec", 0) * 1000 + tf.get("nsec", 0)
    out.update(tai_sec=int(tf["tai_sec"]), ns=int(ns)); return out


def field_label_ns(fr):
    return fr["tai_sec"] * 10 ** 9 + fr["ns"]


def label_for_mark(read_iq, fs, fit, marks, channel, need=NEED, n_try=N_TRY):
    """The label for the arm's mark (fit['a'], frame k = 0 of the fit) from up to n_try bootstraps (best q first).
    read_iq(lo, hi) -> input-rate IQ for input samples [lo, hi) of the segment (the arm passes a wms.iq closure);
    marks: [(pos_bs, q)] as find_marks_stream returns them (bs-rate samples from the segment start).
    -> dict(label_gps_ns (int|None), frames [...], n_tried, n_l1b, n_l1d, agree_ns, time_info_flag, refers, why)."""
    rep = {"label_gps_ns": None, "frames": [], "n_tried": 0, "n_l1b": 0, "n_l1d": 0, "agree_ns": None, "refers": LABEL_REFERS, "scale": LABEL_SCALE}
    cfg = L1_CFG.get(channel)
    if cfg is None: rep["why"] = f"RF channel {channel} not tabled in L1_CFG (first-preamble carrier count unknown)"; return rep
    per_in = fit["period"] * fs / FS_BS
    labels = []
    for pos, q in sorted(marks, key=lambda m: -m[1])[:n_try]:
        k = int(round((pos - fit["a"]) / fit["period"]))
        a_in = pos * fs / FS_BS                                               # A-part start, input samples from the segment start
        c_in = a_in - C_PART * fs / FS_BS
        lo = int(np.floor(c_in - WIN_PRE_S * fs)); hi = int(np.ceil(c_in + (PRE_OFF_S + (P.GI + P.FFT) / FS_PHY + WIN_POST_S) * fs))
        if lo < 0: continue
        x = read_iq(lo, hi)
        if x is None or len(x) < hi - lo: continue
        fr = decode_frame(x, fs, (c_in - lo) / fs, cfg); fr["k"] = k; fr["q"] = round(float(q)); rep["frames"].append(fr); rep["n_tried"] += 1
        rep["n_l1b"] += int(fr["l1b_crc"]); rep["n_l1d"] += int(fr["l1d_crc"])
        if fr["l1d_crc"]:
            labels.append(Fr(field_label_ns(fr)) - k * P_NS); rep["time_info_flag"] = fr.get("time_info_flag")
        if len(labels) >= need: break
    if len(labels) < need:
        rep["why"] = f"{len(labels)} frame(s) with a time field, need {need} ({rep['n_l1b']} L1-Basic, {rep['n_l1d']} L1-Detail of {rep['n_tried']} tried)"
        reasons = [f.get("why") for f in rep["frames"] if f.get("why")]
        if reasons: rep["why"] += "; frames: " + max(set(reasons), key=reasons.count)          # the frames' commonest reason, so a reader need not open them
        return rep
    spread = float(max(labels) - min(labels)); rep["agree_ns"] = round(spread, 3)
    if spread > AGREE_NS:
        rep["why"] = f"frames disagree on the label by {spread:.1f} ns (field steps must be whole periods)"; return rep
    rep["label_gps_ns"] = int(round(labels[0])); rep["per_in"] = per_in
    return rep


# ---- synthetic transmitter for the selftest: bootstraps + a first preamble symbol carrying L1-Basic and L1-Detail -------
def l1basic_bits(time_info_flag, l1d_size_bytes, l1d_fec_type, l1d_total_cells, rng):
    """content168 in parse_l1basic's field order (frame_length_mode 0); the remaining fields random but fixed by rng."""
    def bits(v, n): return [int(b) for b in f"{v:0{n}b}"]
    f = bits(0, 3) + bits(0, 1) + bits(0, 1) + bits(time_info_flag, 2) + bits(0, 1) + bits(0, 2) + bits(0, 1)
    f += bits(int(rng.integers(0, 2 ** 16)), 16) + bits(int(rng.integers(0, 2 ** 7)), 7)
    f += bits(1, 8) + bits(1, 3) + bits(4, 3) + bits(0, 2) + bits(l1d_size_bytes, 13) + bits(l1d_fec_type, 3) + bits(0, 2) + bits(l1d_total_cells, 19)
    f += bits(0, 1) + bits(0, 2) + bits(2, 2) + bits(0, 3) + bits(0, 4) + bits(int(rng.integers(0, 2 ** 11)), 11) + bits(0, 5) + bits(0, 3) + bits(0, 1) + bits(0, 1)
    f += [int(b) for b in rng.integers(0, 2, 48)]
    assert len(f) == 168, len(f); return np.array(f, np.uint8)


def l1detail_content(tai_sec, ns, size_bytes, rng):
    """content without its CRC: version(4) num_rf(3) sec(32) msec(10) usec(10) nsec(10), then random bits to size."""
    def bits(v, n): return [int(b) for b in f"{v:0{n}b}"]
    ms, rem = divmod(ns, 1_000_000); us, nsec = divmod(rem, 1000)
    f = bits(0, 4) + bits(0, 3) + bits(tai_sec, 32) + bits(ms, 10) + bits(us, 10) + bits(nsec, 10)
    n = size_bytes * 8 - 32; f += [int(b) for b in rng.integers(0, 2, n - len(f))]
    return np.array(f, np.uint8)


def synth_labelled_stream(fs, seconds, t0_s, tai0_sec, ns0, rng, snr_db=12.0, cfo_hz=0.0, l1d_mode=3, size_bytes=32, corrupt_frame=None, time_info_flag=3):
    """Frames every P from t0_s: 4 bootstrap symbols (symbol 0's shape, CAB) then a first preamble symbol carrying L1-Basic
    and L1-Detail with the time field tai0 + k * P (+ corrupt_frame[1] ns on frame corrupt_frame[0]).  Returns (stream at fs,
    truth dict: c_start_s per frame, label_gps_ns of frame 0)."""
    if P.NCAR != L1_CFG[12]["ncar"]: P.set_ncar(L1_CFG[12]["ncar"])
    A = P.A0 / np.sqrt(np.mean(np.abs(P.A0) ** 2))
    bs0 = np.concatenate([A[-C_PART:], A, A[-504:] * np.exp(2j * np.pi * np.arange(504) / 2048)])
    # symbols 1-3 carry other sequences on air and do not correlate with symbol 0; here equal-power noise fills their slots
    # (four copies of symbol 0 would give the search four peaks per frame, 3072 samples apart)
    oth = (rng.standard_normal(3 * len(bs0)) + 1j * rng.standard_normal(3 * len(bs0))) * np.sqrt(np.mean(np.abs(bs0) ** 2) / 2)
    bs = np.concatenate([bs0, oth])
    q_bs = Fr(int(round(fs)), int(round(FS_BS))); q_pre = Fr(int(round(fs)), int(round(FS_PHY)))
    bs_fs = resample_poly(bs, q_bs.numerator, q_bs.denominator)
    n = int(seconds * fs); x = np.zeros(n, np.complex64); c_starts = []
    k = 0; P_s = float(B.P_RF12)
    while True:
        t = t0_s + k * P_s
        if t + len(bs) / FS_BS + (P.GI + P.FFT) / FS_PHY + 2e-3 > seconds: break
        field = Fr(tai0_sec * 10 ** 9 + ns0) + k * P_NS
        if corrupt_frame and corrupt_frame[0] == k: field += corrupt_frame[1]
        f_ns = int(round(field)); tai_sec, ns = divmod(f_ns, 10 ** 9)
        l1d = L1D.encode_l1detail(l1detail_content(tai_sec, ns, size_bytes, rng), l1d_mode) if time_info_flag else None
        nc = len(l1d) if l1d is not None else 0
        l1b, _ = L1.encode_l1basic(l1basic_bits(time_info_flag, size_bytes, l1d_mode - 1, nc, rng), mode=L1_CFG[12]["l1b_mode"])
        cells_in = (rng.choice([-1, 1], len(P.DATA)) + 1j * rng.choice([-1, 1], len(P.DATA))) / np.sqrt(2)
        cells_in[:484] = l1b
        if nc: cells_in[484:484 + nc] = l1d
        data_out = np.empty(len(P.DATA), complex); data_out[P.HODD0] = cells_in
        car = np.zeros(P.NCAR, complex); car[P.DATA] = data_out; car[P.PIL] = P.PILVAL
        X = np.zeros(P.FFT, complex); X[P.BIN] = car
        sym = np.fft.ifft(X) * P.FFT / np.sqrt(P.NCAR)
        pre_fs = resample_poly(np.concatenate([sym[-P.GI:], sym]), q_pre.numerator, q_pre.denominator)
        i0 = int(round(t * fs)); i1 = i0 + len(bs_fs)
        x[i0:i1] += bs_fs.astype(np.complex64); x[i1:i1 + len(pre_fs)] += pre_fs.astype(np.complex64)
        c_starts.append(i0 / fs); k += 1
    kk = np.arange(n); x = x * np.exp(2j * np.pi * cfo_hz * kk / fs).astype(np.complex64)
    pw = np.mean(np.abs(x[np.abs(x) > 0]) ** 2); nv = 10 ** (-snr_db / 10) * pw
    x = x + np.sqrt(nv / 2) * (rng.standard_normal(n) + 1j * rng.standard_normal(n))
    truth = {"c_start_s": np.array(c_starts), "label_gps_ns": tai0_sec * 10 ** 9 + ns0, "frames": k}
    return x.astype(np.complex64), truth


if __name__ == "__main__":
    import sys
    if "--selftest" in sys.argv:
        rng = np.random.default_rng(1218); fs = 6e6
        x, tr = synth_labelled_stream(fs, 1.0, 0.0512, 1_800_000_000, 123_456_789, rng, snr_db=12.0, cfo_hz=750.0)
        from bbgad_atsc3 import to_bs_rate, grid_fit
        marks = B.find_bootstraps(to_bs_rate(x, fs), thr=100.0); fit = grid_fit(marks)
        rep = label_for_mark(lambda lo, hi: x[lo:hi], fs, fit, marks, 12)
        print({k: v for k, v in rep.items() if k != "frames"}, "truth", tr["label_gps_ns"], "frames", [(f["k"], f["l1b_crc"], f["l1d_crc"]) for f in rep["frames"]])
        assert rep["label_gps_ns"] == tr["label_gps_ns"], (rep["label_gps_ns"], tr["label_gps_ns"])
        print("atsc3_label selftest OK")
