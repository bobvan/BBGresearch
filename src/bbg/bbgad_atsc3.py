#!/usr/bin/env python3
"""bbgad@atsc3 -- ATSC 3.0 bootstrap MARKS for the cold start (Survey, 2026-12-18; design: bbgld-cold-start-from-hd-radio.md,
"RF12, B mod P").

For every TV-band excursion (role X) of a capture that carries a PASSING watermark solution, correlate the channel against
bootstrap symbol 0, fit one straight line (period and offset) through every bootstrap found, and emit ONE mark-only
observation: the fitted A-part start of the FIRST bootstrap as a PHC time through wms.t_of (never a host clock), WITH the
station's own LABEL for that mark when its L1 decodes (atsc3_label: the L1-Detail emission-time field of at least two frames,
agreeing to the field's 1 ns grid, moved to frame 0 of the fit by whole periods, on TAI as the PHC is), so that the desk forms the
whole station bias B = mark - label and publishes it (Bob, 2026-12-18: producers decode the station's timestamps and the bias
flows through bbgnd; no one-off calibration).  Without a decodable L1 (TimeHat's indoor whip) the observation is mark-only and
the record says why; bbgnd then carries B mod P only.  Also against the watermark from the fitted period, and the mark's random sd from the residual
about the line.  Plausibility gate, recorded with every observation: at least MIN_MARKS bootstraps, the fitted period
within PERIOD_TOL_PPM of P (RF12's 2218/9 ms; other configurations are refused until their period is tabled), residual sd
under RESID_MAX_NS.  No fold: a producer on an indoor whip heard every RF12 bootstrap (244 of 244 at 11/8/5) and the line through them is the
averaging.  SigClock named by RF channel ("a3:rf12"); the facility is not read without L1.

    bbgad_atsc3.py --sock /run/bbgld/bbgad.sock --producer <host> --marks-log /var/lib/bbgld/atsc3-marks.jsonl
    bbgad_atsc3.py --selftest [--raw FILE.sc16]        # synthetic train + chain delay + (with --raw) a real capture as a fake one
"""
import argparse, hashlib, json, os, socket, sys, tempfile, time
from fractions import Fraction as Fr
import numpy as np
import wms as _wms                                                      # for the version tag on the wire


def site_const_version(side):
    """The mark's site_const_version on the wire: WHICH SITE CONSTANTS (antenna, feed, coax) the mark was timed through, so bbgnd's
    desk starts a new segment when they change instead of booking an antenna swap as the station's step.  The sidecar's value if
    bbgld wrote one, else the arm's SITE_CONST_VERSION environment (the arm's env file: a cable or antenna change is announced by
    bumping it there and restarting the arm in an idle window, no bbgld restart), else 1.  Added 2026-12-19 01:50Z when the roof
    VHF-high dipole replaced TimeHat's whip (tens of ns of roof coax on every mark at that site), with no way to say so on the wire."""
    e = os.environ.get("SITE_CONST_VERSION")
    return int(side["site_const_version"]) if side.get("site_const_version") is not None else (int(e) if e else 1)


def core_version_tag(arm, arm_version, wms_version, extra=None):
    """The mark's core_version on the wire (16 bytes): WHICH CODE made the mark, so bbgnd's desk starts a new segment on any change
    (PROV_KEYS) instead of booking a method change as the station's step.  Until 12-18 evening it carried the arm's date and (HD)
    the nrsc5 patch and NOT the watermark solver's version, so the 18:00Z and 18:45Z a3:rf12 marks, timed by two solver versions,
    were provenance-identical on the wire and the +98 ns between them was a step_candidate.  Layout: arm + four hex of the arm's
    VERSION + four of wms.VERSION (+ four of extra, the nrsc5 patch for HD); the full strings travel in the local record."""
    h = lambda s: hashlib.sha256(str(s).encode()).hexdigest()[:4]
    tag = f"{arm}{h(arm_version)}{h(wms_version)}" + (h(extra) if extra else "")
    assert len(tag.encode()) <= 16, tag
    return tag


HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
for p in (HERE, os.path.join(ROOT, "tools")):
    if p not in sys.path: sys.path.append(p)
import atsc3_boot as B
import atsc3_label as LB
from bbgad_hdradio import band_delay_of, verdict_code, frame_rate_true_ppb, wm_rate_for

# VERSION bump rule (the lead, 2026-12-18, after Caleb's question): bump when the TIME an accepted mark receives or its LABEL
# could change (fine time, integer, rate, band-delay method, label assembly); NOT for speed, acceptance, records or other
# bookkeeping.  The string feeds core_version on the wire, and the desk restarts every track on a change (provenance_change
# plus a two-observation warm-up), so a bookkeeping bump costs ten minutes of every producer's marks for nothing.  wms.VERSION
# follows the same rule.  (share1/share2 tonight were bookkeeping bumps made before the rule; left as they are.)
VERSION = "2026-12-20-rate-at"             # frame_rate_ppb converted with wms.rate_at across the segment (Caleb): the RATE changed, bump
# 2026-12-18-a3label2: label on the PHC's TAI scale (a3label1 shifted it to GPS, B read 19 s large): LABEL changed, bump
MARK_CONVENTION = "boot1"                 # the mark's convention (A-part start, parabolic peak); bump it when the convention moves
CORE_VERSION = core_version_tag("a3", VERSION, _wms.VERSION, MARK_CONVENTION)
ARM_NAME = "atsc3"
CHAIN_ID = "a3rs1"                                  # the resampling chain (delay-compensated rational resample to 6.144 MS/s)
OBS_ATSC3_BOOT = 4
FS_BS = B.FS_BS
P_S = B.P_RF12                                      # exact, s
PER_BS = float(P_S) * FS_BS                         # period in 6.144 MS/s samples at rate 1
MIN_MARKS, PERIOD_TOL_PPM, RESID_MAX_NS, Q_THR = 4, 50.0, 1000.0, 100.0


def tv_channel(fc_hz):
    """US TV channel number for a center frequency, or None."""
    f = fc_hz / 1e6
    for ch, c in ((2, 57), (3, 63), (4, 69), (5, 79), (6, 85)):
        if abs(f - c) < 0.5: return ch
    if 176.5 < f < 216.5: return 7 + int(round((f - 177) / 6))
    if 472.5 < f < 608.5: return 14 + int(round((f - 473) / 6))
    return None


