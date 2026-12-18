#!/usr/bin/env python3
"""ATSC 3.0 L1-Detail FEC (QPSK modes 1-3) and the time fields. Survey, 2026-11-11.
Structure read from A/322 and drmpeg/gr-atsc3 framemapper add_l1detail (reading reference); decoder written here.
Modes 1-2 use the 16K rate-3/15 Type A code, mode 3 the 16K rate-6/15 Type B code; Ksig = L1D_size_bytes x 8 including
a trailing CRC-32; additional parity mode K0 only; no segmentation (Ksig must fit one block).

selftest: python3 atsc3_l1d.py --selftest"""
import sys
import numpy as np
import atsc3_l1 as L1

N = 16200
TAB_B = [[27, 430, 519, 828, 1897, 1943, 2513, 2600, 2640, 3310, 3415, 4266, 5044, 5100, 5328, 5483, 5928, 6204, 6392, 6416,
          6602, 7019, 7415, 7623, 8112, 8485, 8724, 8994, 9445, 9667],
         [27, 174, 188, 631, 1172, 1427, 1779, 2217, 2270, 2601, 2813, 3196, 3582, 3895, 3908, 3948, 4463, 4955, 5120, 5809,
          5988, 6478, 6604, 7096, 7673, 7735, 7795, 8925, 9613, 9670],
         [27, 370, 617, 852, 910, 1030, 1326, 1521, 1606, 2118, 2248, 2909, 3214, 3413, 3623, 3742, 3752, 4317, 4694, 5300,
          5687, 6039, 6100, 6232, 6491, 6621, 6860, 7304, 8542, 8634],
         [990, 1753, 7635, 8540], [933, 1415, 5666, 8745], [27, 6567, 8707, 9216], [2341, 8692, 9580, 9615],
         [260, 1092, 5839, 6080], [352, 3750, 4847, 7726], [4610, 6580, 9506, 9597], [2512, 2974, 4814, 9348],
         [1461, 4021, 5060, 7009], [1796, 2883, 5553, 8306], [1249, 5422, 7057], [3965, 6968, 9422], [1498, 2931, 5092],
         [27, 1090, 6215], [26, 4232, 6354]]
KB, QB = 6480, 27
SHORT = {1: [7, 8, 5, 4, 1, 2, 6, 3, 0], 2: [6, 1, 7, 8, 0, 2, 4, 3, 5],
         3: [0, 12, 15, 13, 2, 5, 7, 9, 8, 6, 16, 10, 14, 1, 17, 11, 4, 3]}
GROUPS = {1: [16, 22, 27, 30, 37, 44, 20, 23, 25, 32, 38, 41, 9, 10, 17, 18, 21, 33, 35, 14, 28, 12, 15, 19, 11, 24, 29, 34,
              36, 13, 40, 43, 31, 26, 39, 42],
          2: [9, 31, 23, 10, 11, 25, 43, 29, 36, 16, 27, 34, 26, 18, 37, 15, 13, 17, 35, 21, 20, 24, 44, 12, 22, 40, 19, 32,
              38, 41, 30, 33, 14, 28, 39, 42],
          3: [19, 37, 30, 42, 23, 44, 27, 40, 21, 34, 25, 32, 29, 24, 26, 35, 39, 20, 18, 43, 31, 36, 38, 22, 33, 28, 41]}
PARAM = {1: dict(K=3240, A=(7, 2), B=0), 2: dict(K=3240, A=(2, 1), B=6036), 3: dict(K=6480, A=(11, 16), B=4653)}
MOUTER = 168


def checks_typeB():
    plen = N - KB
    chk = [[] for _ in range(plen)]
    im = 0
    for row in TAB_B:
        for n in range(360):
            for x in row:
                chk[(x + n * QB) % plen].append(im)
            im += 1
    pos = lambda j: KB + 360 * (j % QB) + j // QB
    for j in range(plen):
        chk[j].append(pos(j))
        if j: chk[j].append(pos(j - 1))
    return chk


CHK = {"A": L1.CHECKS, "B": checks_typeB()}


