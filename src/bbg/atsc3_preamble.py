#!/usr/bin/env python3
"""ATSC 3.0 first preamble symbol -> L1-Basic, for preamble_structure 112 (32K FFT, GI 1024, DX 12, L1-Basic Mode 3).
Survey, 2026-11-11. Structure read from A/322 and drmpeg/gr-atsc3 (pilotgenerator, freqinterleaver, params); decoder
written here. The FIRST preamble symbol always uses the maximum carrier reduction (Cred 4: 26,113 carriers, 23,756 data
cells), so L1-Basic is decodable before L1-Basic says anything.

usage:  atsc3_preamble.py --selftest
        atsc3_preamble.py FILE.cf32 FS_HZ      (complex64 IQ centred on the channel; decodes every frame found)"""
import sys, json
import numpy as np
from math import gcd
from scipy.signal import resample_poly, oaconvolve
import atsc3_l1 as L1

FFT, GI, NCAR, NCAR_MAX, DXP = 32768, 1024, 26113, 27649, 12
FS_BS, FS_PHY = 6.144e6, 6.912e6
PR_BOOST, CP_BOOST = 10 ** (4.60 / 20), 10 ** (8.52 / 20)
CP32K = [int(v) for v in """236,316,356,412,668,716,868,1100,1228,1268,1340,1396,1876,1916,2140,2236,2548,2644,2716,2860,3004,3164,
3236,3436,3460,3700,3836,4028,4124,4132,4156,4316,4636,5012,5132,5140,5332,5372,5500,5524,5788,6004,6020,6092,6428,6452,6500,
6740,7244,7316,7372,7444,7772,7844,7924,8020,8164,8308,8332,8348,8788,8804,9116,9140,9292,9412,9436,9604,10076,10204,10340,10348,
10420,10660,10684,10708,11068,11132,11228,11356,11852,11860,11884,12044,12116,12164,12268,12316,12700,12772,12820,12988,13300,
13340,13564,13780,13868,14084,14308,14348,14660,14828,14876,14948,15332,15380,15484,15532,15604,15764,15788,15796,16292,16420,
16516,16580,16940,16964,16988,17228,17300,17308,17444,17572,18044,18212,18236,18356,18508,18532,18844,18860,19300,19316,19340,
19484,19628,19724,19804,19876,20204,20276,20332,20404,20908,21148,21196,21220,21556,21628,21644,21860,22124,22148,22276,22316,
22508,22516,22636,23012,23332,23492,23516,23524,23620,23812,23948,24188,24212,24412,24484,24644,24788,24932,25004,25100,25412,
25508,25732,25772,26252,26308,26380,26420,26548,26780,26932,26980,27236,27292,27332,27412""".replace("\n", "").split(",")]


def _prbs(n):
    sr, out = 0x1b, np.zeros(n, np.uint8)
    for i in range(n):
        b = (sr ^ (sr >> 1) ^ (sr >> 3) ^ (sr >> 4)) & 1
        out[i] = sr & 1; sr >>= 1
        if b: sr |= 0x1000
    return out


PRBS = _prbs(NCAR_MAX)
KIND = np.zeros(NCAR, np.uint8)                     # 0 data, 1 preamble pilot, 2 continual pilot
_sh = (NCAR_MAX - NCAR) // 2
for t in CP32K:
    if t > _sh and t - _sh < NCAR: KIND[t - _sh] = 2
