#!/usr/bin/env python3
"""dvbt_timing.py: per-symbol arrival time of a DVB-T multiplex, to a small fraction of a sample (Caleb, 2026-12-08).

  dvbt_timing.py FILE.cs16 [--rate 9142857.14] [--mode 8k] [--gi 32] [--max-symbols N] [--bands 7.6,5.6,3.6,2.2]
  dvbt_timing.py --selftest

METHOD. (1) Coarse symbol timing and fractional carrier offset from the guard-interval correlation. (2) The sample-clock
rate against the transmitter's symbol rate from where that correlation peaks at the start and at the end of the capture;
each symbol's FFT window is then placed at its PREDICTED real-valued position (the integer part by slicing, the fraction
as a phase ramp). (3) The CONTINUAL PILOTS are found empirically, without the standard's table: the carriers whose value
repeats from symbol to symbol (coherence of X_s * conj(X_s-1) over the capture). (4) Per symbol, the phase of
X_s * conj(Ref) across those carriers is a straight line in carrier index; its slope is the symbol's arrival relative to
its predicted position. Ref is rebuilt once from all symbols after alignment. (5) A straight line through arrival against
symbol index is the transmitter's symbol clock against this receiver's sample clock; the residual sd is the per-symbol
timing noise, reported for the whole band and for narrower bands (pilots inside +-B/2 only).
Reports times in ns, rates in ppb. Absolute arrival offsets are NOT printed (a delay locates a site: 0.1 ms rule)."""
import sys, argparse, json
import numpy as np

# EN 300 744 continual pilot positions, 2K mode (carrier index from Kmin = 0); the 8K set is this list repeated every 1704
# carriers (177 positions in 0..6816). Recalled, then CHECKED against data: on ch 23 at FiL1 (2026-12-08) the carriers
# found empirically (coherence > 0.8 inside the band) were exactly these 177 plus one steady line at +394.
CP_2K = [0, 48, 54, 87, 141, 156, 192, 201, 255, 279, 282, 333, 432, 450, 483, 525, 531, 618, 636, 714, 759, 765, 780, 804,
         873, 888, 918, 939, 942, 969, 984, 1050, 1101, 1107, 1110, 1137, 1140, 1146, 1206, 1269, 1323, 1377, 1491, 1683, 1704]
CP_8K_FROM_CENTRE = np.array(sorted(set(p + 1704 * j for p in CP_2K for j in range(4)))) - 3408

def cp_metric(r, N, G, n_from, n_len):
    a = r[n_from:n_from + n_len + G] * np.conj(r[n_from + N:n_from + N + n_len + G])
    c = np.concatenate([[0], np.cumsum(a)])
    return c[G:G + n_len] - c[0:n_len]          # sum over m=0..G-1 of r[n+m] conj(r[n+m+N]), n = n_from .. n_from+n_len-1

def coarse(r, N, G, start, nsym):
    L = N + G
    m = cp_metric(r, N, G, start, L * nsym)
    acc = np.abs(m).reshape(nsym, L).sum(axis=0)
    p = int(np.argmax(acc))
    ph = np.angle(m.reshape(nsym, L)[:, p].sum())
    return start + p, ph

