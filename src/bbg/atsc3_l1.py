#!/usr/bin/env python3
"""ATSC 3.0 L1-Basic FEC (A/322 6.5), Python. Survey, 2026-11-11.

Encoder ported from drmpeg/gr-atsc3 (framemapper_cc_impl.cc add_l1basic, ldpc_lut.h ldpc_bf_type_a) as the reading
reference; decoder written here: soft QPSK demap -> undo block interleave -> rebuild the 16200-bit LDPC codeword in LLRs
(known shortening zeros = strong 0, punctured parity = 0 LLR) -> undo group-wise parity interleave -> normalized min-sum
LDPC (16K, rate 3/15, Type A) -> descramble -> CRC-32. Only L1-Basic FEC Modes 1-3 (QPSK). Mode 1's repetition is not
handled (RF12 signals Mode 3).

selftest: python3 atsc3_l1.py --selftest   (random L1-Basic bits -> encode -> AWGN -> decode -> exact match + CRC)."""
import sys
import numpy as np

N, K = 16200, 3240                 # 16K LDPC, rate 3/15
M1, M2, Q1, Q2 = 1080, 11880, 3, 33
TAB = [[8, 372, 841, 4522, 5253, 7430, 8542, 9822, 10550, 11896, 11988],
       [80, 255, 667, 1511, 3549, 5239, 5422, 5497, 7157, 7854, 11267],
       [257, 406, 792, 2916, 3072, 3214, 3638, 4090, 8175, 8892, 9003],
       [80, 150, 346, 1883, 6838, 7818, 9482, 10366, 10514, 11468, 12341],
       [32, 100, 978, 3493, 6751, 7787, 8496, 10170, 10318, 10451, 12561],
       [504, 803, 856, 2048, 6775, 7631, 8110, 8221, 8371, 9443, 10990],
       [152, 283, 696, 1164, 4514, 4649, 7260, 7370, 11925, 11986, 12092],
       [127, 1034, 1044, 1842, 3184, 3397, 5931, 7577, 11898, 12339, 12689],
       [107, 513, 979, 3934, 4374, 4658, 7286, 7809, 8830, 10804, 10893],
       [2045, 2499, 7197, 8887, 9420, 9922, 10132, 10540, 10816, 11876],
       [2932, 6241, 7136, 7835, 8541, 9403, 9817, 11679, 12377, 12810],
       [2211, 2288, 3937, 4310, 5952, 6597, 9692, 10445, 11064, 11272]]
SHORTEN = [4, 1, 5, 2, 8, 6, 0, 7, 3]
GROUP = [20, 23, 25, 32, 38, 41, 18, 9, 10, 11, 31, 24, 14, 15, 26, 40, 33, 19, 28, 34, 16, 39, 27, 30,
         21, 44, 43, 35, 42, 36, 12, 13, 29, 22, 37, 17]
MODE_B = {1: 9360, 2: 11460, 3: 12360}
KSIG, MOUTER = 200, 168
NOUTER = KSIG + MOUTER


def _addr(x, n):
    if n == 0: return x
    return (x + n * Q1) % M1 if x < M1 else M1 + (x - M1 + n * Q2) % M2


def _p1_pos(j):  return K + 360 * (j % Q1) + j // Q1               # p1[j] -> codeword index
def _p2_pos(k):  return K + M1 + 360 * (k % Q2) + k // Q2          # p2[k] -> codeword index


def build_checks():
    """list of 12960 check equations, each a list of codeword indices (Type A structure)."""
    chk = [[] for _ in range(N - K)]
    im = 0
    for row in TAB:                                   # rows 0-8: info bits; rows 9-11: P1 bits (aux) into P2 checks
        for n in range(360):
            src = im                                  # rows 9-11: d[im] IS the codeword position (P1 already interleaved there)
            for x in row:
                a = _addr(x, n)
                if im >= K and a < M1:
                    continue                          # aux contributions only reach the P2 part
                chk[a].append(src)
            im += 1
    for j in range(M1):                               # dual diagonal accumulate on P1
        chk[j].append(_p1_pos(j))
        if j: chk[j].append(_p1_pos(j - 1))
    for k in range(M2):
        chk[M1 + k].append(_p2_pos(k))
    return chk


CHECKS = build_checks()


def _randomizer(nbytes):
    sr, out = 0x18f, []
    for _ in range(nbytes):
        out.append(((sr & 0x4) << 5) | ((sr & 0x8) << 3) | ((sr & 0x10) << 1) | ((sr & 0x20) >> 1) |
                   ((sr & 0x200) >> 6) | ((sr & 0x1000) >> 10) | ((sr & 0x2000) >> 12) | ((sr & 0x8000) >> 15))
        b = sr & 1; sr >>= 1
        if b: sr ^= 0xd31c
    return out