KIND[np.arange(0, NCAR, DXP)] = 1
DATA = np.flatnonzero(KIND == 0); PIL = np.flatnonzero(KIND != 0)
PILVAL = np.where(PRBS[PIL] == 0, 1.0, -1.0) * np.where(KIND[PIL] == 1, PR_BOOST, CP_BOOST)
BIN = (np.arange(NCAR) - (NCAR - 1) // 2) % FFT    # carrier n -> FFT bin (carrier (NCAR-1)/2 at DC)


def _fi_hodd0(ncells=23756):
    """32K frequency-interleaver odd address sequence for preamble symbol 0 (lfsr2 initial state)."""
    pn_degree, pn_mask, logic, logic2 = 14, 0x3fff, [0, 1, 2, 12], [0, 1]
    perm = [7, 13, 3, 4, 9, 2, 12, 11, 1, 8, 10, 0, 5, 6]
    lfsr2 = (pn_mask << 1) | 1
    H, lfsr = [], 0
    for j in range(32768):
        if j < 2: lfsr = 0
        elif j == 2: lfsr = 1
        else:
            r = 0
            for k in logic: r ^= (lfsr >> k) & 1
            lfsr = ((lfsr & pn_mask) >> 1) | (r << (pn_degree - 1))
        a = 0
        for n in range(pn_degree): a |= ((lfsr >> n) & 1) << perm[n]
        a = (a + (j % 2) * 16384) ^ lfsr2
        if a < ncells: H.append(a)
    return np.array(H)


HODD0 = _fi_hodd0()


def set_ncar(n):
    """re-derive the carrier map for a first preamble symbol of n carriers (26113 = Cred 4 ... 27649 = Cred 0)."""
    global NCAR, KIND, DATA, PIL, PILVAL, BIN, HODD0
    NCAR = n
    KIND = np.zeros(NCAR, np.uint8); sh = (NCAR_MAX - NCAR) // 2
    for t in CP32K:
        if t > sh and t - sh < NCAR: KIND[t - sh] = 2
    KIND[np.arange(0, NCAR, DXP)] = 1
    DATA = np.flatnonzero(KIND == 0); PIL = np.flatnonzero(KIND != 0)
    PILVAL = np.where(PRBS[PIL] == 0, 1.0, -1.0) * np.where(KIND[PIL] == 1, PR_BOOST, CP_BOOST)
    BIN = (np.arange(NCAR) - (NCAR - 1) // 2) % FFT
    HODD0 = _fi_hodd0(len(DATA))
    return len(DATA)


# ---- bootstrap symbol 0 (full band) at 6.144 MS/s, for timing --------------------------------------------------
def bootstrap_sym0_A():
    nh = 749; k = np.arange(1499)
    z = np.exp(-1j * np.pi * 137 * k * (k + 1) / 1499)
    pn = 1 - 2 * L1_pn(0x019D, 2 * nh + 2)
    S = np.zeros(2048, complex)
    for kk in range(-nh, nh + 1):
        if kk == 0: continue
        S[kk % 2048] = z[kk + nh] * pn[nh + kk if kk < 0 else nh - kk]
    return np.fft.ifft(S)


def L1_pn(seed, n):
    s, out = seed, []
    for _ in range(n):
        o = s & 1; out.append(o)
        fb = bin(s & 0xC003).count("1") & 1
        s = (s >> 1) | (fb << 15)
    return np.array(out)


A0 = bootstrap_sym0_A()


def find_bootstraps(x6144, thr=100):
    c = np.abs(oaconvolve(x6144, np.conj(A0[::-1]), mode="valid")) ** 2
    e = np.cumsum(np.concatenate([[0], np.abs(x6144) ** 2]))
    rho = c / np.maximum((e[2048:] - e[:-2048]) * np.sum(np.abs(A0) ** 2), 1e-12)
    med = np.median(rho); pk = []
    for i in np.flatnonzero(rho >= thr * med)[np.argsort(-rho[rho >= thr * med])]:
        if all(abs(i - j) >= 3000 for j in pk): pk.append(int(i))
    out = []
    for p in sorted(pk):                              # parabolic sub-sample refinement of the A-part start
        if 0 < p < len(c) - 1:
            y0, y1, y2 = float(c[p - 1]), float(c[p]), float(c[p + 1])
            d = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2) if (y0 - 2 * y1 + y2) else 0.0
            out.append((p + d, float(rho[p] / med)))
    return out


SPACING = FS_PHY / FFT                             # 210.94 Hz


def cfo_estimate(x_phy, start, search=12):
    """carrier offset in Hz: fractional part from the guard interval (GI vs the symbol's tail), integer subcarriers from
    a differential pilot correlation over +-search subcarriers (robust to the channel's phase)."""
    i = int(round(start))
    g = x_phy[i + GI // 4:i + GI]; t = x_phy[i + GI // 4 + FFT:i + GI + FFT]       # skip the GI's first quarter (ISI)
    frac = -np.angle(np.sum(g * np.conj(t))) / (2 * np.pi)                       # subcarriers, in (-0.5, 0.5]
    n = np.arange(GI + FFT)
    seg = x_phy[i:i + GI + FFT] * np.exp(-2j * np.pi * frac * n / FFT)
    Yf = np.fft.fft(seg[GI:])
    best = None
    for s in range(-search, search + 1):
        Yp = Yf[(BIN[PIL] + s) % FFT] * np.sign(PILVAL)
        m = np.abs(np.sum(Yp[1:] * np.conj(Yp[:-1])))
        if best is None or m > best[1]: best = (s, m)
    return (best[0] + frac) * SPACING, frac, best[0]


def demod_first_preamble(x_phy, start, cfo_hz=0.0):
    """x_phy at 6.912 MS/s; start = sample index of the first preamble symbol (GI start). Returns L1-Basic cells, nv."""
    i0 = int(round(start)) + GI
    seg = x_phy[i0:i0 + FFT] * np.exp(-2j * np.pi * cfo_hz * (np.arange(FFT) + i0) / FS_PHY)
    Y = np.fft.fft(seg)[BIN]
    Hp = Y[PIL] / PILVAL
    Hr = np.interp(np.arange(NCAR), PIL, Hp.real) + 1j * np.interp(np.arange(NCAR), PIL, Hp.imag)
    d = Y[DATA] / Hr[DATA]
    w = np.abs(Hr[DATA]) ** 2; w = w / np.mean(w)                 # post-equalization noise var scales as 1/|H|^2
    l1b = d[HODD0[:484]]; wl = w[HODD0[:484]]
    l1b = l1b / np.sqrt(np.mean(np.abs(l1b) ** 2))
    hard = (np.sign(l1b.real) + 1j * np.sign(l1b.imag)) / np.sqrt(2)
    nv0 = float(np.sum(wl * np.abs(l1b - hard) ** 2) / len(wl))       # noise at unit channel gain
    return l1b, nv0 / np.maximum(wl, 1e-3), float(np.mean(np.abs(d) ** 2))


def bandlimit(x, fs, edge=2.94e6):
    """keep RF12's occupied +-2.92 MHz only: a strong CW at +3.000 MHz (210.000 MHz, 67 dB over the median bin on the
    X310 capture of 2026-11-11) otherwise dominates every lag correlation."""
    from scipy.signal import firwin
    h = firwin(1201, edge, fs=fs, window=("kaiser", 10.0))
    return oaconvolve(x, h.astype(np.float32), mode="same").astype(np.complex64)


def decode_capture(x, fs):
    x = bandlimit(x, fs)
    g = gcd(int(fs), 6144000); x6 = resample_poly(x, 6144000 // g, int(fs) // g)
    g2 = gcd(int(fs), 6912000); xp = resample_poly(x, 6912000 // g2, int(fs) // g2)
    res = []
    for pA, q in find_bootstraps(x6):
        t_sym0 = (pA - 520) / FS_BS                       # CAB: C (520) precedes A
        t_pre = t_sym0 + 4 * 3072 / FS_BS
        if (t_pre * FS_PHY + GI + FFT) >= len(xp): break
        cfo, frac, integer = cfo_estimate(xp, t_pre * FS_PHY)
        cells, nv, p = demod_first_preamble(xp, t_pre * FS_PHY, cfo)
        r = L1.decode_l1basic(cells, nv)
        f = L1.parse_l1basic(r["content168"]) if r["crc_ok"] else None
        res.append(dict(t_bootstrap_s=t_sym0, q=round(q), cfo_hz=round(float(cfo), 2), nv=round(float(np.median(nv)), 4), crc_ok=r["crc_ok"], fields=f))
    return res


# ---- synthetic transmitter for the selftest (circular: same reading of the structure) -----------------------------
def synth_frame(content168, rng, snr_db=15.0, cfo_hz=0.0):
    l1b, _ = L1.encode_l1basic(content168)
    cells_in = (rng.choice([-1, 1], len(DATA)) + 1j * rng.choice([-1, 1], len(DATA))) / np.sqrt(2)
    cells_in[:484] = l1b
    data_out = np.empty(len(DATA), complex); data_out[HODD0] = cells_in      # out[n] = in[Hinv[n]]: in[k] = out[Hodd[k]]
    car = np.zeros(NCAR, complex); car[DATA] = data_out; car[PIL] = PILVAL
    X = np.zeros(FFT, complex); X[BIN] = car
    sym = np.fft.ifft(X) * FFT / np.sqrt(NCAR)          # unit average sample power
    pre = np.concatenate([sym[-GI:], sym])
    # bootstrap symbols at 6.144 (symbol 0 only carries timing; 1-3 approximated by symbol 0 shapes for the test)
    A = A0 / np.sqrt(np.mean(np.abs(A0) ** 2))
    bs0 = np.concatenate([A[-520:], A, A[-504:] * np.exp(2j * np.pi * np.arange(504) / 2048)])
    bs = np.concatenate([bs0] * 4)
    lead = np.zeros(int(0.01 * FS_BS), complex)
    seg6144 = np.concatenate([lead, bs])
    up = resample_poly(seg6144, 3125, 1536)                             # -> 12.5 MS/s
    pre_up = resample_poly(pre, 3125, 1728)
    tail = np.zeros(int(0.005 * 12.5e6), complex)
    x = np.concatenate([up, pre_up, tail])
    n = np.arange(len(x)); x = x * np.exp(2j * np.pi * cfo_hz * n / 12.5e6)
    nv = 10 ** (-snr_db / 10) * np.mean(np.abs(x[np.abs(x) > 0]) ** 2)
    return (x + np.sqrt(nv / 2) * (rng.standard_normal(len(x)) + 1j * rng.standard_normal(len(x)))).astype(np.complex64)


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        rng = np.random.default_rng(3)
        content = rng.integers(0, 2, 168, dtype=np.uint8); content[5:7] = [1, 0]   # time_info_flag = 10 (us)
        for snr, cfo in ((20, 0.0), (10, 120.0), (10, -437.0), (5, 1250.0)):
            x = synth_frame(content, rng, snr_db=snr, cfo_hz=cfo)
            out = decode_capture(x, 12.5e6)
            ok = [o for o in out if o["crc_ok"]]
            print(f"SNR {snr} dB CFO {cfo:+.0f} Hz -> est {[o['cfo_hz'] for o in out][:1]}: frames found {len(out)}  crc_ok {len(ok)}  "
                  f"time_info_flag {ok[0]['fields']['time_info_flag'] if ok else None}  nv {[o['nv'] for o in out]}")
    else:
        x = np.fromfile(sys.argv[1], np.complex64); fs = float(sys.argv[2])
        print(json.dumps(decode_capture(x, fs), indent=1))
