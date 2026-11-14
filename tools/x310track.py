#!/usr/bin/env python3
"""x310track -- continuous single-carrier phase tracks on the X310 against its external (GNSS) reference (Survey, 2026-11-13).
Plan: docs/papers/survey/x310-single-station-stability-plan.md.  Derived from x310_pilot_cap.py / rf12cap.py; uses x310cap.X310.

WHAT IT DOES
  track  One continuous stream (start_cont) at RATE (default 1 MS/s) for SECS.  Each second of samples is mixed, per carrier,
         to DC with a numerically controlled oscillator whose phase is carried EXACTLY from block to block (an integer sample
         index and exact rational arithmetic on the offset, so no step at block edges), then averaged by DEC (250) to 4 kS/s
         and appended to OUTDIR/<stem>_<name>_4k.c64.  4 kS/s keeps the carrier's phase and enough audio to read a VOR's
         1020 Hz Morse identifier.  The first 2 s are also kept at full rate (<stem>_full2s.c64) as the raw sample.
  scan   One 2 s capture at --rate (default 5 MS/s) and a list of the lines >= 15 dB over the median, each with the level of
         its +-9960 Hz sidebands (a VOR's signature).  Writes a JSON only.  For finding VOR candidates in 108-118 MHz.

GUARDS (CLAUDE.md RULE 2 and the X310 rows)
  - Gain: set with x310cap's own setter, then PROVED from the data (the rms must step 6 dB between gain - 6 and gain);
    a request that did not take, or a compressed front end, refuses.  The BasicRX has no gain and refuses --gain.
  - Reference: clock AND time source are set to external and READ BACK by x310cap.X310 (it refuses otherwise); device time is
    set from the PPS to UTC (rf12cap's method) and checked; ref_locked and lo_locked are recorded at start and end.
  - Start: a track refuses to begin with ref_locked or lo_locked reading false, or with more than three carriers; a sensor
    unlocked at the END also makes it not clean.  Each block's processing time is logged (proc_ms).
  - Loss: any overflow, any driver error, or a gap in the receiver's own timestamps marks the track NOT clean.  A gap's lost
    samples advance the sample index, so the oscillator stays right, and the gap is recorded.
  - Operating point INSIDE the output: tune requested and realised, port, gain requested and read back, rate, per-second
    ADC peak and the fraction of samples at >= 0.98 full scale, the host's PHC pin state, this file's sha256.
  - Output goes to RAM (/dev/shm) only: this tool refuses an OUTDIR outside /dev/shm (the SD write budget).
  - --help and --selftest import no hardware library and touch nothing.
  - Never touches the network link.  RATE is refused above 12.5 MS/s (MadHat's NIC limit).
KNOWN LIMITS OF THE OUTPUT
  - IMAGE: the WBX is direct-conversion, so a signal at +d from the tune leaves an image at -d (some tens of dB down).  The
    tool refuses two carriers at mirror offsets; the operator must also check that no OTHER strong line sits at a carrier's
    mirror (2 x tune - carrier; recorded as mirrors_hz).  One carrier per track is the clean design for a figure.
  - The 250-sample average has its first sidelobes only 13 dB down: a VOR's 9960 Hz subcarrier folds to 1960 Hz about 18 dB
    down.  Harmless for the carrier's phase; a trap when reading the 1020 Hz identifier from the same file.
  - Block 0 carries the stream's start-up transient; the scorer drops it.
NOT DONE HERE: a clip check tuned to DC (a low-frequency overload upstream of the DDC is invisible at an offset tune); the
  per-second full-scale fraction is at THIS tune only.  The BasicRX path has no gain element; the WBX is run well below
  full scale (ADC peak a few percent in the 2026-11-13 chain check).

usage: x310track.py track OUTDIR --sub WBX|Basic [--ant TX/RX|RX2] --fc HZ --carrier NAME=HZ [--carrier ...]
                    --secs S [--gain DB] [--rate HZ] [--note TEXT]
       x310track.py scan  OUTDIR --sub WBX [--ant TX/RX] --fc HZ [--gain DB] [--rate HZ]
       x310track.py gaindiag OUTDIR --sub WBX --ant TX/RX --fc HZ --gains 19,25,31 [--reps 3] [--rate HZ] [--carrier N=HZ] [--same-device 1]
       x310track.py --selftest
       USRP_LOCK_HELD=1 skips taking the usrp lock when the caller already holds it."""
import sys, os, json, time, hashlib, contextlib
from fractions import Fraction
if "-h" in sys.argv or "--help" in sys.argv or len(sys.argv) < 2: print(__doc__); sys.exit(0)
import numpy as np

DEC, BLOCK_S, FULL_KEEP_S, MAX_RATE, SCAN_RATE = 250, 1.0, 2, 12.5e6, 5e6
MAX_CARRIERS = 3                      # three ran clean (AM, 2026-11-13); four overflowed (E1: 8 overflows, 746k samples lost)
CARRY_PHASE = True                    # selftest mutant: False resets the oscillator each block (must FAIL the selftest)