def to_bs_rate(x, fs):
    """Channel at fs -> 6.144 MS/s, band-limited, delay-compensated (both stages resample_poly)."""
    from scipy.signal import resample_poly
    y = B.bandlimit(x, fs)
    q = Fr(int(round(FS_BS)), int(round(fs)))
    return resample_poly(y, q.numerator, q.denominator).astype(np.complex64)


def bs_to_input(j, fs):
    """6.144 MS/s sample index (float) -> input-stream sample index (float)."""
    return float(j) * float(fs) / FS_BS


# ------------------------------------------------------------------------------------------------------ memory gate
# MadHat (8 GB) stopped answering at 15:12Z on 12-18, two minutes after both arms started on the first 10 MS/s coldstart
# capture (1.3 GB in /dev/shm): bbgad_atsc3 at 4.7 GB RSS, hdradio starting (the lead).  Two rules follow.  (1) Never hold a
# whole X segment and its derived arrays: the arms stream their first stage from the mmap in chunks (below).  (2) Refuse a
# capture, logged and recorded, when MemAvailable minus this arm's expected need is under a floor, and stop mid-capture if
# the host falls under the floor while we run (the other arm, or the spool, may have taken it).  The need is a model, so its
# numbers are recorded with every verdict for calibration: MEASURED on gt 12-18 with the streaming code (probe in the survey's
# NOTES/fold-prototype-20261218/scripts): see the constants' comments.  Override: BBGAD_MEM_FLOOR_GB, BBGAD_MEM_NEED_GB.
MEM_FLOOR_GB = float(os.environ.get("BBGAD_MEM_FLOOR_GB", "1.5"))     # keep this much free for the host, the spool and the other arm


def mem_available_gb():
    try:
        with open("/proc/meminfo") as fh:
            for line in fh:
                if line.startswith("MemAvailable:"): return int(line.split()[1]) / 1e6
    except OSError:
        pass
    return None


def mem_gate(need_gb, where, avail_gb=None):
    """-> (ok, dict): ok when MemAvailable - need >= floor (or MemAvailable is unreadable: not a Linux host, do not refuse).
    avail_gb overrides the /proc/meminfo reading, for the selftest only."""
    av = mem_available_gb() if avail_gb is None else avail_gb; ok = av is None or (av - need_gb) >= MEM_FLOOR_GB
    return ok, {"where": where, "mem_available_gb": (None if av is None else round(av, 2)), "need_gb": round(need_gb, 2), "floor_gb": MEM_FLOOR_GB}

MEM_NEED_GB = float(os.environ.get("BBGAD_MEM_NEED_GB", "0.9"))  # the arm's own decode need; the solve term is BBGAD_WMS_SOLVE_GB      # this arm's streaming peak: MEASURED 0.77 GB on gt 12-18, a 5 s segment at 10 MS/s, 1 s chunks (was 2.64 GB whole)
WMS_SOLVE_GB = float(os.environ.get("BBGAD_WMS_SOLVE_GB", "0.3"))         # wms.solve streamed (Caleb, feature/wms-memory e532be4): VmHWM < 300 MB asserted in
                                                                        # its selftest, independent of segment length.  Replaces a 32 B/sample MODEL that
                                                                        # refused six of six MadHat captures on 12-18 (need 5.26 GB against 5.95 free)


def capture_need_gb(side):
    """This arm's expected peak on a capture: its own streamed decode (MEM_NEED_GB) plus the watermark solve unless the sidecar
    already carries the record.  One function so the gate's test can call it on a sidecar of any segment length."""
    return MEM_NEED_GB + (0.0 if side.get("wms") else WMS_SOLVE_GB)


def _record_refusal(marks_log, side, why, mem_log):
    if marks_log:
        with open(marks_log + ".records.jsonl", "a") as fh:
            fh.write(json.dumps({"capture_id": side.get("capture_id"), "refused": why, "mem": mem_log}, default=str) + "\n")


def grid_fit(marks):
    """Marks (pos, q) -> dict: a (fitted position at k = 0), period (samples), resid_sd_ns, n, ks; None if too few."""
    if len(marks) < 2: return None
    pos = np.array([m[0] for m in marks]); k = np.round((pos - pos[0]) / PER_BS)
    A = np.vstack([np.ones_like(k), k]).T; c, *_ = np.linalg.lstsq(A, pos, rcond=None)
    res = (pos - A @ c) / FS_BS * 1e9
    return {"a": float(c[0]), "period": float(c[1]), "resid_sd_ns": float(np.std(res)), "n": int(len(pos)), "k_max": int(k.max()),
            "k_ss": float(np.sum((k - k.mean()) ** 2)),            # sum of squares of the index: the slope's lever arm
            "q_median": float(np.median([m[1] for m in marks]))}


