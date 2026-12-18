#!/usr/bin/env python3
"""bbgad@pn511 -- ATSC 1.0 field-sync (PN511) arrival as a SoOP arm, timed against the PHC through an R1 session.

WHY AN R1 SESSION.  A dongle does not timestamp, host time is ~0.5 ms (run11), and at UHF the i210 comb is past its
sawtooth crossover (dominant order M ~ 4 at 519 MHz), so neither gives a UHF capture an epoch.  bbgld's `seq` items run
ONE continuous read_async session  HF 5 MHz -> ATSC chN -> HF 5 MHz:  the HF comb (carrier-dominant there) fixes the PHC
comb epoch at both ends, and the ATSC segment is placed on that grid by the shared sample count.  MEASURED 2026-10-05 on
BBG3: each retune shifts the sample timeline by a constant ~1.0 us (+-5 ns run to run) -- it goes into this arm's bias.

THE OBSERVABLE.  Odd comb harmonics fix the epoch only mod T/2 = 15.625 us (a half-period shift flips every odd line's
sign, which is absorbed by the LO phase).  So each field's arrival is known in PHC time mod 15.625 us.  The station emits
fields at t0 + N*T_field, T_field = 313*832/RS EXACTLY; the global field number N comes from host time (24 ms period >>
1 ms host error).  y = (arrival - N*T_field) mod 15.625 us is then the station field clock's phase against the PHC,
constant within a capture (checked: per-field scatter), drifting slowly with the station's rate offset.  It is UNWRAPPED
across sessions (per-channel state persisted), which needs |rate offset| < ~3e-8 at a 240 s cadence -- true of the
GPS-disciplined exciters the pilot ADEV implies.  The unknown integer cell and every fixed delay (retune shift, UHF vs HF
chain delay, station's own epoch) are constants: the arm's bias.  Arm observation z = -y_unwrapped (EXTINT's sign
convention: PHC ahead => negative).  Sigma = per-field MAD / sqrt(fields), floored.

Conventions PINNED two ways on 2026-10-05: real-data closure (no-retune halves close to +-12 ns; the non-mirror sign
choices miss by +-410 ns/s or +-2 us) leaves a MIRROR pair, and a synthetic comb with a known delay breaks the tie: the
estimator returns tau = +delay, and the dongle's true sample rate is fs*(1 - eps) with eps = harmonic-fit slope - 1
(a fast sample clock makes RF lines appear LOW).  Comb reference in session time = s/(fs*(1-eps)) + tau.

    bbgad_pn511.py --state /var/lib/bbgld/pn511-state.json        bbgad_pn511.py --selftest
"""
import argparse, glob, json, os, socket, sys, time
from fractions import Fraction
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); TOOLS = os.path.normpath(os.path.join(HERE, "..", "..", "tools"))
sys.path.insert(0, HERE); sys.path.append(TOOLS)       # TRANSITIONAL: pn511_core lives in tools/ (Survey's)
VERSION = "2026-11-07-expired"


EXPIRED_WINDOW_S = 3600.0


def expired_health(store, arm, path, now=None, ram_ttl_hint="RAM TTL"):
    """A capture's RAW was gone before this arm decoded it -- the RAM spool's TTL (2026-11-07) is too short for the arm's lag,
    e.g. under a disk stall.  Turn it into a NAMED alarm (Caleb): health spool:expired with the count in the last hour,
    rather than a fault line and a missing observation.  One key PER ARM, so two arms expiring in the same hour do not
    overwrite each other (Caleb).  Only ever FAIL: it clears by going STALE at max_age_s."""
    now = time.time() if now is None else now
    store.append(now); store[:] = [t for t in store if now - t < EXPIRED_WINDOW_S]
    return {"health": {"key": f"spool:expired:{arm}", "ok": False, "max_age_s": 3600, "t": now,
                       "summary": f"{arm}: raw gone before decode, {len(store)} in the last hour ({ram_ttl_hint} too short "
                                  f"for this arm's lag?); latest {os.path.basename(str(path))}"}}


def process_or_expired(arm, segs, store):
    """arm.process(segs), except that a raw gone before decode becomes ONE spool:expired health message for this session and
    the connection to bbgld SURVIVES (Caleb, 2026-11-07: it used to raise to the outer handler, tear the connection down and
    drop the session, leaving only a journal line)."""
    try:
        return arm.process(segs)
    except FileNotFoundError as e:
        h = expired_health(store, "pn511", e.filename or "?")["health"]
        return [("health", h)]
F0 = 32000.0; HALF = 1.0 / 64000.0; HALFF = Fraction(1, 64000)
T_FIELD = Fraction(313 * 832 * 286, 4500000 * 684)     # 24.1972 ms, exact
EPOCH_MAX_HZ = 62.5e6                                   # comb carrier-dominant below 1/(2*8 ns): the epoch tune must sit under it
T_EPOCH = 1791200000                                    # fixed integer origin for the global field count (host time)


def refuse_unknown_record(rec, path=None):
    """A consumer must REFUSE a record it does not understand, never read it anyway (the lead, 2026-12-18): handed an
    Airspy worker's record (iq_shared: one int16 stream file shared by every segment) this decoder would have read the
    whole stream as one uint8 segment and gone on without error.  Accepts only u8 IQ, one file per segment."""
    rec = rec or {}
    if rec.get("iq_shared"): raise ValueError(f"record {rec.get('id')}: iq_shared (one stream file, int16): not a u8 per-segment capture -- refused")
    fmt = rec.get("format")
    if fmt is not None and not str(fmt).startswith("u8 IQ"): raise ValueError(f"record {rec.get('id')}: format {fmt!r} is not u8 IQ -- refused")


def u8(path, rec=None):
    """MEMORY FIX (Bob-approved queued item; urgent after NewHat's 31 s host freeze, 2026-10-29): complex64, not complex128.
    The samples are 8-bit, so double precision carried nothing but bytes; bbgad@pn511 peaked at 734 MB on a 2 GB host.
    RULE (Caleb): any INDEX arithmetic on this output must be done in float64 -- under numpy 2's weak-scalar rules a Python
    int plus a float32 stays float32, which rounds sample positions to 0.25 at index ~4 M (field_walk was exactly that trap)."""
    refuse_unknown_record(rec, path)
    u = np.fromfile(path, dtype=np.uint8).astype(np.float32)
    return (((u[0::2] - 127.5) + 1j * (u[1::2] - 127.5)) / 127.5).astype(np.complex64)


_REF_CACHE = {}
_REF_CACHE_MAX = 32                                                   # LRU cap (Caleb): insurance against a pathological readback


def _build_reference(P, R, LO, pilot, bands, over=4, N=1 << 15, chunk=2048):
    """pn511_core.reference(), line for line, except the ONE heavy line -- the DTFT of the symbol sequence at N frequencies,
    an N x len(sym) complex128 outer product (~390 MB at N = 2**15) -- is evaluated in blocks of `chunk` frequencies (~24 MB).
    Each row's dot product is unchanged, so the result is the same; the selftest pins it against P.reference.  Built from
    pn511_core's own constants and helpers, so it cannot drift from them (Caleb's follow-up: the arm-start spike)."""
    Rh = R * over
    f = np.fft.fftfreq(N, 1.0 / Rh)
    sym = P.pn511_symbols()
    tn = np.arange(sym.size) / P.RS + 8.0 / P.RS
    A = np.empty(N, np.complex128)
    for i in range(0, N, chunk):
        A[i:i + chunk] = np.exp(-2j * np.pi * np.outer(f[i:i + chunk], tn)) @ sym
    fa = np.abs(f); f1 = (1 - P.ALPHA) * P.RS / 2; f2 = (1 + P.ALPHA) * P.RS / 2
    H = np.zeros(N); H[fa <= f1] = 1.0
    mm = (fa > f1) & (fa <= f2)
    H[mm] = np.sqrt(0.5 * (1 + np.cos(np.pi / (P.ALPHA * P.RS) * (fa[mm] - f1))))
    X = A * H
    X[f < 0] = 0.0; X[f > 0] *= 2.0
    M = np.zeros(N)
    for lo, hi in bands: M += P.tukey_mask(f, lo, hi)
    X *= np.clip(M, 0, 1)
    r = np.fft.ifft(X) * np.exp(2j * np.pi * (pilot - LO) * np.arange(N) / Rh)
    Y = np.fft.fft(r); fb = np.fft.fftfreq(N, 1.0 / Rh)
    Y[np.abs(fb) > R / 2 * 0.98] = 0.0
    r = np.fft.ifft(Y)[::over]
    return r[:int(1.4 * 511 * R / P.RS)]


def _reference(P, fs, lo, pilot, bands):
    """The PN511 matched filter, CACHED per (rate, tune, pilot, bands).  MEASURED 2026-10-29: pn511_core.reference() is the
    arm's memory peak, ~390 MB in ONE call (an outer product of 2**15 frequencies x the symbol count, complex128), and the arm
    rebuilt it for every channel of every 30 s session though it depends only on these four inputs.  Cached, the spike happens
    once per channel at arm start.  The shared pn511_core.reference is left alone for its other callers."""
    k = (round(float(fs), 3), round(float(lo), 3), round(float(pilot), 3), tuple((round(a, 3), round(b, 3)) for a, b in bands))
    if k in _REF_CACHE:
        _REF_CACHE[k] = _REF_CACHE.pop(k)                             # LRU: most recently used last
    else:
        if len(_REF_CACHE) >= _REF_CACHE_MAX: _REF_CACHE.pop(next(iter(_REF_CACHE)))
        _REF_CACHE[k] = _build_reference(P, fs, lo, pilot, list(bands)).astype(np.complex64)
    return _REF_CACHE[k]


def _correlate(x, ref, block=1 << 16):
    """Linear cross-correlation c[k] = sum_j x[k+j] * conj(ref[j]) (zero beyond the end), exactly what pn511_core.correlate
    computes, by OVERLAP-SAVE in blocks, in single precision.  MEASURED 2026-10-29: after the reference cache, the one
    full-length FFT (4.1 M points with its padded copies and scratch) was the arm's steady-state peak, +190 MB transient.  The
    reference is only ~136 taps, so blocks of 64 K need O(block) memory.  The shared pn511_core.correlate is left alone."""
    from scipy.fft import next_fast_len
    L = ref.size; N = x.size; M = next_fast_len(block + L - 1)
    R = np.conj(np.fft.fft(ref.astype(np.complex64), M))
    c = np.empty(N, np.complex64)
    for s0 in range(0, N, block):
        seg = x[s0:s0 + block + L - 1]                          # the block plus the L-1 samples its last outputs need
        b = min(block, N - s0)
        c[s0:s0 + b] = np.fft.ifft(np.fft.fft(seg, M) * R)[:b]  # fft(seg, M) zero-pads a short final block: linear, no wrap
    return c


