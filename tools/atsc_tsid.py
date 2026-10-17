#!/usr/bin/env python3
"""Decode an ATSC 1.0 (8-VSB) capture far enough to read WHO is transmitting: the TSID from the MPEG PAT,
and the PSIP TVCT's short names and major.minor channels (Survey, 2026-10-17).

Why: a pilot at the right frequency says SOME station is on that RF channel; it does not say which one.
The TSID (and the TVCT) is the station's own identity in its own data, and it is the confirmation the
channel-by-market-listing identification lacks (RF30 has two licensed candidates).

Usage:
  atsc_tsid.py FILE --fs HZ --fc HZ --ch N [--fmt ci16|cf32|cu8] [--max-s S]
      FILE  complex IQ at sample rate fs, centred at fc; must cover the 6 MHz channel (fs >= ~7 MS/s)
  atsc_tsid.py --selftest

Chain (A/53 Part 2:2011, doclib A53-Part-2-2011; section numbers below):
  pilot -> DC and phase-locked; resample to 2 x symbol rate; real part; RRC matched filter;
  PN511 field-sync correlation (zero-stuffed template) -> field starts (sub-sample) -> symbol instants by
  interpolation between successive field syncs; per-field 255-tap least-squares equaliser trained on segment
  sync + PN511, then decision-directed; SOFT-DECISION VITERBI over the 12 interleaved 4-state encoders (trellis
  z0[n] = x1[n-1] ^ z0[n-2], MEASURED on WLS RF22), differential decode of X2; 12-encoder intrasegment
  de-interleave (5.2.4, Table 5.2); 52-branch convolutional byte de-interleave (5.2.3); RS(207,187) t=10 (5.2.2);
  de-randomise (5.2.1; one register clock per byte, MEASURED on RF22); MPEG-TS sections with CRC32.
THRESHOLD (simulator): every RS block valid down to 14 dB in-band SNR with Viterbi (hard decisions needed ~20).
CONFIRMED ON AIR 2026-10-17 (X310, DB8e): TSIDs 1117/1003/1011/1013/1005/1031 on RF21/22/23/24/19/35 = WJYS,
  WLS-TV, WCIU-TV, WFLD, WGN-TV, WGBO-DT, each equal to the licensee TSID RabbitEars lists.
ORACLES (each layer is checked by the next, so a wrong mapping cannot produce a plausible answer):
  RS syndromes are zero only if the trellis/interleaver mapping is right; the CRC32 of a PAT/TVCT
  section is right only if the de-randomiser is right.  The script reports the RS-valid fraction and
  the CRC result beside every identity it prints.
"""
import sys, os, argparse, json
from fractions import Fraction
import numpy as np
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 4.5e6 * 684 / 286                 # 10.762238 Msym/s (A/53 Part 2, 5.1)
PILOT_OFFSET = 309440.559              # pilot above the lower channel edge
SEG, NSEG = 832, 313                   # symbols per segment, segments per field
NDATA = 312 * 828                      # data symbols per field
LEVELS = np.array([-7, -5, -3, -1, 1, 3, 5, 7], float)

def channel_edge(ch):
    if 14 <= ch <= 36: return (470 + 6 * (ch - 14)) * 1e6
    if 7 <= ch <= 13: return (174 + 6 * (ch - 7)) * 1e6
    raise ValueError(ch)

# ---------------------------------------------------------------- GF(256) and RS(207,187), 5.2.2
PRIM = 0x11D                            # x^8 + x^4 + x^3 + x^2 + 1
EXP = np.zeros(512, np.int32); LOG = np.full(256, -1, np.int32)
_v = 1
for _i in range(255):
    EXP[_i] = _v; LOG[_v] = _i; _v <<= 1
    if _v & 0x100: _v ^= PRIM
EXP[255:510] = EXP[:255]
def gmul(a, b): return 0 if a == 0 or b == 0 else int(EXP[LOG[a] + LOG[b]])
def ginv(a): return int(EXP[255 - LOG[a]])
NPAR, NRS = 20, 207
GEN = [1]                               # prod_{i=0}^{19} (x + alpha^i)
for _i in range(NPAR):
    nxt = GEN + [0]
    for j in range(len(GEN)): nxt[j + 1] ^= gmul(GEN[j], int(EXP[_i]))
    GEN = nxt

def rs_encode(msg):
    msg = list(msg); rem = [0] * NPAR
    for m in msg:
        f = m ^ rem[0]; rem = rem[1:] + [0]
        if f:
            for j in range(NPAR): rem[j] ^= gmul(GEN[j + 1], f)
    return bytes(msg + rem)

_POW = (np.arange(NPAR)[:, None] * np.arange(NRS - 1, -1, -1)[None, :]) % 255   # alpha^(i*(206-j))
def rs_syndromes(blocks):
    """blocks: (n, 207) uint8 -> (n, 20) syndromes, vectorised."""
    b = blocks.astype(np.int32); lg = LOG[b]
    out = np.zeros((b.shape[0], NPAR), np.int32)
    for i in range(NPAR):
        t = np.where(lg >= 0, EXP[(lg + _POW[i]) % 255], 0)
        out[:, i] = np.bitwise_xor.reduce(t, axis=1)
    return out