def _edges(chk):
    ec = np.concatenate([np.full(len(c), i) for i, c in enumerate(chk)]); ev = np.concatenate([np.array(c) for c in chk])
    return ec, ev


EDGES = {k: _edges(v) for k, v in CHK.items()}


def min_sum(L, typ, iters=60, alpha=1.0, stop=None):
    ec, ev = EDGES[typ]
    starts = np.flatnonzero(np.r_[True, ec[1:] != ec[:-1]]); rep = np.diff(np.r_[starts, len(ev)])
    m_cv = np.zeros(len(ev)); post = L.copy()
    for it in range(1, iters + 1):
        post = L + np.bincount(ev, weights=m_cv, minlength=N)
        m_vc = post[ev] - m_cv
        sgn = np.where(m_vc < 0, -1.0, 1.0); mag = np.abs(m_vc)
        prod = np.multiply.reduceat(sgn, starts)
        mn1 = np.minimum.reduceat(mag, starts); is_min = mag == np.repeat(mn1, rep)
        mn2 = np.minimum.reduceat(np.where(is_min, np.inf, mag), starts)
        mn2 = np.where(np.add.reduceat(is_min.astype(int), starts) > 1, mn1, mn2)
        m_cv = alpha * np.repeat(prod, rep) * sgn * np.where(is_min, np.repeat(mn2, rep), np.repeat(mn1, rep))
        post = L + np.bincount(ev, weights=m_cv, minlength=N)
        if stop is not None and stop(post): return post, it
    return post, iters


def _pad(mode, nouter):
    K = PARAM[mode]["K"]; npad = (K - nouter) // 360; padbits = (K - nouter) - 360 * npad
    m = np.zeros(K, bool)
    for g in SHORT[mode][:npad]: m[g * 360:(g + 1) * 360] = True
    g = SHORT[mode][npad]; m[g * 360:g * 360 + padbits] = True
    return m