def comb_lines(x, fs, fc, nfft=1 << 21, search=400.0, min_snr=15.0):
    nfft = min(nfft, 1 << int(np.floor(np.log2(x.size))))
    X = np.fft.fft(x[:nfft] * np.hanning(nfft)); P = np.abs(X) ** 2; L = np.log(P + 1e-30); b = fs / nfft
    out = []
    for n in range(int(np.ceil((fc - 0.4 * fs) / F0)), int((fc + 0.4 * fs) / F0) + 1):
        if n % 2 == 0: continue
        i0 = int(round((n * F0 - fc) / b)); k = int(search / b); win = np.arange(i0 - k, i0 + k + 1) % nfft
        j = int(np.argmax(P[win])); a, bb, c = L[win[max(j - 1, 0)]], L[win[j]], L[win[min(j + 1, len(win) - 1)]]
        den = a - 2 * bb + c; d = 0.5 * (a - c) / den if den != 0 else 0.0; idx = win[j]
        snr = 10 * np.log10(P[idx] / np.median(P[win]))
        if snr < min_snr: continue
        out.append((n, ((idx if idx < nfft / 2 else idx - nfft) + d) * b, float(np.angle(X[idx])) - np.pi * d * (nfft - 1) / nfft, snr))
    return out


def comb_epoch(x, fs, fc):
    """(tau mod 15.625 us, eps = harmonic-fit slope - 1, n_lines).  Comb reference at sample s is s/(fs*(1-eps)) + tau."""
    ls = comb_lines(x, fs, fc)
    if len(ls) < 8: return None, None, len(ls)
    n = np.array([l[0] for l in ls]); fo = np.array([l[1] for l in ls]); ph = np.array([l[2] for l in ls]); w = np.array([10 ** (l[3] / 20) for l in ls])
    co = np.linalg.lstsq(np.vstack([n * F0, np.ones_like(n)]).T, fo + fc, rcond=None)[0]; eps = co[0] - 1
    taus = np.linspace(0, HALF, 15625, endpoint=False)
    t0 = taus[np.argmax(np.abs(np.exp(1j * (ph[None, :] + 2 * np.pi * (n * F0)[None, :] * taus[:, None])) @ w))]
    tt = np.linspace(t0 - 2e-9, t0 + 2e-9, 401)
    tau = tt[np.argmax(np.abs(np.exp(1j * (ph[None, :] + 2 * np.pi * (n * F0)[None, :] * tt[:, None])) @ w))]
    return float(tau), float(eps), len(n)