def rs_correct(block, synd):
    """Berlekamp-Massey + Chien + Forney on one block.  Returns corrected bytes or None."""
    S = [int(s) for s in synd]
    C, B, L, m, bb = [1], [1], 0, 1, 1
    for n in range(NPAR):
        d = S[n]
        for i in range(1, L + 1): d ^= gmul(C[i], S[n - i]) if i < len(C) else 0
        if d == 0: m += 1; continue
        T = C[:]; coef = gmul(d, ginv(bb))
        C = C + [0] * (len(B) + m - len(C))
        for i in range(len(B)): C[i + m] ^= gmul(coef, B[i])
        if 2 * L <= n: L, B, bb, m = n + 1 - L, T, d, 1
        else: m += 1
    C = C[:L + 1]
    if L > NPAR // 2: return None
    pos = []                                                  # Chien: position j has locator X = alpha^(206-j)
    for j in range(NRS):
        xinv = int(EXP[(255 - (NRS - 1 - j)) % 255]); v = 0; p = 1
        for c in C: v ^= gmul(c, p); p = gmul(p, xinv)
        if v == 0: pos.append(j)
    if len(pos) != L: return None
    Om = [0] * NPAR                                           # Omega = S(x) C(x) mod x^20
    for i in range(NPAR):
        for k in range(min(i, L) + 1): Om[i] ^= gmul(C[k], S[i - k])
    dC = [C[i] if i % 2 else 0 for i in range(1, len(C))]     # formal derivative
    out = bytearray(block)
    for j in pos:
        X = int(EXP[(NRS - 1 - j) % 255]); xinv = ginv(X)
        num = 0; p = 1
        for o in Om: num ^= gmul(o, p); p = gmul(p, xinv)
        den = 0; p = 1
        for c in dC: den ^= gmul(c, p); p = gmul(p, xinv)
        if den == 0: return None
        out[j] ^= gmul(X, gmul(num, ginv(den)))               # b = 0 (roots alpha^0..alpha^19)
    return bytes(out)

# ---------------------------------------------------------------- randomiser, 5.2.1
def randomizer_keystream(n=312 * 187):
    """PRBS G = x^16+x^13+x^12+x^11+x^7+x^6+x^3+x+1, preload 0xF180 at each field start; one byte per data
    byte.  The register-to-output bit map is in a FIGURE of A/53, not its text: this follows the widely used
    Galois realisation (state 0x018F = 0xF180 bit-reversed, feedback mask 0xA638, output map below).  It is
    VERIFIED ONLY BY THE TS CRC32: a wrong map cannot produce a valid PAT/TVCT CRC."""
    st, out = 0x018F, np.zeros(n, np.uint8)
    omap = [(0x8000, 0x01), (0x2000, 0x02), (0x1000, 0x04), (0x0200, 0x08), (0x0020, 0x10), (0x0010, 0x20), (0x0008, 0x40), (0x0004, 0x80)]
    for k in range(n):
        o = 0
        for m, b in omap:
            if st & m: o |= b
        out[k] = o
        st = (((st ^ 0xA638) >> 1) | 0x8000) if st & 1 else (st >> 1)   # ONE clock per byte: this Galois form
    return out                                                              # yields a whole byte per clock
KEY = None