RAND = np.unpackbits(np.array(_randomizer(KSIG // 8), np.uint8))


def crc32_bits(bits, poly=0x00210801):
    crc = 0xffffffff
    for b in bits:
        fb = int(b) ^ ((crc >> 31) & 1)
        crc = (crc << 1) & 0xffffffff
        if fb: crc ^= poly
    return np.array([(crc >> n) & 1 for n in range(31, -1, -1)], np.uint8)


def _pad_mask():
    """boolean mask over the K info positions: True = shortening zero (not transmitted)."""
    npad = (K - NOUTER) // 360; padbits = (K - NOUTER) - 360 * npad
    m = np.zeros(K, bool)
    for g in SHORTEN[:npad]: m[g * 360:(g + 1) * 360] = True
    g = SHORTEN[npad]; m[g * 360:g * 360 + padbits] = True
    return m


PAD = _pad_mask()


def _sizes(mode):
    npunc_t = MODE_B[mode]; nfec_t = NOUTER + (N - K) - npunc_t
    nfec = ((nfec_t + 1) // 2) * 2
    return nfec, npunc_t - (nfec - nfec_t)


def encode_codeword(info_k):
    """systematic encode by solving the checks: P1 by accumulation, P2 directly."""
    c = np.zeros(N, np.uint8); c[:K] = info_k
    # P1: check j = (info + aux-free) xor p1[j] xor p1[j-1]
    acc = 0
    for j in range(M1):
        s = 0
        for i in CHECKS[j]:
            if i < K: s ^= int(c[i])
        acc ^= s; c[_p1_pos(j)] = acc
    for k in range(M2):
        s = 0
        for i in CHECKS[M1 + k]:
            if i != _p2_pos(k): s ^= int(c[i])
        c[_p2_pos(k)] = s
    return c


def bch_parity(info200):
    """the 168 BCH parity bits are not needed for decoding; for the selftest they are drawn at random (the LDPC does
    not care what they are). A real transmission carries true BCH parity, which the decoder simply passes through."""
    return np.random.default_rng(1).integers(0, 2, MOUTER, dtype=np.uint8)


def encode_l1basic(content168, mode=3):
    bits = np.concatenate([content168, crc32_bits(content168)]).astype(np.uint8)
    scr = bits ^ RAND
    nouter = np.concatenate([scr, bch_parity(scr)])
    info = np.zeros(K, np.uint8); info[~PAD] = nouter
    c = encode_codeword(info)
    par = np.concatenate([c[g * 360:(g + 1) * 360] for g in GROUP])                 # parity groups 9..44, group-wise interleaved
    nfec, npunc = _sizes(mode)
    tx = np.concatenate([info[~PAD], par[:len(par) - npunc]])
    assert len(tx) == nfec, (len(tx), nfec)
    rows = nfec // 2
    il = np.empty(nfec, np.uint8); il[0::2] = tx[:rows]; il[1::2] = tx[rows:]
    sym = (1 - 2 * il[1::2].astype(float)) + 1j * (1 - 2 * il[0::2].astype(float))    # m_qpsk: bit0 -> I sign, bit1 -> Q
    return sym / np.sqrt(2), c


def decode_l1basic(cells, noise_var, mode=3, iters=50, alpha=0.75):
    """cells: equalized QPSK cells (unit power). Returns dict(content168, crc_ok, iterations, parity_ok)."""
    nfec, npunc = _sizes(mode); rows = nfec // 2
    s = cells[:rows] * np.sqrt(2)
    llr_il = np.empty(nfec); llr_il[0::2] = 2 * s.imag / (noise_var / 2 + 1e-12); llr_il[1::2] = 2 * s.real / (noise_var / 2 + 1e-12)   # b0 -> Q, b1 -> I
    tx = np.concatenate([llr_il[0::2], llr_il[1::2]])               # undo the 2-column block interleaver
    L = np.zeros(N)
    info = np.full(K, 1e3); info[~PAD] = tx[:NOUTER]; L[:K] = info
    par = np.zeros(N - K); par[:len(par) - npunc] = tx[NOUTER:]
    for idx, g in enumerate(GROUP):
        L[g * 360:(g + 1) * 360] = par[idx * 360:(idx + 1) * 360]
    out = min_sum(L, iters, alpha)
    hard = (out["post"] < 0).astype(np.uint8)
    scr = hard[:K][~PAD][:KSIG]
    bits = scr ^ RAND
    crc_ok = bool(np.array_equal(crc32_bits(bits[:168]), bits[168:200]))
    return dict(content168=bits[:168], crc_ok=crc_ok, iterations=out["iters"], parity_ok=out["ok"])


_EDGE_C = np.concatenate([np.full(len(c), i) for i, c in enumerate(CHECKS)])
_EDGE_V = np.concatenate([np.array(c) for c in CHECKS])


def min_sum(L, iters, alpha):
    m_cv = np.zeros(len(_EDGE_V))
    order = np.argsort(_EDGE_C, kind="stable"); ec, ev = _EDGE_C[order], _EDGE_V[order]
    starts = np.flatnonzero(np.r_[True, ec[1:] != ec[:-1]]); m_cv = np.zeros(len(ev))
    for it in range(1, iters + 1):
        post = L + np.bincount(ev, weights=m_cv, minlength=N)
        m_vc = post[ev] - m_cv
        sgn = np.where(m_vc < 0, -1.0, 1.0); mag = np.abs(m_vc)
        prod = np.multiply.reduceat(sgn, starts)
        # min and second min per check
        big = np.full(len(starts), np.inf)
        mn1 = np.minimum.reduceat(mag, starts)
        is_min = mag == np.repeat(mn1, np.diff(np.r_[starts, len(mag)]))
        mag2 = np.where(is_min, np.inf, mag)
        mn2 = np.minimum.reduceat(mag2, starts)
        cnt = np.add.reduceat(is_min.astype(int), starts)
        mn2 = np.where(cnt > 1, mn1, mn2)
        rep = np.diff(np.r_[starts, len(mag)])
        m_cv = alpha * np.repeat(prod, rep) * sgn * np.where(is_min, np.repeat(mn2, rep), np.repeat(mn1, rep))
        post = L + np.bincount(ev, weights=m_cv, minlength=N)
        hard = (post < 0).astype(np.int64)
        if not np.any(np.add.reduceat(hard[ev], starts) & 1):
            return dict(post=post, iters=it, ok=True)
    return dict(post=post, iters=iters, ok=False)


def parse_l1basic(b):
    """field split for frame_length_mode = 0 (time offset form); A/322 Table 9.2 order as in the reference encoder."""
    pos = [0]
    def take(n):
        v = int("".join(map(str, b[pos[0]:pos[0] + n])), 2); pos[0] += n; return v
    f = dict(version=take(3), mimo_sp_enc=take(1), lls_flag=take(1), time_info_flag=take(2), return_channel=take(1),
             papr=take(2), frame_length_mode=take(1))
    if f["frame_length_mode"]:
        f.update(frame_length=take(10), excess_samples_per_symbol=take(13))
    else:
        f.update(time_offset=take(16), additional_samples=take(7))
    f.update(num_subframes=take(8), preamble_num_symbols=take(3), preamble_reduced_carriers=take(3),
             L1D_content_tag=take(2), L1D_size_bytes=take(13), L1D_fec_type=take(3), L1D_additional_parity_mode=take(2),
             L1D_total_cells=take(19), first_sub_mimo=take(1), first_sub_miso=take(2), first_sub_fft_size=take(2),
             first_sub_reduced_carriers=take(3), first_sub_guard_interval=take(4), first_sub_num_ofdm_symbols=take(11),
             first_sub_scattered_pilot_pattern=take(5), first_sub_scattered_pilot_boost=take(3),
             first_sub_sbs_first=take(1), first_sub_sbs_last=take(1), reserved=take(48))
    f["_bits_used"] = pos[0]
    return f


if __name__ == "__main__" and "--selftest" in sys.argv:
    rng = np.random.default_rng(7)
    c = encode_codeword(rng.integers(0, 2, K, dtype=np.uint8))
    bad = sum(int(np.sum(c[ch]) & 1) for ch in CHECKS)
    print("codeword satisfies all checks:", bad == 0, f"({len(CHECKS)} checks, {len(_EDGE_V)} edges)")
    content = rng.integers(0, 2, 168, dtype=np.uint8)
    content[5:7] = [1, 1]                                  # time_info_flag = 11 in the test vector
    for snr_db in (10, 4, 2):
        sym, _ = encode_l1basic(content)
        nv = 10 ** (-snr_db / 10)
        rx = sym + np.sqrt(nv / 2) * (rng.standard_normal(len(sym)) + 1j * rng.standard_normal(len(sym)))
        r = decode_l1basic(rx, nv)
        print(f"SNR {snr_db:>3} dB: cells {len(sym)}  crc_ok {r['crc_ok']}  match {np.array_equal(r['content168'], content)}  "
              f"iters {r['iterations']}  parity_ok {r['parity_ok']}  time_info_flag {parse_l1basic(r['content168'])['time_info_flag']}")