def find_marks_stream(mm, a, b, fs, chunk_s=1.0, overlap_in=20000):
    """Bootstrap marks (position in 6.144 MS/s samples from input sample a, quality) over input samples [a, b) of the mmap,
    streamed in chunks so no whole-segment array exists: each chunk is read with an overlap on both sides, converted
    (to_bs_rate is FIR, so the overlap absorbs its edges), searched, and only marks whose start lies in the chunk's own
    region are kept.  Chunk starts are multiples of the rate ratio's denominator, so a chunk's first output sample has an
    exact integer index and the concatenation is the whole-segment result (proven by the selftest: identical marks)."""
    import wms
    q = Fr(int(round(FS_BS)), int(round(fs))); den = q.denominator
    L = max(den, (int(chunk_s * fs) // den) * den); n = b - a; marks = []
    s = 0
    while s < n:
        e = min(n, s + L); lo_in = max(0, s - overlap_in); hi_in = min(n, e + overlap_in)
        lo_in -= lo_in % den                                     # keep the chunk start on the exact output grid
        y = to_bs_rate(wms.iq(mm, a + lo_in, a + hi_in), fs)
        j0 = lo_in * q.numerator // den                          # output index of this chunk's first sample (exact)
        lo_bs = s * q.numerator / den - j0; hi_bs = e * q.numerator / den - j0
        for pos, qual in B.find_bootstraps(y, thr=Q_THR):
            if lo_bs <= pos < hi_bs: marks.append((pos + j0, qual))
        s = e
    return marks


def analyse_channel(x, fs, marks=None):
    """-> (fit, gate) for one X segment's IQ at fs (x), or for marks already found by find_marks_stream (x unused)."""
    if marks is None:
        y = to_bs_rate(x, fs)
        marks = B.find_bootstraps(y, thr=Q_THR)
    fit = grid_fit(marks)
    if fit is None:
        return None, {"accepted": False, "why": f"{len(marks)} bootstrap(s) found, need {MIN_MARKS}", "n": len(marks)}
    rate_chan = (PER_BS / fit["period"] - 1.0) * 1e9                       # frequency error vs the channel's sample clock
    gate = {"n": fit["n"], "min_marks": MIN_MARKS, "period_err_ppm": (fit["period"] / PER_BS - 1.0) * 1e6, "period_tol_ppm": PERIOD_TOL_PPM,
            "resid_sd_ns": fit["resid_sd_ns"], "resid_max_ns": RESID_MAX_NS, "q_median": fit["q_median"]}
    gate["accepted"] = fit["n"] >= MIN_MARKS and abs(gate["period_err_ppm"]) < PERIOD_TOL_PPM and fit["resid_sd_ns"] < RESID_MAX_NS
    fit["rate_chan_ppb"] = rate_chan
    # the rate's own uncertainty (ppb): the fitted slope's sd, resid_sd / sqrt(sum (k - kbar)^2), as a fraction of the period.
    # bbgnd's lock test (|rate| > K sd) uses it; without it the test falls back to the watermark's rate sd alone (~1 ppb)
    # and the fit noise of a 5 s capture (about 1.6 ppb at 20 marks, 10 ns) reads as a frame clock off GPS (e2e, 12-18)
    per_ns = PER_BS / FS_BS * 1e9
    fit["rate_chan_sd_ppb"] = (fit["resid_sd_ns"] / np.sqrt(fit["k_ss"]) / per_ns * 1e9) if fit["k_ss"] > 0 else None
    return fit, gate


def observation(seg, rec, fit, gate, producer, side, label=None):
    import wms
    lab_ns = None if label is None else label.get("label_gps_ns")
    fs = float(side["rate_hz"]); n_in = seg["start"] + bs_to_input(fit["a"], fs)
    whole, frac = wms.t_of(rec, n_in)
    xr = next((x for x in rec.get("x", []) if x.get("i") == seg.get("i")), None); bd = band_delay_of(xr)
    # PHC time.  On a LOCKED producer the PHC is on the GPS scale and the wire's t_gps_ns/mark_gps_ns are literally that; on a
    # REMOTE producer the PHC is NOT GPS until bbgld's estimate maps it, so the value is named PHC here and the record says so
    mark_phc_ns = int(whole) * 10 ** 9 + int(round(float(frac) * 1e9)) - int(round(float(bd.get("ns") or 0.0)))
    q = min([q for q in rec["q"] if "second" in q], key=lambda q: abs(q["pps"]["edge_sample"] - n_in))
    r, r_info = wm_rate_for(rec, seg, q); frame_rate_ppb = frame_rate_true_ppb(fit["rate_chan_ppb"], r)   # the rate across seg (Caleb 12-20)
    ch = tv_channel(float(seg["fc_hz"])); sig = f"a3:rf{ch}" if ch else f"a3:{int(round(float(seg['fc_hz']) / 1e3))}"
    sd_ns = max(1.0, fit["resid_sd_ns"] / np.sqrt(fit["n"]))                # random part: the line's intercept
    sysd = {"band_delay": float(bd.get("sd_ns", 50.0)), "chain": float(side.get("chain_sd_ns", 100.0)), "pre_injection": float(side.get("pre_injection_sd_ns", 20.0))}
    sys_prov = {"band_delay": bd.get("source"), "chain": ("sidecar" if "chain_sd_ns" in side else "placeholder-100ns"),
                "pre_injection": ("sidecar" if "pre_injection_sd_ns" in side else "placeholder-20ns")}
    dev = str(rec.get("device") or side.get("device") or "")
    o = {"producer": producer, "sigclock": sig, "observable": OBS_ATSC3_BOOT, "freq_hz": int(round(float(seg["fc_hz"]))),
         "t_gps_ns": mark_phc_ns, "mark_gps_ns": mark_phc_ns, "label_gps_ns": lab_ns, "sd_ns": round(float(sd_ns), 1),
         "wms_verdict": verdict_code(rec), "wms_id": rec.get("wms_id"), "capture_id": side.get("capture_id"),
         "chain": CHAIN_ID, "receiver_serial": dev.split("-", 1)[-1][:12], "band_delay_source": str(bd.get("source"))[:12],
         "band_delay_cal_id": str(bd.get("cal_id") or "")[:12], "retune_cal_id": str(((xr or {}).get("retune_correction") or {}).get("cal_id") or "")[:12],
         "core_version": CORE_VERSION, "site_const_version": site_const_version(side), "systematic_sd_ns": sysd,
         "lock_frac": None, "frame_rate_ppb": frame_rate_ppb,
         "frame_rate_sd_ppb": (None if fit.get("rate_chan_sd_ppb") is None else round(float(fit["rate_chan_sd_ppb"]), 3)),
         "wm_rate_sd_ppb": float(np.hypot(float(q["rate"]["sd_ppm"]) * 1e3, r_info.get("sd_add_ppb", 0.0)))}   # a fallback adds its sd
    local = {"capture_id": side.get("capture_id"), "device": dev, "sigclock": sig, "gate": gate, "fit": fit, "band_delay": bd,
             "fine_time_source": (wms.fine_time_source(rec, n_in) if hasattr(wms, "fine_time_source") else "count"),   # which path timed it (wms 12-18)
             "mark_phc_ns": mark_phc_ns, "time_scale": "phc (GPS scale only on a LOCKED producer)",
             "systematic_provenance": sys_prov, "mark_input_sample": n_in, "q_used": q.get("i"), "wm_r": r, "wm_r_info": r_info, "frame_rate_ppb": frame_rate_ppb,
             "core_version": CORE_VERSION, "versions": {"arm": VERSION, "wms": _wms.VERSION, "convention": MARK_CONVENTION},
             "label": label}                                              # the frames tried, which decoded, agreement, why (or None)
    return o, local



def capture_identity(cap, side):
    """What a shared wms record is keyed on beside wms_version: the raw's byte count, the sidecar's sha256 (the sidecar carries the
    segments and the transport verdict the solve depends on) and the capture id."""
    with open(cap["meta"], "rb") as fh: sha = hashlib.sha256(fh.read()).hexdigest()
    return {"capture_id": side.get("capture_id"), "iq_bytes": os.path.getsize(cap["iq"]), "meta_sha256": sha}


def write_wms_record(cap, rec):
    """The capture's wms record, PASS or refused, beside its sidecar as <capture>.wms.json (tmp + os.replace), so it can be read
    after the raw expires (280 s) and, since 12-18 evening, by the OTHER arm so a capture is solved once.  Numbers are written as
    floats (default=float, as wms's own selftest does), not strings: the reading arm computes with them.  Never raises."""
    try:
        path = os.path.splitext(cap["meta"])[0] + ".wms.json"
        with open(path + ".tmp", "w") as fh: json.dump(rec, fh, default=float)
        os.replace(path + ".tmp", path); return path
    except Exception as e:                                                   # noqa: BLE001 -- the arm goes on either way
        print(f"wms record not written: {e}", flush=True); return None


def shared_wms_record(cap, side, mm, solve=None, arm=None):
    """ONE wms.solve per capture across the arms (the lead, 12-18: both arms solved the same 10 MS/s capture, one core each, so
    half of a 30 min cycle was one solve done twice).  Under a BLOCKING flock on <capture>.wms.lock, so the second arm waits for
    the first's solve instead of racing it: an existing <capture>.wms.json whose wms_version equals the running wms and whose
    capture identity (bytes, sidecar sha, capture id) matches is read; otherwise solve and write.  A sidecar already carrying a
    solve wins.  Any failure of the lock, the identity or the read falls back to solving: bookkeeping never refuses a capture.
    -> (rec, how) with how in sidecar | read | solved."""
    import wms, fcntl
    if side.get("wms"): return side["wms"], "sidecar"
    solve = solve or wms.solve; base = os.path.splitext(cap["meta"])[0]; path = base + ".wms.json"
    try: ident = capture_identity(cap, side)
    except Exception as e:                                                   # noqa: BLE001
        print(f"wms record: identity failed ({e}); solving", flush=True); return solve(mm, side), "solved"
    lk = None
    try: lk = open(base + ".wms.lock", "a+"); fcntl.flock(lk, fcntl.LOCK_EX)
    except Exception as e:                                                   # noqa: BLE001
        print(f"wms record: lock failed ({e}); solving unlocked", flush=True)
    try:
        if os.path.exists(path):
            try:
                with open(path) as fh: old = json.load(fh)
                if old.get("wms_version") == wms.VERSION and old.get("capture") == ident: return old, "read"
            except Exception as e:                                           # noqa: BLE001
                print(f"wms record unreadable ({e}); solving", flush=True)
        rec = solve(mm, side); rec["capture"] = ident; rec["solved_by"] = arm or ARM_NAME; write_wms_record(cap, rec)
        return rec, "solved"
    finally:
        if lk is not None:
            try: fcntl.flock(lk, fcntl.LOCK_UN); lk.close()
            except Exception: pass                                           # noqa: BLE001


def _shared_record_cases(wd, iq, side, mm, rec):
    """Selftest of shared_wms_record: two arms on one capture make ONE solve and the second reads; a record from another wms version
    or another sidecar is re-solved; an arm arriving while the other holds the lock WAITS and then reads (the lock is tested by a
    child process that holds it, so the blocking branch has run once).  rec is a PASSING record of the real shape."""
    import subprocess, wms
    side_nw = {k: v for k, v in side.items() if k != "wms"}; meta = os.path.join(wd, "shared.json"); json.dump(side_nw, open(meta, "w"))
    cap = {"ok": True, "item": "selftest", "iq": iq, "meta": meta}; base = os.path.splitext(meta)[0]; path = base + ".wms.json"; calls = []
    def fake_solve(mm_, side_): calls.append(1); return dict(json.loads(json.dumps(rec, default=float)), wms_version=wms.VERSION)
    r1, h1 = shared_wms_record(cap, side_nw, mm, solve=fake_solve, arm="A"); assert (h1, len(calls)) == ("solved", 1), (h1, calls)
    r2, h2 = shared_wms_record(cap, side_nw, mm, solve=fake_solve, arm="B")
    assert (h2, len(calls), r2["solved_by"]) == ("read", 1, "A") and r2["capture"]["iq_bytes"] == os.path.getsize(iq), (h2, calls, r2.get("solved_by"))
    old = json.load(open(path)); json.dump(dict(old, wms_version="older"), open(path, "w"))
    _, h3 = shared_wms_record(cap, side_nw, mm, solve=fake_solve, arm="B"); assert (h3, len(calls)) == ("solved", 2), "another wms version must re-solve"
    json.dump(dict(side_nw, note="sidecar changed"), open(meta, "w"))
    _, h4 = shared_wms_record(cap, side_nw, mm, solve=fake_solve, arm="B"); assert (h4, len(calls)) == ("solved", 3), "another sidecar must re-solve"
    # the WAIT: a child takes the lock, flags it, sleeps, writes a valid record, releases; the parent arrives meanwhile and must read
    os.remove(path); want = dict(fake_solve(None, None), capture=capture_identity(cap, side_nw), solved_by="child")
    json.dump(want, open(path + ".child", "w")); flag = base + ".locked"
    child = subprocess.Popen([sys.executable, "-c", "import fcntl, os, sys, time\nb, p, f = sys.argv[1:4]\nlk = open(b + '.wms.lock', 'a+')\n"
                              "fcntl.flock(lk, fcntl.LOCK_EX); open(f, 'w').close(); time.sleep(1.2); os.replace(p + '.child', p); fcntl.flock(lk, fcntl.LOCK_UN)",
                              base, path, flag])
    t0 = time.time()
    while not os.path.exists(flag) and time.time() - t0 < 10: time.sleep(0.02)
    assert os.path.exists(flag), "child never took the lock"
    def no_solve(mm_, side_): raise AssertionError("solved while the other arm held the lock")
    t1 = time.time(); r5, h5 = shared_wms_record(cap, side_nw, mm, solve=no_solve, arm="B"); waited = time.time() - t1; child.wait(10)
    assert (h5, r5["solved_by"]) == ("read", "child") and waited >= 0.8, (h5, r5.get("solved_by"), waited)
    for fn in (meta, path, base + ".wms.lock", flag):
        if os.path.exists(fn): os.remove(fn)
    print(f"shared wms record OK: two arms one solve (second read), another wms version and another sidecar re-solved, "
          f"the waiting arm blocked {waited:.2f} s on the lock and then read the child's record", flush=True)


def process_capture(cap, producer, marks_log, send):
    import wms
    mm, side = wms.load_capture(cap["iq"], cap["meta"])
    slewed = bool(cap.get("slewed"))                 # bbgld: it slewed or stepped the PHC inside this capture's window
    if slewed:
        # the PHC times straddle the move, so a mark from this capture is NOT an observation (Caleb, bbgld REMOTE review 1c);
        # refused before the watermark solve, recorded so the gap has a reason, nothing sent and no MARK line
        print(f"REFUSE {side.get('capture_id')}: capture spans a PHC slew or step (bbgld slewed=True)", flush=True)
        if marks_log:
            with open(marks_log + ".records.jsonl", "a") as fh:
                fh.write(json.dumps({"capture_id": side.get("capture_id"), "refused": "slewed", "cmd_disp_ns": cap.get("cmd_disp_ns"),
                                     "cmd_boot": cap.get("cmd_boot")}, default=str) + "\n")
        return []
    fs = float(side["rate_hz"]); out = []; mem_log = []; refused_mem = False
    ok, g = mem_gate(capture_need_gb(side), "before wms.solve"); mem_log.append(g)
    if not ok:
        print(f"REFUSE {side.get('capture_id')}: memory floor ({g})", flush=True)
        _record_refusal(marks_log, side, "memory", mem_log); return []
    rec, how = shared_wms_record(cap, side, mm)                          # one solve per capture across the arms; the record is written
    if rec.get("verdict") != "PASS":
        print(f"REFUSE {side.get('capture_id')}: wms {rec.get('verdict')} {rec.get('why')} (record {how})", flush=True); return []
    for seg in side["segments"]:
        if (seg.get("role") or "").upper().startswith("Q") or tv_channel(float(seg["fc_hz"])) is None: continue
        a, b = seg["start"] + int(wms.SETTLE_S * fs), seg["end"]
        seg = dict(seg, start=a)
        ok, g = mem_gate(MEM_NEED_GB, f"before {float(seg['fc_hz']) / 1e6:.0f} MHz"); mem_log.append(g)
        if not ok:
            print(f"REFUSE {side.get('capture_id')}: memory floor ({g})", flush=True); refused_mem = True; break
        marks = find_marks_stream(mm, a, b, fs); fit, gate = analyse_channel(None, fs, marks=marks)
        if not gate["accepted"]:
            print(f"  {float(seg['fc_hz']) / 1e6:.0f} MHz: refused {gate}", flush=True); continue
        # the LABEL: the station's L1-Detail time field for the fitted first bootstrap (None, with the reason, when it does not decode)
        lab = LB.label_for_mark(lambda lo, hi: wms.iq(mm, a + lo, min(a + hi, b)), fs, fit, marks, tv_channel(float(seg["fc_hz"])))
        o, local = observation(seg, rec, fit, gate, producer, side, label=lab)
        o["slewed"] = local["slewed"] = slewed
        local["wms_record"] = how                                        # sidecar | read | solved: which arm paid for the solve
        local["mem"] = list(mem_log)        # the gate's numbers at every check so far: a PASS carries the operating point it was taken at
        send({"obs": {"arm": "atsc3", "sigclock": o["sigclock"], "mark_phc_ns": o["mark_gps_ns"], "label_gps_ns": o["label_gps_ns"], "sd_ns": o["sd_ns"],
                      "frame_rate_ppb": o["frame_rate_ppb"], "n_marks": fit["n"], "capture_id": o["capture_id"]}})
        if marks_log:
            import rtcm1313
            rtcm1313.mark_encode(o)
            with open(marks_log, "a") as fh: fh.write(rtcm1313.mark_to_json(o) + "\n")
            with open(marks_log + ".records.jsonl", "a") as fh: fh.write(json.dumps(local, default=str) + "\n")
        print(f"  {o['sigclock']}: {fit['n']} bootstraps, resid sd {fit['resid_sd_ns']:.1f} ns, period {gate['period_err_ppm']:+.2f} ppm, "
              f"q {fit['q_median']:.0f}, mark sd {o['sd_ns']} ns, rate {o['frame_rate_ppb']:+.1f} ppb, "
              f"label {'yes' if o['label_gps_ns'] is not None else 'no'} ({lab['n_l1d']}/{lab['n_tried']} frames{'' if o['label_gps_ns'] is not None else ': ' + str(lab.get('why'))})", flush=True)
        out.append(o)
    if refused_mem: _record_refusal(marks_log, side, "memory", mem_log)
    return out


def run(sock_path, producer, marks_log, item_prefix="atsc3"):
    import collections; seen = collections.deque(maxlen=64)      # iq paths already processed (a sequence is ~5 events)
    while True:
        try:
            c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); c.connect(sock_path); f = c.makefile("r")
            send = lambda m: c.sendall((json.dumps(m) + "\n").encode())
            send({"hello": {"observer": "atsc3", "version": VERSION, "core_version": CORE_VERSION, "arms": ["atsc3"]}})
            send({"subscribe": {"all": True}})
            print(f"connected to {sock_path}; items starting '{item_prefix}'; core {CORE_VERSION}", flush=True)
            for line in f:
                m = json.loads(line); cap = m.get("capture")
                if not cap or not cap.get("ok") or not str(cap.get("item", "")).startswith(item_prefix) or not cap.get("iq") or not cap.get("meta"):
                    continue
                # bbgld emits one capture event PER SEGMENT of a sequence, all naming the same iq: process each capture ONCE
                # (TimeHat 12-18: five events per sequence, so each arm solved the same 790 MB five times and the raw had expired)
                if cap["iq"] in seen: continue
                seen.append(cap["iq"])
                try: process_capture(cap, producer, marks_log, send)
                except FileNotFoundError: print(f"EXPIRED {cap.get('iq')}", flush=True)
                except Exception as e: print(f"fault on {cap.get('iq')}: {type(e).__name__}: {e}", flush=True)
            # a clean EOF (bbgld closed the socket: a restart, or it refused our hello) must back off like a fault does,
            # or this loop reconnects at once and spins: 29,755 reconnects in six minutes on TimeHat, 12-18 (the lead)
            print(f"bbgld closed the connection; retry in 5 s", flush=True); time.sleep(5)
        except Exception as e:
            print(f"bbgld connection fault: {type(e).__name__}: {e}; retry in 5 s", flush=True); time.sleep(5)


# ------------------------------------------------------------------------------------------------------ selftest
def synth_train(fs, seconds, t0_s, period_s, snr_db, cfo_hz, rng):
    """Bootstrap symbol 0 (with CP) every period_s from t0_s, at 6.144 MS/s, then resampled to fs, noise added; returns
    the stream and the true A-part start times (s) of each bootstrap."""
    from scipy.signal import resample_poly
    n = int(seconds * FS_BS); x = np.zeros(n, np.complex64); s = B.sym0_with_cp(); truth = []
    t = t0_s
    while (t + 2568 / FS_BS) < seconds:
        i0 = int(round(t * FS_BS)); x[i0:i0 + 2568] = s; truth.append(i0 / FS_BS + 520 / FS_BS); t += period_s
    q = Fr(int(round(fs)), int(round(FS_BS))); y = resample_poly(x, q.numerator, q.denominator)
    k = np.arange(len(y)); y = y * np.exp(2j * np.pi * cfo_hz * k / fs)
    nv = 10 ** (-snr_db / 10) * np.mean(np.abs(s) ** 2) * (2568 / (period_s * FS_BS)) ** 0      # noise relative to symbol power
    y = y + np.sqrt(nv / 2) * (rng.standard_normal(len(y)) + 1j * rng.standard_normal(len(y)))
    return y.astype(np.complex64), np.array(truth)


def _chain_selftest():
    """A smooth 40 us pulse train at known times through to_bs_rate at 12.5, 10 and 6 MS/s must map back (bs_to_input) to
    the same input time within 0.1 us; the chain adds no delay."""
    errs = []
    for fs in (12.5e6, 10e6, 6e6):
        n = int(1.0 * fs); x = np.zeros(n, np.complex64); t_true = 0.3312345; w = int(40e-6 * fs)
        for k in range(8):
            c = (t_true + k * 0.08) * fs; i = np.arange(int(c) - w, int(c) + w + 1); x[i] = (0.5 * (1 + np.cos(np.pi * (i - c) / w))).astype(np.complex64)
        y = to_bs_rate(x, fs); env = np.abs(y); W = int(40e-6 * FS_BS)
        j = int(np.argmax(env[: int(0.37 * FS_BS)])); seg = env[j - W:j + W + 1]; jf = j - W + float(np.sum(np.arange(2 * W + 1) * seg) / np.sum(seg))
        errs.append((fs, (bs_to_input(jf, fs) / fs - t_true) * 1e6))
    assert max(abs(e) for _, e in errs) < 0.1, errs
    return errs


def _selftest(raw=None):
    import rtcm1313, wms
    errs = _chain_selftest(); print(f"chain selftest OK: pulse time through to_bs_rate to {max(abs(e) for _, e in errs):.3f} us at 12.5/10/6 MS/s", flush=True)
    # the memory gate's NEED must not grow with the segment: a 130 M-sample X segment (13 s at 10 MS/s, MadHat's) on a host with
    # 6 GB free PASSES the gate, and on one with 1.2 GB free is refused.  A 32 B/sample model refused MadHat six of six (12-18)
    _side = {"segments": [{"start": 0, "end": 130_000_000, "role": "X"}]}; _need = capture_need_gb(_side)
    assert _need < 2.0, _need
    assert mem_gate(_need, "test", avail_gb=6.0)[0] and not mem_gate(_need, "test", avail_gb=1.2)[0], _need
    print(f"memory gate OK: need {_need:.2f} GB for a 130 M-sample segment; passes at 6.0 GB free, refuses at 1.2 GB free", flush=True)
    _t = core_version_tag("a3", VERSION, _wms.VERSION, MARK_CONVENTION); assert _t == CORE_VERSION and len(_t.encode()) <= 16, _t
    _e = os.environ.pop("SITE_CONST_VERSION", None)                     # site constants: the sidecar's value wins, else the arm's env, else 1
    assert site_const_version({}) == 1 and site_const_version({"site_const_version": 3}) == 3
    os.environ["SITE_CONST_VERSION"] = "7"; assert site_const_version({}) == 7 and site_const_version({"site_const_version": 3}) == 3
    os.environ.pop("SITE_CONST_VERSION"); _e and os.environ.__setitem__("SITE_CONST_VERSION", _e)
    assert core_version_tag("a3", VERSION, "another-wms", MARK_CONVENTION) != _t and core_version_tag("a3", VERSION, _wms.VERSION, "boot2") != _t
    print(f"core_version OK: {_t} (a3 + arm + wms + convention hashes), changes with the solver version", flush=True)
    rng = np.random.default_rng(7)
    # (1) synthetic train at the Mini's 6 MS/s, an indoor-whip SNR, 750 Hz CFO: marks, period and the FIRST mark against truth
    fs = 6e6; y, truth = synth_train(fs, 5.0, 0.1234567, float(P_S), snr_db=-3.0, cfo_hz=750.0, rng=rng)
    fit, gate = analyse_channel(y, fs)
    assert gate["accepted"], gate
    t_mark = bs_to_input(fit["a"], fs) / fs; k0 = int(np.argmin(np.abs(truth - t_mark))); err_ns = (t_mark - truth[k0]) * 1e9
    assert fit["n"] == len(truth) and abs(gate["period_err_ppm"]) < 1.0 and abs(err_ns) < 100.0, (fit, gate, err_ns)
    print(f"synthetic train OK: {fit['n']}/{len(truth)} bootstraps, q {fit['q_median']:.0f}, period {gate['period_err_ppm']:+.3f} ppm, "
          f"resid sd {fit['resid_sd_ns']:.1f} ns, first mark {err_ns:+.1f} ns from truth", flush=True)
    # (1s) the STREAMED search (find_marks_stream, 1 s chunks from a memmap) must return the whole-segment marks exactly:
    # same count, positions identical to 1e-6 sample at 6.144 MS/s.  The whole-segment path is what an 8 GB host cannot afford
    import wms as _w
    v = np.empty(2 * len(y), np.int16); sc = 0.5 / max(np.abs(y).max(), 1e-9); v[0::2] = np.round(y.real * sc * 32767); v[1::2] = np.round(y.imag * sc * 32767)
    _p = tempfile.mktemp(suffix=".cs16", dir="/dev/shm"); v.tofile(_p); _mm = np.memmap(_p, dtype=np.int16, mode="r")
    m_whole = B.find_bootstraps(to_bs_rate(_w.iq(_mm, 0, len(y)), fs), thr=Q_THR); m_str = find_marks_stream(_mm, 0, len(y), fs)
    assert len(m_whole) == len(m_str) == fit["n"], (len(m_whole), len(m_str))
    dpos = max(abs(a_[0] - b_[0]) for a_, b_ in zip(sorted(m_whole), sorted(m_str))); assert dpos < 1e-6, dpos
    del _mm; os.remove(_p)
    print(f"streamed search OK: {len(m_str)} marks identical to the whole-segment search (max position difference {dpos:.1e} samples)", flush=True)
    # (2) FIRE the gate: noise alone -> no marks; a train at the wrong period (+200 ppm) -> refused on period
    yn = (rng.standard_normal(int(2 * fs)) + 1j * rng.standard_normal(int(2 * fs))).astype(np.complex64)
    _, gn = analyse_channel(yn, fs); assert not gn["accepted"], gn
    yw, _ = synth_train(fs, 5.0, 0.05, float(P_S) * (1 + 200e-6), snr_db=-3.0, cfo_hz=0.0, rng=rng)
    _, gw = analyse_channel(yw, fs); assert not gw["accepted"] and abs(gw["period_err_ppm"] - 200) < 5, gw
    print(f"gate fired: noise -> {gn.get('why') or gn}; +200 ppm train -> period {gw['period_err_ppm']:+.1f} ppm refused", flush=True)
    # (3) the synthetic stream as a FAKE capture through the whole arm: a wms record of the real shape, the real t_of, MARK line exact
    wd = tempfile.mkdtemp(prefix="a3self_", dir="/dev/shm"); S0 = 1_400_000_000
    def fake_capture(y, fs, fc, tag):
        v = np.empty(2 * len(y), np.int16); sc = 0.5 / max(np.abs(y).max(), 1e-9); v[0::2] = np.round(y.real * sc * 32767); v[1::2] = np.round(y.imag * sc * 32767)
        iq = os.path.join(wd, f"{tag}.cs16"); v.tofile(iq)
        rec = {"verdict": "PASS", "why": [], "wms_id": "selftest-wms-00000000001", "device": "airspy-SELFTEST", "rate_hz": fs,
               "q": [{"i": 0, "rate": {"r": 1.0 + 3.5e-6, "r_ppm": 3.5, "sd_ppm": 0.0005}, "pps": {"edge_sample": 0.0}, "n_edge": 0.0, "second": {"phc_s": S0, "edge_at": 0.0}}],
               "x": [{"i": 1, "band_delay": {"source": "comb_at_X", "ns": 0.0, "sd_ns": 1.0, "cal_id": None}, "retune_correction": {"method": "none", "cal_id": None}}]}
        side = {"capture_id": "selftest-cap-0000000001", "rate_hz": fs, "device": "airspy-SELFTEST", "sample_type": "INT16_IQ", "site_const_version": 1,
                "segments": [{"i": 1, "role": "X", "fc_hz": fc, "start": -int(wms.SETTLE_S * fs), "end": len(y)}], "wms": rec}
        meta = os.path.join(wd, f"{tag}.json"); json.dump(side, open(meta, "w"))
        return {"ok": True, "item": "atsc3-selftest", "iq": iq, "meta": meta}
    sent = []; log = os.path.join(wd, "marks.jsonl")
    cap0 = fake_capture(y, fs, 207e6, "syn"); obs = process_capture(cap0, "SelfTest", log, sent.append)
    # the shared wms record: helper cases on this capture, then the REAL path from a pre-written record (the other arm's case): the
    # marks from a record read back from JSON must equal the in-memory ones
    side0 = json.load(open(cap0["meta"])); _shared_record_cases(wd, cap0["iq"], side0, None, side0["wms"])
    side_nw = {k: v for k, v in side0.items() if k != "wms"}; meta_nw = os.path.join(wd, "syn_nw.json"); json.dump(side_nw, open(meta_nw, "w"))
    cap_nw = dict(cap0, meta=meta_nw); json.dump(dict(side0["wms"], wms_version=wms.VERSION, capture=capture_identity(cap_nw, side_nw), solved_by="other-arm"),
                                                 open(os.path.join(wd, "syn_nw.wms.json"), "w"), default=float)
    obs_nw = process_capture(cap_nw, "SelfTest", log, sent.append)
    assert obs and [(o["sigclock"], o["mark_gps_ns"], o["sd_ns"]) for o in obs_nw] == [(o["sigclock"], o["mark_gps_ns"], o["sd_ns"]) for o in obs], "read record != in-memory"
    assert json.loads(open(log + ".records.jsonl").read().splitlines()[-1]).get("wms_record") == "read"
    print("shared record through the real path OK: marks from the read-back record identical to the in-memory ones", flush=True)
    # a capture that straddles a PHC move (bbgld `slewed`) is REFUSED before decoding: no obs, no MARK line, nothing sent, a refusal record
    _n_log = sum(1 for _ in open(log)) if os.path.exists(log) else 0; _n_sent = len(sent)
    assert process_capture(dict(cap0, slewed=True), "SelfTest", log, sent.append) == []
    assert (sum(1 for _ in open(log)) if os.path.exists(log) else 0) == _n_log and len(sent) == _n_sent
    assert any(json.loads(l).get("refused") == "slewed" for l in open(log + ".records.jsonl")), "no refusal record"
    assert all(o.get("slewed") is False for o in obs)
    assert len(obs) == 1 and obs[0]["sigclock"] == "a3:rf12" and obs[0]["observable"] == OBS_ATSC3_BOOT and obs[0]["label_gps_ns"] is None, obs
    _lab0 = json.loads(open(log + ".records.jsonl").read().splitlines()[0])["label"]
    assert _lab0["label_gps_ns"] is None and _lab0["n_l1b"] == 0 and "need 2" in _lab0["why"], _lab0      # bootstraps alone: mark-only, and the record says why
    o = obs[0]; o2 = rtcm1313.mark_from_json(rtcm1313.mark_to_json(o)); assert o2["mark_gps_ns"] == o["mark_gps_ns"] and o2["label_gps_ns"] is None
    assert S0 * 10 ** 9 <= o["mark_gps_ns"] <= (S0 + 6) * 10 ** 9
    # the true first-mark time through the fake t_of: samples occur at fs_true = fs / r, so nominal sample time t maps to t * r
    pred = S0 * 10 ** 9 + truth[k0] * (1 + 3.5e-6) * 1e9
    assert abs(o["mark_gps_ns"] - pred) < 100.0, (o["mark_gps_ns"] - pred)
    assert abs(o["frame_rate_ppb"] + 3500.0) < 5.0, o["frame_rate_ppb"]            # an on-frequency train against a receiver 3.5 ppm slow
    print(f"fake capture OK: {o['sigclock']} mark {o['mark_gps_ns'] - pred:+.1f} ns from truth through t_of, rate {o['frame_rate_ppb']:+.1f} ppb (expect -3500), "
          f"sd {o['sd_ns']} ns, MARK line exact", flush=True)
    # (5) LABELLED frames: bootstraps followed by a first preamble symbol carrying L1-Basic and L1-Detail with the time field
    #     tai0 + k P; through the whole arm the observation carries label_gps_ns == the field of the fitted first frame, in GPS
    TAI0, NS0 = 1_800_000_000, 123_456_789
    yl, trl = LB.synth_labelled_stream(fs, 1.2, 0.0512, TAI0, NS0, rng, snr_db=12.0, cfo_hz=750.0)
    obsl = process_capture(fake_capture(yl, fs, 207e6, "lab"), "SelfTest", log, sent.append)
    assert len(obsl) == 1 and obsl[0]["label_gps_ns"] == trl["label_gps_ns"], (obsl[0].get("label_gps_ns") if obsl else None, trl["label_gps_ns"])
    _labl = json.loads(open(log + ".records.jsonl").read().splitlines()[-1])["label"]
    assert _labl["n_l1d"] >= 2 and _labl["agree_ns"] is not None and _labl["agree_ns"] <= LB.AGREE_NS and _labl["time_info_flag"] == 3, _labl
    assert sent[-1]["obs"]["label_gps_ns"] == trl["label_gps_ns"]                                   # the label reaches bbgld's socket too
    o2l = rtcm1313.mark_from_json(rtcm1313.mark_to_json(obsl[0])); assert o2l["label_gps_ns"] == trl["label_gps_ns"]   # and the MARK line
    print(f"labelled frames OK: {_labl['n_l1d']}/{_labl['n_tried']} frames decoded L1-Detail, agree {_labl['agree_ns']} ns, label == the field of the first frame (on TAI, the PHC's scale), MARK line and socket carry it", flush=True)
    # FIRE the label gate: one frame's field moved by +1 ms (a field not stepping whole periods) -> frames disagree -> NO label,
    # the mark still emitted; and time_info_flag 0 (no time field in L1-Detail) -> no label with that reason
    yc, _ = LB.synth_labelled_stream(fs, 1.2, 0.0512, TAI0, NS0, rng, snr_db=12.0, cfo_hz=0.0, corrupt_frame=(1, 1_000_000))
    obsc = process_capture(fake_capture(yc, fs, 207e6, "cor"), "SelfTest", log, sent.append)
    _labc = json.loads(open(log + ".records.jsonl").read().splitlines()[-1])["label"]
    assert len(obsc) == 1 and obsc[0]["label_gps_ns"] is None and "disagree" in _labc["why"], _labc
    y0, _ = LB.synth_labelled_stream(fs, 1.2, 0.0512, TAI0, NS0, rng, snr_db=12.0, time_info_flag=0)
    obs0 = process_capture(fake_capture(y0, fs, 207e6, "tif0"), "SelfTest", log, sent.append)
    _lab0f = json.loads(open(log + ".records.jsonl").read().splitlines()[-1])["label"]
    assert len(obs0) == 1 and obs0[0]["label_gps_ns"] is None and "no time field" in _lab0f["why"], _lab0f
    print(f"label gate fired: a +1 ms field on one frame -> {_labc['why']}; time_info_flag 0 -> {_lab0f['why']}; marks still emitted", flush=True)
    n_real = None; lab_real = None
    if raw and os.path.exists(raw):
        # (4) a real X310 capture (12.5 MS/s, 5 s) as a fake capture: marks, period, residual; no absolute comparison (that is locating)
        meta = json.load(open(os.path.splitext(raw)[0] + ".json")); fsr = float(meta["rate_hz"]); nr = int(min(meta["nsamp"], 5 * fsr))
        v = np.memmap(raw, np.int16, "r")[: 2 * nr]; xr = np.asarray(v, np.float32) / 32767.0; xr = (xr[0::2] + 1j * xr[1::2]).astype(np.complex64)
        fitr, gater = analyse_channel(xr, fsr)
        assert gater["accepted"] and fitr["n"] >= 15 and fitr["resid_sd_ns"] < 100.0, (fitr, gater)
        obsr = process_capture(fake_capture(xr, fsr, float(meta["fc_hz"]), "real"), "SelfTest", log, sent.append)
        assert len(obsr) == 1 and obsr[0]["sigclock"] == f"a3:rf{tv_channel(float(meta['fc_hz']))}", obsr
        n_real = (fitr["n"], fitr["resid_sd_ns"], gater["period_err_ppm"], fitr["q_median"])
        lab_real = json.loads(open(log + ".records.jsonl").read().splitlines()[-1])["label"]
        assert obsr[0]["label_gps_ns"] is not None and lab_real["n_l1d"] >= 2 and lab_real["time_info_flag"] in (1, 2, 3), lab_real   # the value itself is not printed
        print(f"real capture OK: {fitr['n']} bootstraps in 5 s, resid sd {fitr['resid_sd_ns']:.1f} ns, period {gater['period_err_ppm']:+.3f} ppm vs 2218/9 ms, q {fitr['q_median']:.0f}; "
              f"LABEL decoded from {lab_real['n_l1d']}/{lab_real['n_tried']} frames, agree {lab_real['agree_ns']} ns, time_info_flag {lab_real['time_info_flag']}", flush=True)
    for fn in os.listdir(wd): os.remove(os.path.join(wd, fn))
    os.rmdir(wd)
    print(f"bbgad_atsc3 selftest OK -- synthetic 6 MS/s train found whole ({fit['n']} marks, first mark {err_ns:+.1f} ns) and identically by the streamed search, gate fired on noise and on a "
          f"+200 ppm period, fake capture through the real t_of to {o['mark_gps_ns'] - pred:+.1f} ns with the rate sign checked, MARK line exact"
          + f"; labelled frames carry the field as the label and the gate fired on a disagreeing field and on no field"
          + (f", real X310 capture: {n_real[0]} bootstraps, resid sd {n_real[1]:.1f} ns, period {n_real[2]:+.3f} ppm, label from {lab_real['n_l1d']} frames" if n_real else ", no --raw given"), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="bbgad@atsc3 -- ATSC 3.0 bootstrap marks for the cold start")
    ap.add_argument("--sock", default="/run/bbgld/bbgad.sock"); ap.add_argument("--producer", default=os.uname().nodename)
    # the marks log: one rtcm1313.mark_to_json line per observation, appended; bbgad@remote tails it; "" turns it off
    ap.add_argument("--marks-log", default="/var/lib/bbgld/atsc3-marks.jsonl")
    ap.add_argument("--item-prefix", default="atsc3")
    ap.add_argument("--selftest", action="store_true"); ap.add_argument("--raw")
    a = ap.parse_args()
    if a.selftest: _selftest(a.raw); sys.exit(0)
    run(a.sock, a.producer, a.marks_log or None, a.item_prefix)