def analyse(r, fs, N=8192, G=256, max_symbols=None, bands=(7.6e6, 5.6e6, 3.6e6, 2.2e6), backoff=None, verbose=True, standard=True):
    L = N + G
    backoff = G // 4 if backoff is None else backoff
    nsym_avail = (len(r) - 2 * L) // L
    S = nsym_avail if max_symbols is None else min(nsym_avail, max_symbols)
    p0, ph0 = coarse(r, N, G, 0, 20)
    # p0 is the guard-correlation peak taken modulo L, so it can refer to the SECOND symbol slot: count symbols from p0,
    # with one spare, or the last "symbol" runs past the end of the data (found 2026-12-08 on constructed data, where it
    # read 4 samples wrong and tilted the fitted rate by 2 ppb at 1,200 symbols).
    S = min(S, (len(r) - p0) // L - 2)
    cfo = -ph0 * fs / (2 * np.pi * N)
    end0 = p0 + (S - 25) * L
    p1, _ = coarse(r, N, G, end0 - L // 2, 20)
    # p1 is the peak within [end0 - L/2, end0 + L/2): the symbol count between p0 and p1 is (S-25) (+-0)
    drift = (p1 - p0) - (S - 25) * L
    rho = drift / ((S - 25) * L)                 # receiver samples per transmitter sample, minus 1 (coarse, +-1 sample)
    n = np.arange(len(r))
    r = r * np.exp(-2j * np.pi * cfo * n / fs).astype(np.complex64)
    k = np.fft.fftshift(np.fft.fftfreq(N, 1.0 / N))           # carrier index, -N/2 .. N/2-1
    omega = p0 + G - backoff + np.arange(S) * L * (1 + rho)     # predicted real-valued window starts
    W = np.floor(omega).astype(np.int64); frac = omega - W
    ok = (W >= 0) & (W + N <= len(r)); W, frac, omega = W[ok], frac[ok], omega[ok]; S = len(W)
    X = np.empty((S, N), np.complex64)
    for s in range(S):
        X[s] = np.fft.fftshift(np.fft.fft(r[W[s]:W[s] + N])) * np.exp(2j * np.pi * k * frac[s] / N)
    # continual pilots: coherence of consecutive-symbol products
    prod = X[1:] * np.conj(X[:-1])
    coh = np.abs(prod.sum(axis=0)) / (np.abs(prod).sum(axis=0) + 1e-30)
    order = np.argsort(coh)[::-1]
    npil = int(np.sum(coh > 0.8))
    pil = np.sort(order[:max(npil, 20)])
    # Exclude carriers whose symbol-to-symbol product FLIPS sign (a TPS carrier is DBPSK: coherent enough to pass the
    # threshold, but a pi jump on some symbols biases the slope; one such carrier is worth about 0.6 ns). A continual
    # pilot never flips: count pairs whose phase, after removing each pair's common phase, is > pi/2 from the carrier's.
    pp = prod[:, pil] * np.exp(-1j * np.angle(prod[:, pil].sum(axis=1)))[:, None]
    dev = np.abs(np.angle(pp * np.exp(-1j * np.angle(pp.sum(axis=0)))[None, :]))
    flip = (dev > np.pi / 2).mean(axis=0)
    flipped = pil[flip > 0.02]
    pil = pil[flip <= 0.02]
    if len(pil) < 20:
        # no repeating carriers: not a DVB-T 8K signal (absent, too weak, another mode, or DVB-T2). Say so; never fit noise.
        raise SystemExit("NO DVB-T 8K continual pilots found: %d coherent carriers (8K mode has 177); coherence median %.3f. "
                         "Not a DVB-T 8K multiplex at this tune, or too weak; nothing fitted." % (len(pil), float(np.median(coh))))
    extras = []
    if N == 8192 and standard:
        kin = k[pil].astype(int); isstd = np.isin(kin, CP_8K_FROM_CENTRE)
        extras = [int(x) for x in kin[(~isstd) & (np.abs(kin) <= 3408)]]
        missing = [int(x) for x in CP_8K_FROM_CENTRE if x not in set(kin.tolist())]
        pil = pil[isstd]
    npil_kept = len(pil)
    def fit(ref, sel):
        # Z(k) = X_s(k) conj(Ref(k)) ~ exp(i a_s) exp(-i 2 pi k e_s / N). Unwrapping phase across carriers fails in noise
        # (selftest, 2026-12-08), so: (i) delay search, the peak over tau of |sum_k Z(k) exp(+i 2 pi k tau / N)|, on a
        # 0.02-sample grid over +-6 samples; (ii) remove that slope and the common phase; (iii) weighted LS on the small
        # residual phases, which cannot wrap.
        Z = X[:, sel] * np.conj(ref[sel])
        kk = k[sel].astype(np.float64)
        taus = np.arange(-6.0, 6.0001, 0.02)
        E = np.exp(2j * np.pi * np.outer(kk, taus) / N).astype(np.complex64)
        tau0 = taus[np.argmax(np.abs(Z @ E), axis=1)]
        Z2 = Z * np.exp(2j * np.pi * kk[None, :] * tau0[:, None] / N)
        c = np.angle(Z2.sum(axis=1))
        ph = np.angle(Z2 * np.exp(-1j * c)[:, None]).astype(np.float64)
        w = np.abs(Z2).astype(np.float64)
        sw = w.sum(axis=1); km = (w * kk).sum(axis=1) / sw; pm = (w * ph).sum(axis=1) / sw
        b = (w * (kk - km[:, None]) * (ph - pm[:, None])).sum(axis=1) / (w * (kk - km[:, None]) ** 2).sum(axis=1)
        a = c + pm - b * km
        e = tau0 - b * N / (2 * np.pi)
        return e, a
    e, a = fit(X[0], pil)
    ref = (X * np.exp(2j * np.pi * k[None, :] * e[:, None] / N) * np.exp(-1j * a[:, None])).mean(axis=0)
    out = {"symbols": int(S), "cfo_hz": round(float(cfo), 2), "pilots_found": int(npil), "excluded_flipping": [int(x) for x in k[flipped]], "excluded_not_standard_in_band": extras, "pilots_used": int(npil_kept), "flip_max_kept": round(float(flip[flip <= 0.02].max()), 4), "coh_median_all": round(float(np.median(coh)), 3),
           "coh_pilot_min": round(float(coh[pil].min()), 3), "bands": []}
    sidx = np.arange(S)
    for B in bands:
        kmax = B / 2 / (fs / N)
        sel = pil[np.abs(k[pil]) <= kmax]
        if len(sel) < 6: continue
        e, a = fit(ref, sel)
        t = omega - omega[0] + e                                 # arrival (samples) up to a constant
        # straight line with an outlier guard: refit without symbols more than 10 MADs (and 0.05 sample) from the line;
        # the count is reported, never hidden
        keep = np.ones(len(t), bool)
        for _ in range(3):
            c = np.polyfit(sidx[keep], t[keep], 1); res = t - np.polyval(c, sidx)
            mad = 1.4826 * np.median(np.abs(res[keep] - np.median(res[keep])))
            keep = np.abs(res - np.median(res[keep])) <= max(10 * mad, 0.05)
        excluded = int((~keep).sum())
        res = res[keep]; sidx_k = sidx[keep]
        rate_ppb = (c[0] / L - 1) * 1e9                          # receiver samples per transmitter sample - 1, in ppb
        mad = 1.4826 * np.median(np.abs(res - np.median(res)))
        blocks = {}
        for m in (8, 26, 68):                                   # 26 symbols = 24.0 ms, about one ATSC field; 68 = a DVB-T frame
            nb = len(res) // m
            if nb >= 4: blocks[m] = round(float(res[:nb * m].reshape(nb, m).mean(axis=1).std() / fs * 1e9), 3)
        out["bands"].append({"band_mhz": round(B / 1e6, 2), "pilots": int(len(sel)), "rate_ppb": round(float(rate_ppb), 2), "excluded": excluded,
                             "sd_ns": round(float(res.std() / fs * 1e9), 3), "robust_sd_ns": round(float(mad / fs * 1e9), 3),
                             "block_sd_ns": blocks, "res": res, "omega": omega[keep], "sidx": sidx_k})
    return out

def synth(rng, D, kact, pil, pv, q, H, N, G):
    """Symbol s's slot starts at s*L + floor(D_s); the fractional part of D_s is a fractional delay of the whole slot
    (guard included). So the guard-interval timing drifts as in a real signal. (A first version encoded the whole drift as
    a phase inside fixed slots, which the guard correlation cannot see: the selftest then failed for that reason.)"""
    L = N + G; S = len(D)
    buf = np.zeros(S * L + 2 * L + int(abs(D).max()) + 2, np.complex64); off = int(abs(D).max()) + 1
    for s in range(S):
        C = rng.choice(q, len(kact)) + 1j * rng.choice(q, len(kact))
        C[np.searchsorted(kact, pil)] = pv
        fl = int(np.floor(D[s])); fr = D[s] - fl
        F = np.zeros(N, complex); F[kact % N] = C * H * np.exp(-2j * np.pi * kact * fr / N)
        x = np.fft.ifft(F) * np.sqrt(N)
        st = off + s * L + fl
        buf[st:st + L] = np.concatenate([x[-G:], x])
    return buf

def selftest():
    rng = np.random.default_rng(7)
    N, G, fs = 8192, 256, 64e6 / 7; L = N + G; S = 300
    kact = np.arange(-3408, 3409)
    pil = np.sort(rng.choice(kact, 177, replace=False)); pv = (4 / 3) * rng.choice([-1, 1], 177)
    q = np.array([-7, -5, -3, -1, 1, 3, 5, 7]) / np.sqrt(42)
    H = 1 + 0.5 * np.exp(-2j * np.pi * kact * 20 / N) + 0.2j * np.exp(-2j * np.pi * kact * 57 / N)
    rho = 2.3e-6; sidx = np.arange(S)
    wob = 0.05 * np.sin(2 * np.pi * sidx / 61.0)                 # a known timing wobble, 0.05 sample
    D = sidx * L * rho + wob                                     # true delay of symbol s beyond s*L, samples
    buf = synth(rng, D, kact, pil, pv, q, H, N, G)
    n = np.arange(len(buf))
    buf = buf * np.exp(2j * np.pi * 137.0 * n / fs)
    pw = np.mean(np.abs(buf[:S * L]) ** 2); snr_db = 20.0
    buf = buf + np.sqrt(pw / 10 ** (snr_db / 10) / 2) * (rng.standard_normal(len(buf)) + 1j * rng.standard_normal(len(buf)))
    out = analyse(buf.astype(np.complex64), fs, N, G, bands=(7.6e6, 2.2e6), verbose=False, standard=False)
    print("selftest: %d symbols, cfo %.1f Hz (true 137.0), pilots found %d (true 177), pilot coherence min %.3f, others median %.3f" % (
        out["symbols"], out["cfo_hz"], out["pilots_found"], out["coh_pilot_min"], out["coh_median_all"]))
    truth = D[:out["symbols"]]
    tc = np.polyfit(np.arange(len(truth)), truth, 1); twob = truth - np.polyval(tc, np.arange(len(truth)))
    tslope = (tc[0] / L) * 1e9                                    # the truth's own fitted rate (the wobble tilts a line)
    for b in out["bands"]:
        err = b["res"] - twob[b["sidx"]]
        print("  band %.1f MHz, %d pilots: rate %.2f ppb (injected %.2f; the truth's own fitted slope %.2f); excluded %d; residual sd %.3f ns (truth's wobble alone %.3f ns); estimator error sd %.3f ns" % (
            b["band_mhz"], b["pilots"], b["rate_ppb"], rho * 1e9, tslope, b["excluded"], b["sd_ns"], twob.std() / fs * 1e9, err.std() / fs * 1e9))
    ok = abs(out["cfo_hz"] - 137) < 2 and 150 <= out["pilots_found"] <= 200 and all(abs(b["rate_ppb"] - tslope) < 1.5 and b["excluded"] == 0 for b in out["bands"])
    print("selftest", "PASS" if ok else "FAIL")
    return ok

if __name__ == "__main__":
    if "--selftest" in sys.argv: sys.exit(0 if selftest() else 1)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file"); ap.add_argument("--rate", type=float, default=64e6 / 7)
    ap.add_argument("--max-symbols", type=int, default=None); ap.add_argument("--bands", default="7.6,5.6,3.6,2.2")
    A = ap.parse_args()
    raw = np.fromfile(A.file, dtype=np.int16).astype(np.float32)
    r = (raw[0::2] + 1j * raw[1::2]).astype(np.complex64) / 32768.0; del raw
    out = analyse(r, A.rate, max_symbols=A.max_symbols, bands=tuple(float(b) * 1e6 for b in A.bands.split(",")))
    print("file %s: %d symbols, cfo %.1f Hz, coherent carriers %d (8K mode has 177 continual pilots), excluded as flipping %s, in-band but not a standard position %s, used %d, max flip kept %.4f, coherence min %.3f, others median %.3f" % (
        A.file, out["symbols"], out["cfo_hz"], out["pilots_found"], out["excluded_flipping"], out["excluded_not_standard_in_band"], out["pilots_used"], out["flip_max_kept"], out["coh_pilot_min"], out["coh_median_all"]))
    for b in out["bands"]:
        print("  band %.1f MHz, %3d pilots: symbol clock vs sample clock %+.2f ppb; timing sd per symbol %.3f ns (robust %.3f), block means of 8/26/68 symbols %s ns; symbols excluded as outliers %d" % (
            b["band_mhz"], b["pilots"], b["rate_ppb"], b["sd_ns"], b["robust_sd_ns"], b["block_sd_ns"], b["excluded"]))