def field_walk(c, fs, field_t, with_mag=False):
    mag = np.abs(c); med = np.median(mag); mad = np.median(np.abs(mag - med)) * 1.4826; step = field_t * fs
    k0 = int(np.argmax(mag)); j = -int(k0 // step); idx = []; sn = []; pk = []
    while True:
        c0 = k0 + j * step
        if c0 < 2: j += 1; continue
        if c0 > mag.size - 3: break
        lo, hi = max(int(c0 - 0.25 * step), 1), min(int(c0 + 0.25 * step), mag.size - 2); kk = lo + int(np.argmax(mag[lo:hi]))
        # float64 (2026-10-29): with a complex64 correlation, mag is float32, and kk + fr in float32 rounds every position
        # to 0.25 sample at indices ~4 M (error up to 0.125 sample = 61 ns) -- caught by the old-vs-new regression
        y0, y1, y2 = float(mag[kk - 1]), float(mag[kk]), float(mag[kk + 1]); den = y0 - 2 * y1 + y2; fr = 0.5 * (y0 - y2) / den if den != 0 else 0.0
        idx.append(kk + fr); sn.append((y1 - float(med)) / (float(mad) + 1e-12)); pk.append(y1 - 0.25 * (y0 - y2) * fr); j += 1
    return (np.array(idx), np.array(sn), np.array(pk)) if with_mag else (np.array(idx), np.array(sn))


def subsample(c, j, K=8, up=64):
    """Peak of |c| near integer lag j to ~1/100 sample, by windowed-sinc interpolation of the COMPLEX correlation; returns
    (position, |c| there).  Copied from tools/contobs.py (Survey, 2026-10-12): the parabola on |c| that field_walk uses is
    biased up to ~0.3 sample toward integer lags, periodic in the fractional position, and its height scallops with it.
    Search +-0.6 sample, not +-1 (contobs: with two paths 2.1 samples apart a +-1 search slid onto the stronger one)."""
    lo, hi = max(j - K, 0), min(j + K + 1, c.size)
    k = np.arange(lo, hi); u = j + np.arange(-int(0.6 * up), int(0.6 * up) + 1) / up
    D = u[:, None] - k[None, :]
    cu = (np.sinc(D) * 0.5 * (1 + np.cos(np.pi * np.clip(D / (K + 1), -1, 1)))) @ c[lo:hi]
    m = np.abs(cu); i = int(np.argmax(m))
    if 0 < i < m.size - 1:
        d = m[i - 1] - 2 * m[i] + m[i + 1]; di = 0.5 * (m[i - 1] - m[i + 1]) / d if d else 0.0
    else: di = 0.0
    return float(u[i] + di / up), float(m[i])


def field_fold(c, step, excl=50):
    """FOLD the correlation POWER over every whole field at the exact field period `step` (samples, at the TRUE sample rate).

    WHY (MEASURED 2026-10-05, MadHat's indoor feed, NANO1): the per-field walk needs each field > 8 sigma on its own and
    found 0/82 on ch19/24/33/34, while folding the same captures gave ch24 64-112 and ch19 27 against an empty-window
    control of ~5 -- the field sync was weak, not absent.  The arm uses the MEAN arrival per capture anyway, so folding
    costs it nothing it uses.  Returns dict(j0 = first-field arrival in samples (sub-sample), peak, control, K, hw)
    where peak/control are (value - median)/MAD of the folded profile, control the best value > excl samples from the
    peak (the empty-window control), hw the half-width at half height above the median, in samples."""
    pw = np.abs(c) ** 2; W = int(np.floor(step)); K = int((pw.size - W - 2) // step)
    if K < 2: return None
    prof = np.zeros(W)
    for k in range(K):
        s0 = k * step; i0 = int(np.floor(s0)); fr = s0 - i0
        prof += pw[i0:i0 + W] * (1 - fr) + pw[i0 + 1:i0 + W + 1] * fr
    med = float(np.median(prof)); mad = float(np.median(np.abs(prof - med))) * 1.4826 + 1e-30
    j = int(np.argmax(prof)); y0, y1, y2 = prof[(j - 1) % W], prof[j], prof[(j + 1) % W]
    den = y0 - 2 * y1 + y2; d = 0.5 * (y0 - y2) / den if den != 0 else 0.0
    q = prof.copy(); q[np.abs(((np.arange(W) - j + W // 2) % W) - W // 2) <= excl] = med
    half = med + 0.5 * (y1 - med); hw = 0
    while hw < excl and prof[(j + hw + 1) % W] > half and prof[(j - hw - 1) % W] > half: hw += 1
    return {"j0": (j + d) % W, "peak": (y1 - med) / mad, "control": (float(q.max()) - med) / mad, "K": K, "hw": hw + 0.5}


def t_sample0(U):
    """Wall time of the session's FIRST SAMPLE: the callback-timed `t_sample0` when the worker recorded it (2026-10-08),
    else `t_session_start`, which precedes it by the preamble (32-72 ms, MEASURED by Caleb; ~805 ms with a device open) and varies with it -- the
    measured cause of the +-5.93 us field-count flips."""
    v = U.get("t_sample0")
    return float(v) if v not in (None, "") else float(U["t_session_start"])


def field_number(ref, th0, rate_ppb=0.0):
    """The global field number of the field arriving at host time th0, CONTINUOUS from the previous session's (ref).

    MEASURED 2026-10-07 on both sites (epoch-gated data): between consecutive sessions y jumped by EXACTLY +-5.93 us --
    T_field mod 15.625 us, one field mis-counted -- in up to 40 % of pairs at MadHat (ch19/ch33) and ~10 % at NewHat,
    and almost never by anything else.  N was round((th - T_EPOCH)/T) every session, independently; a station whose field
    arrivals sit near that rounding boundary is numbered N or N+1 by ms-level host-time jitter.  These looked like
    recurring "multipath modes".  Carrying N forward by elapsed time instead puts the decision ~0.5 field from any
    boundary (the step between sessions is near an integer number of fields), so host jitter cannot flip it.  The
    numbering is consistent per site, which is all a bias needs.  ref = [t_ref, N_ref] or None.  Returns (N0, how)."""
    x = (th0 - T_EPOCH) / float(T_FIELD)
    if ref is None:
        return int(round(x)), "absolute (first session)"
    Ts = float(T_FIELD) / (1.0 + (rate_ppb or 0.0) * 1e-9)          # the station's own field period (a slow station's is longer)
    n = int(ref[1]) + int(round((th0 - float(ref[0])) / Ts))
    if abs(x - n) > 1.0:                                              # host-time jump or a gap the rate cannot bridge: restart
        return int(round(x)), f"RESET (continuity said {n}, host time {x:.2f})"
    return n, "continuous"


def placement_eps(eps_a, eps_b, epoch_ok):
    """This SESSION's own sample-rate estimate: the mean of the ep0 and ep1 fits when both exist and agree (epoch_ok), else ep0
    alone (2026-10-11).  Placement now uses smoothed_eps() of these, not this value directly."""
    return (eps_a + eps_b) / 2 if (eps_b is not None and epoch_ok) else eps_a


EPS_N, EPS_MAXAGE_S, EPS_JUMP, EPS_MINH = 15, 3600.0, 60e-9, 3
EPS_REJ_K, EPS_REJ_FLOOR, EPS_PAIR = 4.0, 15e-9, 30e-9


def regime_gate(st, regime_a, regime_b):
    """EVENT-DRIVEN clearing (2026-10-11, Bob): bbgld stamps every capture with its PHC frequency regime ('boot:n', bumped on
    bbgld start, a mode change, a slew start/end, a step).  If this session's ep0 regime differs from the history's, the
    history describes a different PHC frequency: clear it.  Returns 'cleared' | 'straddle' (ep0 and ep1 in different regimes:
    the event fell inside this session, so its own estimate mixes two frequencies -- place it with its own eps and keep it out)
    | 'same' | 'unknown' (an older bbgld that stamps nothing: the eps-inferred jump rule still applies)."""
    if regime_a is None: return "unknown"
    if regime_b is not None and regime_b != regime_a: return "straddle"
    if st.get("regime") not in (None, regime_a):
        st["hist"] = []; st["pending"] = None; st["regime"] = regime_a; return "cleared"
    st["regime"] = regime_a; return "same"


def smoothed_eps(st, t, m, n=EPS_N, maxage=EPS_MAXAGE_S, jump=EPS_JUMP, minh=EPS_MINH):
    """CAUSAL smoothed sample-rate error for placement (Bob: 'go ahead with the better epsilon work', 2026-10-11).
    st = {"hist": [[t, m], ...], "pending": [t, m] or None}, MUTATED.  Returns (eps for placement, what happened).
      * entries older than maxage drop out; the result is the mean of the last n, or m itself below minh entries;
      * a JUMP (a PHC frequency change: slew, free-run, restart) is declared only when TWO CONSECUTIVE sessions both sit
        > `jump` from the history median and within EPS_PAIR of each other: the history is then restarted from the pair.
        A LONE session that far off never restarts or enters the history (Caleb's review: as first deployed, one gross
        fit -- the ep0/ep1 gate passes anything up to 200 ppb -- restarted the history from itself).  It is placed with
        its OWN eps, not the history's: on 5 days of both hosts' data every such session was the first one after a real
        PHC event (MadHat's calibrations and free-runs: 32 held, 0 lone gross fits), and placing those with the stale
        history cost up to ~270 ppb x 8 s ~ 2 us each (post-reset ch33 TDEV(240 s) 42.6 -> 68.8 ns);
      * with >= 5 in the history, an estimate > 4 robust sd (floor 15 ppb) from the median is placed with the mean and kept
        out, so one bad fit cannot shift the next hour (a 100 ppb fit would move a 15-mean by 6.7 ppb, ~50 ns on ch33).
    WHY (measured 2026-10-11 on 43.5 h + 8.3 h of FoB0-FoB1 common view): ep0-ep1 disagree with sd 20 ppb (NewHat) / 12 ppb
    (MadHat), while consecutive session means differ by only what that fit noise predicts -- the true eps barely moves in
    240 s, so the per-session fit noise IS the placement error.  ch33 (8 s from ep0) TDEV(240 s): ep0 143.5, ep0/ep1 mean 110.9,
    this 56.1 ns; post-reset span 132.6 / 102.5 / 42.6 ns.  Without a jump reset the hour after MadHat's free-run was worse
    than no smoothing (ch33 TDEV(3360 s) 71 vs 25 ns)."""
    h = st.setdefault("hist", []); pend = st.get("pending")
    h[:] = [x for x in h if t - x[0] <= maxage]
    if pend is not None and t - pend[0] > maxage: pend = None
    mean = lambda: sum(v for _, v in h) / len(h)
    if not h:
        st["pending"] = None; h.append([t, m]); return m, "start"
    vals = sorted(v for _, v in h); med = vals[len(vals) // 2]
    if abs(m - med) > jump:
        if pend is not None and abs(m - pend[1]) <= EPS_PAIR:
            h[:] = [pend, [t, m]]; st["pending"] = None
            return (mean() if len(h) >= minh else m), "jump: history restarted from two agreeing sessions"
        st["pending"] = [t, m]
        return m, "held: session > jump from the history, placed with its own eps; history kept until a second agrees"
    st["pending"] = None
    if len(h) >= 5:
        mad = sorted(abs(v - med) for v in vals)[len(vals) // 2] * 1.4826
        if abs(m - med) > max(EPS_REJ_K * mad, EPS_REJ_FLOOR):
            return mean(), "rejected: outlier kept out of the history"
    h.append([t, m]); del h[:-n]
    return (mean() if len(h) >= minh else m), "used"


def station_phase(idx, sU, sA, tauA, fse, fs, t_session, N0=None):
    """Per field: y = (arrival - N*T_field) mod HALF.  N0 = the first field's global number (from field_number); without
    it N comes from host time per field, the pre-2026-10-07 behaviour.  Returns (y_mean mod HALF, per-field MAD)."""
    tref = sA / fse + tauA
    a = ((sU + idx) / fse - tref) % HALF
    th = t_session + (sU + idx) / fs
    if N0 is not None:
        N = int(N0) + np.arange(len(idx), dtype=np.int64)             # the fold's fields are consecutive
    else:
        N = np.round((th - T_EPOCH) / float(T_FIELD)).astype(np.int64)
    NT = np.array([float((int(k) * T_FIELD) % HALFF) for k in N])
    y = (a - NT) % HALF
    ym = (np.angle(np.mean(np.exp(2j * np.pi * y / HALF))) / (2 * np.pi) * HALF) % HALF
    r = ((y - ym + HALF / 2) % HALF) - HALF / 2
    return float(ym), float(np.median(np.abs(r)) * 1.4826)


def cmd_delta_s(uw, U):
    """How far bbgld MOVED y between this arm's previous session and this one, s: -(change of its commanded (PHC - GNSS)),
    because y ~ -(PHC - GNSS) + station.  0 when either end lacks cmd_disp_ns or they come from different bbgld processes
    (a restart resets the accumulator).  2026-11-08 MadHat: a +34 us re-acquire slew between two 240 s sessions, unmodelled,
    put the unwrap 2 x 15,625 ns off (Caleb's measurement)."""
    prev = uw.get("cmd"); d = U.get("cmd_disp_ns"); b = U.get("cmd_boot")
    if prev is None or d is None or b is None or prev[0] != b: return 0.0
    return -(float(d) - float(prev[1])) * 1e-9


def new_unwrap_epoch(uw, U):
    """True when this capture comes from a NEW bbgld process (cmd_boot changed) whose own commanded PHC move before it is
    nonzero.  Across a restart cmd_delta_s is 0 by construction (the accumulator restarts), so a startup slew or step would
    be unmodelled.  A restart with no move carries the integer (nothing commands the PHC while bbgld is down; bbgld is
    its only writer).  Residual gap, documented: a move by the OLD process after its last capture."""
    prev = uw.get("cmd"); d = U.get("cmd_disp_ns"); b = U.get("cmd_boot")
    return prev is not None and b is not None and d is not None and prev[0] != b and abs(float(d)) > 100.0


def unwrap_next(prev_unwrapped, y_new, dt=None, rate=None, cmd=0.0):
    """Continue an unwrapped series with a new value known mod HALF: choose the branch nearest the PREDICTED value,
    prev + rate*dt (rate in s/s).  Without a rate, nearest the previous value (the pre-2026-10-11 rule).

    MEASURED 2026-10-11: the station drifts +92.8 / +79.0 / +22.8 ns/s in y (ch19/24/33), so one 240 s session moves it
    22.3 / 19.0 / 5.5 us against a 7.8 us half-cell.  Nearest-previous therefore lands on an ALIAS one cell per 240 s from
    the truth (ch19 read +27.7 ns/s, ch24 +13.9) -- self-consistent while sessions are exactly 240 s apart, ~1 us wrong on
    every session that is not (MadHat's 225/255 s), and a wrong branch whenever a session is late or missed: 282 of 1488
    MadHat ch19 steps over 10-06..11.  With the rate predicted, 14 (all at restarts or the 10-08 ch24 rate switch)."""
    if prev_unwrapped is None: return y_new
    pred = prev_unwrapped + (rate * dt if (rate is not None and dt is not None) else 0.0) + float(cmd)   # + bbgld's own move
    k = round((pred - y_new) / HALF)
    return y_new + k * HALF


UNWRAP_N, UNWRAP_MIN, UNWRAP_GATE = 15, 5, 30e-9     # steps kept / needed; series rate must sit within 30 ns/s of the station rate
UNWRAP_STEP_MAX_S = 900.0                           # only steps this short teach the rate (a long gap may hide a branch error)


def unwrap_rate(steps, station_rate_ppb):
    """The rate (s/s, y sign) to predict the next unwrap with, and where it came from.

    The SERIES rate (median of recent unwrapped steps) is precise (~0.1 ns/s) but, learned from the series itself, cannot
    tell its own alias -- aliases are HALF/240 s = 65.1 ns/s apart.  The in-session STATION rate (field walk) is
    independent of the unwrap but biased per site by 12-15 ppb (NewHat -12, MadHat +15, 10-08..11), which is far inside
    half an alias.  So: use the series rate while it agrees with the station rate to within UNWRAP_GATE, else the
    station rate (CLAUDE.md: pick the alias from an INDEPENDENT rate).  y-rate = -station_rate_ppb (a slow station's fields
    arrive later and later)."""
    sta = None if station_rate_ppb is None else -float(station_rate_ppb) * 1e-9
    ser = float(np.median(steps)) if len(steps) >= UNWRAP_MIN else None
    if ser is not None and (sta is None or abs(ser - sta) < UNWRAP_GATE):
        return ser, "series"
    if sta is not None:
        return sta, "station"
    return None, "none"


def _welch(x, nfft=1 << 16):
    """Streaming Welch power (Hann), one block at a time so the transient is one block, not the segment."""
    w = np.hanning(nfft); acc = np.zeros(nfft); nb = len(x) // nfft
    for i in range(nb):
        acc += np.abs(np.fft.fft(x[i * nfft:(i + 1) * nfft] * w)) ** 2
    return np.fft.fftshift(acc / max(nb, 1))


def _line_track(x, fs, f_guess, blk_s=0.05):
    """A CW line's frequency and phase by single-bin DFTs on blk_s blocks: unwrap the block phases, fit a line.
    Returns (f_hz, phase_rad at sample 0, phase rms after the fit, rad).  Two passes: the first fit's slope refines f."""
    n = int(blk_s * fs); nb = len(x) // n; f = float(f_guess); t = np.arange(n) / fs
    for _ in range(2):
        e = np.exp(-2j * np.pi * f * t)
        z = np.array([np.dot(x[i * n:(i + 1) * n], e) * np.exp(-2j * np.pi * f * i * n / fs) for i in range(nb)])
        ph = np.unwrap(np.angle(z)); tc = (np.arange(nb) * n + 0.5 * n) / fs
        sl, ic = np.polyfit(tc, ph, 1); f += sl / (2 * np.pi)
    rms = float(np.std(ph - (sl * tc + ic)))
    ph0 = float(np.angle(np.exp(1j * (ic - sl * 0.0))))          # the fit's phase at sample 0 (the residual-f slope removed)
    return f, ph0, rms


def pilot_and_near_line(x, fs, f_pilot_bb, search_hz=20000.0, near_hz=40000.0, nfft=1 << 16):
    """LOG-ONLY (2026-10-06, Bob: 'add pilot logging'): the ATSC pilot and the strongest OTHER line within +-near_hz of it
    (on this bench, a comb line) in ONE capture, so a later analysis can difference their phases and cancel the tuner's
    arbitrary LO phase.  No harmonic number is claimed for the near line: at UHF the received comb line is a displaced
    PM sideband (M*f_m), and only the analysis can decide which.  SNR is peak bin over the band median AT THIS RBW
    (GLOSSARY: peak-over-median means nothing without its RBW)."""
    P = _welch(x, nfft); fr = (np.arange(nfft) - nfft // 2) * fs / nfft; rbw = fs / nfft
    med = float(np.median(P))
    def peak_in(lo, hi, excl=None):
        m = (fr >= lo) & (fr <= hi)
        if excl is not None: m &= np.abs(fr - excl) > 500.0
        if not m.any(): return None
        j = np.flatnonzero(m)[np.argmax(P[m])]
        if 0 < j < nfft - 1:                                     # quadratic interpolation on log power
            a, b, c = np.log(P[j - 1:j + 2] + 1e-30); d = 0.5 * (a - c) / (a - 2 * b + c)
        else: d = 0.0
        return fr[j] + d * rbw, 10 * np.log10(P[j] / med)
    out = {"pil_rbw_hz": round(rbw, 3)}
    pk = peak_in(f_pilot_bb - search_hz, f_pilot_bb + search_hz)
    if pk is None: return out
    fp, snr = pk; f, ph0, rms = _line_track(x, fs, fp)
    out.update(pilot_bb_hz=round(f, 4), pilot_ph_rad=round(ph0, 5), pilot_ph_rms_rad=round(rms, 5), pilot_snr_db=round(snr, 2))
    nk = peak_in(f - near_hz, f + near_hz, excl=f)
    if nk is not None:
        fn, sn = nk; f2, ph2, rms2 = _line_track(x, fs, fn)
        out.update(near_bb_hz=round(f2, 4), near_ph_rad=round(ph2, 5), near_ph_rms_rad=round(rms2, 5), near_snr_db=round(sn, 2))
    return out


class Arm:
    PILOT_COLS = ("t_session_start", "slot240", "host", "channel", "sU", "fs_hz", "fc_hz", "pilot_nominal_hz", "eps_ppb", "epoch_ok",
                  "pil_rbw_hz", "pilot_bb_hz", "pilot_ph_rad", "pilot_ph_rms_rad", "pilot_snr_db",
                  "near_bb_hz", "near_ph_rad", "near_ph_rms_rad", "near_snr_db", "eps_a_ppb")
    OBS_COLS = ("t_session_start", "slot240", "host", "channel", "detected", "y_ns", "y_unwrapped_ns", "z_ns", "sigma_ns", "peak",
                "control", "hw_ns", "fields", "tauA_ns", "eps_ppb", "sA", "sU", "retunes_before", "closure_ns", "fc_hz", "gain_db", "adc_peak", "eps_b_ppb", "epoch_ok", "station_rate_ppb", "rate_fields")

    def _log(self, row):
        """PERSIST EVERY SESSION'S NUMBERS (CLAUDE.md: a gate is data).  The FoB0/FoB1 corrections test pairs these offline by
        UTC slot; before 2026-10-06 01:3xZ the arm sent observations only into bbgld's KF and nothing was recoverable."""
        if not self.obslog: return
        new = not os.path.exists(self.obslog)
        with open(self.obslog, "a") as f:
            if new: f.write(",".join(self.OBS_COLS) + "\n")
            f.write(",".join("" if row.get(c) is None else str(row.get(c)) for c in self.OBS_COLS) + "\n")

    def _log_pilot(self, row):
        """Its OWN file (pn511-pilot-v2.csv beside the obs log; v2 2026-10-11 adds eps_a_ppb, the raw ep0 fit, and eps_ppb is now the ep0/ep1 mean used for placement), so the obs log's header -- which the OBS pusher reads --
        is untouched."""
        if not self.obslog: return
        path = os.path.join(os.path.dirname(self.obslog), "pn511-pilot-v2.csv"); new = not os.path.exists(path)
        with open(path, "a") as f:
            if new: f.write(",".join(self.PILOT_COLS) + "\n")
            f.write(",".join("" if row.get(c) is None else str(row.get(c)) for c in self.PILOT_COLS) + "\n")

    FIELD_COLS = ("t_session_start", "t_sample0", "host", "channel", "sU", "sA", "fs_hz", "eps_ppb", "k", "idx", "snr", "peak",
                  "idx_ws", "peak_ws")
    FIELD_KEEP_DAYS = 14                     # Survey, 2026-10-12: covers any overnight comparison; pull and archive anything older

    def _log_fields(self, U, sA, fs, eps, ch, idx, sn, pk, c=None):
        """EVERY field the walk found, one row each (Survey, 2026-10-12): the session aggregate averages a 1 Hz square to zero,
        and keeping raw costs ~5 GB/h.  idx is the sub-sample field-peak position WITHIN the segment (add sU for the session
        sample count, anchored by ep0 at sA, or absolutely by t_sample0 + (sU + idx)/fs); snr is (peak - median)/MAD of |corr|; peak the interpolated |corr| (unnormalised,
        comparable within one channel and gain).  idx/peak are field_walk's PARABOLA (biased ~+-0.3 sample, periodic in the
        fraction: fine for a half-second fold, NOT for code values); idx_ws/peak_ws are the windowed-sinc estimate on the complex
        correlation -- use those for anything that reads the code value or the peak height.
        t_sample0 is NOT a stream-open time: bbgld_radio's sample0_update takes, over the session's read_async callbacks, the
        minimum of (callback arrival - samples delivered so far / rate), so it carries the SMALLEST callback latency (selftest:
        +1.03 ms) plus host clock error, not a per-session buffer's worth.  Validate it against an SDP0 edge in kept raw before
        folding finer than ~ms (Caleb).  ~3 MB/h; one file per UTC day, files older than FIELD_KEEP_DAYS pruned."""
        if not self.obslog: return
        day = time.strftime("%Y%m%d", time.gmtime(float(U.get("t_session_start") or time.time())))
        path = os.path.join(os.path.dirname(self.obslog), f"pn511-fields-{day}.csv"); new = not os.path.exists(path)
        t0 = U.get("t_session_start"); sU = U["sample_index_since_session"]
        try: ts0 = f"{t_sample0(U):.6f}"            # host time of session sample 0 (~1 ms): the absolute sub-second anchor
        except Exception: ts0 = ""
        if new: self._prune_fields(os.path.dirname(path))
        with open(path, "a") as f:
            if new: f.write(",".join(self.FIELD_COLS) + "\n")
            for k in range(len(idx)):
                ws = subsample(c, int(round(idx[k]))) if c is not None else None
                f.write(f"{t0},{ts0},{self.host},{ch},{sU},{sA},{fs:.3f},{eps * 1e9:.3f},{k},{idx[k]:.3f},{sn[k]:.2f},{pk[k]:.6g},"
                        + (f"{ws[0]:.4f},{ws[1]:.6g}" if ws else ",") + "\n")

    def _prune_fields(self, d, now=None):
        cut = time.strftime("%Y%m%d", time.gmtime((now or time.time()) - self.FIELD_KEEP_DAYS * 86400))
        for p in glob.glob(os.path.join(d, "pn511-fields-*.csv")):
            day = os.path.basename(p)[len("pn511-fields-"):-4]
            if day.isdigit() and len(day) == 8 and day < cut:
                try: os.remove(p)
                except OSError: pass

    def __init__(self, state_path, sigma_floor_ns=20.0, fold_min=10.0, fold_over_control=2.0, obslog=None):
        # Detection gate on the FOLDED profile: an absolute floor AND a multiple of this capture's own empty-window control
        # (CLAUDE.md: gate on the run's own statistics, never a constant alone).  2026-10-05 data: detections 10.6-112 against
        # controls 4.3-5.9; refusals 4.4-5.6 against 4.4-4.8.
        self.obslog = obslog; self.host = socket.gethostname(); self.eps_agree = 0.2e-6
        self.path = state_path; self.floor = sigma_floor_ns; self.fold_min = fold_min; self.fold_over_control = fold_over_control
        try: self.st = json.load(open(state_path))
        except (OSError, ValueError): self.st = {}

    def save(self):
        tmp = self.path + ".tmp"; json.dump(self.st, open(tmp, "w")); os.replace(tmp, self.path)

    def process(self, segs):
        """segs: sidecars of one session, in order.  Returns list of (kind, payload) messages for bbgld."""
        import pn511_core as P
        # EPOCH segments = every non-ATSC segment below the sawtooth crossover, not just "HF" (2026-10-05): NANO1 has NO HF path
        # (R820T2, both direct branches unwired), so its epoch tune is low VHF in tuner mode.  What the epoch needs is a
        # CARRIER-dominant comb, i.e. f below the i210's 8 ns-tick crossover (62.5 MHz) -- not f below the tuner floor.
        hf = [s for s in segs if not str(s.get("label", "")).startswith("ch") and s["fc_hz"] < EPOCH_MAX_HZ]
        at = [s for s in segs if str(s.get("label", "")).startswith("ch")]
        if len(hf) < 1 or not at: return [("health", {"key": "pn511:session", "ok": False, "summary": "session lacks an epoch segment (< 62.5 MHz) or an ATSC segment"})]
        if any(sg.get("slewed") for sg in segs):
            # bbgld slewed or stepped the PHC during this session (Caleb, 2026-11-08): eps and the A->U bridge were measured on a
            # comb running ppm off, so y is corrupt.  Touch NO state (prev, steps, eps history) and report nothing; the next
            # session's prediction carries the move through cmd_disp_ns.
            return [("health", {"key": "pn511:slewed", "ok": True, "max_age_s": 900,
                                "summary": "session skipped: bbgld slewed or stepped the PHC during it (state untouched)"})]
        A = hf[0]; xA = u8(A["iq"], A); fs = float(A["rate_hz"])
        tauA, eps, nl = comb_epoch(xA, fs, A["fc_hz"]); del xA                # free before the ATSC segments (memory fix)
        if tauA is None: return [("health", {"key": "pn511:epoch", "ok": False, "summary": f"HF comb epoch failed ({nl} lines)"})]
        msgs = []; clo = None; epsB = None; epoch_ok = True
        if len(hf) >= 2:
            B = hf[-1]; tauB, epsB, nlB = comb_epoch(u8(B["iq"], B), fs, B["fc_hz"])
            if tauB is not None:
                e = (eps + epsB) / 2; dt = (B["sample_index_since_session"] - A["sample_index_since_session"]) / (fs * (1 - e)) + (tauB - tauA)
                k = dt / HALF; clo = (k - round(k)) * HALF * 1e9; nret = B.get("retunes_before", 0) - A.get("retunes_before", 0)
                ref = self.st.get("closure_ns", {}).get(str(nret))
                ok = ref is None or abs(clo - ref) < 50.0
                if ref is None: self.st.setdefault("closure_ns", {})[str(nret)] = clo
                msgs.append(("health", {"key": "pn511:closure", "ok": ok, "max_age_s": 900,
                    "summary": f"HF epoch closure over {nret} retunes {clo:+.0f} ns (learned {ref if ref is None else round(ref)}; eps {eps*1e9:+.0f}/{epsB*1e9:+.0f} ppb)"}))
        # EPOCH-FIT CONSISTENCY GATE (2026-10-06, measured): in 2 of 11 FoB1 sessions ep0 and ep1 disagreed by ~2 ppm in eps
        # (normally <= 30 ppb) -- a grossly failed fit that would misplace every arrival in the session.  No observation then.
        if epsB is not None and abs(eps - epsB) > self.eps_agree:
            epoch_ok = False
            msgs.append(("health", {"key": "pn511:epoch", "ok": False, "max_age_s": 900,
                "summary": f"ep0/ep1 sample-rate fits disagree by {abs(eps - epsB) * 1e9:.0f} ppb (> {self.eps_agree * 1e9:.0f}): session not observed"}))
        # SEGMENT PLACEMENT uses the MEAN of the ep0 and ep1 sample-rate fits (Bob, 2026-10-11; Caleb's derivation): a single
        # ep0 fit's ~5 ppb error grows with each segment's distance from ep0 (ch19 ~2.7 s in, ch33 ~7.5 s in: ~19 vs ~53 ns
        # in the FoB0-FoB1 common view), and ep1 sits after the last ATSC segment, so the mean halves the variance.  eps_ppb
        # is logged as the eps ACTUALLY USED, because bbgnd_txfilter/bbgad_signet back it out before applying their own
        # smoothed eps; the raw ep0 fit goes to eps_a_ppb.  Only when the two fits agree (the gate above) -- else ep0 alone.
        # SMOOTHED across sessions (2026-10-11): the session's own estimate goes into a causal 1 h history (cleared on a
        # >60 ppb jump) and placement uses its mean -- see smoothed_eps().  Only sessions whose fits agree feed it.  eps_ppb is
        # still logged as the eps USED; the session's own m is (eps_a_ppb in pilot-v2 + eps_b_ppb) / 2 -- so the identity
        # eps_a = 2*eps_ppb - eps_b_ppb holds ONLY for rows before this change.
        eps_a = eps; eps_m = placement_eps(eps, epsB, epoch_ok)
        t_sess = float(A.get("t_session_start") or time.time())
        es = self.st.setdefault("eps_smooth", {"hist": self.st.pop("eps_hist", []), "pending": None})
        rg = regime_gate(es, A.get("phc_regime"), B.get("phc_regime") if len(hf) >= 2 else None)
        if not epoch_ok: eps, eps_how = eps_m, "own (epoch not ok)"
        elif rg == "straddle": eps, eps_how = eps_m, "own (a PHC regime change fell inside this session)"
        else:
            eps, eps_how = smoothed_eps(es, t_sess, eps_m)
            if rg == "cleared": eps_how = f"cleared: bbgld PHC regime -> {A.get('phc_regime')}; " + eps_how
        if not eps_how.startswith(("used", "start")):
            msgs.append(("health", {"key": "pn511:eps", "ok": eps_how.startswith(("jump", "cleared", "own (a PHC")), "max_age_s": 900,
                                    "summary": f"eps {eps_m * 1e9:+.1f} ppb: {eps_how}; placed with {eps * 1e9:+.1f} ppb"}))
        fse = fs * (1 - eps); joint = []
        for U in at:
            ch = int(str(U["label"])[2:]); pilot = P.channel_edge(ch) + P.PILOT_OFFSET; lo = float(U["fc_hz"]); off = lo - pilot
            ref = _reference(P, fs, lo, pilot, ((off - 0.45 * fs, off + 0.45 * fs),))
            step = float(T_FIELD) * fse                      # samples per field at the TRUE sample rate
            xU = u8(U["iq"], U)
            cU = _correlate(xU, ref)
            try:                                              # LOG-ONLY: a pilot failure must never cost the arm its observation
                pl = pilot_and_near_line(xU, fs, -off)
                self._log_pilot({"t_session_start": U.get("t_session_start"), "slot240": int(float(U.get("t_session_start", 0)) // 240),
                                 "host": self.host, "channel": ch, "sU": U["sample_index_since_session"], "fs_hz": fs, "fc_hz": lo,
                                 "pilot_nominal_hz": pilot, "eps_ppb": round(eps * 1e9, 3), "epoch_ok": int(epoch_ok),
                                 "eps_a_ppb": round(eps_a * 1e9, 3), **pl})
            except Exception as e:
                msgs.append(("health", {"key": f"pn511:pilot-log:ch{ch}", "ok": False, "max_age_s": 900,
                                        "summary": f"pilot logging failed: {type(e).__name__}: {e}"}))
            del xU
            F = field_fold(cU, step)
            # STATION RATE from the within-segment field period (2026-10-06, measured ~11 ppb per session at FoB1): per-field
            # arrivals vs field number, scaled by this session's TRUE sample rate.  Only where >= 30 fields clear 8 sigma alone
            # (a weak site's per-field walk is noise).  Resolves the 240 s aliasing of the per-slot advance (bbgnd design §2).
            rate_ppb = None; nrf = 0
            try:
                idxw, snw, pkw = field_walk(cU, fs, T_FIELD, with_mag=True); gw = snw > 8.0; nrf = int(gw.sum())
                try: self._log_fields(U, A["sample_index_since_session"], fs, eps, ch, idxw, snw, pkw, c=cU)
                except Exception as e: print(f"pn511: field log failed: {type(e).__name__}: {e}", flush=True)   # never the arm
                if nrf >= 30:
                    nn = np.round((idxw[gw] - idxw[gw][0]) / (float(T_FIELD) * fs))
                    rate_ppb = (float(T_FIELD) / (np.polyfit(nn, idxw[gw], 1)[0] / fse) - 1) * 1e9
            except Exception:
                rate_ppb = None
            del cU                                                    # last use above: free before the next segment (memory fix)
            arm = f"pn511:ch{ch}"
            base = {"t_session_start": U.get("t_session_start"), "slot240": int(float(U.get("t_session_start", 0)) // 240), "host": self.host,
                    "channel": ch, "tauA_ns": round(tauA * 1e9, 3), "eps_ppb": round(eps * 1e9, 3), "sA": A["sample_index_since_session"],
                    "sU": U["sample_index_since_session"], "retunes_before": U.get("retunes_before"), "closure_ns": None if clo is None else round(clo, 1),
                    "fc_hz": U.get("fc_hz"), "gain_db": U.get("gain_db"), "adc_peak": U.get("adc_peak"),
                    "peak": None if F is None else round(F["peak"], 2), "control": None if F is None else round(F["control"], 2),
                    "hw_ns": None if F is None else round(F["hw"] / fse * 1e9, 1), "fields": None if F is None else F["K"],
                    "eps_b_ppb": None if epsB is None else round(epsB * 1e9, 3), "epoch_ok": int(epoch_ok),
                    "station_rate_ppb": None if rate_ppb is None else round(rate_ppb, 2), "rate_fields": nrf}
            if not epoch_ok or F is None or F["peak"] < self.fold_min or F["peak"] < self.fold_over_control * max(F["control"], 1e-9):
                msgs.append(("health", {"key": arm, "ok": False, "max_age_s": 900,
                    "summary": (f"ch{ch}: folded {F['K']} fields, peak {F['peak']:.1f} vs control {F['control']:.1f} "
                                f"(need >= {self.fold_min:g} and >= {self.fold_over_control:g}x control) -- no observation") if F else f"ch{ch}: segment too short to fold"}))
                self._log({**base, "detected": 0})
                continue
            idx = F["j0"] + np.arange(F["K"]) * step
            th0 = t_sample0(U) + (U["sample_index_since_session"] + idx[0]) / fs
            fr = self.st.setdefault("fieldref", {}).get(arm)
            if rate_ppb is not None:                                 # the station's rate, smoothed, for long-gap bridging
                rp = self.st.setdefault("rate_ppb", {})              # FIRST: the right-hand side used to read it before it
                rp[arm] = rate_ppb if arm not in rp else 0.95 * rp[arm] + 0.05 * rate_ppb   # existed (KeyError, NewHat 01:34Z)
            N0, how = field_number(fr, th0, self.st.get("rate_ppb", {}).get(arm, 0.0))
            self.st["fieldref"][arm] = [th0, N0]
            if how.startswith("RESET"):
                msgs.append(("health", {"key": f"pn511:fieldcount:ch{ch}", "ok": False, "max_age_s": 900, "summary": f"ch{ch}: field count {how}"}))
            ym, _ = station_phase(idx, U["sample_index_since_session"], A["sample_index_since_session"], tauA, fse, fs,
                                  t_sample0(U), N0=N0)
            prev = self.st.get("unwrapped", {}).get(arm)
            uw = self.st.setdefault("unwrap", {}).setdefault(arm, {"t": None, "steps": [], "regime": None})
            dt = None if (prev is None or uw["t"] is None) else th0 - uw["t"]
            r_uw, r_src = unwrap_rate(uw["steps"], self.st.get("rate_ppb", {}).get(arm))
            dcmd = cmd_delta_s(uw, U)
            if new_unwrap_epoch(uw, U):
                # a NEW bbgld process that has already moved the PHC before this capture: that move is unmodelled here, so the
                # integer is not carried across it -- a new unwrap epoch, flagged (Caleb's restart question, 2026-11-08)
                prev = None; uw["steps"] = []; uw["epoch"] = int(uw.get("epoch", 0)) + 1
                msgs.append(("health", {"key": f"pn511:unwrap-epoch:ch{ch}", "ok": True, "max_age_s": 3600,
                                        "summary": f"ch{ch}: new unwrap epoch {uw['epoch']} (bbgld restarted and moved the PHC "
                                                   f"{float(U['cmd_disp_ns']):+.0f} ns before its first capture)"}))
            yu = unwrap_next(prev, ym, dt, r_uw, dcmd); self.st.setdefault("unwrapped", {})[arm] = yu
            reg = A.get("phc_regime")
            # a step teaches the rate only if it is short and inside one PHC regime (a slew or step moves the PHC phase,
            # and with it every y, by an amount no station rate predicts)
            if dt is not None and 0 < dt <= UNWRAP_STEP_MAX_S and (reg is None or reg == uw["regime"]):
                uw["steps"] = (uw["steps"] + [(yu - prev - dcmd) / dt])[-UNWRAP_N:]   # the STATION's rate: bbgld's move removed
            uw.update(t=th0, regime=reg, rate_ns_s=None if r_uw is None else round(r_uw * 1e9, 3), src=r_src,
                      cmd=(None if U.get("cmd_disp_ns") is None or U.get("cmd_boot") is None else (U["cmd_boot"], float(U["cmd_disp_ns"]))))
            # DERIVED, not yet validated against a repeat: peak half-width over sqrt(folded SNR).  Multipath (~150-250 ns flat in
            # tau on this observable) will dominate at good SNR; the floor and the KF's own residuals are the real check.
            sig = max(F["hw"] / fse / np.sqrt(F["peak"]) * 1e9, self.floor)
            msgs.append(("arm", {"name": arm, "sigma_ns": sig, "kind": f"ATSC field sync ch{ch} (R1 session)", "auth": "NONE",
                                 "bias": True, "prior_sd_ns": HALF * 1e9, "tx_q_ns2_s": 1.0,
                                 "rate": True, "rate_prior_sd": 150.0}))
            # TIMESTAMPED (2026-10-06): y is this segment's mean field-train phase, so it describes the middle of the 2 s
            # ATSC segment; bbgld relates it to now (the session is processed tens of seconds after capture).
            t_obs = t_sample0(U) + (U["sample_index_since_session"] + 0.5 * float(U.get("nsamp", 4096000))) / fs
            joint.append({"arm": arm, "z_ns": -yu * 1e9, "sigma_ns": sig, "t": time.time(), "t_obs": t_obs})
            self._log({**base, "detected": 1, "y_ns": round(ym * 1e9, 3), "y_unwrapped_ns": round(yu * 1e9, 3), "z_ns": round(-yu * 1e9, 3),
                       "sigma_ns": round(sig, 2)})
            msgs.append(("health", {"key": arm, "ok": True, "max_age_s": 900,
                "summary": f"ch{ch}: folded {F['K']} fields, peak {F['peak']:.1f} vs control {F['control']:.1f}, half-width {F['hw']/fse*1e9:.0f} ns, sigma {sig:.0f} ns"}))
        if joint:
            # JOINT (2026-10-06): one session's channels share its epoch fit, so they go as ONE set with that shared error.
            msgs.append(("obsset", {"items": joint, "shared_sd_ns": 150.0}))
        self.save()
        return msgs


def run(a):
    arm = Arm(a.state, obslog=a.obslog); sessions = {}; sock = None; announced = set(); expired = []
    while True:
        try:
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); sock.connect(a.sock); f = sock.makefile("r")
            send = lambda m: sock.sendall((json.dumps(m) + "\n").encode())
            send({"hello": {"observer": "pn511", "version": VERSION, "arms": []}}); send({"subscribe": {"all": True}}); announced = set()
            for line in f:
                cap = json.loads(line).get("capture")
                if not cap or not str(cap.get("item", "")).startswith(a.item) or not cap.get("session_id") or not cap.get("meta"): continue
                sid = cap["session_id"]; m = json.load(open(cap["meta"]))
                m.update({k: cap[k] for k in ("cmd_disp_ns", "cmd_boot") if k in cap})   # bbgld's commanded PHC move (2026-11-08)
                sessions.setdefault(sid, []).append(m)
                segs = sorted(sessions[sid], key=lambda s: s["sample_index_since_session"])
                if len(segs) < a.segments: continue
                del sessions[sid]
                for kind, p in process_or_expired(arm, segs, expired):
                    if kind == "arm":
                        if p["name"] not in announced:
                            send({"hello": {"observer": "pn511", "version": VERSION, "arms": [p]}}); announced.add(p["name"])
                    else:
                        send({kind: p})
        except Exception as e:
            print(f"fault: {type(e).__name__}: {e}; retry in 10 s", flush=True); time.sleep(10)


def _selftest():
    # a record this decoder does not understand is REFUSED before any read (2026-12-18): an Airspy worker's shared int16
    # stream (iq_shared), or a non-u8 format; a plain u8 record with or without a format field passes
    for bad in ({"id": "a", "iq_shared": True, "format": "int16 IQ"}, {"id": "b", "format": "cs16"}):
        try: refuse_unknown_record(bad); raise AssertionError(f"{bad} accepted")
        except ValueError: pass
    refuse_unknown_record({"id": "c", "format": "u8 IQ interleaved, (v-127.5)/127.5"}); refuse_unknown_record({}); refuse_unknown_record(None)
    # spool:expired (2026-11-07): a session whose raw was unlinked before decode yields ONE health message, no exception
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        arm = Arm(os.path.join(td, "state.json"))
        gone = os.path.join(td, "gone_ep0.iq")
        segs = [{"label": "ep0", "fc_hz": 30.048e6, "rate_hz": 2.048e6, "iq": gone, "sample_index_since_session": 0,
                 "t_session_start": 1.8e9, "session_id": "s"},
                {"label": "ch19", "fc_hz": 500.80944e6, "rate_hz": 2.048e6, "iq": os.path.join(td, "gone_ch19.iq"),
                 "sample_index_since_session": 4096000, "t_session_start": 1.8e9, "session_id": "s"}]
        out = process_or_expired(arm, segs, [])
        assert len(out) == 1 and out[0][0] == "health" and out[0][1]["key"] == "spool:expired:pn511" and "pn511" in out[0][1]["summary"], out
    print("  spool:expired: a session whose raw is gone yields one named health alarm, and does not raise   PASS")
    # placement eps (2026-10-11): mean of ep0/ep1 when both exist and agree; ep0 alone otherwise.  With independent ~5 ppb fit
    # errors the mean's placement error at 7.5 s is ~1/sqrt(2) of ep0's -- measured on 20k synthetic sessions.
    import random as _r
    g = _r.Random(1); ea = eb = 0.0; n = 20000
    for _ in range(n):
        a, b = g.gauss(0, 5e-9), g.gauss(0, 5e-9)
        ea += (a * 7.5) ** 2; eb += (placement_eps(a, b, True) * 7.5) ** 2
    ratio = (eb / ea) ** 0.5
    assert 0.66 < ratio < 0.75, ratio
    assert placement_eps(1e-6, None, True) == 1e-6 and placement_eps(1e-6, 3e-6, False) == 1e-6
    print(f"  placement eps: ep0/ep1 mean cuts the 7.5 s placement error to {ratio:.2f} of ep0 alone; ep0 used when ep1 is missing or the fits disagree   PASS")
    # smoothed eps: (1) white fit noise is averaged ~1/sqrt(15); (2) a LONE gross fit neither clears the history nor is placed
    # with its own eps; (3) a 100 ppm PHC slew (two agreeing sessions) restarts the history; (4) a 4-sd outlier stays out;
    # (5) a gap > 1 h ages the history out.  Each case is built to make the rule fire (CLAUDE.md: make the safeguard FIRE).
    es = {}; g = _r.Random(2); se = sm = 0.0; t0 = 1e9
    for k in range(400):
        m = 500e-9 + g.gauss(0, 10e-9); e, _ = smoothed_eps(es, t0 + 240 * k, m)
        if k >= 20: se += (e - 500e-9) ** 2; sm += (m - 500e-9) ** 2
    red = (se / sm) ** 0.5
    assert 0.2 < red < 0.35, red
    assert len(es["hist"]) == EPS_N
    before = list(es["hist"]); e, how = smoothed_eps(es, t0 + 240 * 400, 500e-9 + 150e-9)
    assert how.startswith("held") and e == 500e-9 + 150e-9 and es["hist"] == before, (how, e)
    e, how = smoothed_eps(es, t0 + 240 * 401, 500e-9 + g.gauss(0, 10e-9))
    assert how == "used" and es["pending"] is None, how
    smoothed_eps(es, t0 + 240 * 402, 500e-9 + 100e-6)
    e, how = smoothed_eps(es, t0 + 240 * 403, 500e-9 + 100e-6 + 5e-9)
    assert how.startswith("jump") and len(es["hist"]) == 2, (how, len(es["hist"]))
    e, how = smoothed_eps(es, t0 + 240 * 404, 500e-9 + 100e-6)
    assert abs(e - (500e-9 + 100e-6)) < 5e-9, e
    for k in range(405, 420): smoothed_eps(es, t0 + 240 * k, 500e-9 + 100e-6 + g.gauss(0, 5e-9))
    n0 = len(es["hist"]); e, how = smoothed_eps(es, t0 + 240 * 420, 500e-9 + 100e-6 + 45e-9)
    assert how.startswith("rejected") and len(es["hist"]) == n0, how
    e, how = smoothed_eps(es, t0 + 240 * 421 + 7200, 520e-9)
    assert how == "start" and len(es["hist"]) == 1 and e == 520e-9, (how, e)
    # event-driven clearing: a new regime on ep0 clears a full history BEFORE the session is used; a session whose ep0 and ep1
    # carry different regimes is a straddle; an unstamped (older bbgld) capture leaves the history alone.
    es2 = {"hist": [[t0 + 240 * k, 500e-9] for k in range(10)], "pending": None, "regime": "1:0"}
    assert regime_gate(es2, "1:0", "1:0") == "same" and len(es2["hist"]) == 10
    assert regime_gate(es2, None, None) == "unknown" and len(es2["hist"]) == 10
    assert regime_gate(es2, "1:0", "1:1") == "straddle" and len(es2["hist"]) == 10
    assert regime_gate(es2, "1:1", "1:1") == "cleared" and es2["hist"] == [] and es2["regime"] == "1:1"
    assert regime_gate(es2, "2:0", None) == "cleared" and es2["regime"] == "2:0"
    print(f"  smoothed eps: white fit noise cut to {red:.2f}; a bbgld PHC-regime change clears the history, a straddling session stays out; a lone 150 ppb session never enters or restarts the history; two agreeing sessions after a 100 ppm slew restart it; a 4-sd outlier stays out; a 2 h gap ages it out   PASS")
    rng = np.random.default_rng(7); fs = 2048000.0; n = 1 << 20; t = np.arange(n) / fs
    # comb epoch on a synthetic 30%-duty 32 kHz pulse train seen at fc=5 MHz in tuner mode, known delay
    for tau_true in (3.21e-6, 11.0e-6):
        fc = 5e6; sig = np.zeros(n, complex)
        for m in range(int((fc - 0.4 * fs) / F0), int((fc + 0.4 * fs) / F0) + 1):
            if m % 2 == 0: continue
            sig += np.exp(1j * (2 * np.pi * (m * F0 - fc) * t - 2 * np.pi * m * F0 * tau_true + 0.7))
        x = sig / 30 + 0.01 * (rng.normal(size=n) + 1j * rng.normal(size=n))
        tau, eps, nl = comb_epoch(x, fs, fc)
        err = ((tau - tau_true + HALF / 2) % HALF) - HALF / 2      # a comb delayed by tau_true is estimated as +tau_true
        assert abs(err) < 2e-9 and abs(eps) < 1e-9, (tau, tau_true, err, eps)
    # station phase: fields every T_FIELD exactly, PHC = truth -> y constant, scatter ~ 0
    T = float(T_FIELD); th0 = 1791230000.123; idx = np.arange(80) * T * fs + 5000.0
    ym, mad = station_phase(idx, 0, 0, 0.0, fs, fs, th0)
    assert mad < 1e-9, mad
    # unwrap: a slow drift across the cell boundary is followed, not folded
    seq = [((14e-6 + k * 1e-6) % HALF) for k in range(6)]; u = None; out = []
    for v in seq: u = unwrap_next(u, v); out.append(u)
    assert np.allclose(np.diff(out), 1e-6), out
    # unwrap with a rate (2026-10-11): ch19 at +92.8 ns/s in y, sessions 225/240/255 s apart, one missed.  Nearest-previous
    # takes an alias (and ~1 us errors off the 240 s grid); the rate-predicted unwrap, seeded by a station rate 15 ppb off,
    # recovers the true series, and its series rate then wins over the station rate.  A station rate within 30 ns/s of the
    # ALIAS is refused as the seed the other way round: the series is gated against the station, never the reverse.
    r_true = 92.8e-9; ts_ = np.cumsum([0] + [240, 225, 255, 240, 240, 480, 240, 225, 255, 240, 240, 240, 255, 225, 240, 240, 240])
    ys = (3e-6 + r_true * ts_ + np.random.default_rng(11).normal(0, 80e-9, len(ts_))) % HALF   # own rng: the fold test below is seed-sensitive
    u_old = None; old = []
    for v in ys: u_old = unwrap_next(u_old, v); old.append(u_old)
    steps, u, prev_t, new = [], None, None, []
    for t, v in zip(ts_, ys):
        r, src = unwrap_rate(steps, -(92.8 + 15.0))            # station rate in ppb, z sign: biased by 15
        dt = None if prev_t is None else t - prev_t
        un = unwrap_next(u, v, dt, r)
        if u is not None and dt <= UNWRAP_STEP_MAX_S: steps = (steps + [(un - u) / dt])[-UNWRAP_N:]
        u, prev_t = un, t; new.append(un)
    truth = 3e-6 + r_true * ts_
    e_new = np.array(new) - truth; e_old = np.array(old) - truth
    assert np.ptp(e_new) < 1e-6 and src == "series" and abs(r - r_true) < 2e-9, (np.ptp(e_new), src, r)
    assert np.ptp(e_old) > HALF, np.ptp(e_old)
    assert unwrap_rate([27.7e-9] * 10, -92.8)[1] == "station"    # a series on the alias is overruled by the station rate
    # fold: per-field SNR far below the per-field gate, yet folded it is found at the right sub-sample offset; noise is refused
    step = T * fs; N = int(40.5 * step); j_true = 12345.4
    for amp, want in ((0.6, True), (0.0, False)):
        c = (rng.normal(size=N) + 1j * rng.normal(size=N)) / np.sqrt(2)
        for k in range(40):
            p = j_true + k * step; i = int(np.floor(p)); f = p - i
            c[i] += amp * 3.0 * (1 - f); c[i + 1] += amp * 3.0 * f
        F = field_fold(c, step); ok = F["peak"] >= 10.0 and F["peak"] >= 2.0 * F["control"]
        assert ok == want, (amp, F)
        if want:
            _, sn = field_walk(c, fs, T_FIELD)
            assert (sn > 8.0).sum() == 0, "case must be invisible to the per-field gate, or it does not test folding"
            assert abs(F["j0"] - j_true) < 0.5, F
    # The rate-smoothing branch on a FRESH state (2026-10-08: it raised KeyError on NewHat for every session with a station
    # rate -- the selftest above never had one, so the branch had never run).
    import tempfile
    _A = Arm(os.path.join(tempfile.mkdtemp(), "st.json")); arm_ = "pn511:ch19"
    for rp_ in (-93.0, -94.0):
        rp = _A.st.setdefault("rate_ppb", {}); rp[arm_] = rp_ if arm_ not in rp else 0.95 * rp[arm_] + 0.05 * rp_
    assert abs(_A.st["rate_ppb"][arm_] - (-93.05)) < 1e-9
    assert t_sample0({"t_sample0": 100.25, "t_session_start": 100.0}) == 100.25
    assert t_sample0({"t_sample0": None, "t_session_start": 100.0}) == 100.0 and t_sample0({"t_session_start": 100.0}) == 100.0
    # FIELD-COUNT CONTINUITY (2026-10-07): a station whose fields arrive exactly ON the rounding boundary, sessions every 240 s
    # with +-3 ms host jitter and ch19's -93 ppb rate.  Host-time rounding mis-counts often (the measured +-5.93 us flips);
    # the continuous numbering must keep N - N_true CONSTANT in every session.
    rj = np.random.default_rng(11); Tf = float(T_FIELD); Ts = Tf / (1 - 93e-9); n0 = 3_570_000; ref = None
    old_off, new_off = [], []
    for k in range(200):
        Nt = n0 + int(round(240.0 * k / Ts))                          # the station's field nearest each 240 s session
        # its arrival: ON the host grid's rounding boundary (phase 0.5) at the start, then drifting at the station's rate
        th = T_EPOCH + (n0 + 0.5) * Tf + (Nt - n0) * Ts + rj.uniform(-0.003, 0.003)
        old_off.append(int(round((th - T_EPOCH) / Tf)) - Nt)
        n0, how = field_number(ref, th, -93.0); ref = [th, n0]; new_off.append(n0 - Nt)
    assert len(set(new_off)) == 1, set(new_off)
    flips_old = sum(1 for a, b in zip(old_off, old_off[1:]) if a != b)
    assert flips_old >= 20, flips_old
    print(f"  field-count continuity: arrivals on the rounding boundary, +-3 ms host jitter: host-time rounding flips "
          f"{flips_old} times in 200 sessions, the continuous count 0   PASS")
    # PILOT LOG (2026-10-06): known-answer.  A pilot and a stronger line 23.4 kHz away, each with a known frequency and phase,
    # in noise and quantised to the u8 grid; both must come back, and the near-line search must not return the pilot itself.
    ns = int(2.0 * fs); tt = np.arange(ns) / fs
    fpil, ppil, fnr, pnr = -14321.37, 1.234, -14321.37 + 23412.9, -2.5
    xx = 0.05 * np.exp(1j * (2 * np.pi * fpil * tt + ppil)) + 0.2 * np.exp(1j * (2 * np.pi * fnr * tt + pnr))
    xx += 0.3 * (rng.standard_normal(ns) + 1j * rng.standard_normal(ns))
    xx = (np.round(xx.real * 127.5) + 1j * np.round(xx.imag * 127.5)) / 127.5
    pl = pilot_and_near_line(xx, fs, fpil + 900.0)                  # a guess 900 Hz off, as an LO error would leave it
    dph = lambda a, b: abs(np.angle(np.exp(1j * (a - b))))
    assert abs(pl["pilot_bb_hz"] - fpil) < 0.01 and dph(pl["pilot_ph_rad"], ppil) < 0.05, pl
    assert abs(pl["near_bb_hz"] - fnr) < 0.01 and dph(pl["near_ph_rad"], pnr) < 0.02, pl
    assert pl["pilot_ph_rms_rad"] < 0.1 and pl["pilot_snr_db"] > 10 and pl["pil_rbw_hz"] == round(fs / 65536, 3), pl
    del xx, tt
    print(f"  pilot log: pilot {pl['pilot_bb_hz'] - fpil:+.4f} Hz / {dph(pl['pilot_ph_rad'], ppil):.3f} rad, "
          f"near line {pl['near_bb_hz'] - fnr:+.4f} Hz / {dph(pl['near_ph_rad'], pnr):.3f} rad from truth   PASS")
    # PER-FIELD LOG (Survey + Caleb, 2026-10-12): every walked field lands as a row with its sub-sample position, snr, peak and
    # the session's absolute anchor; with_mag must not change the walk's positions.
    fs2 = 2.048e6; stp = float(T_FIELD) * fs2; cc = 0.05 * (rng.standard_normal(int(fs2)) + 1j * rng.standard_normal(int(fs2)))
    tru = [1000.3 + k * stp for k in range(int((cc.size - 1100) // stp))]
    for k, x0 in enumerate(tru):                    # a BAND-LIMITED peak (+-0.45 fs, as the real correlation is): sinc(0.9 x)
        x0 += (k % 7) / 7.0; tru[k] = x0; n_ = np.arange(int(x0) - 40, int(x0) + 41)
        cc[n_] += 4.0 * np.sinc(0.9 * (n_ - x0))
    i1, s1 = field_walk(cc, fs2, T_FIELD); i2, s2, p2 = field_walk(cc, fs2, T_FIELD, with_mag=True)
    assert np.array_equal(i1, i2) and np.array_equal(s1, s2) and len(p2) == len(i2), "with_mag must not change the walk"
    assert (s2 > 8).sum() == len(tru) and (p2[s2 > 8] > 1.0).all() and np.abs(i2[s2 > 8] - np.array(tru)).max() < 0.5, (len(tru), (s2 > 8).sum())
    dlog = tempfile.mkdtemp(); _L = Arm(os.path.join(dlog, "st.json"), obslog=os.path.join(dlog, "pn511-obs-v3.csv"))
    Uf = {"t_session_start": 1791820000.0, "t_sample0": 1791820000.0421, "sample_index_since_session": 123456}
    # MEMORY FIX guards (2026-10-29), FIRED: (a) overlap-save _correlate == pn511_core.correlate on random data, short final
    # block included; (b) field_walk positions are IDENTICAL for complex64 and complex128 input at sample index ~4 M -- the
    # float32 kk + fr rounding to 0.25 sample (61 ns) that the old-vs-new regression caught must not come back
    import pn511_core as _P
    rng3 = np.random.default_rng(7)
    xr = (rng3.standard_normal(200003) + 1j * rng3.standard_normal(200003)).astype(np.complex64)
    rr = (rng3.standard_normal(136) + 1j * rng3.standard_normal(136)).astype(np.complex64)
    ca, cb = _P.correlate(xr.astype(np.complex128), rr.astype(np.complex128)), _correlate(xr, rr)
    assert np.max(np.abs(ca - cb)) / np.max(np.abs(ca)) < 1e-5, "overlap-save correlation differs from pn511_core.correlate"
    big = np.zeros(4096000, np.complex128); kpk = 4000001
    for jj in range(-3, 4): big[kpk + jj] = np.exp(-(jj - 0.31) ** 2 / 2.0)    # one field peak at 4,000,001.31
    i64, _ = field_walk(big, 2.048e6, Fraction(1, 2)); i32, _ = field_walk(big.astype(np.complex64), 2.048e6, Fraction(1, 2))
    assert np.max(np.abs(i64 - i32)) < 1e-4, ("float32 position arithmetic in field_walk", np.max(np.abs(i64 - i32)))
    # (c) the chunked reference == pn511_core.reference (small N keeps the selftest light on any host), to rounding
    fsr, lor, pil = 2.048e6, 584809440.0, _P.channel_edge(33) + _P.PILOT_OFFSET; offr = lor - pil
    ra = _P.reference(fsr, lor, pil, [(offr - 0.45 * fsr, offr + 0.45 * fsr)], N=1 << 12)
    rb = _build_reference(_P, fsr, lor, pil, [(offr - 0.45 * fsr, offr + 0.45 * fsr)], N=1 << 12, chunk=300)
    assert ra.shape == rb.shape and np.max(np.abs(ra - rb)) / np.max(np.abs(ra)) < 1e-12, ("chunked reference differs", np.max(np.abs(ra - rb)))
    print(f"  memory fix: chunked reference == pn511_core.reference (rel {np.max(np.abs(ra - rb)) / np.max(np.abs(ra)):.1e}, uneven chunks)   PASS")
    print(f"  memory fix: overlap-save correlation == pn511_core.correlate (rel {np.max(np.abs(ca - cb)) / np.max(np.abs(ca)):.1e}); "
          f"field_walk complex64 vs complex128 at index ~4e6: {np.max(np.abs(i64 - i32)):.1e} sample   PASS")
    # fixture names RELATIVE TO TODAY (2026-10-29): the fixed 20261001 name aged past the 14-day rule after 10-15 and failed
    # on main by the calendar alone; _log_fields prunes against the real clock
    old_n = time.strftime("pn511-fields-%Y%m%d.csv", time.gmtime(time.time() - 30 * 86400))
    keep_n = time.strftime("pn511-fields-%Y%m%d.csv", time.gmtime(time.time() - 7 * 86400))
    open(os.path.join(dlog, old_n), "w").close(); open(os.path.join(dlog, keep_n), "w").close()
    _L._log_fields(Uf, 7, fs2, -3.2e-6, 33, i2, s2, p2, c=cc)
    left = sorted(os.listdir(dlog))
    assert old_n not in left and keep_n in left, left   # 14-day retention, by name
    rows = open(os.path.join(dlog, "pn511-fields-20261012.csv")).read().splitlines()
    hdr = rows[0].split(","); r0 = dict(zip(hdr, rows[1].split(",")))
    assert hdr == list(Arm.FIELD_COLS) and len(rows) == len(i2) + 1, (hdr, len(rows))
    assert r0["t_sample0"] == "1791820000.042100" and r0["sU"] == "123456" and r0["channel"] == "33" and abs(float(r0["idx"]) - i2[0]) < 1e-3
    det = [dict(zip(hdr, r.split(","))) for r in rows[1:]]; det = [d_ for d_ in det if float(d_["snr"]) > 8]
    e_ws = max(abs(float(d_["idx_ws"]) - tru[n_]) for n_, d_ in enumerate(det))
    e_pb = max(abs(float(d_["idx"]) - tru[n_]) for n_, d_ in enumerate(det))
    assert e_ws < 0.05, (e_ws, e_pb)                       # Survey's pin: windowed-sinc to <0.05 sample where the parabola needs 0.5
    print(f"  field log: {len(i2)} fields walked and logged one row each with the session anchor; windowed-sinc max error {e_ws:.3f} sample vs parabola {e_pb:.3f}; 14-day prune   PASS")
    # SLEW (Caleb's spec, 2026-11-08, the MadHat replay): station +93 ns/s, sessions every 240 s; the PHC drifts +34 us in
    # (PHC - GNSS) over a holdover in sub-half-cell steps (y tracks it), then bbgld's re-acquire SLEWS it back -34 us
    # between two sessions (cmd_disp_ns -34,000).  y_unwrapped must return to the pre-event line within 1 us.  FIRES on the
    # pre-fix unwrap (cmd ignored): it lands 2 x 15,625 ns off, as MadHat did.
    def _slew_run(use_cmd):
        r = 93e-9; t0 = 1.8e9; uw = {"t": None, "steps": [], "regime": None}; prev = None
        ramp = [0, 0, 0, 0, 0, 2.7e-6, 10.3e-6, 17.4e-6, 22.6e-6, 27.2e-6, 29.9e-6, 32.0e-6, 34.0e-6]   # e = PHC - GNSS, s
        out = []
        for k in range(len(ramp) + 4):
            t = t0 + 240.0 * k
            slewed = k >= len(ramp); e = (ramp[-1] - 34.0e-6) if slewed else ramp[k]
            U = {"cmd_disp_ns": (-34000.0 if slewed else 0.0), "cmd_boot": 7}
            y_true = 1e-6 + r * (t - t0) - e
            y_mod = ((y_true + HALF / 2) % HALF) - HALF / 2
            dt = None if uw["t"] is None else t - uw["t"]
            ra, _ = unwrap_rate([x for x in uw["steps"]], -r * 1e9)
            dc = cmd_delta_s(uw, U) if use_cmd else 0.0
            yu = unwrap_next(prev, y_mod, dt, ra, dc)
            if dt is not None and prev is not None: uw["steps"] = (uw["steps"] + [(yu - prev - dc) / dt])[-UNWRAP_N:]
            uw.update(t=t, cmd=(U["cmd_boot"], U["cmd_disp_ns"])); prev = yu
            out.append(yu - (1e-6 + r * (t - t0)))           # against the pre-event line
        return out
    good = _slew_run(True); bad = _slew_run(False)
    assert abs(good[-1]) < 1e-6 and max(abs(x) for x in good[-4:]) < 1e-6, [round(x * 1e9) for x in good]
    assert abs(abs(bad[-1]) - 2 * HALF) < 1e-6, [round(x * 1e9) for x in bad]      # the fix is what removes the slip
    assert cmd_delta_s({"cmd": (7, 0.0)}, {"cmd_disp_ns": -34000.0, "cmd_boot": 8}) == 0.0   # a bbgld restart: no carry
    with tempfile.TemporaryDirectory() as td2:
        a2 = Arm(os.path.join(td2, "st.json")); before = json.dumps(a2.st, sort_keys=True, default=str)
        segsS = [{"label": "ep0", "fc_hz": 30.048e6, "rate_hz": 2.048e6, "iq": os.path.join(td2, "x.iq"), "sample_index_since_session": 0,
                  "t_session_start": 1.8e9, "session_id": "s", "slewed": True},
                 {"label": "ch33", "fc_hz": 584e6, "rate_hz": 2.048e6, "iq": os.path.join(td2, "y.iq"),
                  "sample_index_since_session": 4096000, "t_session_start": 1.8e9, "session_id": "s", "slewed": True}]
        out = a2.process(segsS)
        assert [m[1]["key"] for m in out] == ["pn511:slewed"], out                     # FIRES on 682974f: it opens the raw
        assert json.dumps(a2.st, sort_keys=True, default=str) == before, "a slewed session must not touch unwrap state"
    assert new_unwrap_epoch({"cmd": (7, 0.0)}, {"cmd_disp_ns": -30000.0, "cmd_boot": 8})
    assert not new_unwrap_epoch({"cmd": (7, 0.0)}, {"cmd_disp_ns": 0.0, "cmd_boot": 8})            # restart, no move: carry
    assert not new_unwrap_epoch({"cmd": (7, 0.0)}, {"cmd_disp_ns": -30000.0, "cmd_boot": 7})       # same process: dcmd handles it
    print(f"  SLEW: a +34 us re-acquire slew between two 240 s sessions -- unwrap back on the pre-event line to "
          f"{abs(good[-1]) * 1e9:.0f} ns with cmd_disp_ns; {bad[-1] * 1e9:+.0f} ns (2 cells) without it; no carry across a restart; "
          f"a session bbgld slewed during is skipped with state untouched; a restart that moved the PHC opens a new unwrap epoch   PASS")
    print("selftest OK -- fold finds a field sync the per-field gate cannot see (to <0.5 sample) and refuses pure noise; comb epoch recovered to <2 ns at two delays (convention pinned), exact field grid gives zero scatter, unwrap follows drift across the cell")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="bbgad@pn511 -- ATSC field-sync SoOP arm via R1 sessions")
    ap.add_argument("--sock", default="/run/bbgld/bbgad.sock"); ap.add_argument("--state", default="/var/lib/bbgld/pn511-state.json")
    ap.add_argument("--item", default="pn511"); ap.add_argument("--segments", type=int, default=3)
    ap.add_argument("--obslog", default="/var/lib/bbgld/pn511-obs-v3.csv", help="per-session per-channel CSV ('' to disable)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    _selftest() if a.selftest else run(a)