def sizes(mode, ksig):
    p = PARAM[mode]; K = p["K"]; nouter = ksig + MOUTER
    nrep = 2 * ((61 * nouter) // 16) - 508 if mode == 1 else 0
    npunc_t = (p["A"][0] * (K - nouter)) // p["A"][1] + p["B"]
    nfec_t = nouter + (N - K) - npunc_t; nfec = ((nfec_t + 1) // 2) * 2
    return nouter, nrep, nfec - 0, npunc_t - (nfec - nfec_t), nfec + nrep


def encode_codeword(mode, info):
    if PARAM[mode]["K"] == 3240:
        return L1.encode_codeword(info)
    c = np.zeros(N, np.uint8); c[:KB] = info
    plen = N - KB; pos = lambda j: KB + 360 * (j % QB) + j // QB
    acc = 0
    for j in range(plen):
        s = 0
        for i in CHK["B"][j]:
            if i < KB: s ^= int(c[i])
        acc ^= s; c[pos(j)] = acc
    return c


def encode_l1detail(content_wo_crc, mode):
    bits = np.concatenate([content_wo_crc, L1.crc32_bits(content_wo_crc)]).astype(np.uint8)
    ksig = len(bits); K = PARAM[mode]["K"]
    rnd = np.unpackbits(np.array(L1._randomizer((ksig + 7) // 8), np.uint8))[:ksig]
    scr = bits ^ rnd
    nouter, nrep, nfec, npunc, numbits = sizes(mode, ksig)
    pad = _pad(mode, nouter)
    info = np.zeros(K, np.uint8); info[~pad] = np.concatenate([scr, np.random.default_rng(2).integers(0, 2, MOUTER, dtype=np.uint8)])
    c = encode_codeword(mode, info)
    par = np.concatenate([c[g * 360:(g + 1) * 360] for g in GROUPS[mode]])
    tx = np.concatenate([info[~pad], par[:nrep], par[:len(par) - npunc]])
    assert len(tx) == numbits
    rows = numbits // 2
    il = np.empty(numbits, np.uint8); il[0::2] = tx[:rows]; il[1::2] = tx[rows:]
    return ((1 - 2 * il[1::2].astype(float)) + 1j * (1 - 2 * il[0::2].astype(float))) / np.sqrt(2)


def decode_l1detail(cells, noise_var, mode, size_bytes, iters=60):
    if mode not in PARAM: raise NotImplementedError(f"L1-Detail FEC mode {mode} (only QPSK modes 1-3)")
    ksig = size_bytes * 8; K = PARAM[mode]["K"]; typ = "A" if K == 3240 else "B"
    nouter, nrep, nfec, npunc, numbits = sizes(mode, ksig); rows = numbits // 2
    s = cells[:rows] * np.sqrt(2)
    llr = np.empty(numbits); llr[0::2] = 4 * s.imag / (noise_var + 1e-12); llr[1::2] = 4 * s.real / (noise_var + 1e-12)   # b0 -> Q, b1 -> I
    tx = np.concatenate([llr[0::2], llr[1::2]])
    pad = _pad(mode, nouter)
    L = np.zeros(N); info = np.full(K, 1e3); info[~pad] = tx[:nouter]; L[:K] = info
    par = np.zeros(N - K); par[:len(par) - npunc] = tx[nouter + nrep:]
    par[:nrep] += tx[nouter:nouter + nrep]                        # mode 1 repetition: add the repeated copies
    for idx, g in enumerate(GROUPS[mode]): L[g * 360:(g + 1) * 360] = par[idx * 360:(idx + 1) * 360]
    rnd = np.unpackbits(np.array(L1._randomizer((ksig + 7) // 8), np.uint8))[:ksig]

    def crc_ok(post):
        b = ((post[:K] < 0).astype(np.uint8)[~pad][:ksig]) ^ rnd
        return np.array_equal(L1.crc32_bits(b[:-32]), b[-32:])
    post, it = min_sum(L, typ, iters, stop=crc_ok)
    b = ((post[:K] < 0).astype(np.uint8)[~pad][:ksig]) ^ rnd
    return dict(bits=b, crc_ok=crc_ok(post), iterations=it)


def time_fields(bits, time_info_flag):
    """L1D_version(4) L1D_num_rf(3) then, if time_info_flag != 0: sec(32) msec(10) [usec(10) [nsec(10)]]."""
    v = lambda a, n: int("".join(map(str, bits[a:a + n])), 2)
    out = dict(version=v(0, 4), num_rf=v(4, 3))
    if time_info_flag == 0: return out
    out.update(tai_sec=v(7, 32), msec=v(39, 10))
    if time_info_flag >= 2: out["usec"] = v(49, 10)
    if time_info_flag == 3: out["nsec"] = v(59, 10)
    return out


if __name__ == "__main__" and "--selftest" in sys.argv:
    rng = np.random.default_rng(11)
    cb = CHK["B"]; c = encode_codeword(3, rng.integers(0, 2, KB, dtype=np.uint8))
    print("Type B codeword satisfies all checks:", sum(int(np.sum(c[ch]) & 1) for ch in cb) == 0)
    for mode in (1, 2, 3):
        size_bytes = 32
        content = rng.integers(0, 2, size_bytes * 8 - 32, dtype=np.uint8)
        hdr = [0, 0, 0, 0, 0, 0, 0] + [int(b) for b in f"{1_478_000_123:032b}"] + [int(b) for b in f"{271:010b}{828:010b}{93:010b}"]
        content[:len(hdr)] = hdr
        sym = encode_l1detail(content, mode)
        for snr in (8, 3):
            nv = 10 ** (-snr / 10)
            rx = sym + np.sqrt(nv / 2) * (rng.standard_normal(len(sym)) + 1j * rng.standard_normal(len(sym)))
            r = decode_l1detail(rx, nv, mode, size_bytes)
            print(f"mode {mode} SNR {snr} dB cells {len(sym)}: crc {r['crc_ok']} iters {r['iterations']} "
                  f"time {time_fields(r['bits'], 3) if r['crc_ok'] else None}")