class Reducer:
    """Mix one carrier to DC and decimate, block after block, with the oscillator phase carried exactly.
    n0 is the absolute sample index of the block's first sample (it advances by lost samples too)."""
    def __init__(self, f_off_hz, rate_hz):
        self.r = Fraction(f_off_hz).limit_denominator(10 ** 6) / Fraction(rate_hz).limit_denominator(10 ** 6)   # cycles per sample
        self.rf = float(self.r); self.tail = np.zeros(0, np.complex64)

    def block(self, x, n0):
        ph0 = float((self.r * n0) % 1) if CARRY_PHASE else 0.0                  # exact fractional cycles at the block's start
        y = x * np.exp(-2j * np.pi * (ph0 + self.rf * np.arange(len(x)))).astype(np.complex64)
        y = np.concatenate([self.tail, y]); k = (len(y) // DEC) * DEC; self.tail = y[k:]
        return y[:k].reshape(-1, DEC).mean(axis=1).astype(np.complex64)

    def reset_tail(self): self.tail = np.zeros(0, np.complex64)


def phase_stats(z, fs):
    """Frequency (Hz) and detrended phase sd (rad) of a decimated carrier."""
    ph = np.unwrap(np.angle(z)); t = np.arange(len(ph)) / fs; p = np.polyfit(t, ph, 1)
    return p[0] / (2 * np.pi), float(np.std(ph - np.polyval(p, t)))


def selftest(mutants=True):
    rng = np.random.default_rng(11); rate = 1e6; nb = 6; out = {}

    def run(f_true, f_off_nominal, gap_at=None, gap=0, amp=1.0, noise=0.01, tell=True):
        r = Reducer(f_off_nominal, rate); n0 = 0; zs = []; untold = 0
        for b in range(nb):
            if gap_at == b:
                n0 += gap; r.reset_tail()                                      # samples were lost here ...
                if not tell: untold = gap                                       # ... and the tool is NOT told (the index it gets lags)
            n = int(rate * BLOCK_S) + (137 if b % 2 else -91)                    # ragged blocks: recv never returns round counts
            i = n0 + np.arange(n)
            x = (amp * np.exp(2j * np.pi * ((f_true / rate) * i % 1.0)) + noise * (rng.standard_normal(n) + 1j * rng.standard_normal(n))).astype(np.complex64)
            zs.append(r.block(x, n0 - untold)); n0 += n
        return np.concatenate(zs)

    # (a) a tone 0.137 Hz from the nominal carrier, 350 kHz from the tune: frequency recovered, no steps at block edges
    z = run(350000.137, 350000.0); f, sd = phase_stats(z, rate / DEC); out["a"] = (f, sd)
    pred = 0.01 / np.sqrt(DEC)                                                   # phase sd of a unit tone after averaging DEC samples
    assert abs(f - 0.137) < 2e-4 and 0.6 * pred < sd < 1.6 * pred, out["a"]
    # (b) a NEGATIVE offset that is not a round number (rational arithmetic, sign)
    z = run(-123456.789 + 0.05, -123456.789); f, sd = phase_stats(z, rate / DEC); out["b"] = (f, sd)
    assert abs(f - 0.05) < 2e-4 and sd < 1.6 * pred, out["b"]
    # (c) 12,345 samples lost before block 3, and the tool TOLD so (the index advances): a tone exactly on the nominal carrier
    #     keeps one constant phase across the loss.  (A tone off nominal would also show the 12 ms hole in the output's time
    #     axis; the scorer takes each block's time from n0 in the seconds log, never from the sample count.)
    z = run(350000.0, 350000.0, gap_at=3, gap=12345); f, sd = phase_stats(z, rate / DEC); out["c"] = (f, sd)
    assert abs(f) < 2e-4 and sd < 1.6 * pred, out["c"]
    # (d) the same loss NOT told: the oscillator is 12,345 samples behind, a step of frac(0.35 x 12345) = 0.75 cycle.
    #     This is why the capture loop must take the loss from the timestamps.
    z = run(350000.0, 350000.0, gap_at=3, gap=12345, tell=False); f, sd = phase_stats(z, rate / DEC); out["d"] = (f, sd)
    assert sd > 50 * pred, out["d"]
    # (e) the capture loop's gap arithmetic: timestamps -> lost samples
    assert lost_between((100, 0.25), 1000, (100, 0.2512345), 1e6) == 234.5 or abs(lost_between((100, 0.25), 1000, (100, 0.2512345), 1e6) - 234.5) < 1e-3
    assert abs(lost_between((100, 0.999), 1000, (101, 0.0), 1e6)) < 1e-3
    # (f2) a track is refused at the start with a sensor unlocked or with too many carriers; an n/a sensor (BasicRX) passes
    check_start({"ref_locked": "true", "lo_locked": "n/a (RuntimeError)"}, 3)
    for bad in (({"ref_locked": "true", "lo_locked": "false"}, 1), ({"ref_locked": "true", "lo_locked": "true"}, 4)):
        try: check_start(*bad); ok = False
        except SystemExit: ok = True
        assert ok, ("a track that cannot be valid was allowed to start", bad)
    # (f) OUTDIR outside RAM is refused
    try: check_outdir("/home/bob/x"); ok = False
    except SystemExit: ok = True
    assert ok, "an OUTDIR on the card was accepted"
    # (g) the capture loop's bookkeeping, against a fake receiver whose samples carry their own absolute index: ragged recv
    #     sizes, and 7,777 samples lost in the middle of block 2.  Every block must start at the index it reports.
    class Fake:
        def __init__(self): self.i = 0; self.calls = 0
        def __call__(self, view):
            self.calls += 1
            if self.i == 45000: self.i += 7777                                  # the loss
            n = min(len(view), 3000 + 17 * (self.calls % 5)); view[:n] = (self.i + np.arange(n)).astype(np.float32)
            t = (1000 + int(self.i // 100000), (self.i % 100000) / 1e5); self.i += n
            return n, "NONE", t
    fk = Fake(); st = dict(n_abs=0, prev=None, rep=dict(overflows=0, errors=[], gaps=[], lost_samples=0.0, t0_full=None, t0_frac=None)); buf = np.empty(20000, np.complex64); seen = []
    def recv_exact(view):                                                       # make a recv boundary fall exactly on the loss
        if fk.i < 45000: view = view[: 45000 - fk.i]
        return fk(view)
    for _ in range(5):
        n0, gp = fill_block(recv_exact, buf, st, 1e5); seen.append((n0, gp, bool(np.array_equal(buf.real, (n0 + np.arange(20000)).astype(np.float32)))))
    out["g"] = seen
    fk2 = Fake(); fk2.i = 100000; st2 = dict(n_abs=0, prev=None, rep=dict(overflows=0, errors=[], gaps=[], lost_samples=0.0, t0_full=None, t0_frac=None))
    def recv_some_untimed(view):                                                # every third recv carries no timestamp
        n, ec, t = fk2(view); return n, ec, (None if fk2.calls % 3 == 0 else t)
    for _ in range(3): fill_block(recv_some_untimed, buf, st2, 1e5)
    assert not st2["rep"]["gaps"], ("an untimestamped recv faked a gap", st2["rep"]["gaps"])
    assert all(ok for _, _, ok in seen) and [g_ for _, g_, _ in seen] == [False, False, True, False, False] and seen[2][0] == 52777, seen
    assert abs(st["rep"]["lost_samples"] - 7777) < 1e-6 and len(st["rep"]["gaps"]) == 1, st["rep"]
    # (h) the gain proof and the streaming capture, against a fake X310: a gain that takes passes; one that reads back
    #     correctly but is NOT in effect (the X310 trap) refuses.
    class _TS:
        def __init__(s, i, r): s.i, s.r = i, r
        def get_full_secs(s): return 5000 + int(s.i // s.r)
        def get_frac_secs(s): return (s.i % s.r) / s.r
    class _MD: error_code = "RXMetadataErrorCode.none"; has_time_spec = True; time_spec = None
    class _FU:
        class types:
            class StreamMode: start_cont = "start"; stop_cont = "stop"
            class StreamCMD:
                def __init__(s, mode): s.mode = mode; s.stream_now = False
    class _FX:
        def __init__(s, stuck): s.rate = 1e5; s.gain_max = 37.5; s.gain = 37.5; s.eff = 37.5; s.stuck = stuck; s.on = False; s.i = 0; s._md = _MD(); s.rx = s; s.u = s; s.ch = 0
        def set_ifgr(s, red):
            s.gain = s.gain_max - red
            if not s.stuck: s.eff = s.gain
        def get_rx_gain(s, ch): return s.gain
        def issue_stream_cmd(s, cmd): s.on = cmd.mode == "start"
        def recv(s, view, md, to):
            if not s.on: return 0
            n = min(len(view), 4096); view[:n] = (10 ** (s.eff / 20) * 1e-3 * (rng.standard_normal(n) + 1j * rng.standard_normal(n))).astype(np.complex64)
            md.time_spec = _TS(s.i, s.rate); s.i += n; return n
    gv = verify_gain(_FX(False), _FU, 25.0); out["h"] = gv["measured_step_db"]
    assert abs(gv["measured_step_db"] - 6.0) < 0.5 and gv["readback_db"] == 25.0, gv
    try: verify_gain(_FX(True), _FU, 25.0); refused = False
    except SystemExit: refused = True
    assert refused, "a gain that reads back but is not in effect was accepted"
    iq, rp = stream_capture(_FX(False), _FU, 30000); assert iq is not None and rp["clean"] and len(iq) == 30000, rp
    # (i) ladders: two combs (64.000 and 61.066 kHz) plus five lone carriers; the carriers must come back as the rest
    lone = [112.100115e6, 113.899878e6, 114.549995e6, 116.209317e6, 117.968723e6]
    fr = [114.596342e6 + 64000.0 * k for k in range(50)] + [110.667580e6 + 61066.0 * k + rng.normal(0, 5) for k in range(30)] + lone
    lad, rest = find_ladders(fr); out["i"] = [(L["spacing_hz"], L["n"]) for L in lad]
    assert sorted(round(v) for v in rest) == sorted(round(v) for v in lone) and len(lad) == 2 and {round(L["spacing_hz"] / 10) for L in lad} == {6400, 6107}, (out["i"], rest)
    d_, S_ = nearest_ladder_line(lad, 114.532342e6 + 100.0); assert abs(d_ - 100.0) < 1.0 and abs(S_ - 64000) < 1, (d_, S_)   # an UNLISTED rung, below the first
    print(f"selftest: (a) f {out['a'][0]:.6f} Hz (truth 0.137), phase sd {out['a'][1]:.5f} rad (predicted {pred:.5f})  "
          f"(b) f {out['b'][0]:.6f} (truth 0.05)  (c) told 12,345-sample loss: f {out['c'][0]:.6f}, sd {out['c'][1]:.5f}  (d) untold: sd {out['d'][1]:.3f} rad (caught)  (e,f,g,i) PASS  (h) gain step measured {out['h']:.2f} dB; a gain not in effect is refused")
    if mutants:
        g = globals(); g["CARRY_PHASE"] = False
        try:
            selftest(mutants=False); fired = False
        except AssertionError: fired = True
        finally: g["CARRY_PHASE"] = True
        assert fired, "MUTANT SURVIVED: resetting the oscillator each block did not fail the selftest"
        print("selftest: mutant (oscillator phase not carried between blocks) FIRES   OK")


def lost_between(t_prev, n_prev, t_now, rate):
    """Samples lost between two recv calls, from the receiver's own timestamps given as (full, frac) pairs."""
    return ((t_now[0] - t_prev[0]) + (t_now[1] - t_prev[1])) * rate - n_prev


def fill_block(recv, buf, st, rate):
    """Fill buf with CONTIGUOUS samples from recv(view) -> (n, error_code, (full, frac) or None).  st carries n_abs (the absolute
    index of the next sample), prev and the report.  A timestamp gap drops the partial block before it, COUNTS those samples and
    the lost ones into n_abs, and restarts the block at the first sample after the gap.  Returns (n0, gap_seen) or None on error."""
    rep = st["rep"]; got = 0; gap = False; t_give_up = time.time() + 30
    while got < len(buf):
        if time.time() > t_give_up: rep["errors"].append("TIMEOUT filling a block"); return None
        n, ec, t = recv(buf[got:])
        if ec != "NONE":
            if "OVERFLOW" in ec: rep["overflows"] += 1                          # md.time_spec is then the overflow's time, not the data's;
                                                                                # the track is NOT clean from here, so the arithmetic after it is moot
            else: rep["errors"].append(ec); return None
        if n <= 0: continue
        if t is not None:
            if rep["t0_full"] is None: rep["t0_full"], rep["t0_frac"] = int(t[0]), float(t[1])
            if st["prev"] is not None:
                lost = lost_between(st["prev"][0], st["prev"][1], t, rate)
                if abs(lost) > 1.0:
                    rep["gaps"].append({"at_sample": st["n_abs"] + got, "lost": float(lost)}); rep["lost_samples"] += float(lost)
                    st["n_abs"] += got + int(round(lost)); gap = True
                    if got: buf[:n] = buf[got:got + n].copy()
                    got = 0
            st["prev"] = (t, n)
        elif st["prev"] is not None:
            st["prev"] = (st["prev"][0], st["prev"][1] + n)                     # a recv with no timestamp: count its samples, or the next
        got += n                                                                # timestamped recv reports a false gap of exactly n (the lead)
    n0 = st["n_abs"]; st["n_abs"] += len(buf)
    return n0, gap


def find_ladders(freqs_hz, tol_hz=40.0, min_n=6, max_ladders=4):
    """Group lines that sit on an equal-spacing ladder (a comb from some source), so real carriers are not pushed out of a
    scan's list.  Returns (ladders, rest): each ladder is dict(spacing_hz, first_hz, last_hz, n, residue_hz, members)."""
    f = np.array(sorted(freqs_hz), float); used = np.zeros(len(f), bool); ladders = []
    for _ in range(max_ladders):
        g = f[~used]
        if len(g) < min_n: break
        d = np.diff(g); d = d[(d > 5e3) & (d < 500e3)]
        if len(d) < min_n - 1: break
        q = np.round(d / 20.0) * 20.0; vals, cnt = np.unique(q, return_counts=True); S0 = vals[np.argmax(cnt)]
        if cnt.max() < min_n - 1: break
        S = float(np.median(d[np.abs(d - S0) <= 40.0])); r = g % S; best = None
        for r0 in r:                                                             # the residue most lines share
            m = np.abs((r - r0 + S / 2) % S - S / 2) <= tol_hz
            if best is None or m.sum() > best.sum(): best = m
        if best.sum() < min_n: break
        mem = g[best]; idx = np.flatnonzero(~used)[best]; used[idx] = True
        ladders.append(dict(spacing_hz=round(S, 1), first_hz=float(mem.min()), last_hz=float(mem.max()), n=int(len(mem)),
                            residue_hz=round(float(np.median(mem % S)), 1), members=[float(v) for v in mem]))
    return ladders, [float(v) for v in f[~used]]


def nearest_ladder_line(ladders, f_hz):
    """Distance (Hz) from f_hz to the nearest line of any ladder, EXTENDED beyond the lines actually listed."""
    out = []
    for L in ladders:
        S = L["spacing_hz"]; d = (f_hz - L["first_hz"] + S / 2) % S - S / 2; out.append((abs(d), S))
    return min(out) if out else (None, None)


def check_start(sens, n_carriers):
    """Refuse to START a track that cannot be valid: a sensor reading unlocked, or more carriers than one capture has run clean with.
    (C3 on 2026-11-13 began with lo_locked false and still called itself clean; E1 overflowed with four carriers.)"""
    for k, v in sens.items():
        if str(v).lower() == "false": raise SystemExit(f"refusing to start: {k} reads false ({sens})")
    if n_carriers > MAX_CARRIERS: raise SystemExit(f"refusing: {n_carriers} carriers in one capture (limit {MAX_CARRIERS}); split the track")


def check_outdir(d):
    if not os.path.realpath(d).startswith("/dev/shm/"): raise SystemExit(f"refusing: OUTDIR {d} is not under /dev/shm (RAM); the SD card must not take captures")


def pins():
    import glob
    out = {}
    for p in sorted(glob.glob("/sys/class/ptp/ptp*/pins/*")):
        try: out[p[len("/sys/class/ptp/"):]] = open(p).read().strip()
        except OSError: pass
    return out


def set_time_utc(u, uhd):
    last = u.get_time_last_pps().get_full_secs(); t_w = time.time() + 2.5
    while u.get_time_last_pps().get_full_secs() == last and time.time() < t_w: time.sleep(0.01)
    if u.get_time_last_pps().get_full_secs() == last: raise SystemExit("refusing: no PPS edge seen on the X310's PPS input in 2.5 s")
    nxt = int(time.time()) + 1
    u.set_time_next_pps(uhd.types.TimeSpec(nxt, 0.0)); time.sleep(2.2)
    tl = u.get_time_last_pps(); full, frac = tl.get_full_secs(), tl.get_frac_secs()
    if frac != 0.0 or abs(full - time.time()) > 1.0: raise SystemExit(f"refusing: device time after the PPS set reads {full}+{frac}, host UTC {time.time():.3f}")
    return int(full)


def sensors(x):
    s = {"ref_locked": str(x.u.get_mboard_sensor("ref_locked", 0).value)}
    try: s["lo_locked"] = str(x.u.get_rx_sensor("lo_locked", x.ch).value)
    except Exception as e: s["lo_locked"] = f"n/a ({type(e).__name__})"            # the BasicRX has no LO
    return s


def open_radio(a, rate):
    sys.path.insert(0, os.path.expanduser("~/bbg/dev/tools"))
    import uhd
    from x310cap import X310
    x = X310(rate=rate, freq=a["fc"], subdev_match=a["sub"], antenna=a.get("ant"))
    c = x.conditions()
    if c.get("clock_source") != "external" or c.get("time_source") != "external": raise SystemExit(f"refusing: reference not external: {c}")
    utc0 = set_time_utc(x.u, uhd)
    gv = None
    if a.get("gain") is not None:
        if "Basic" in x.subdev: raise SystemExit("refusing: the BasicRX has no gain element; drop --gain")
        gv = verify_gain(x, uhd, float(a["gain"]))
    return x, uhd, utc0, gv


GAIN_STEP_DB, GAIN_TOL_DB = 6.0, 1.5


def stream_capture(x, uhd, nsamp):
    """nsamp contiguous samples by the SAME path the tracks use (start_cont, recv into a large view, loss from timestamps).
    x310cap's own capture() receives packet by packet in Python and lost 28,273 samples at 12.5 MS/s (scan A, 2026-11-13)."""
    buf = np.empty(int(nsamp), np.complex64); rep = dict(overflows=0, errors=[], gaps=[], lost_samples=0.0, t0_full=None, t0_frac=None)
    st = dict(n_abs=0, prev=None, rep=rep); md = x._md

    def recv(view):
        n = x.rx.recv(view[: 1 << 20], md, 3.0); ec = str(md.error_code).split(".")[-1].upper()
        return n, ec, ((md.time_spec.get_full_secs(), md.time_spec.get_frac_secs()) if md.has_time_spec else None)
    cmd = uhd.types.StreamCMD(uhd.types.StreamMode.start_cont); cmd.stream_now = True; x.rx.issue_stream_cmd(cmd)
    try: r_ = fill_block(recv, buf, st, x.rate)
    finally: x.rx.issue_stream_cmd(uhd.types.StreamCMD(uhd.types.StreamMode.stop_cont)); drain(x, md)
    rep["clean"] = bool(r_ is not None and not r_[1] and not rep["errors"] and rep["overflows"] == 0)
    return (buf if r_ is not None else None), rep


def drain(x, md):
    """After stop_cont, read out whatever is still queued so the next stream starts empty."""
    junk = np.empty(1 << 16, np.complex64); t = time.time() + 1.0
    while time.time() < t:
        if x.rx.recv(junk, md, 0.1) <= 0: break


def verify_gain(x, uhd, gain_db):
    """SET the gain with the class's own setter and PROVE it from the data (CLAUDE.md, X310 row: get_rx_gain can confirm a value
    that is not in effect; scan A recorded 37.5 dB against a request of 25).  The rms at gain - 6 dB and at gain must differ by
    6 dB within 1.5; anything else (not applied, or a compressed front end) refuses."""
    rms = {}
    for g in (gain_db - GAIN_STEP_DB, gain_db):
        x.set_ifgr(x.gain_max - g); time.sleep(0.3)
        stream_capture(x, uhd, int(0.1 * x.rate))                                # discard the first capture after a gain change
        iq, rep = stream_capture(x, uhd, int(0.3 * x.rate))
        if iq is None: raise SystemExit(f"refusing: gain check capture failed: {rep}")
        rms[g] = float(np.sqrt(np.mean(np.abs(iq) ** 2)))
    step = 20 * np.log10(rms[gain_db] / rms[gain_db - GAIN_STEP_DB]); rb = float(x.u.get_rx_gain(x.ch))
    out = dict(requested_db=gain_db, readback_db=rb, class_gain_db=x.gain, rms_low=rms[gain_db - GAIN_STEP_DB], rms=rms[gain_db],
               measured_step_db=round(float(step), 2), expected_step_db=GAIN_STEP_DB)
    if abs(step - GAIN_STEP_DB) > GAIN_TOL_DB or abs(rb - gain_db) > 0.6:
        raise SystemExit(f"refusing: gain not verified from the data: {out}")
    return out


def track(a):
    check_outdir(a["out"]); os.makedirs(a["out"], exist_ok=True)
    rate = float(a.get("rate", 1e6))
    if rate > MAX_RATE: raise SystemExit("refusing: rate above 12.5 MS/s (MadHat's NIC limit)")
    x, uhd, utc0, gv = open_radio(a, rate); rate = x.rate
    c = x.conditions(); fc = c["freq_hz"]; gain_rb = float(x.u.get_rx_gain(x.ch))
    stem = os.path.join(a["out"], f"x310track_{utc0}"); red = {n: Reducer(f - fc, rate) for n, f in a["carriers"].items()}
    fh = {n: open(f"{stem}_{n}_4k.c64", "wb") for n in red}; full = open(f"{stem}_full{FULL_KEEP_S}s.c64", "wb"); log = open(f"{stem}_seconds.jsonl", "w")
    s0 = sensors(x); check_start(s0, len(red)); nblk = int(round(rate * BLOCK_S)); buf = np.empty(nblk, np.complex64); md = x._md
    rep = dict(overflows=0, errors=[], gaps=[], lost_samples=0.0, t0_full=None, t0_frac=None, blocks=0)
    cmd = uhd.types.StreamCMD(uhd.types.StreamMode.start_cont); cmd.stream_now = True; x.rx.issue_stream_cmd(cmd)
    st = dict(n_abs=0, prev=None, rep=rep); t_end = time.time() + float(a["secs"]) + 30; want = int(round(float(a["secs"]) / BLOCK_S))

    def recv(view):
        n = x.rx.recv(view, md, 3.0); ec = str(md.error_code).split(".")[-1].upper()
        t = (md.time_spec.get_full_secs(), md.time_spec.get_frac_secs()) if md.has_time_spec else None
        return n, ec, t
    try:
        while rep["blocks"] < want and time.time() < t_end:
            r_ = fill_block(recv, buf, st, rate)
            if r_ is None: break
            n0, gap_in_block = r_; t_proc = time.time()
            if gap_in_block: [r.reset_tail() for r in red.values()]
            a_ = np.abs(buf.view(np.float32)); pk = float(a_.max()); fs_frac = float(np.mean(a_ >= 0.98))
            n_out = 0
            for nme, r in red.items(): z = r.block(buf, n0); z.tofile(fh[nme]); n_out = len(z)
            if rep["blocks"] < FULL_KEEP_S: buf.tofile(full)
            log.write(json.dumps(dict(block=rep["blocks"], n0=int(n0), n_out=int(n_out), gap=bool(gap_in_block), adc_peak=round(pk, 5), full_scale_frac=fs_frac,
                                      overflows=rep["overflows"], lost=rep["lost_samples"], proc_ms=round((time.time() - t_proc) * 1e3, 1))) + "\n")
            rep["blocks"] += 1
    finally:
        stop = uhd.types.StreamCMD(uhd.types.StreamMode.stop_cont); x.rx.issue_stream_cmd(stop)
        [f.close() for f in fh.values()]; full.close(); log.close()
    s1 = sensors(x)
    rep["sensors_locked_at_end"] = not any(str(v).lower() == "false" for v in s1.values())
    rep["clean"] = bool(rep["blocks"] >= want and not rep["errors"] and rep["overflows"] == 0 and abs(rep["lost_samples"]) < 1.0 and rep["sensors_locked_at_end"])
    import x310cap
    side = dict(tool="x310track.py", sha256=hashlib.sha256(open(__file__, "rb").read()).hexdigest(),
                x310cap_path=x310cap.__file__, x310cap_sha256=hashlib.sha256(open(x310cap.__file__, "rb").read()).hexdigest(),
                mirrors_hz={n: 2 * fc - f for n, f in a["carriers"].items()}, utc_set=utc0, conditions=c,
                fc_requested_hz=a["fc"], fc_realised_hz=fc, carriers_hz=a["carriers"], offsets_hz={n: f - fc for n, f in a["carriers"].items()},
                rate_hz=rate, dec=DEC, out_rate_hz=rate / DEC, block_s=BLOCK_S, gain_requested_db=a.get("gain"), gain_readback_db=gain_rb, gain_verified=gv,
                sensors_start=s0, sensors_end=s1, pins=pins(), secs_requested=a["secs"], report=rep, note=a.get("note", ""),
                t0="t0_full + t0_frac is the device (UTC, PPS-set) time of sample 0; kept as two numbers on purpose")
    json.dump(side, open(stem + ".json", "w"), indent=1)
    x.close()
    print(f"track {stem}: clean {rep['clean']} blocks {rep['blocks']}/{want} overflows {rep['overflows']} lost {rep['lost_samples']:.0f} "
          f"sensors {s0} -> {s1} gain {gain_rb:.1f} dB fc {fc/1e6:.6f} MHz", flush=True)
    return 0 if rep["clean"] else 1


def scan(a):
    check_outdir(a["out"]); os.makedirs(a["out"], exist_ok=True)
    rate = float(a.get("rate", SCAN_RATE))
    if rate > MAX_RATE: raise SystemExit("refusing: rate above 12.5 MS/s (MadHat's NIC limit)")
    x, uhd, utc0, gv = open_radio(a, rate); c = x.conditions(); rate = x.rate
    stream_capture(x, uhd, int(0.2 * rate)); iq, rep = stream_capture(x, uhd, int(2 * rate)); s = sensors(x); x.close()
    if iq is None: raise SystemExit(f"scan incomplete: {rep}")
    n = len(iq); w = np.hanning(n).astype(np.float32); X = np.abs(np.fft.fftshift(np.fft.fft(iq * w))) ** 2
    f = np.fft.fftshift(np.fft.fftfreq(n, 1 / rate)) + c["freq_hz"]; med = np.median(X); db = 10 * np.log10(X / med); df = rate / n
    lines = []; idx = np.argsort(X)[::-1]; taken = np.zeros(n, bool)
    for k in idx[:200000]:
        if db[k] < 15 or len(lines) >= 600: break
        if taken[k]: continue
        lo, hi = max(0, k - int(25e3 / df)), min(n, k + int(25e3 / df)); taken[lo:hi] = True
        sb = []
        for sgn in (-1, 1):
            j = k + sgn * int(round(9960 / df)); m = slice(max(0, j - int(600 / df)), min(n, j + int(600 / df)))
            sb.append(float(db[m].max()) if m.stop > m.start else None)
        lines.append(dict(mhz=round(float(f[k]) / 1e6, 6), db=round(float(db[k]), 1), sb_minus_9960_db=sb[0], sb_plus_9960_db=sb[1]))
    a_ = np.abs(iq.view(np.float32)); ladders, rest = find_ladders([r["mhz"] * 1e6 for r in lines]); restset = {round(v) for v in rest}
    for r in lines: r["ladder"] = round(r["mhz"] * 1e6) not in restset
    iqp = os.path.join(a["out"], f"x310scan_{utc0}_{c['freq_hz']/1e6:.1f}MHz.c64"); iq.tofile(iqp)      # kept so a line can be re-examined
    out = dict(tool="x310track.py scan", iq_file=os.path.basename(iqp), ladders=[{k: v for k, v in L.items() if k != "members"} for L in ladders], utc_set=utc0, conditions=c, gain_verified=gv, sensors=s, report=rep,
               adc_peak=float(a_.max()), bin_hz=df, lines=sorted(lines, key=lambda r: r["mhz"]), pins=pins())
    p = os.path.join(a["out"], f"x310scan_{utc0}_{c['freq_hz']/1e6:.1f}MHz.json"); json.dump(out, open(p, "w"), indent=1)
    print(f"scan {p}: clean {rep['clean']} ADC peak {out['adc_peak']:.4f}; {len(lines)} lines >= 15 dB, {sum(not r['ladder'] for r in lines)} not on a ladder")
    for L in out["ladders"]: print(f"   LADDER {L['n']} lines every {L['spacing_hz']:.1f} Hz from {L['first_hz']/1e6:.6f} to {L['last_hz']/1e6:.6f} MHz (residue {L['residue_hz']:.1f} Hz)")
    for r in out["lines"]:
        if not r["ladder"]: print(f"   {r['mhz']:.6f} MHz  {r['db']:5.1f} dB   +-9960 Hz sidebands {r['sb_minus_9960_db']:.1f} / {r['sb_plus_9960_db']:.1f} dB")
    return 0 if rep["clean"] else 1


def gaindiag(a):
    """DIAGNOSTIC (2026-11-13, after the gain proof refused three times with a non-repeating rms): is the band's power steady,
    and does a gain change take effect?  Interleaves the gains REPS times.  Default: a FRESH device per measurement with the
    gain given to the constructor (the fix CLAUDE.md names).  --same-device 1 steps one device with set_ifgr, the path
    verify_gain uses.  Per measurement: wideband rms and peak, the spread of the rms over 10 ms slices (bursts show as a large
    max/median), and the absolute level of each --carrier line.  Writes nothing; prints one line per measurement."""
    sys.path.insert(0, os.path.expanduser("~/bbg/dev/tools"))
    import uhd
    from x310cap import X310
    rate = float(a.get("rate", 1e6)); gains = [float(g) for g in a["gains"].split(",")]; reps = int(a.get("reps", 3)); same = a.get("same-device") == "1"
    GMAX = 37.5; x = None

    def measure(x, tag):
        stream_capture(x, uhd, int(0.1 * x.rate)); iq, rep = stream_capture(x, uhd, int(0.5 * x.rate))
        if iq is None: print(f"{tag}: capture failed {rep}"); return
        n10 = int(0.01 * x.rate); sl = np.sqrt(np.mean(np.abs(iq[: len(iq) // n10 * n10].reshape(-1, n10)) ** 2, axis=1))
        w = np.hanning(len(iq)).astype(np.float32); X = np.abs(np.fft.fft(iq * w)) / w.sum(); f = np.fft.fftfreq(len(iq), 1 / x.rate) + x.freq
        lines = "  ".join(f"{n} {20 * np.log10(X[np.abs(f - fq) < 2000].max()):.1f} dBFS" for n, fq in a["carriers"].items())
        print(f"{tag}: readback {float(x.u.get_rx_gain(x.ch)):.1f} dB  rms {np.sqrt(np.mean(np.abs(iq) ** 2)):.5f}  peak {np.abs(iq.view(np.float32)).max():.4f}  "
              f"10 ms slices min/med/max {sl.min():.5f}/{np.median(sl):.5f}/{sl.max():.5f}  clean {rep['clean']}  {lines}", flush=True)
    if same:
        x = X310(rate=rate, freq=a["fc"], subdev_match=a["sub"], antenna=a.get("ant")); assert x.gain_max == GMAX, x.gain_max
    for r in range(reps):
        for g in gains:
            if same: x.set_ifgr(GMAX - g); time.sleep(0.3); measure(x, f"same-device rep {r} gain {g:4.1f}")
            else:
                y = X310(rate=rate, freq=a["fc"], subdev_match=a["sub"], antenna=a.get("ant"), gain_reduction=GMAX - g)
                assert y.gain_max == GMAX, y.gain_max
                measure(y, f"fresh-device rep {r} gain {g:4.1f}"); y.close(); del y
    if x is not None: x.close()
    return 0


def main():
    if sys.argv[1] == "--selftest": selftest(); return 0
    mode, out = sys.argv[1], sys.argv[2]; a = dict(out=out, carriers={})
    it = iter(sys.argv[3:])
    for k in it:
        v = next(it)
        if k == "--carrier": n, f = v.split("="); a["carriers"][n] = float(f)
        elif k in ("--fc", "--secs", "--gain", "--rate"): a[k[2:]] = float(v)
        elif k in ("--sub", "--ant", "--note", "--gains", "--reps", "--same-device"): a[k[2:]] = v
        else: raise SystemExit(f"unknown option {k}")
    if mode not in ("track", "scan", "gaindiag") or "sub" not in a or "fc" not in a: raise SystemExit("see --help")
    if mode == "gaindiag" and "gains" not in a: raise SystemExit("gaindiag needs --gains")
    if mode == "track" and (not a["carriers"] or "secs" not in a): raise SystemExit("track needs --carrier and --secs")
    check_outdir(out)
    names = list(a["carriers"])
    for i_, n1 in enumerate(names):                                             # MIRROR GUARD (the lead's review): a direct-conversion front end
        for n2 in names[i_ + 1:]:                                               # puts each signal's I/Q image at the opposite offset from the tune
            if abs((a["carriers"][n1] - a["fc"]) + (a["carriers"][n2] - a["fc"])) < 20e3:
                raise SystemExit(f"carriers {n1} and {n2} sit at mirror offsets about the tune: each would carry the other's image; move --fc")
    for n, f in a["carriers"].items():
        if abs(f - a["fc"]) > 0.45 * float(a.get("rate", 1e6)): raise SystemExit(f"carrier {n} is outside the capture")
        if mode != "gaindiag" and abs(f - a["fc"]) < 20e3: raise SystemExit(f"carrier {n} is within 20 kHz of the tune (the DC term); move --fc")
    if os.environ.get("USRP_LOCK_HELD") == "1": lock = contextlib.nullcontext()
    else:
        sys.path.insert(0, os.path.expanduser("~/bbg/prod/tools"))
        from radiolock import radio; lock = radio("survey", f"x310track {mode} {a['sub']} {a.get('ant', '')} {a['fc']/1e6:.3f} MHz", device="usrp")
    with lock:
        return track(a) if mode == "track" else scan(a) if mode == "scan" else gaindiag(a)


if __name__ == "__main__":
    sys.exit(main())