# ---------------------------------------------------------------- byte <-> symbol maps, 5.2.4 Table 5.2
def symbol_map():
    """For each data symbol t (0..NDATA-1) of a field: (field byte index, dibit 0..3 = bits (7,6)..(1,0),
    trellis encoder).  Byte index counts the 312*207 interleaved bytes of the field."""
    t = np.arange(NDATA); s, k = t // 828, t % 828
    enc = (k + 4 * s) % 12
    G = t // 48; sG = (48 * G) // 828
    byte = 12 * G + (enc - 4 * sG) % 12
    dib = (t // 12) % 4
    return byte, dib, enc
BYTE_OF, DIBIT_OF, ENC_OF = symbol_map()

def _check_table52():
    """Entries copied from A/53 Part 2 Table 5.2: (segment, symbol, encoder, byte, bits-pair index)."""
    rows = [(0, 0, 0, 0, 0), (0, 12, 0, 0, 1), (0, 48, 0, 12, 0), (0, 816, 0, 204, 0), (0, 827, 11, 215, 0),
            (1, 0, 4, 208, 1), (1, 8, 0, 204, 1), (1, 24, 4, 208, 3), (1, 36, 4, 216, 0), (1, 47, 3, 227, 0),
            (1, 815, 3, 419, 0), (1, 816, 4, 408, 1), (2, 0, 8, 412, 2), (2, 4, 0, 416, 2), (2, 24, 8, 420, 0),
            (2, 36, 8, 420, 1), (2, 816, 8, 612, 2), (3, 0, 0, 616, 3), (3, 8, 8, 612, 3), (3, 12, 0, 624, 0),
            (3, 24, 0, 624, 1), (3, 816, 0, 816, 3), (3, 827, 11, 827, 3), (4, 0, 4, 828, 0)]
    for s, k, e, b, d in rows:
        t = 828 * s + k
        assert (ENC_OF[t], BYTE_OF[t], DIBIT_OF[t]) == (e, b, d), (s, k, (ENC_OF[t], BYTE_OF[t], DIBIT_OF[t]), (e, b, d))
    assert np.bincount(BYTE_OF, minlength=312 * 207).min() == 4      # every byte exactly 4 dibits
    return len(rows)

# convolutional byte interleaver, B=52, M=4 (5.2.3): stream position m -> transmitted position m + 208*(m mod 52)
def deinterleave(R):
    """R: continuous received byte stream starting at a field's first data byte.  Returns O (shorter)."""
    m = np.arange(len(R) - 208 * 51)
    return R[m + 208 * (m % 52)]
def interleave(O, seed=None):
    """Slots that would carry the PREVIOUS field's bytes are filled at random when seed is given (as in a live
    stream).  Left at zero they make a ~1.6 ms run of the lowest levels whose mean cancels the pilot (selftest)."""
    n = len(O)
    R = np.zeros(n + 208 * 51, np.uint8) if seed is None else np.random.default_rng(seed).integers(0, 256, n + 208 * 51, dtype=np.uint8)
    m = np.arange(n); R[m + 208 * (m % 52)] = O
    return R

# ---------------------------------------------------------------- field sync, 5.3.2
def pn511():
    b = np.array([int(c) for c in open(os.path.join(HERE, "pn511_lit.txt")).read().strip()])
    assert b.size == 511
    return np.where(b == 1, 5.0, -5.0)
SEGSYNC = np.array([5, -5, -5, 5], float)

# ---------------------------------------------------------------- transmitter (selftest only)
def ts_packet(pid, payload, pusi=False, cc=0):
    h = bytes([0x47, (0x40 if pusi else 0) | (pid >> 8), pid & 0xFF, 0x10 | (cc & 15)])
    return h + payload + b"\xff" * (184 - len(payload))
def crc32_mpeg(data):
    c = 0xFFFFFFFF
    for byte in data:
        c ^= byte << 24
        for _ in range(8): c = ((c << 1) ^ 0x04C11DB7) & 0xFFFFFFFF if c & 0x80000000 else (c << 1) & 0xFFFFFFFF
    return c
def section(table_id, ext, body, private=False):
    L = 5 + len(body) + 4
    s = bytes([table_id, 0xB0 | (0x40 if private else 0) | (L >> 8), L & 0xFF, ext >> 8, ext & 0xFF, 0xC1, 0, 0]) + body
    return s + crc32_mpeg(s).to_bytes(4, "big")
def make_pat(tsid): return section(0x00, tsid, bytes([0, 1, 0xE0 | 0x00, 0x30]))
def make_tvct(tsid, chans):
    body = bytes([0, len(chans)])
    for name, maj, mnr, ctsid, prog in chans:
        nm = name.encode("utf-16-be")[:14].ljust(14, b"\x00")
        v = (0xF << 20) | (maj << 10) | mnr
        body += nm + v.to_bytes(3, "big") + bytes([4]) + (0).to_bytes(4, "big") + ctsid.to_bytes(2, "big") + prog.to_bytes(2, "big") \
                + (0x0D02).to_bytes(2, "big") + (1).to_bytes(2, "big") + (0xFC00).to_bytes(2, "big")
    body += (0xFC00).to_bytes(2, "big")
    return section(0xC8, tsid, body, private=True)

def tx_bytes(nfields, tsid, chans, seed=0):
    """Interleaved, RS-coded field byte streams for nfields fields (data segments only)."""
    rng = np.random.default_rng(seed)
    pat, tvct = make_pat(tsid), make_tvct(tsid, chans)
    pkts, cc = [], {}
    for f in range(nfields):
        for s in range(312):
            if s % 50 == 0: pid, sec = 0x0000, pat
            elif s % 50 == 25: pid, sec = 0x1FFB, tvct
            else: pid, sec = 0x1FFF, None
            c = cc.get(pid, 0); cc[pid] = c + 1
            if sec is None: pkts.append(ts_packet(pid, bytes(rng.integers(0, 256, 184, dtype=np.uint8)), cc=c))
            else: pkts.append(ts_packet(pid, b"\x00" + sec, pusi=True, cc=c))
    data = np.frombuffer(b"".join(p[1:] for p in pkts), np.uint8).reshape(nfields, 312 * 187)
    data = data ^ randomizer_keystream()[None, :]
    rs = np.frombuffer(b"".join(rs_encode(data[f, s * 187:(s + 1) * 187]) for f in range(nfields) for s in range(312)), np.uint8)
    return interleave(rs, seed=seed + 99)[:nfields * 312 * 207]

def tx_symbols(nfields, tsid, chans, seed=0):
    R = tx_bytes(nfields, tsid, chans, seed)
    pn = pn511(); sym = []
    z2prev = np.zeros(12, int); st = np.zeros((12, 2), int)
    for f in range(nfields):
        fb = R[f * 312 * 207:(f + 1) * 312 * 207]
        dibit = (fb[BYTE_OF] >> (6 - 2 * DIBIT_OF)) & 3
        x2, x1 = dibit >> 1, dibit & 1
        z = np.zeros(NDATA, int)
        for t in range(NDATA):                                  # differential + 4-state feedback encoder, Fig 5.6
            e = ENC_OF[t]
            z2 = x2[t] ^ z2prev[e]; z2prev[e] = z2
            a, b = st[e]; z0 = a; st[e] = (x1[t] ^ b, a)         # MEASURED on WLS RF22: z0[n] = x1[n-1] ^ z0[n-2]
            z[t] = (z2 << 2) | (x1[t] << 1) | z0
        data = LEVELS[z].reshape(312, 828)
        fsync = np.concatenate([SEGSYNC, pn, np.zeros(SEG - 4 - 511)])
        fsync[515:] = np.random.default_rng(f).choice([-5.0, 5.0], SEG - 515)
        sym.append(fsync)
        for s in range(312): sym.append(np.concatenate([SEGSYNC, data[s]]))
    return np.concatenate(sym)

def vsb_filter(fs, span=64):
    """The 8-VSB shaping filter at sample rate fs: a root-raised-cosine for symbol rate Sr/2 (alpha 0.1152, so
    0.31 MHz roll-offs) shifted up by Sr/4 -- the band runs 0..5.38 MHz above the carrier, as in A/53 Fig 5.13."""
    sps = fs / (SR / 2); n = int(span * sps)
    t = np.arange(-n, n + 1) / sps
    return rrc_t(0.1152, t) * np.exp(1j * 2 * np.pi * (SR / 4) / fs * np.arange(-n, n + 1))

def rrc_t(alpha, t):
    h = np.zeros_like(t)
    for i, x in enumerate(t):
        if abs(x) < 1e-9: h[i] = 1 - alpha + 4 * alpha / np.pi
        elif abs(abs(x) - 1 / (4 * alpha)) < 1e-9:
            h[i] = alpha / np.sqrt(2) * ((1 + 2 / np.pi) * np.sin(np.pi / (4 * alpha)) + (1 - 2 / np.pi) * np.cos(np.pi / (4 * alpha)))
        else: h[i] = (np.sin(np.pi * x * (1 - alpha)) + 4 * alpha * x * np.cos(np.pi * x * (1 + alpha))) / (np.pi * x * (1 - (4 * alpha * x) ** 2))
    return h / np.sqrt(np.sum(h ** 2))

def rrc(alpha, sps, span):
    t = np.arange(-span * sps, span * sps + 1) / sps
    h = np.zeros_like(t)
    for i, x in enumerate(t):
        if abs(x) < 1e-9: h[i] = 1 - alpha + 4 * alpha / np.pi
        elif abs(abs(x) - 1 / (4 * alpha)) < 1e-9:
            h[i] = alpha / np.sqrt(2) * ((1 + 2 / np.pi) * np.sin(np.pi / (4 * alpha)) + (1 - 2 / np.pi) * np.cos(np.pi / (4 * alpha)))
        else: h[i] = (np.sin(np.pi * x * (1 - alpha)) + 4 * alpha * x * np.cos(np.pi * x * (1 + alpha))) / (np.pi * x * (1 - (4 * alpha * x) ** 2))
    return h / np.sqrt(np.sum(h ** 2))

def tx_iq(sym, fs, f_off, eps_rx, snr_db, echo=(0.0, 0), seed=1):
    """8-VSB complex baseband at fs: pilot (1.25) at f_off from the capture centre, a receiver clock FAST by
    eps_rx (more samples per symbol), AWGN at snr_db over the signal, plus an echo (gain, delay in symbols)."""
    sps = 4
    up = np.zeros(len(sym) * sps); up[::sps] = sym + 1.25
    x = signal.fftconvolve(up, vsb_filter(sps * SR))         # VSB: RRC at Sr/2, shifted up by Sr/4; carrier at 0
    if echo[0]: x = x + echo[0] * np.concatenate([np.zeros(echo[1] * sps), x[:-echo[1] * sps]])
    fs_tx = sps * SR
    x = x * np.exp(1j * 2 * np.pi * f_off * np.arange(len(x)) / fs_tx)   # shift BEFORE decimating, or the band aliases
    r = Fraction(fs * (1 + eps_rx) / fs_tx).limit_denominator(4000)
    y = signal.resample_poly(x, r.numerator, r.denominator)
    rng = np.random.default_rng(seed); p = np.mean(np.abs(y) ** 2)
    y = y + np.sqrt(p / 10 ** (snr_db / 10) / 2) * (rng.standard_normal(len(y)) + 1j * rng.standard_normal(len(y)))
    return y.astype(np.complex64)

# ---------------------------------------------------------------- receiver
def demod(x, fs, f_pilot_nom, log=print):
    """Complex IQ -> list of per-field symbol arrays (313*832, equalised, nominal levels) + diagnostics."""
    n = len(x); diag = {}
    # 1. pilot: coarse from an FFT within +-30 kHz of nominal, then a phase track
    N = 1 << int(np.floor(np.log2(min(n, 1 << 22))))
    X = np.abs(np.fft.fft(x[:N] * np.hanning(N))); f = np.fft.fftfreq(N, 1 / fs)
    w = np.abs(f - f_pilot_nom) < 30e3; k = np.flatnonzero(w)[np.argmax(X[w])]
    fp = f[k]; diag["pilot_hz_from_centre"] = float(fp); diag["pilot_offset_from_nominal_hz"] = float(fp - f_pilot_nom)
    # 2. resample to 2 x Sr FIRST (the capture is centred on the channel; shifting the pilot to DC at the capture
    #    rate would push the band's top past Nyquist), then pilot -> DC with a ~2 kHz phase track
    r = Fraction(2 * SR / fs).limit_denominator(4000)
    z = signal.resample_poly(x, r.numerator, r.denominator)
    fs2 = fs * r.numerator / r.denominator
    y = z * np.exp(-1j * 2 * np.pi * fp * np.arange(len(z)) / fs2)
    L = int(fs2 / 2e3)
    cs = np.concatenate([[0], np.cumsum(y)]); lp = np.empty_like(y)       # O(n) moving average (an L-tap lfilter
    lp[L - 1:] = (cs[L:] - cs[:-L]) / L; lp[:L - 1] = cs[1:L] / np.arange(1, L)   # was ~1e11 MACs per channel)
    ph = np.unwrap(np.angle(lp)); ph = np.concatenate([ph[L // 2:], np.full(L // 2, ph[-1])])
    y = y * np.exp(-1j * ph)
    # matched VSB filter (RRC at Sr/2 shifted by Sr/4); the real part is the 8-level PAM
    pam = np.real(signal.fftconvolve(y, vsb_filter(fs2), mode="same"))
    # 3. field syncs: correlate with PN511 at 2 sps
    tmpl = np.zeros(2 * 511); tmpl[::2] = pn511()          # zero-stuffed: a repeated-chip template peaks HALF A SAMPLE early
    c = signal.fftconvolve(pam - np.mean(pam), tmpl[::-1], mode="valid")
    per = SEG * NSEG * 2 * (fs2 / (2 * SR))
    pk = []
    i0 = int(np.argmax(np.abs(c[:int(per * 1.05)])))
    while i0 < len(c):
        lo, hi = max(0, i0 - 40), min(len(c), i0 + 40)
        j = lo + int(np.argmax(np.abs(c[lo:hi])))
        if 1 <= j < len(c) - 1:
            a, b_, d = np.abs(c[j - 1:j + 2]); frac = 0.5 * (a - d) / (a - 2 * b_ + d) if (a - 2 * b_ + d) != 0 else 0
        else: frac = 0
        pk.append((j + frac, np.sign(c[j]), float(np.abs(c[j]) / (np.median(np.abs(c[lo:hi])) + 1e-12))))
        i0 = int(round(j + frac + per))
    pk = [p for p in pk if p[2] > 3]
    if pk:                                                   # a real field sync is as strong as its neighbours
        hmed = np.median([abs(c[int(round(p[0]))]) for p in pk])
        pk = [p for p in pk if abs(c[int(round(p[0]))]) > 0.5 * hmed]
    runs, cur = [], pk[:1]                                   # keep the longest run of CONSECUTIVE fields:
    for p in pk[1:]:                                         # the byte de-interleaver needs an unbroken stream
        if abs((p[0] - cur[-1][0]) - per) < 0.01 * per: cur.append(p)
        else: runs.append(cur); cur = [p]
    runs.append(cur); pk = max(runs, key=len) if pk else []
    diag["fields_found"] = len(pk)
    if len(pk) < 2: return [], diag
    starts = np.array([p[0] for p in pk]) - 8                # PN511 begins at symbol 4 = sample 8
    diag["field_starts"] = [round(float(v), 2) for v in starts]; diag["sync_peak_over_local"] = [round(p[2], 1) for p in pk]
    T = np.diff(starts) / (SEG * NSEG)                       # samples per symbol, per field
    diag["rx_clock_ppm"] = float((np.median(T) / (fs2 / SR) - 1) * 1e6)   # + = receiver clock fast
    pol = np.sign(np.median([p[1] for p in pk]))
    fields = []
    for i in range(len(starts) - 1):
        idx = starts[i] + np.arange(SEG * NSEG) * T[i]
        sym = interp(pam, idx) * pol
        fields.append(sym)
    return fields, diag

def interp(x, idx, half=8):
    """Windowed-sinc fractional interpolation of x at real-valued indices idx."""
    i0 = np.floor(idx).astype(np.int64); fr = idx - i0
    out = np.zeros(len(idx))
    for k in range(-half + 1, half + 1):
        j = np.clip(i0 + k, 0, len(x) - 1); d = k - fr
        w = np.sinc(d) * (0.5 + 0.5 * np.cos(np.pi * d / half))
        out += x[j] * w
    return out

def equalise(sym, ntap=255, iters=2, sub=25):
    """Least squares FIR + DC, trained on the field sync (segment sync + PN511) and every segment sync, then
    decision-directed on a 1-in-`sub` subsample of the data.  Windows are built only for the rows being fitted and
    the filter is APPLIED by convolution, so 255 taps (+-12 us of echo; RF19 needed it, 19.2 -> 23.1 dB) cost no
    full-field design matrix.  Returns equalised symbols (nominal levels) and the decision-residual rms."""
    ref = np.full(len(sym), np.nan)
    ref[:4] = SEGSYNC; ref[4:515] = pn511()
    for s in range(1, NSEG): ref[s * SEG:s * SEG + 4] = SEGSYNC
    half = ntap // 2
    pad = np.concatenate([np.zeros(half), sym, np.zeros(half)])
    W = np.lib.stride_tricks.sliding_window_view(pad, ntap)
    def design(rows): return np.hstack([W[rows], np.ones((len(rows), 1))])
    def apply(w): return np.convolve(sym, w[:ntap][::-1], mode="same") + w[ntap]
    known = np.flatnonzero(~np.isnan(ref))
    w = np.linalg.lstsq(design(known), ref[known], rcond=None)[0]
    rows = np.union1d(known, np.arange(0, len(sym), sub))
    M = design(rows)
    for _ in range(iters):
        eq = apply(w)
        dec = ref.copy(); u = np.isnan(dec)
        dec[u] = LEVELS[np.clip(np.round((eq[u] + 7) / 2), 0, 7).astype(int)]
        w = np.linalg.lstsq(M, dec[rows], rcond=None)[0]
    eq = apply(w)
    dec = LEVELS[np.clip(np.round((eq + 7) / 2), 0, 7).astype(int)]
    datam = np.ones(len(sym), bool); datam[:SEG] = False
    for s in range(1, NSEG): datam[s * SEG:s * SEG + 4] = False
    rms = float(np.sqrt(np.mean((eq[datam] - dec[datam]) ** 2)))
    return eq, rms

def viterbi_z(d):
    """Soft-decision Viterbi over the 12 interleaved 4-state encoders (5.2.4).  d: equalised DATA symbols of
    consecutive fields in transmission order.  Trellis MEASURED on WLS RF22 (100 %): per encoder
    z0[n] = x1[n-1] ^ z0[n-2], i.e. state (a, b) emits z0 = a and moves to (x1 ^ b, a); z1 = x1; z2 is the uncoded
    parallel branch (the nearer of the two levels).  Returns (z2, z1) per symbol.  ~5 dB better than slicing."""
    enc = np.tile(ENC_OF, len(d) // NDATA)
    T = len(d) // 12
    R = np.zeros((12, T))
    for e in range(12): R[e] = d[enc == e][:T]
    INF = 1e18
    pm = np.zeros((12, 4)); pm[:, 1:] = 0.0                     # unknown start state
    back = np.zeros((T, 12, 4), np.uint8)                       # chosen predecessor b (0/1)
    z2c = np.zeros((T, 12, 4), np.uint8)                        # z2 decision on the surviving branch into s'
    # into s' = (a', b'): predecessors s = (b', b) for b in {0,1}, with x1 = a' ^ b; branch emits z1 = x1, z0 = b'
    for t in range(T):
        r = R[:, t][:, None]
        new = np.empty((12, 4)); 
        for sp in range(4):
            ap, bp = sp >> 1, sp & 1
            best = None
            for b in (0, 1):
                s0 = (bp << 1) | b; x1 = ap ^ b
                l0 = LEVELS[(0 << 2) | (x1 << 1) | bp]; l1 = LEVELS[(1 << 2) | (x1 << 1) | bp]
                m0 = (r[:, 0] - l0) ** 2; m1 = (r[:, 0] - l1) ** 2
                m = np.minimum(m0, m1) + pm[:, s0]
                if best is None: best, bb, zz = m, np.zeros(12, np.uint8), (m1 < m0).astype(np.uint8)
                else:
                    take = m < best
                    best = np.where(take, m, best); bb = np.where(take, 1, bb); zz = np.where(take, (m1 < m0), zz).astype(np.uint8)
            new[:, sp] = best; back[t, :, sp] = bb; z2c[t, :, sp] = zz
        pm = new - new.min(axis=1, keepdims=True)
    z1o = np.zeros((12, T), np.uint8); z2o = np.zeros((12, T), np.uint8)
    s_ = pm.argmin(axis=1)
    idx = np.arange(12)
    for t in range(T - 1, -1, -1):
        ap, bp = s_ >> 1, s_ & 1
        b = back[t, idx, s_]
        z1o[:, t] = ap ^ b; z2o[:, t] = z2c[t, idx, s_]
        s_ = (bp << 1) | b
    Z2 = np.zeros(len(d), np.uint8); Z1 = np.zeros(len(d), np.uint8)
    for e in range(12):
        m = np.flatnonzero(enc == e)[:T]; Z2[m] = z2o[e]; Z1[m] = z1o[e]
    return Z2, Z1

def fields_to_bytes(fields_eq, soft=True):
    """Trellis inversion (Viterbi when soft, else per-symbol slicing) + intrasegment de-interleave -> continuous
    interleaved byte stream."""
    z2prev = np.zeros(12, np.int64); out = []
    D = [eq.reshape(NSEG, SEG)[1:, 4:].ravel() for eq in fields_eq]
    if soft and D:
        Z2a, Z1a = viterbi_z(np.concatenate(D))
    for fi, d in enumerate(D):
        if soft:
            z2 = Z2a[fi * NDATA:(fi + 1) * NDATA].astype(np.int64); z1 = Z1a[fi * NDATA:(fi + 1) * NDATA].astype(np.int64)
        else:
            lev = np.clip(np.round((d + 7) / 2), 0, 7).astype(np.int64)
            z2, z1 = lev >> 2, (lev >> 1) & 1
        x2 = np.zeros(NDATA, np.int64)
        for e in range(12):                                   # previous Z2 of the same encoder (12-symbol delay)
            m = np.flatnonzero(ENC_OF == e); zz = z2[m]
            prev = np.concatenate([[z2prev[e]], zz[:-1]]); x2[m] = zz ^ prev; z2prev[e] = zz[-1]
        dib = (x2 << 1) | z1
        b = np.zeros(312 * 207, np.int64)
        np.add.at(b, BYTE_OF, dib << (6 - 2 * DIBIT_OF))
        out.append(b.astype(np.uint8))
    return np.concatenate(out) if out else np.zeros(0, np.uint8)

def bytes_to_packets(R, nfields):
    """De-interleave, RS-decode, de-randomise -> list of (field, segment, ok, 188-byte TS packet)."""
    global KEY
    if KEY is None: KEY = randomizer_keystream()
    O = deinterleave(R)
    nf = len(O) // (312 * 207)
    blocks = O[:nf * 312 * 207].reshape(-1, 207)
    S = rs_syndromes(blocks)
    res, stats = [], {"blocks": len(blocks), "clean": 0, "corrected": 0, "failed": 0}
    for i, blk in enumerate(blocks):
        if i == 300 and stats["clean"] + stats["corrected"] == 0:           # below threshold: stop paying for BM
            stats["aborted_after"] = 300; break
        if not S[i].any(): good = bytes(blk); stats["clean"] += 1
        else:
            good = rs_correct(bytes(blk), S[i])
            if good is not None and not rs_syndromes(np.frombuffer(good, np.uint8)[None, :]).any(): stats["corrected"] += 1
            else: good = None; stats["failed"] += 1
        f, s = divmod(i, 312)
        if good is None: res.append((f, s, False, None)); continue
        payload = np.frombuffer(good[:187], np.uint8) ^ KEY[s * 187:(s + 1) * 187]
        res.append((f, s, True, b"\x47" + payload.tobytes()))
    return res, stats

def parse_sections(packets):
    """Reassemble PSI sections on PID 0 (PAT) and 0x1FFB (PSIP); return dict of decoded tables with CRC flags."""
    buf, out = {}, {"pat": [], "tvct": [], "pids": {}}
    for f, s, ok, p in packets:
        if not ok: continue
        pid = ((p[1] & 0x1F) << 8) | p[2]; out["pids"][pid] = out["pids"].get(pid, 0) + 1
        if pid not in (0x0000, 0x1FFB): continue
        afc = (p[3] >> 4) & 3; pay = p[4:]
        if afc == 3: pay = pay[1 + pay[0]:]
        elif afc != 1: continue
        if p[1] & 0x40:
            ptr = pay[0]
            if pid in buf and ptr: buf[pid] += pay[1:1 + ptr]; _emit(pid, buf[pid], out)
            buf[pid] = bytearray(pay[1 + ptr:])
        elif pid in buf: buf[pid] += pay
        if pid in buf: _emit(pid, buf[pid], out, keep=True)
    return out

def _emit(pid, b, out, keep=False):
    while len(b) >= 3 and b[0] != 0xFF:
        L = ((b[1] & 0x0F) << 8) | b[2]
        if len(b) < 3 + L: return
        sec = bytes(b[:3 + L]); del b[:3 + L]
        crc_ok = crc32_mpeg(sec[:-4]) == int.from_bytes(sec[-4:], "big")
        tid = sec[0]; ext = (sec[3] << 8) | sec[4]
        if pid == 0 and tid == 0x00: out["pat"].append({"tsid": ext, "crc_ok": crc_ok})
        elif tid == 0xC8 and len(sec) > 10:
            n = sec[9]; p = 10; ch = []
            for _ in range(n):
                if p + 32 > len(sec) - 4: break
                name = sec[p:p + 14].decode("utf-16-be", "replace").rstrip("\x00 ")
                v = int.from_bytes(sec[p + 14:p + 17], "big"); maj, mnr = (v >> 10) & 0x3FF, v & 0x3FF
                ctsid = int.from_bytes(sec[p + 22:p + 24], "big")
                dl = int.from_bytes(sec[p + 30:p + 32], "big") & 0x3FF
                ch.append({"name": name, "major": maj, "minor": mnr, "channel_tsid": ctsid}); p += 32 + dl
            out["tvct"].append({"tsid": ext, "crc_ok": crc_ok, "channels": ch})

def decode(x, fs, fc, ch, log=print):
    fpn = channel_edge(ch) + PILOT_OFFSET - fc
    fields, diag = demod(x, fs, fpn, log)
    eqs, rmss = [], []
    for s in fields:
        e, r = equalise(s); eqs.append(e); rmss.append(r)
    diag["eq_rms_per_field"] = [round(r, 3) for r in rmss]
    R = fields_to_bytes(eqs)
    if len(R) < 312 * 207 * 2:
        diag["note"] = "fewer than 2 fields -- capture too short for the 52-segment de-interleaver"; return diag, {}
    pk, st = bytes_to_packets(R, len(eqs)); diag["rs"] = st
    tabs = parse_sections(pk)
    return diag, tabs

def summarise(tabs):
    pats = [p for p in tabs.get("pat", []) if p["crc_ok"]]
    tv = [t for t in tabs.get("tvct", []) if t["crc_ok"]]
    out = {"pat_tsid_crc_ok": sorted({p["tsid"] for p in pats}), "pat_sections_crc_ok": len(pats),
           "pat_sections_crc_bad": len(tabs.get("pat", [])) - len(pats), "tvct_crc_ok": len(tv)}
    if tv:
        out["tvct_tsid"] = sorted({t["tsid"] for t in tv})
        out["channels"] = sorted({(c["major"], c["minor"], c["name"], c["channel_tsid"]) for t in tv for c in t["channels"]})
    out["top_pids"] = sorted(tabs.get("pids", {}).items(), key=lambda kv: -kv[1])[:8]
    return out

def load(path, fmt):
    if fmt == "cf32": return np.fromfile(path, np.complex64)
    if fmt == "ci16":
        a = np.fromfile(path, np.int16).astype(np.float32); return (a[0::2] + 1j * a[1::2]).astype(np.complex64)
    if fmt == "cu8":
        a = np.fromfile(path, np.uint8).astype(np.float32) - 127.5; return (a[0::2] + 1j * a[1::2]).astype(np.complex64)
    raise ValueError(fmt)

def selftest():
    n = _check_table52(); print(f"Table 5.2: {n} entries match the symbol map")
    m = np.random.default_rng(3).integers(0, 256, 5000, dtype=np.uint8)
    assert np.array_equal(deinterleave(interleave(m))[:len(m) - 208 * 51], m[:len(m) - 208 * 51]); print("byte interleaver round-trips")
    msg = bytes(range(187)); cw = bytearray(rs_encode(msg))
    assert not rs_syndromes(np.frombuffer(bytes(cw), np.uint8)[None, :]).any()
    for j in (0, 17, 50, 99, 120, 150, 186, 190, 200, 206): cw[j] ^= (j * 37 + 11) & 0xFF or 1
    fixed = rs_correct(bytes(cw), rs_syndromes(np.frombuffer(bytes(cw), np.uint8)[None, :])[0])
    assert fixed is not None and fixed[:187] == msg; print("RS(207,187) corrects 10 byte errors")
    tsid, chans = 0x2373, [("WMEU-CD", 48, 1, 0x2373, 1), ("TEST 2", 48, 2, 0x2373, 2)]
    nf = 4; sym = tx_symbols(nf, tsid, chans)
    fs = 8e6; pil = PILOT_OFFSET - 3e6 + 1.7e3     # capture centred on the channel: pilot at -2.69 MHz (+1.7 kHz offset)
    for snr, eps, echo in ((30, 0, (0.0, 0)), (24, 23e-6, (0.25, 7))):
        x = tx_iq(sym, fs, pil, eps, snr, echo)
        fields, diag = demod(x, fs, pil, print)
        eqs = [equalise(s)[0] for s in fields]
        R = fields_to_bytes(eqs); pk, st = bytes_to_packets(R, len(eqs)); tabs = parse_sections(pk); sm = summarise(tabs)
        print(f"  snr {snr} dB eps {eps*1e6:+.0f} ppm echo {echo}: fields {diag['fields_found']} rx_clock {diag.get('rx_clock_ppm', float('nan')):+.1f} ppm  RS {st}  -> {sm['pat_tsid_crc_ok']} tvct {sm.get('channels')}")
        assert sm["pat_tsid_crc_ok"] == [tsid], sm
        realised = (float(Fraction(fs * (1 + eps) / (4 * SR)).limit_denominator(4000)) / (fs / (4 * SR)) - 1) * 1e6
        assert abs(diag["rx_clock_ppm"] - realised) < 0.5, (diag, realised)   # + = receiver fast; vs the RATIONAL ratio the simulator realised
        assert sm.get("channels") and sm["channels"][0][2] == "WMEU-CD", sm
    global KEY                                                # the CRC oracle must FIRE: a wrong de-randomiser
    good = KEY; KEY = good ^ np.uint8(0x01)                   # (one output bit flipped) must yield NO valid section
    sm_bad = summarise(parse_sections(bytes_to_packets(R, len(eqs))[0])); KEY = good
    assert not sm_bad["pat_tsid_crc_ok"] and not sm_bad["tvct_crc_ok"], sm_bad
    print("  negative control: one randomiser bit flipped -> 0 valid PAT/TVCT sections (the CRC oracle fires)")
    print("selftest OK -- synthetic 8-VSB through pilot, timing, equaliser, trellis, interleavers, RS, randomiser, PAT and TVCT CRC")

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("file", nargs="?"); ap.add_argument("--fs", type=float); ap.add_argument("--fc", type=float)
    ap.add_argument("--ch", type=int); ap.add_argument("--fmt", default="ci16"); ap.add_argument("--max-s", type=float, default=0.6)
    ap.add_argument("--selftest", action="store_true"); ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.selftest: return selftest()
    x = load(a.file, a.fmt)[:int(a.fs * a.max_s)]
    x = x - np.mean(x)
    diag, tabs = decode(x, a.fs, a.fc, a.ch)
    res = {"file": a.file, "ch": a.ch, "diag": diag, "result": summarise(tabs) if tabs else {}}
    print(json.dumps(res, indent=1, default=str))

if __name__ == "__main__":
    main()
