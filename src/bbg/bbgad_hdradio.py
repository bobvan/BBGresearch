#!/usr/bin/env python3
"""bbgad@hdradio -- HD Radio frame marks for the cold start (Survey, 2026-12-18; design: bbgld-cold-start-from-hd-radio.md).

For every FM-band excursion (role X) of a capture that carries a PASSING watermark solution, find the HD stations in the
band, decode each with the patched nrsc5 (HDT BLK / HDT PIDS logging), and emit ONE observation per station per capture:
  mark      the start of symbol 0 of L1 block 0 of the first complete frame, as a PHC time from the watermark
            (wms.t_of: comb fine time + PPS cell + the second), never from any host clock;
  label     the ALFN of that frame, as the exact GPS-scale time ALFN * 65536/44100 s (a Fraction; remainders are 1/441 ns);
  quality   lock-bit fraction over the CRC-good PIDS, frames used, the mark's random sd (block scatter / sqrt(16)), the
            station's frame-clock rate against the watermark rate, facility id and name from SIS;
  provenance capture_id, wms_id and verdict, chain id, core_version (this file's version + the nrsc5 patch hash),
            band-delay source/cal, systematic sds (band delay, chain, pre-injection) SEPARATE from the random sd.
The decode is tried STOCK first (one frame).  Where stock finds no complete frame the frame FOLD runs at N = 4 then 8
(Bob, 2026-12-18: "folding 8 frames or fewer"), with the phase-and-frequency TRACKING fold (a TCXO receiver's LO wanders
by f_RF x eps), the measured-amplitude line mask that shields the reference subcarriers, the carrier from the sideband
edges, and the notch before decode (tools/hdfold/hd_fold18).  A folded mark is ACCEPTED only on the WITHIN-FOLD BLOCK
SCATTER (the decoder's own block timings inside the folded frame, residual sd after a linear fit; wrong marks read
2-5 us, right ones under 1 us), never on decode success and never on the uniqueness flags or the fold score, which do
not separate them [M, 12-18].  Each observation's local record carries N, the tracker's step rms, the block scatter and
the mask record, so a reader can see why the mark was accepted.

Outputs: (a) to bbgld's socket, the observation for the local chain (mark_phc exact, label, quality) as an 'obs' message;
(b) when --marks-log is given (a LOCKED producer), one rtcm1313.mark_to_json line per observation for bbgad@exchange;
(c) the local record <marks-log>.records.jsonl.  A mark-only observation (no label) goes on the wire too, flagged label-free (since 12-18 evening): bbgnd keeps it as a PHASE-ONLY track, never an anchor for the second.

    bbgad_hdradio.py --sock /run/bbgld/bbgad.sock --producer <host> --marks-log /var/lib/bbgld/hdradio-marks.jsonl
    bbgad_hdradio.py --selftest [--raw FILE --fs HZ --fc HZ]     # end to end through a FAKE capture (an FM-band sc16 raw)
"""
import argparse, hashlib, json, math, os, re, socket, subprocess, sys, tempfile, time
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
for p in (HERE, os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "hdfold")):
    if p not in sys.path: sys.path.append(p)
# VERSION bump rule (the lead, 2026-12-18, after Caleb's question): bump when the TIME an accepted mark receives or its LABEL
# could change (fine time, integer, rate, band-delay method, label assembly); NOT for speed, acceptance, records or other
# bookkeeping.  The string feeds core_version on the wire, and the desk restarts every track on a change (provenance_change
# plus a two-observation warm-up), so a bookkeeping bump costs ten minutes of every producer's marks for nothing.  wms.VERSION
# follows the same rule.  (share1/share2 tonight were bookkeeping bumps made before the rule; left as they are.)
VERSION = "2026-12-20-rate-at"       # frame_rate_ppb converted with wms.rate_at across the segment, not the nearest anchor's comb_rate (Caleb)
# 2026-12-19-tai1: the LABEL is now on the PHC's TAI scale (seconds since 1970), not GPS seconds since 1980: every label moves, bump
# (2026-12-18-notch1: the comb notch before the stock decode (Bob, 12-18 eve): the set of labelled stations changes)
GPS_EPOCH_TAI_NS = (315_964_800 + 19) * 10 ** 9   # 1980-01-06T00:00:00 UTC is unix 315,964,800 s, and TAI - UTC was 19 s then: GPS time t is TAI 315,964,819 + t
ARM_NAME = "hdradio"
NRSC5 = os.environ.get("NRSC5", "/home/bob/src/nrsc5/build/src/nrsc5")
NRSC5_PATCH_SHA = os.environ.get("NRSC5_PATCH_SHA", "6d00ed3b")   # sha256 of the HDT-logging patch (git diff), first 8 hex
CORE_VERSION = core_version_tag("hd", VERSION, _wms.VERSION, NRSC5_PATCH_SHA)
FS = Fr(1488375, 2)                 # nrsc5's input rate, 744187.5 S/s
TF = Fr(65536, 44100)               # L1 frame period, s
TF_SAMP = 1105920                   # frames in samples at FS (exact)
BLK = 69120                         # L1 block, samples
GPS0 = 315964800
FOLD_NS = (4, 8)                    # Bob 2026-12-18: 8 frames or fewer
GATE_SCATTER_US = 1.5               # within-fold block scatter accepted below this (calibration: rerun 8 pending)
# NO rate term in the gate (12-18, MEASURED): a real station runs +458 ppb against the GPS-locked X310 (its SigClock rate, wanted by
# bbgnd, recorded beside every observation), and the scatter alone fires on a 2 samples/frame period error (1.8 us on two stations)
CHAIN_ID = "chan6v1"                # 8-byte wire field: this channelizer (decimate to ~1 MS/s, rational to FS); its group delay is ZERO
                                    # by construction (scipy.signal.resample_poly is delay-compensated), proven by the chain selftest
HD_LO, HD_HI = 125e3, 200e3


# ------------------------------------------------------------------------------------------------------ nrsc5 I/O
def nrsc5_run(y, workdir, tag):
    """Decode a cf32 stream at FS; returns (sync, blocks[(bc, abs, slope)], pids[{bc, ok, b65, p}] in order, sis{fac, name}).  Logs are
    read from a pipe and never kept."""
    fn = os.path.join(workdir, f"{tag}.cf32"); y.astype(np.complex64).tofile(fn)
    try:
        p = subprocess.run([NRSC5, "-r", fn, "-o", "/dev/null", "-t", "raw", "-l", "1", "0"], stdout=subprocess.DEVNULL,
                           stderr=subprocess.PIPE, text=True, timeout=900)
    finally:
        os.remove(fn)
    L = p.stderr.splitlines(); blocks = []; pids = []; fac = None; name = None
    for l in L:
        if l.startswith("HDT BLK"):
            _, _, bc, a, sl = l.split(); blocks.append((int(bc), int(a), float(sl)))
        elif l.startswith("HDT PIDS"):
            v = list(map(int, l.split()[2:]))
            # EVERY PIDS line is kept, in order (one per decoded block).  Until 12-18 evening only the FIRST per bc was kept and then
            # attached to every frame, so one failed CRC in the first frame denied the ALFN to every frame of the capture: TimeHat's
            # "lock 1.0, eight frames, no label"
            pids.append({"ok": v[1], "b65": v[4], "p": 2 * v[5] + v[6], "bc": v[0]})
        else:
            m = re.search(r"FCC facility ID: (\d+)", l)
            if m: fac = int(m.group(1))
            m = re.search(r"Station name: (.*)", l)
            if m: name = m.group(1).strip()
    return any("Synchronized" in l for l in L), blocks, pids, {"fac": fac, "name": name}


def frames_from(blocks, pids_by_index):
    """Complete frames: 16 consecutive blocks bc 0..15 with BLK spacing; ALFN from the 16 CRC-good PIDS two-bit fields."""
    out = []
    for i, (bc, a, sl) in enumerate(blocks):
        if bc != 0 or i + 16 > len(blocks): continue
        fr = blocks[i:i + 16]
        if [b[0] for b in fr] != list(range(16)) or any(abs(fr[k + 1][1] - fr[k][1] - BLK) > 3 for k in range(15)): continue
        pp = [pids_by_index.get(i + k) for k in range(16)]
        ok = all(p and p["ok"] for p in pp)
        alfn = sum(p["p"] << (2 * k) for k, p in enumerate(pp)) if ok else None
        fields = {k: p["p"] for k, p in enumerate(pp) if p and p["ok"]}        # the CRC-good two-bit fields, for alfn_across
        out.append({"i": i, "abs": fr[0][1], "slope": fr[0][2], "alfn": alfn, "alfn_source": ("frame" if ok else None), "fields": fields,
                    "blk_scatter_samp": float(np.std([fr[k][1] + fr[k][2] - (fr[0][1] + fr[0][2]) - k * BLK for k in range(16)]))})
    return out


def alfn_across(frames, tiled=False):
    """Fill the ALFN of frames that lack one from the CRC-good fields of ALL the capture's frames.  The ALFN counts up by one per
    frame, so field k (bits 2k, 2k+1) of frame m is ((A + m) >> 2k) & 3, m the frame's index from the first complete frame by block
    position (m = 0 for every frame of a TILED fold stream, which repeats one frame).  A is solved field by field from the low end,
    each from any frame that decoded it, the carry from the fields already known; then every decoded field of every frame is
    checked against A, and one mismatch refuses the whole thing (nothing is labelled from an inconsistent set).  Needs one good
    block per field in any frame instead of 16 good blocks in one frame: at a per-block PIDS success p over F frames the label
    probability goes from p^16 to (1 - (1 - p)^F)^16.  Returns the number of frames labelled this way."""
    if not frames: return 0
    a0 = frames[0]["abs"]; ms = [0 if tiled else int(round((f["abs"] - a0) / TF_SAMP)) for f in frames]
    A = 0
    for k in range(16):
        src = next(((f, m) for f, m in zip(frames, ms) if k in f["fields"]), None)
        if src is None: return 0
        f, m = src; carry = (A + m) >> (2 * k)
        A |= ((f["fields"][k] - carry) & 3) << (2 * k)
    for f, m in zip(frames, ms):
        if any(((A + m) >> (2 * k)) & 3 != v for k, v in f["fields"].items()): return 0
    n = 0
    for f, m in zip(frames, ms):
        if f["alfn"] is None: f["alfn"] = A + m; f["alfn_source"] = "across"; n += 1
    return n


def pids_by_block_index(blocks, pids):
    """nrsc5 prints one HDT PIDS line per decoded block; the j-th PIDS with block counter bc belongs to the j-th BLK line with that
    bc (both are printed in decode order).  -> {block list index: pids dict}."""
    seen = {}; out = {}
    for i, (bc, a, sl) in enumerate(blocks):
        seen.setdefault(bc, []).append(i)
    nth = {}
    for p in pids:
        j = nth.get(p["bc"], 0); nth[p["bc"]] = j + 1
        if j < len(seen.get(p["bc"], [])): out[seen[p["bc"]][j]] = p
    return out


def block_scatter_us(blocks):
    """The production gate: the decoder's block timings against block index, residual sd after a linear fit, in us.
    ROBUST to nrsc5 re-originating its sample counter inside a long stream (rerun 7 read 1.6 s of 'scatter' from one
    such jump): consecutive spacings are reduced mod the frame, a jump larger than 100 us between neighbours breaks the
    series into runs, the rate comes from the longest run, and the sd is the MAD-scaled residual over ALL runs each
    about its own origin.  Returns (scatter_us, frame_clock_RATE_ppb_vs_channel) or None; the rate is a FREQUENCY error
    (negative when the frames come long), the SigClock convention, not the period error hd_time.py printed."""
    if len(blocks) < 6: return None
    pos = np.array([a + sl for _, a, sl in blocks], float)
    d = np.diff(pos); nb = np.round(d / BLK); res_sp = d - nb * BLK
    cut = np.flatnonzero(np.abs(res_sp) > 100e-6 * float(FS)) + 1          # run boundaries (counter jumps)
    runs = np.split(np.arange(len(pos)), cut); runs = [r for r in runs if len(r) >= 4]
    if not runs: return None
    long = max(runs, key=len); n = np.cumsum(np.concatenate([[0], nb[long[:-1]]]))
    co = np.polyfit(n, pos[long], 1); rate = co[0] / BLK
    res = []
    for r in runs:
        n = np.cumsum(np.concatenate([[0], nb[r[:-1]]])); y = pos[r] - n * co[0]; res.extend(y - np.median(y))
    res = np.array(res); sd = 1.4826 * np.median(np.abs(res - np.median(res))) if len(res) >= 6 else float(np.std(res))
    nl = np.cumsum(np.concatenate([[0], nb[long[:-1]]])); ss = float(np.sum((nl - nl.mean()) ** 2))
    rate_sd = float(sd / np.sqrt(ss) / BLK * 1e9) if ss > 0 else None       # the slope's sd over the longest run, in ppb
    # (scatter_us, RATE ppb, rate sd ppb): the RATE (frequency) error, a long period is a SLOW clock; the sd feeds bbgnd's
    # lock test, which otherwise falls back to the watermark's rate sd alone and reads fit noise as a clock off GPS
    return float(sd / float(FS) * 1e6), float((1.0 / rate - 1.0) * 1e9), rate_sd



# ------------------------------------------------------------------------------------------------------ memory gate
# MadHat (8 GB) stopped answering at 15:12Z on 12-18, two minutes after both arms started on the first 10 MS/s coldstart
# capture (1.3 GB in /dev/shm): bbgad_atsc3 at 4.7 GB RSS, hdradio starting (the lead).  Two rules follow.  (1) Never hold a
# whole X segment and its derived arrays: the arms stream their first stage from the mmap in chunks (below).  (2) Refuse a
# capture, logged and recorded, when MemAvailable minus this arm's expected need is under a floor, and stop mid-capture if
# the host falls under the floor while we run (the other arm, or the spool, may have taken it).  The need is a model, so its
# numbers are recorded with every verdict for calibration: MEASURED on gt 12-18 with the streaming code (probe in the survey's
# NOTES/fold-prototype-20261218/scripts): see the constants' comments.  Override: BBGAD_MEM_FLOOR_GB, BBGAD_MEM_NEED_GB.
MEM_FLOOR_GB = float(os.environ.get("BBGAD_MEM_FLOOR_GB", "1.5"))     # keep this much free for the host, the spool and the other arm


def rate_sd_candidates(blocks):
    """CANDIDATE rate uncertainties for the stock path, RECORDED ONLY (the local record), never on the wire: the wire's
    frame_rate_sd_ppb stays block_scatter_us's white-residual slope sd until a day of marks picks its replacement.
    MEASURED 2026-12-20 (Survey; NOTES/timehat-scoring-review-20261220/hd_nframes.*): that sd is ~5x too small at every
    n_frames on TimeHat (n 7-8: a robust 37-41 ppb per mark against 8 claimed; two HD stations in ONE capture give x5.2, so it
    is not the watermark's rate) and x3.6 to x15 by station pair on MadHat.  nrsc5's block timings on Caleb's kept Airspy
    captures (MadHat R2 and TimeHat's Mini) show why: per-STATION timing WANDER over seconds (not common to the stations of
    one capture), whose quadratic term is 2-5x its white-noise sd and whose half-run rates differ by ~4x theirs, while the
    residuals after the linear fit look nearly white (lag-1 autocorrelation 0.1-0.6), so a residual-based estimator (HAC) only
    reaches 2-3x.  So the raw quantities are recorded, signed, and the HD-pair test (same-capture HD a - HD b over many
    captures) decides which, at what scale, becomes the sd.  All on the LONGEST run, as the rate is.  -> dict or None."""
    if len(blocks) < 6: return None
    pos = np.array([a + sl for _, a, sl in blocks], float)
    d = np.diff(pos); nb = np.round(d / BLK); res_sp = d - nb * BLK
    cut = np.flatnonzero(np.abs(res_sp) > 100e-6 * float(FS)) + 1
    runs = [r for r in np.split(np.arange(len(pos)), cut) if len(r) >= 4]
    if not runs: return None
    L = max(runs, key=len); n = np.cumsum(np.concatenate([[0], nb[L[:-1]]])); y = pos[L]
    # run_chan: the longest run's first and last block starts, CHANNEL samples, so the watermark rate that converts this
    # frame rate can be taken over the same span (Caleb, 12-20: a partial run at the worse end of the 13 s X-fm differs from
    # the segment mean by 4 to 14 ppb median, the Mini drifting -15 ppb across it); observation maps it with chan_to_input
    run_chan = [float(y[0]), float(y[-1])]
    # n_runs (Caleb): white_ppb equals the wire's sd only for ONE run; block_scatter_us takes its MAD over ALL runs, so on an
    # nrsc5 re-origination (rerun 7) the two differ, and the pair test splits those marks out by this field
    if len(n) < 24: return {"n_run": int(len(n)), "n_runs": len(runs), "run_s": round(float((n[-1] - n[0]) * BLK / float(FS)), 2), "run_chan": run_chan}
    co = np.polyfit(n, y, 1); e = y - np.polyval(co, n)
    def ppb(slope): return (BLK / slope - 1.0) * 1e9                        # the frame-rate convention block_scatter_us uses
    def to_ppb_sd(sd_slope): return float(sd_slope * BLK / co[0] ** 2 * 1e9)
    x = n - n.mean(); w = x / np.sum(x ** 2)
    def hac(Lb):                                                             # Newey-West (Bartlett) sd of the OLS slope
        v = np.sum(w ** 2 * e ** 2)
        for k in range(1, min(Lb, len(e) - 1) + 1): v += 2 * (1 - k / (Lb + 1)) * np.sum(w[k:] * w[:-k] * e[k:] * e[:-k])
        return to_ppb_sd(np.sqrt(max(v, 0.0)))
    sdr = 1.4826 * np.median(np.abs(e - np.median(e)))
    h = len(n) // 2
    c2 = np.polyfit(x, y, 2)
    return {"n_run": int(len(n)), "n_runs": len(runs), "run_s": round(float((n[-1] - n[0]) * BLK / float(FS)), 2), "run_chan": run_chan,
            "white_ppb": round(to_ppb_sd(sdr / np.sqrt(np.sum(x ** 2))), 2), "hac16_ppb": round(hac(16), 2),
            "half_diff_ppb": round(float(ppb(np.polyfit(n[h:], y[h:], 1)[0]) - ppb(np.polyfit(n[:h], y[:h], 1)[0])), 1),   # 2nd half - 1st
            "quad_dr_ppb": round(float(-2 * c2[0] * (n[-1] - n[0]) / BLK * 1e9), 1),       # the quadratic's rate change across the run
            "acf1": round(float(np.corrcoef(e[:-1], e[1:])[0, 1]), 3)}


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

MEM_NEED_GB = float(os.environ.get("BBGAD_MEM_NEED_GB", "1.1"))  # the arm's own decode need; the solve term is BBGAD_WMS_SOLVE_GB      # this arm's streaming peak per station: MEASURED 1.01 GB on gt 12-18, a 13 s block at 10 MS/s, 4 M-sample chunks (was 6.69 GB whole)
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


# ------------------------------------------------------------------------------------------------------ channelizer
def channelize(x, fs, fc, st_hz):
    """Band centre fc at rate fs -> the station at FS.  Delay-compensated (resample_poly), so channel sample j is input sample
    j * fs / FS exactly; the chain selftest proves it at two input rates."""
    from scipy.signal import resample_poly
    off = st_hz - fc; k = np.arange(len(x), dtype=np.float64)
    y = (x * np.exp(-2j * np.pi * off * k / fs)).astype(np.complex64)
    d = max(1, int(fs // 1.0e6)); y = resample_poly(y, 1, d).astype(np.complex64) if d > 1 else y
    q = FS / Fr(int(round(fs)), d)
    return resample_poly(y, q.numerator, q.denominator).astype(np.complex64)


def channelize_stream(mm, a, b, fs, fc, st_hz, chunk=4_000_000, overlap=8192):
    """channelize() without the whole-segment arrays: input samples [a, b) of the mmap, mixed and decimated by d in chunks
    (chunk starts on multiples of d, an overlap on both sides for the FIR's edges, the chunk's own region kept), then the
    rational stage on the ~1 MS/s stream as before.  The chain selftest proves it equals channelize() on the same samples."""
    import wms
    from scipy.signal import resample_poly
    off = st_hz - fc; d = max(1, int(fs // 1.0e6)); n = b - a
    L = max(d, (chunk // d) * d); parts = []; s = 0
    while s < n:
        e = min(n, s + L); lo = max(0, s - overlap); lo -= lo % d; hi = min(n, e + overlap)
        k = np.arange(lo, hi, dtype=np.float64)                              # index within the segment, as channelize()
        y = (wms.iq(mm, a + lo, a + hi) * np.exp(-2j * np.pi * off * k / fs)).astype(np.complex64)
        y = resample_poly(y, 1, d).astype(np.complex64) if d > 1 else y
        parts.append(y[(s - lo) // d: (s - lo) // d + (e - s + d - 1) // d])    # this chunk's own output samples
        s = e
    y = np.concatenate(parts) if len(parts) > 1 else parts[0]
    q = FS / Fr(int(round(fs)), d)
    return resample_poly(y, q.numerator, q.denominator).astype(np.complex64)


def chan_to_input(j, fs):
    """Channel sample index (float) -> input-stream sample index (float), for the mark's PHC time."""
    return float(j) * float(fs) / float(FS)


# ------------------------------------------------------------------------------------------------- the comb notch
# MEASURED 2026-12-18 on MadHat's R2 (comb lines 14.7 dB over the floor between them at 9.5 Hz bins, HD stations +1 to +6 dB):
# the stock nrsc5 decode locked 1 station on the capture as recorded and 4 with +-1 kHz notched at every comb line (6.2 % of the
# band), among them the station TimeHat labels; the fold path already masks the lines (hd_fold18.MASK) and was unaffected.  So
# the watermark is removed from the copy the DECODER sees, and only there: the comb is located from the data of the same segment
# (no PHC or host time read), the notch is zero-phase and unity-gain off the lines (overlap-added Hann blocks), so the frame
# position nrsc5 reports is the same sample it would be without it; not applied when no comb is measured, and the record says so.
COMB_HZ = 32000.0; NOTCH_HZ = 1000.0; NOTCH_MIN_DB = 3.0
# TWO PASSES under a TIME BUDGET (the lead, from the first notched production run, 2026-12-18 23:38Z: MadHat's HD arm took
# 13.4 min on one capture against a 10 min cadence, three stations through the fold path at 2-4 min each, and the next raw
# EXPIRED unread, so the arm labelled every other capture).  Pass 1: the stock decode of every station, strongest first (the
# labels come from here, and one station labelled in the first two minutes); pass 2: the fold for the stations that gave no stock
# frame, strongest first, each started only while the capture's elapsed time is under the budget.  A station not folded for
# time is recorded as such.  The budget is a constant below the shortest cadence in use, not the cadence itself.
HD_TIME_BUDGET_S = float(os.environ.get("HD_TIME_BUDGET_S", "360"))
# The budget is the whole capture's wall time, from the raw's arrival: the watermark SOLVE counts (4.7 min on MadHat, the lead,
# 2026-12-19 00:30Z), and a fold is admitted only if it can FINISH inside the budget: elapsed + its expected duration <= budget.
# The first version started the clock after the solve and gated only the START of a fold, so the last fold overran by minutes
# and the 00:10Z raw expired unread (MadHat: 4.7 min solve + 6 min budget + a 4 min fold against a 10 min cadence).
FOLD_EST_S = 240.0                   # a fold's expected wall time before this process has measured one (2-4 min on a Pi 5)
_FOLD_SECONDS = []                   # this process's measured fold durations; the estimate is the max of the last five


def fold_estimate_s():
    return max(_FOLD_SECONDS[-5:]) if _FOLD_SECONDS else FOLD_EST_S


def fold_candidates(stations, stock_ok, elapsed_s, budget_s=HD_TIME_BUDGET_S, fold_s=None):
    """The stations to take to the fold pass, strongest first, while a fold started now would still END inside the budget;
    [] otherwise (the caller re-checks before EACH fold with the time then).  stations: [(st_hz, level_db)]; stock_ok: the set
    of st_hz that gave a stock frame; fold_s: a fold's expected duration (default this process's estimate)."""
    if elapsed_s + (fold_estimate_s() if fold_s is None else fold_s) > budget_s: return []
    return [(st, lvl) for st, lvl in sorted(stations, key=lambda t: -t[1]) if st not in stock_ok]     # applied when the lines stand >= 3 dB over their LOCAL floor AND the fold's best phase beats its runner-up by >= 3 dB


def locate_comb(x, fs, comb_hz=COMB_HZ, nfft=1 << 20, local_hz=4000.0, line_hz=150.0):
    """The comb's line phase in the input baseband and its contrast, from the data: the power spectrum of the first nfft samples
    (~9.5 Hz bins at 10 MS/s) folded modulo the comb spacing.  The receiver's scale error moves a line by under a bin across the
    band here, so one phase serves the whole band.  CONTRAST is each line against its LOCAL floor (the median power within
    +-local_hz of the line, the line's own +-line_hz excluded), the median over the lines: a comb measure that does not depend on
    what else is in the band (the first version compared the lines to the whole band's mid-grid median, which in an FM band is
    broadcast power and read +16.4 and +6.5 dB on two captures of one unchanged comb; 2026-12-18 23:xxZ).  Also returned: the
    band-wide mid-grid figure as `contrast_band_db` for continuity, the fraction of lines individually over 3 dB, and the
    second-best fold phase's margin, so a wrong phase cannot pass as a comb.  -> dict."""
    n = min(len(x), nfft); X = np.abs(np.fft.fft(x[:n])) ** 2; f = np.fft.fftfreq(n, 1 / fs); phase = np.mod(f, comb_hz); bw = fs / n
    FB = 320; fe = np.linspace(0, comb_hz, FB + 1); idx = np.minimum((phase / comb_hz * FB).astype(int), FB - 1)
    lg = 10 * np.log10(X + 1e-30); fine = np.bincount(idx, lg, FB) / np.maximum(np.bincount(idx, None, FB), 1)
    order = np.argsort(fine)[::-1]; k = int(order[0]); line_phase = 0.5 * (fe[k] + fe[k + 1])
    far = [j for j in order[1:] if min(abs(j - k), FB - abs(j - k)) > 3]; second_margin_db = float(fine[k] - fine[far[0]]) if far else 0.0
    d = np.mod(f - line_phase + comb_hz / 2, comb_hz) - comb_hz / 2
    on = np.abs(d) < 3 * bw; mid = np.abs(d) > comb_hz / 4
    band = 10 * np.log10(np.median(X[on]) / np.median(X[mid])) if on.any() and mid.any() else 0.0   # the first version's figure, kept for continuity
    # per line: the line's power (max within +-3 bins) over the median of its local floor
    per = []
    for fl in np.arange(line_phase - comb_hz * np.ceil(fs / 2 / comb_hz), fs / 2, comb_hz):
        if abs(fl) > 0.47 * fs: continue
        i0 = int(round(fl / bw)); w_line = int(line_hz / bw); w_loc = int(local_hz / bw)
        lo, hi = i0 - w_loc, i0 + w_loc + 1; ii = np.arange(lo, hi) % n
        seg = X[ii]; core = np.abs(np.arange(lo, hi) - i0) <= w_line
        # the core's ENERGY over what the floor predicts for that many bins (a max over the core would be an extreme-value
        # statistic: on noise alone it read +7.6 dB with every line "over 3 dB"; the energy ratio reads 0 dB there)
        floor = np.median(seg[~core]) / np.log(2.0); nc = int(core.sum())      # median -> mean for exponential (noise) power: unbiased, still robust to lines
        if floor > 0 and nc: per.append(10 * np.log10(seg[core].sum() / (nc * floor)))
    per = np.array(per) if per else np.zeros(1)
    return {"line_phase_hz": round(float(line_phase), 1), "contrast_db": round(float(np.median(per)), 2), "contrast_band_db": round(float(band), 2),
            "lines_over_3db": round(float(np.mean(per > 3.0)), 3), "n_lines": int(per.size), "second_phase_margin_db": round(second_margin_db, 2), "bin_hz": round(bw, 2)}


def notch_comb(y, fs, line_phase_hz, comb_hz=COMB_HZ, notch_hz=NOTCH_HZ, nb=1 << 17):
    """Zero the bins within +-notch_hz of every comb line (lines at line_phase_hz + k comb_hz in this stream's baseband), in
    Hann-windowed blocks at 50 % overlap added back (the periodic Hann sums to one), so off the notches the gain is one and the
    phase zero: the stream's timing is untouched.  Returns (y_notched, n_lines_in_band)."""
    f = np.fft.fftfreq(nb, 1 / fs); d = np.mod(f - line_phase_hz + comb_hz / 2, comb_hz) - comb_hz / 2
    mask = np.abs(d) <= notch_hz; n_lines = int(np.ceil(fs / comb_hz))
    h = nb // 2; w = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(nb) / nb)).astype(np.float32)
    n = len(y); z = np.zeros(n + 2 * nb, np.complex64); z[nb:nb + n] = y; out = np.zeros_like(z)
    for s0 in range(0, n + nb, h):
        blk = np.fft.fft(z[s0:s0 + nb] * w); blk[mask] = 0; out[s0:s0 + nb] += np.fft.ifft(blk).astype(np.complex64)
    return out[nb:nb + n], n_lines


def hd_stations(x, fs, fc, min_db=1.0):
    """Candidate HD stations: odd-100-kHz FM channels inside the usable band whose digital sidebands stand min_db over the
    floor between channels (a cheap screen; nrsc5 decides)."""
    n = 1 << 20; X = np.abs(np.fft.fftshift(np.fft.fft(x[:n] * np.hanning(n)))) ** 2; f = np.fft.fftshift(np.fft.fftfreq(n, 1 / fs)) + fc
    usable = 0.4 * fs - 0.2e6; out = []
    for st in np.arange(np.ceil((fc - usable) / 2e5) * 2e5 + 1e5, fc + usable, 2e5):
        sb = X[(np.abs(f - st) > HD_LO) & (np.abs(f - st) < HD_HI)]; fl = X[(np.abs(f - st) > 205e3) & (np.abs(f - st) < 245e3)]
        if sb.size and fl.size:
            d = 10 * np.log10(np.median(sb) / np.median(fl)); out.append((round(float(st)), round(float(d), 1)))
    return [(s, d) for s, d in out if d >= min_db]


# ------------------------------------------------------------------------------------------------------ the mark
# A FOLD-path mark's position carries the fold's own alignment (the tau refinement, nrsc5's sync on a tiled stream), which the
# block scatter of the tiled stream does not see.  MEASURED 2026-12-18 on MadHat's 21:15Z capture, one HD station, the same notched
# channel decoded both ways: fold4 mark minus stock mark = -1.65 us (-1.23 channel samples of 1.34 us), one capture, one station.
# Without this floor three fold-only marks (sd 40-139 ns) 2.2 us apart read as a confirmed edge step on the labelled HD station (the lead,
# 23:08Z); the station had not been shown to move.  The floor is one measured difference, not a distribution: a floor, not a sd.
FOLD_SD_FLOOR_NS = 1650.0


def mark_sd_ns(dec):
    """the mark's random sd: block scatter / sqrt(16 blocks); on a fold path with the alignment floor added in quadrature."""
    sd = (dec.get("blk_scatter_us") or 2.0) * 1e3 / 4.0
    return math.hypot(sd, FOLD_SD_FLOOR_NS) if str(dec.get("path", "")).startswith("fold") else sd


def label_gps_ns(alfn):
    """ALFN -> the exact label in ns on the PHC's own scale: TAI seconds since 1970 (PHC - REALTIME = +37 s on a LOCKED producer),
    i.e. the GPS epoch in that numbering plus ALFN * 65536/44100 s.  The wire key keeps its name (label_gps_ns).
    Until 2026-12-19 the label was GPS seconds since 1980 alone, so an HD B carried the epoch constant, 3.16e17 ns: fine for
    the desk's arithmetic (B absorbs any constant) but NOT for the wire, whose theta is a double that resolves 64 ns there, and
    rtcm1313 rightly refused the first whole HD publication (the lead, 00:09Z).  On the TAI scale an HD B is the station's
    emission lateness in seconds, like RF12's 15.6 s, and the same scale as the ATSC 3.0 label (A/331 TAI seconds since 1970)."""
    return GPS_EPOCH_TAI_NS + Fr(alfn) * TF * 10 ** 9


def stock_decode(y, workdir, tag, level_db=None):
    """The stock nrsc5 decode.  -> (dec or None, base): dec when a frame decoded (path 'stock'); base carries what the run saw
    (SIS, lock, PIDS counts) for the fold pass and the 'none' record."""
    sync, blocks, pids, sis = nrsc5_run(y, workdir, tag)
    fr = frames_from(blocks, pids_by_block_index(blocks, pids)); n_across = alfn_across(fr)
    lock = [p["b65"] for p in pids if p["ok"]]
    base = {"sis": sis, "lock_frac": (float(np.mean(lock)) if lock else None), "n_pids_ok": len(lock), "n_pids": len(pids), "hd_level_db": level_db,
            "alfn_across": n_across}
    if fr:
        sc = block_scatter_us(blocks)
        return base | {"path": "stock", "N": 1, "frame": fr[0], "n_frames": len(fr), "blocks": len(blocks),
                       "blk_scatter_us": sc and sc[0], "frame_rate_ppb_chan": sc and sc[1], "frame_rate_sd_ppb_chan": sc and sc[2],
                       "rate_sd_cand": rate_sd_candidates(blocks),
                       "gate": {"accepted": True, "why": "stock"}}, base
    return None, base


def decode_station(y, workdir, tag, allow_fold=True, level_db=None):
    """Stock first; then the fold at N in FOLD_NS behind the block-scatter gate.  Returns a dict with the chosen frame,
    the path taken and the gate record, or None."""
    dec, base = stock_decode(y, workdir, tag, level_db)
    if dec: return dec
    if not allow_fold: return None
    return fold_decode(y, workdir, tag, base)


def fold_decode(y, workdir, tag, base):
    """The fold pass alone (two to four minutes a station on a Pi 5): N in FOLD_NS behind the block-scatter gate."""
    import hd_fold18 as H
    H.MASK = True
    tau0 = 0.0; W = 20e-6 * H.TF                                   # +-20 ppm residual on top of the watermark's rate correction
    for N in FOLD_NS:
        if (N - 1) * (H.TF + W) + H.LF + 1 > len(y): break
        delta, tau, _, _, ud, ut = H.acquire(y, N, tau0, W)
        Yb, nu, tau, sc_fold, f, un = H.fold_tracked(y, N, tau, delta)
        trk = dict(H.LAST_TRACK); msk = dict(H.LAST_MASK)
        sync, fblocks, fpids, _ = nrsc5_run(H.tile(Yb, f, nu, tau, 4), workdir, f"{tag}_f{N}")
        ffr = frames_from(fblocks, pids_by_block_index(fblocks, fpids)); alfn_across(ffr, tiled=True)
        sc = block_scatter_us(fblocks)
        steps = np.diff(trk.get("shift_hz") or [0.0, 0.0])
        # the station's frame-clock rate in the FOLD path is the fold's period tau (the tiled stream's block slope is the tile spacing, not the station)
        rate_chan = (H.TF / (H.TF + float(tau)) - 1.0) * 1e9                # frequency error from the fold's period
        rate_sd_chan = (0.4 / N) / float(H.TF) * 1e9                         # a BOUND: the fold's tau refinement step, not a fit sd
        gate = {"accepted": bool(ffr) and sc is not None and sc[0] < GATE_SCATTER_US,
                "blk_scatter_us": sc and sc[0], "frame_rate_ppb_chan": rate_chan, "frame_rate_sd_ppb_chan": rate_sd_chan, "hd_level_db": base.get("hd_level_db"),
                # the limits are CONSTANTS calibrated on one capture (the lead, 12-18): the level is recorded so the scatter limit can be
                # restated as a multiple of the station's expected single-block scatter at its level once rows allow; 1.5 us stays the ceiling
                "limit_us": GATE_SCATTER_US, "unique_rate": ut, "unique_fold": un, "fold_score": round(float(sc_fold), 3),
                "tracker_step_rms_hz": round(float(np.sqrt(np.mean(steps ** 2))), 3), "coh": trk.get("coh"),
                "mask": {k: msk.get(k) for k in ("masked_frac", "n_runs", "ref_bins_lost")}}
        if gate["accepted"]:
            # the fold's frame 0 is the first frame's position; nrsc5's abs is within the TILED stream (tile m <-> frame m)
            return base | {"path": f"fold{N}", "N": N, "frame": ffr[0], "n_frames": len(ffr), "blocks": len(fblocks),
                           "blk_scatter_us": sc[0], "frame_rate_ppb_chan": rate_chan, "frame_rate_sd_ppb_chan": rate_sd_chan, "gate": gate,
                           "fold": {"nu": nu, "tau": float(tau), "delta_hz": delta}}
        last = gate
    return base | {"path": "none", "gate": last if 'last' in dir() else None}


def band_delay_of(xr):
    """The excursion's band-delay record, CHECKED: comb_at_X means zero and no cal; cal means a cal_id and a value; never both
    (the lead's contract, 12-18).  Raises on a record that mixes them."""
    bd = (xr or {}).get("band_delay") or {"source": "assumed0", "ns": 0.0, "sd_ns": 50.0, "cal_id": None}
    src = bd.get("source")
    if src == "comb_at_X" and (bd.get("cal_id") or float(bd.get("ns") or 0.0) != 0.0):
        raise ValueError(f"band delay comb_at_X with a cal/value {bd}: comb at X and a carried calibration are exclusive")
    if src == "cal" and not bd.get("cal_id"):
        raise ValueError(f"band delay from cal without a cal_id {bd}")
    return bd


def frame_rate_true_ppb(rate_chan_ppb, r):
    """The station's frame-clock RATE against the watermark, from the rate read off a channel cut at the NOMINAL sample rate.
    wms: fs_true = rate_hz / r, so every channel interval is r times too short in time; a frequency read off it is r times
    too high: true = (1 + rc) / r - 1  (first order: rc - (r - 1), the lead's form, 12-18)."""
    return ((1.0 + rate_chan_ppb * 1e-9) / r - 1.0) * 1e9


FALLBACK_RATE_SD_PPB = 60.0     # added in quadrature to a FALLBACK mark's wm_rate_sd_ppb: the nearest anchor's comb_rate missed the rate
                                # at the mark by -50 to -60 ppb at TimeHat's Q0 (MEASURED 12-20), so its sd must carry that (Survey)


def wm_rate_for(rec, seg, q, span=None):
    """The receiver-vs-PHC rate r to convert a frame rate measured across segment seg: wms's rate_at over span (recorded samples
    [n_a, n_b), the frame rate's own run when the arm knows it) or else the analysed span [seg start, seg end); falling back to
    the nearest anchor q's comb_rate where wms has no rate_at, no bridge ('count'), or rate_at raised: every fallback names its
    why and adds FALLBACK_RATE_SD_PPB (info["sd_add_ppb"]) to the rate sd the caller publishes.  -> (r, info for the record).
    SPAN (MEASURED 12-20, 82 TimeHat PASS records): the Mini's rate drifts a median -14.9 ppb across the 13 s X-fm, so a partial
    run differs from the segment mean by 13.8 ppb (1.9 s run), 6.4 (7.4 s), 3.8 (9.7 s), median at the worse end.
    WHY (Caleb, 2026-12-20, MEASURED on 90 TimeHat captures): the nearest anchor's comb_rate is read from that anchor's first
    0.35 s, and the Mini's rate drifts through a capture: HD (converted at Q0) read -51 ppb against truth's PHC rate, RF12 (at
    Q2/Q4) +10/-5; over the segment the fine-time model reads +0.7 and -1.3/+1.2 ppb."""
    import wms
    rq = float(q["rate"]["r"]); na, nb = (int(span[0]), int(span[1])) if span else (int(seg["start"]), int(seg["end"]))
    fb = lambda why: (rq, {"source": "comb_rate", "why": why, "sd_add_ppb": FALLBACK_RATE_SD_PPB, "r_q": rq, "q": q.get("i")})
    if not hasattr(wms, "rate_at"): return fb("wms has no rate_at")
    try: ra = wms.rate_at(rec, na, nb)
    except Exception as e:                                                            # noqa: BLE001
        return fb(f"rate_at: {type(e).__name__}: {e}")
    if ra.get("source") == "count": return fb("rate_at: no bridge (count)")
    return float(ra["r"]), {"source": ra["source"], "span_s": ra.get("span_s"), "span": "run" if span else "segment", "r_q": rq, "q": q.get("i")}


def _wm_rate_selftest():
    """wm_rate_for's three paths FIRE (Survey's review of 7a36cc5): a PASS-shaped record gives the model's rate (source anchor, the
    quadratic's slope), an X with no bridge falls back with why 'no bridge (count)', and a raising rate_at falls back with ITS why;
    both fallbacks carry the added sd.  A broad except would otherwise route every mark through the biased fallback silently."""
    import wms
    eps = -3.5e-6; fs = 6e6
    rec = {"rate_hz": fs, "segments": [{"i": 0, "role": "Q", "start": 0, "end": 6_000_000}, {"i": 1, "role": "X-fm", "start": 6_000_000, "end": 12_000_000}],
           "q": [{"i": 0, "anchor": {"t_mid": 0.5, "p": [0.0, -eps, 1e-6], "t0": 0.0, "t1": 1.0}, "rate": {"r": 1.0 + eps + 50e-9, "sd_ppm": 0.0025},
                  "pps": {"edge_sample": 3e6}, "second": {"phc_s": 1, "edge_at": 0.0}, "n_edge": 3e6}], "x": []}
    r, info = wm_rate_for(rec, rec["segments"][0], rec["q"][0])
    assert info["source"] == "anchor" and "sd_add_ppb" not in info and abs((r - (1.0 + eps)) * 1e9) < 0.01, (r, info)   # NOT comb_rate's +50 ppb
    r, info = wm_rate_for(rec, rec["segments"][1], rec["q"][0])
    assert info["source"] == "comb_rate" and info["why"] == "rate_at: no bridge (count)" and info["sd_add_ppb"] == FALLBACK_RATE_SD_PPB, info
    keep = wms.rate_at
    def boom(*a, **k): raise RuntimeError("selftest")
    wms.rate_at = boom
    try: r, info = wm_rate_for(rec, rec["segments"][0], rec["q"][0])
    finally: wms.rate_at = keep
    assert info["source"] == "comb_rate" and info["why"] == "rate_at: RuntimeError: selftest" and r == rec["q"][0]["rate"]["r"], info
    r, info = wm_rate_for(rec, rec["segments"][0], rec["q"][0], span=(1_000_000, 4_000_000))
    assert info["span"] == "run" and info["source"] == "anchor", info


def verdict_code(rec):
    """rtcm1313's verdict vocabulary from wms's record: PASS, or FAIL:<class> from the first reason (drop/carry/comb/pps/other)."""
    if rec.get("verdict") == "PASS": return "PASS"
    why = " ".join(rec.get("why") or []).lower()
    for key, cls in (("transport", "drop"), ("comb not proved", "comb"), ("no rate", "comb"), ("pps slot", "pps"), ("test 3", "pps"),
                     ("closure", "carry"), ("test 4", "carry"), ("coherence", "carry")):
        if key in why: return f"FAIL:{cls}"
    return "FAIL:other"


def observation(cap, seg, rec, st_hz, dec, producer, side, notch=None):
    """One observation dict (the form rtcm1313.mark_encode takes), plus its local record.  rec is wms.solve's record."""
    import wms
    fs = float(side["rate_hz"])
    fr = dec["frame"]; j = fr["abs"] + fr["slope"]                     # mark in CHANNEL samples (frame-0 symbol-0 start)
    n_in = seg["start"] + chan_to_input(j, fs)
    whole, frac = wms.t_of(rec, n_in)                                   # PHC time: (whole s, fraction s); the second stays an int
    xr = next((x for x in rec.get("x", []) if x.get("i") == seg.get("i")), None)
    bd = band_delay_of(xr)
    # D(X) - D(Q) < 0 means this band reaches the converter EARLIER than the comb's band: the antenna-referred mark is later by -D.
    # PHC time: on a LOCKED producer the PHC is on the GPS scale and the wire's t_gps_ns/mark_gps_ns are literally that; on a
    # REMOTE producer it is NOT GPS until bbgld's estimate maps it, so the value is named PHC here and the record says so
    mark_phc_ns = int(whole) * 10 ** 9 + int(round(float(frac) * 1e9)) - int(round(float(bd.get("ns") or 0.0)))
    q = min([q for q in rec["q"] if "second" in q], key=lambda q: abs(q["pps"]["edge_sample"] - n_in))
    # the rate across the frame rate's OWN run when the decoder says where it is (Survey's run_chan, the longest run's first and last
    # block start in CHANNEL samples, mapped as n_in is; bugfix/hdradio-rate-sd), else across seg; a fallback adds its sd
    rc_ = (dec.get("rate_sd_cand") or {}).get("run_chan"); span = None
    if rc_:
        na = int(seg["start"]) + int(round(float(chan_to_input(rc_[0], fs))))
        nb = min(int(seg["end"]), int(seg["start"]) + int(round(float(chan_to_input(rc_[1], fs)))) + 1)
        span = (na, nb) if nb - na > 1 else None
    r, r_info = wm_rate_for(rec, seg, q, span=span)
    wm_sd_ppb = float(np.hypot(float(q["rate"]["sd_ppm"]) * 1e3, r_info.get("sd_add_ppb", 0.0)))
    rc = dec.get("frame_rate_ppb_chan")
    frame_rate_ppb = None if rc is None else frame_rate_true_ppb(rc, r)             # the channel is cut at the NOMINAL rate
    alfn = fr["alfn"]
    sd_ns = mark_sd_ns(dec)                                            # 16 blocks -> /sqrt(16); plus the fold's alignment floor on a fold path
    sysd = {"band_delay": float(bd.get("sd_ns", 50.0)), "chain": float(side.get("chain_sd_ns", 100.0)),
            "pre_injection": float(side.get("pre_injection_sd_ns", 20.0))}
    sys_prov = {"band_delay": bd.get("source"), "chain": ("sidecar" if "chain_sd_ns" in side else "placeholder-100ns"),
                "pre_injection": ("sidecar" if "pre_injection_sd_ns" in side else "placeholder-20ns")}   # named so nobody reads them as measured
    sig = f"hd:fac{dec['sis']['fac']}" if dec["sis"]["fac"] else f"HD-{int(round(st_hz / 1e3))}"
    dev = str(rec.get("device") or side.get("device") or "")
    o = {"producer": producer, "sigclock": sig, "observable": 3, "freq_hz": int(st_hz),
         "t_gps_ns": mark_phc_ns, "mark_gps_ns": mark_phc_ns, "label_gps_ns": (label_gps_ns(alfn) if alfn is not None else None),
         "sd_ns": round(sd_ns, 1), "wms_verdict": verdict_code(rec), "wms_id": rec.get("wms_id"), "capture_id": side.get("capture_id"),
         "chain": CHAIN_ID, "receiver_serial": dev.split("-", 1)[-1][:12],          # 12-byte field: the serial, not the driver prefix
         "band_delay_source": str(bd.get("source"))[:12], "band_delay_cal_id": str(bd.get("cal_id") or "")[:12],
         "retune_cal_id": str(((xr or {}).get("retune_correction") or {}).get("cal_id") or "")[:12],
         "core_version": CORE_VERSION, "site_const_version": site_const_version(side),
         "systematic_sd_ns": sysd, "lock_frac": dec["lock_frac"], "frame_rate_ppb": frame_rate_ppb,
         "frame_rate_sd_ppb": (None if dec.get("frame_rate_sd_ppb_chan") is None else round(float(dec["frame_rate_sd_ppb_chan"]), 2)),
         "wm_rate_sd_ppb": wm_sd_ppb}
    local = {"capture_id": side.get("capture_id"), "device": dev, "sigclock": sig, "path": dec["path"], "N": dec.get("N"), "gate": dec.get("gate"),
             "mark_phc_ns": mark_phc_ns, "time_scale": "phc (GPS scale only on a LOCKED producer)",
             "hd_level_db": dec.get("hd_level_db"), "blk_scatter_us": dec.get("blk_scatter_us"), "frame_rate_ppb_chan": rc,
             "frame_rate_ppb": frame_rate_ppb, "wm_r": r, "wm_r_info": r_info, "band_delay": bd, "systematic_provenance": sys_prov, "mark_input_sample": n_in, "q_used": q.get("i"),
             "fine_time_source": (wms.fine_time_source(rec, n_in) if hasattr(wms, "fine_time_source") else "count"),   # which path timed it (wms 12-18)
             "n_frames": dec.get("n_frames"), "blocks": dec.get("blocks"), "sis": dec["sis"], "alfn": alfn, "alfn_source": fr.get("alfn_source"),
             "n_pids_ok": dec.get("n_pids_ok"), "n_pids": dec.get("n_pids"), "core_version": CORE_VERSION,
             "rate_sd_cand": dec.get("rate_sd_cand"),     # candidate rate sds, record only (rate_sd_candidates); None on a fold path
             "comb_notch": notch,                                          # what the decoder saw: the comb measured, the notch applied or not
             "sd_floor_ns": (FOLD_SD_FLOOR_NS if dec["path"].startswith("fold") else None),   # the fold alignment floor, when it is in sd_ns
             "label_scale": "TAI seconds since 1970 (the PHC's own numbering): GPS epoch 315,964,819 s + ALFN * 65536/44100 s; since 2026-12-19-tai1 (was GPS seconds since 1980, so B carried 3.16e17 ns)",
             "versions": {"arm": VERSION, "wms": _wms.VERSION, "nrsc5_patch": NRSC5_PATCH_SHA}}
    return o, local


# ------------------------------------------------------------------------------------------------------ the arm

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


def process_capture(cap, producer, marks_log, send, workdir, allow_fold=True):
    import wms
    t_cap0 = time.monotonic()                        # the budget clock: from the raw's arrival, the solve included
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
    solve_s = round(time.monotonic() - t_cap0, 1)
    print(f"  watermark record {how} in {solve_s:.0f} s; time budget {HD_TIME_BUDGET_S:.0f} s, a fold expected to take {fold_estimate_s():.0f} s", flush=True)
    if rec.get("verdict") != "PASS":
        print(f"REFUSE {side.get('capture_id')}: wms {rec.get('verdict')} {rec.get('why')} (record {how})", flush=True); return []
    for seg in side["segments"]:
        if refused_mem: break
        if (seg.get("role") or "").upper().startswith("Q") or not (88e6 <= float(seg["fc_hz"]) <= 108e6): continue
        a, b = seg["start"] + int(wms.SETTLE_S * fs), seg["end"]
        seg = dict(seg, start=a)
        x0 = wms.iq(mm, a, min(b, a + (1 << 20)))
        loc = locate_comb(x0, fs); apply_notch = loc["contrast_db"] >= NOTCH_MIN_DB and loc["second_phase_margin_db"] >= NOTCH_MIN_DB
        notch = dict(loc, applied=apply_notch, notch_hz=NOTCH_HZ, band_fraction=round(2 * NOTCH_HZ / COMB_HZ, 3), min_db=NOTCH_MIN_DB)
        print(f"  comb in the band: lines {loc['contrast_db']:+.1f} dB over their local floor ({loc['lines_over_3db']:.0%} of {loc['n_lines']} over 3 dB; band-wide {loc['contrast_band_db']:+.1f} dB; "
              f"phase {loc['line_phase_hz']} Hz by {loc['second_phase_margin_db']:+.1f} dB) at {loc['bin_hz']} Hz bins -> notch {'applied' if apply_notch else 'NOT applied'}", flush=True)
        stations = sorted(hd_stations(x0, fs, float(seg["fc_hz"])), key=lambda t: -t[1]); t_seg0 = t_cap0
        stock_ok, bases = set(), {}
        def channel(st):
            y = channelize_stream(mm, a, b, fs, float(seg["fc_hz"]), st)
            if apply_notch:
                y, nl = notch_comb(y, float(FS), (loc["line_phase_hz"] - (st - float(seg["fc_hz"]))) % COMB_HZ); notch["n_lines_in_channel"] = nl
            return y
        # pass 1: stock, strongest first; pass 2: the fold for the rest while the budget lasts
        plan = [(st, lvl, "stock") for st, lvl in stations]
        folds = None
        while plan or folds is None:
            if not plan:
                folds = fold_candidates(stations, stock_ok, time.monotonic() - t_seg0)
                skipped = [(st, lvl) for st, lvl in sorted(stations, key=lambda t: -t[1]) if st not in stock_ok and (st, lvl) not in folds]
                for st, lvl in skipped:
                    print(f"  {st / 1e6:.1f} MHz lvl {lvl:+.1f} dB: no stock frame; fold NOT run (at {time.monotonic() - t_seg0:.0f} s a {fold_estimate_s():.0f} s fold would end past the {HD_TIME_BUDGET_S:.0f} s budget)", flush=True)
                plan = [(st, lvl, "fold") for st, lvl in folds]
                if not plan: break
            st, lvl, which = plan.pop(0)
            if which == "fold" and time.monotonic() - t_seg0 + fold_estimate_s() > HD_TIME_BUDGET_S:
                for st2, lvl2, _ in [(st, lvl, which)] + plan:
                    print(f"  {st2 / 1e6:.1f} MHz lvl {lvl2:+.1f} dB: no stock frame; fold NOT run (at {time.monotonic() - t_seg0:.0f} s a {fold_estimate_s():.0f} s fold would end past the {HD_TIME_BUDGET_S:.0f} s budget)", flush=True)
                break
            if which == "fold" and not allow_fold: break
            ok, g = mem_gate(MEM_NEED_GB, f"before {st / 1e6:.1f} MHz ({which})"); mem_log.append(g)
            if not ok:
                print(f"REFUSE {side.get('capture_id')}: memory floor ({g})", flush=True); refused_mem = True; break
            y = channel(st)
            if which == "stock":
                dec, base = stock_decode(y, workdir, f"hd{st // 1000}", level_db=lvl); bases[st] = base
                if dec: stock_ok.add(st)
                else:
                    print(f"  {st / 1e6:.1f} MHz lvl {lvl:+.1f} dB: no stock frame ({base['n_pids_ok']}/{base['n_pids']} PIDS)" + ("" if allow_fold else " (fold off)"), flush=True); continue
            else:
                t_f0 = time.monotonic(); dec = fold_decode(y, workdir, f"hd{st // 1000}", bases[st]); _FOLD_SECONDS.append(time.monotonic() - t_f0)
                if not dec or dec.get("path") == "none":
                    print(f"  {st / 1e6:.1f} MHz lvl {lvl:+.1f} dB: no frame ({(dec or {}).get('gate')})", flush=True); continue
            o, local = observation(cap, seg, rec, st, dec, producer, side, notch=notch)
            local["elapsed_s"] = round(time.monotonic() - t_seg0, 1)                   # when in the capture's budget this station landed (from the raw's arrival)
            local["solve_s"] = solve_s; local["budget_s"] = HD_TIME_BUDGET_S; local["fold_est_s"] = round(fold_estimate_s(), 1)
            o["slewed"] = local["slewed"] = slewed
            local["wms_record"] = how                                        # sidecar | read | solved: which arm paid for the solve
            local["mem"] = list(mem_log)        # the gate's numbers at every check so far: a PASS carries the operating point it was taken at
            send({"obs": {"arm": "hdradio", "sigclock": o["sigclock"], "mark_phc_ns": o["mark_gps_ns"],
                          "label_gps_ns": (str(o["label_gps_ns"]) if o["label_gps_ns"] is not None else None),
                          "sd_ns": o["sd_ns"], "lock_frac": o["lock_frac"], "path": dec["path"], "capture_id": o["capture_id"]}})
            if marks_log:
                # EVERY observation is written: the MARK line (label-free marks included, FLAG_LABEL_FREE travels on the wire and
                # bbgnd keeps them as PHASE-ONLY tracks: a mark without its ALFN is a phase mod one frame, 1.486 s, and cannot anchor
                # the second; only a labelled mark does HD's job in the chain) and the local record.  Until 12-18 both were written
                # only for labelled marks, so a day of label-free marks left no n_pids_ok, blocks or level anywhere (computed, dropped)
                import rtcm1313
                rtcm1313.mark_encode(o)                                  # refuses before anything is written
                with open(marks_log, "a") as fh: fh.write(rtcm1313.mark_to_json(o) + "\n")
                with open(marks_log + ".records.jsonl", "a") as fh: fh.write(json.dumps(local, default=str) + "\n")
            print(f"  {st / 1e6:.1f} MHz lvl {lvl:+.1f} dB: {dec['path']} frames {dec['n_frames']} lock {o['lock_frac']} sd {o['sd_ns']} ns "
                  f"label {'yes' if o['label_gps_ns'] is not None else 'no'} -> {o['sigclock']}", flush=True)
            out.append(o)
    if refused_mem: _record_refusal(marks_log, side, "memory", mem_log)
    return out


def run(sock_path, producer, marks_log, item_prefix="hd"):
    workdir = tempfile.mkdtemp(prefix="hdradio_", dir="/dev/shm")
    import collections; seen = collections.deque(maxlen=64)      # iq paths already processed (a sequence is ~5 events)
    while True:
        try:
            c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); c.connect(sock_path); f = c.makefile("r")
            send = lambda m: c.sendall((json.dumps(m) + "\n").encode())
            send({"hello": {"observer": "hdradio", "version": VERSION, "core_version": CORE_VERSION, "arms": ["hdradio"]}})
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
                try:
                    process_capture(cap, producer, marks_log, send, workdir)
                except FileNotFoundError:
                    print(f"EXPIRED {cap.get('iq')}", flush=True)
                except Exception as e:
                    print(f"fault on {cap.get('iq')}: {type(e).__name__}: {e}", flush=True)
            # a clean EOF (bbgld closed the socket: a restart, or it refused our hello) must back off like a fault does,
            # or this loop reconnects at once and spins: 29,755 reconnects in six minutes on TimeHat, 12-18 (the lead)
            print(f"bbgld closed the connection; retry in 5 s", flush=True); time.sleep(5)
        except Exception as e:
            print(f"bbgld connection fault: {type(e).__name__}: {e}; retry in 5 s", flush=True); time.sleep(5)


# ------------------------------------------------------------------------------------------------------ selftest
def _chain_selftest():
    """The chain's delay: a train of smooth 40 us raised-cosine pulses at a known input time, channelized from 10 MS/s and
    from 6 MS/s, must map back (chan_to_input) to the same input time, within 0.1 us absolute and 10 ns between the two
    rates.  (A bare impulse biases the centroid by +0.17 us at BOTH rates: the estimator, not the chain; measured 12-18.)"""
    errs = []
    for fs in (10e6, 6e6):
        n = int(2.0 * fs); x = np.zeros(n, np.complex64); t_true = 0.7312345; w = int(40e-6 * fs)
        for k in range(20):
            c = (t_true + k * 0.05) * fs; i = np.arange(int(c) - w, int(c) + w + 1)
            x[i] = (0.5 * (1 + np.cos(np.pi * (i - c) / w))).astype(np.complex64)
        y = channelize(x, fs, 100.0e6, 100.0e6); env = np.abs(y); W = 40
        # the STREAMED channelizer (chunks from a memmap, the production path) must equal channelize() sample for sample
        import wms as _w
        v = np.empty(2 * n, np.int16); v[0::2] = np.round(x.real * 20000); v[1::2] = np.round(x.imag * 20000)
        _p = tempfile.mktemp(suffix=".cs16", dir="/dev/shm"); v.tofile(_p); _mm = np.memmap(_p, dtype=np.int16, mode="r")
        y0 = channelize(_w.iq(_mm, 0, n), fs, 105.5e6, 103.5e6); y1 = channelize_stream(_mm, 0, n, fs, 105.5e6, 103.5e6, chunk=3_000_000)
        assert len(y0) == len(y1) and np.max(np.abs(y0 - y1)) == 0.0, (len(y0), len(y1), float(np.max(np.abs(y0 - y1))))
        del _mm; os.remove(_p)
        j = int(np.argmax(env[: int(0.76 * float(FS))])); seg = env[j - W:j + W + 1]
        jf = j - W + float(np.sum(np.arange(2 * W + 1) * seg) / np.sum(seg))
        errs.append((fs, (chan_to_input(jf, fs) / fs - t_true) * 1e6))
    assert max(abs(e) for _, e in errs) < 0.1, errs
    assert abs(errs[0][1] - errs[1][1]) < 0.01, errs
    return errs


def _rate_cand_selftest():
    """rate_sd_candidates on synthetic nrsc5 block timings (137 blocks, 12.7 s): with WHITE timing noise the HAC sd agrees
    with the white one and the half-run difference and quadratic stay near their noise; with a known rate RAMP across the
    run (what nrsc5's per-station wander does) the quadratic recovers the ramp and the half-run difference is half of it,
    while the white sd grows only by the ramp's leftover curvature (x1.4 here, against a ramp 90x it) -- the case the wire's
    sd misses.  A short run carries its size and nothing else."""
    rng = np.random.default_rng(5); N = 137; nb = np.arange(N, dtype=float)
    def blocks_of(pos): return [(int(k % 16), int(np.floor(p)), float(p - np.floor(p))) for k, p in enumerate(pos)]
    sd_s = 0.3e-6 * float(FS)                                                 # 0.3 us of block-timing noise, in channel samples
    base = 1000.0 + nb * BLK * (1 + 50e-9)
    wh = [rate_sd_candidates(blocks_of(base + rng.normal(0, sd_s, N))) for _ in range(200)]
    rel = np.median([c["hac16_ppb"] / c["white_ppb"] for c in wh]); hd = np.std([c["half_diff_ppb"] for c in wh]); qd = np.std([c["quad_dr_ppb"] for c in wh])
    wsd = np.median([c["white_ppb"] for c in wh])
    assert 0.7 < rel < 1.3, rel                                                # white noise: HAC ~ white
    assert 2.5 < hd / wsd < 5.5 and 5.0 < qd / wsd < 10.5, (hd / wsd, qd / wsd)   # their white-noise spreads (theory 4.0 and 7.7)
    T = (N - 1) * BLK / float(FS); dr = 600e-9                               # a 600 ppb rate change across the run
    t = nb * BLK / float(FS); ramp = (dr / (2 * T)) * t ** 2 * float(FS)      # phase (samples) of a linearly changing rate
    rp = [rate_sd_candidates(blocks_of(base + ramp + rng.normal(0, sd_s, N))) for _ in range(50)]
    q = np.median([c["quad_dr_ppb"] for c in rp]); hh = np.median([c["half_diff_ppb"] for c in rp]); w2 = np.median([c["white_ppb"] for c in rp])
    # a SLOWER block period reads as a NEGATIVE frame rate (block_scatter_us's convention), so a rising period is a falling rate
    assert abs(q + 600) < 60 and abs(hh + 300) < 50 and 1.0 < w2 / wsd < 1.7, (q, hh, w2, wsd)
    short = rate_sd_candidates(blocks_of(base[:20] + rng.normal(0, sd_s, 20)))
    assert {k: v for k, v in short.items() if k != "run_chan"} == {"n_run": 20, "n_runs": 1, "run_s": round(float(19 * BLK / float(FS)), 2)}, short
    assert abs(short["run_chan"][1] - short["run_chan"][0] - 19 * BLK * (1 + 50e-9)) < 6 * sd_s, short["run_chan"]
    # two runs (a re-origination mid-stream): n_runs says so, and white_ppb stays the LONGEST run's (block_scatter_us pools)
    two = rate_sd_candidates(blocks_of(np.concatenate([base[:90], base[90:] + 5000.0]) + rng.normal(0, sd_s, N)))
    assert two["n_runs"] == 2 and two["n_run"] == 90 and two["run_chan"][1] < base[89] + 6 * sd_s, two   # the span is the LONGEST run's
    print(f"rate-sd candidates OK -- white timing noise: HAC/white {rel:.2f}, half-run and quadratic spreads {hd / wsd:.1f}x and {qd / wsd:.1f}x "
          f"the white sd (theory 4.0 and 7.7); a 600 ppb rate ramp: quadratic {q:+.0f} ppb, half-run {hh:+.0f} ppb, white sd only "
          f"{w2:.1f} against {wsd:.1f} ppb; a 20-block run carries only its size", flush=True)


def _selftest(raw, fs, fc, seconds=8.0):
    import rtcm1313, wms
    _rate_cand_selftest()
    # the memory gate's NEED must not grow with the segment: a 130 M-sample X segment (13 s at 10 MS/s, MadHat's) on a host with
    # 6 GB free PASSES the gate, and on one with 1.2 GB free is refused.  A 32 B/sample model refused MadHat six of six (12-18)
    _side = {"segments": [{"start": 0, "end": 130_000_000, "role": "X"}]}; _need = capture_need_gb(_side)
    assert _need < 2.0, _need
    assert mem_gate(_need, "test", avail_gb=6.0)[0] and not mem_gate(_need, "test", avail_gb=1.2)[0], _need
    print(f"memory gate OK: need {_need:.2f} GB for a 130 M-sample segment; passes at 6.0 GB free, refuses at 1.2 GB free", flush=True)
    # the ALFN assembled ACROSS frames: synthetic PIDS for frames A, A+1, ..., every block CRC-good with probability p, blocks
    # spaced as nrsc5 prints them.  Where no single frame is clean the per-frame ALFN is None and alfn_across recovers A for
    # every frame; a tiled stream (one frame repeated) is solved with m = 0; one corrupted field refuses the whole set
    import random as _r; _rng = _r.Random(11); A_true = 996977841
    def synth(F, p, tiled=False, corrupt=False):
        blocks, pids = [], []
        for m in range(F):
            Am = A_true if tiled else A_true + m
            for k in range(16):
                blocks.append((k, m * TF_SAMP + k * BLK, 0.1)); ok = 1 if _rng.random() < p else 0
                v = ((Am >> (2 * k)) & 3); v = (v + 1) & 3 if (corrupt and m == F - 1 and k == 7 and ok) else v
                pids.append({"ok": ok, "b65": 1, "p": v, "bc": k})
        return blocks, pids
    hits = 0
    for trial in range(40):
        b_, p_ = synth(5, 0.8); fr_ = frames_from(b_, pids_by_block_index(b_, p_)); assert len(fr_) == 5, len(fr_)
        clean = sum(1 for f in fr_ if f["alfn"] is not None); n_ = alfn_across(fr_)
        assert all(f["alfn"] == A_true + i for i, f in enumerate(fr_)) or any(f["alfn"] is None for f in fr_), [f["alfn"] for f in fr_]
        hits += all(f["alfn"] is not None for f in fr_)
    assert hits >= 30, hits                                                     # (1 - 0.2^5)^16 = 99.5 % expected; clean frames 3 % each
    b_, p_ = synth(4, 0.7, tiled=True); fr_ = frames_from(b_, pids_by_block_index(b_, p_)); alfn_across(fr_, tiled=True)
    assert all(f["alfn"] in (A_true, None) for f in fr_) and fr_[0]["alfn"] == A_true, [f["alfn"] for f in fr_]
    b_, p_ = synth(5, 1.0, corrupt=True); fr_ = frames_from(b_, pids_by_block_index(b_, p_))
    assert fr_[-1]["alfn"] is not None and fr_[-1]["alfn"] != A_true + 4, "the corrupted clean frame carries a wrong per-frame ALFN, as before"
    for f in fr_: f["alfn"] = None
    assert alfn_across(fr_) == 0, "an inconsistent field set must refuse"
    print(f"ALFN across frames OK: {hits}/40 five-frame sets at p = 0.8 fully labelled (a clean frame alone: 3 %), tiled m = 0, inconsistent set refused", flush=True)
    # core_version carries the SOLVER's version: a different wms.VERSION gives a different tag (the desk's provenance rule then
    # starts a new segment), the arm's and the patch's too, and the tag fits the 16-byte wire field
    _t = core_version_tag("hd", VERSION, _wms.VERSION, NRSC5_PATCH_SHA); assert _t == CORE_VERSION and len(_t.encode()) <= 16, _t
    _e = os.environ.pop("SITE_CONST_VERSION", None)                     # site constants: the sidecar's value wins, else the arm's env, else 1
    assert site_const_version({}) == 1 and site_const_version({"site_const_version": 3}) == 3
    os.environ["SITE_CONST_VERSION"] = "7"; assert site_const_version({}) == 7 and site_const_version({"site_const_version": 3}) == 3
    os.environ.pop("SITE_CONST_VERSION"); _e and os.environ.__setitem__("SITE_CONST_VERSION", _e)
    assert core_version_tag("hd", VERSION, "another-wms", NRSC5_PATCH_SHA) != _t and core_version_tag("hd", "v0", _wms.VERSION, NRSC5_PATCH_SHA) != _t
    assert core_version_tag("hd", VERSION, _wms.VERSION, "deadbeef") != _t
    print(f"core_version OK: {_t} (hd + arm + wms + nrsc5 hashes), changes with the solver version", flush=True)
    errs = _chain_selftest()
    print(f"chain selftest OK: pulse time recovered through channelize() to {max(abs(e) for _, e in errs):.3f} us at both rates; channelize_stream identical to channelize at both", flush=True)
    # (1b) the slewed refusal needs only a sidecar, so it runs WITHOUT a raw file: a stand-in capture of 1,000 zero samples
    # whose message says slewed is refused before any decoding: no obs, nothing sent, no MARK line, a refusal record
    wd0 = tempfile.mkdtemp(prefix="hdself_sl_", dir="/dev/shm"); iq0 = os.path.join(wd0, "x.cs16"); meta0 = iq0[:-5] + ".json"
    np.zeros(2 * 1000, np.int16).tofile(iq0)
    json.dump({"capture_id": "selftest-slewed-00000001", "rate_hz": fs, "device": "airspy-SELFTEST", "sample_type": "INT16_IQ", "segments": []}, open(meta0, "w"))
    log0 = os.path.join(wd0, "marks.jsonl"); sent0 = []
    assert process_capture({"ok": True, "item": "hd-selftest", "iq": iq0, "meta": meta0, "slewed": True, "cmd_disp_ns": 12345, "cmd_boot": False},
                           "SelfTest", log0, sent0.append, wd0) == []
    assert not os.path.exists(log0) and not sent0, "a slewed capture produced output"
    ref0 = [json.loads(l) for l in open(log0 + ".records.jsonl")]
    assert len(ref0) == 1 and ref0[0]["refused"] == "slewed" and ref0[0]["cmd_disp_ns"] == 12345, ref0
    for fn in os.listdir(wd0): os.remove(os.path.join(wd0, fn))
    os.rmdir(wd0)
    print("slewed refusal OK: a capture flagged slewed by bbgld is refused before decoding (no obs, nothing sent, no MARK line, one refusal record)", flush=True)
    # the shared wms record, on a tiny stand-in raw (the helper never reads the samples; its identity is the file's size)
    wds = tempfile.mkdtemp(prefix="hdshare_", dir="/dev/shm"); iqs = os.path.join(wds, "tiny.cs16"); np.zeros(4096, np.int16).tofile(iqs)
    _rec0 = {"verdict": "PASS", "why": [], "wms_id": "selftest-wms-00000000001", "device": "airspy-SELFTEST", "rate_hz": 6e6, "q": [], "x": []}
    _shared_record_cases(wds, iqs, {"capture_id": "selftest-cap-share", "rate_hz": 6e6, "sample_type": "INT16_IQ", "segments": [], "wms": _rec0}, None, _rec0)
    os.remove(iqs); os.rmdir(wds)
    ran = ["chain", "slewed refusal", "shared wms record"]
    # the COMB NOTCH: (a) a synthetic band with 32 kHz lines at a known phase (the live 8,350 Hz) 15 dB over the floor is located
    # to a fine bin and read as present; (b) the notch at channel rate removes the lines (> 20 dB) and leaves an off-grid tone's
    # amplitude and PHASE unchanged (zero-phase, unity gain: the frame timing nrsc5 reads cannot move); (c) noise alone reads under
    # the floor, so the notch is NOT applied.  Both branches run.
    _rng = np.random.default_rng(1218); _fs = 10e6; _n = 1 << 20; _k = np.arange(_n)
    _x = (_rng.standard_normal(_n) + 1j * _rng.standard_normal(_n)).astype(np.complex64) * np.float32(np.sqrt(0.5))
    _lines = np.arange(8350.0 - 160 * COMB_HZ, _fs / 2, COMB_HZ); _lines = _lines[np.abs(_lines) < 0.45 * _fs]
    _amp = np.sqrt(10 ** (15 / 10) * (_fs / _n) / _fs) * 3        # a line 15 dB over the noise in one 9.5 Hz bin (x3 margin for the window)
    for _fl in _lines: _x += (_amp * np.exp(2j * np.pi * _fl * _k / _fs)).astype(np.complex64)
    _loc = locate_comb(_x, _fs); assert abs(_loc["line_phase_hz"] - 8350.0) < 2 * _loc["bin_hz"] + 60 and _loc["contrast_db"] >= NOTCH_MIN_DB and _loc["second_phase_margin_db"] >= NOTCH_MIN_DB, _loc
    _loc0 = locate_comb((_rng.standard_normal(_n) + 1j * _rng.standard_normal(_n)).astype(np.complex64), _fs)
    assert abs(_loc0["contrast_db"]) < 1.0 and _loc0["second_phase_margin_db"] < 1.0 and _loc0["lines_over_3db"] < 0.1, ("noise alone must read ~0 dB with no phase margin", _loc0)
    # the contrast is LOCAL: a strong wideband signal elsewhere in the band (an FM station 30 dB up over 200 kHz, far from most lines)
    # moves the band-wide figure and not the local one by more than a dB
    _xs = _x.copy(); _fm = 10 ** (30 / 20) * (_rng.standard_normal(_n) + 1j * _rng.standard_normal(_n)).astype(np.complex64) * np.float32(np.sqrt(0.5))
    _Xf = np.fft.fft(_fm); _ff = np.fft.fftfreq(_n, 1 / _fs); _Xf[np.abs(_ff - 2.3e6) > 100e3] = 0; _xs += np.fft.ifft(_Xf).astype(np.complex64)
    _locs = locate_comb(_xs, _fs)
    assert abs(_locs["contrast_db"] - _loc["contrast_db"]) < 1.0 and abs(_locs["line_phase_hz"] - _loc["line_phase_hz"]) < 60, (_loc, _locs)
    _fc = float(FS); _m = 1 << 19; _kk = np.arange(_m); _ph = 8350.0 - 16 * COMB_HZ            # a channel at FS with lines at the same phase
    _yc = (_rng.standard_normal(_m) + 1j * _rng.standard_normal(_m)).astype(np.complex64) * np.float32(np.sqrt(0.5))
    for _fl in np.arange(_ph - 12 * COMB_HZ, _fc / 2, COMB_HZ):
        if abs(_fl) < 0.45 * _fc: _yc += (0.3 * np.exp(2j * np.pi * _fl * _kk / _fc)).astype(np.complex64)
    _ft = _ph + 0.5 * COMB_HZ + 1234.5; _tone = (0.2 * np.exp(2j * np.pi * _ft * _kk / _fc + 0.7j)).astype(np.complex64); _yc += _tone
    _yn, _nl = notch_comb(_yc, _fc, _ph % COMB_HZ)
    def _proj(v, f): return np.vdot(np.exp(2j * np.pi * f * _kk / _fc), v) / _m          # complex amplitude at f
    _lp = max(abs(_proj(_yn, _fl)) for _fl in np.arange(_ph - 12 * COMB_HZ, _fc / 2, COMB_HZ) if abs(_fl) < 0.45 * _fc)
    _t0, _t1 = _proj(_yc, _ft), _proj(_yn, _ft)
    assert _lp < 0.3 * 10 ** (-20 / 20), ("lines not removed", _lp)
    assert abs(abs(_t1) / abs(_t0) - 1) < 0.01 and abs(np.angle(_t1 / _t0)) < 0.01, ("off-grid tone changed", abs(_t1) / abs(_t0), np.angle(_t1 / _t0))
    assert len(_yn) == len(_yc) and _nl == int(np.ceil(_fc / COMB_HZ))
    print(f"comb notch OK: located at {_loc['line_phase_hz']} Hz ({_loc['contrast_db']:+.1f} dB local, phase margin {_loc['second_phase_margin_db']:+.1f} dB, truth 8350), noise alone {_loc0['contrast_db']:+.1f} dB margin {_loc0['second_phase_margin_db']:+.1f} -> not applied; "
          f"a 30 dB wideband signal in the band moves the local figure {_locs['contrast_db'] - _loc['contrast_db']:+.2f} dB and the band-wide one {_locs['contrast_band_db'] - _loc['contrast_band_db']:+.2f} dB; "
          f"lines removed to < -20 dB, off-grid tone gain {abs(_t1) / abs(_t0):.4f} phase {np.angle(_t1 / _t0) * 1e3:+.2f} mrad", flush=True)
    ran.append("comb notch")
    # the fold-path sd floor: a stock mark keeps scatter/4; a fold mark carries the measured alignment floor in quadrature
    assert abs(mark_sd_ns({"path": "stock", "blk_scatter_us": 0.4}) - 100.0) < 1e-9
    assert abs(mark_sd_ns({"path": "fold4", "blk_scatter_us": 0.4}) - math.hypot(100.0, FOLD_SD_FLOOR_NS)) < 1e-9
    assert mark_sd_ns({"path": "fold4", "blk_scatter_us": 0.16}) > 2.2e3 / 3, "three fold marks 2.2 us apart must not read as a step at K_STEP"
    ran.append("fold sd floor")
    # the two-pass planner: the fold list is strongest-first among the stations without a stock frame, and EMPTY once the budget
    # is spent (the production case: 13.4 min on a 10 min cadence)
    _sts = [(101.8e6, 5.6), (102.6e6, 5.3), (106.6e6, 5.3), (104.2e6, 1.9), (107.8e6, 2.2)]
    assert fold_candidates(_sts, {102.6e6, 106.6e6}, 10.0, 360.0, 240.0) == [(101.8e6, 5.6), (107.8e6, 2.2), (104.2e6, 1.9)]
    assert fold_candidates(_sts, {102.6e6, 106.6e6}, 120.0, 360.0, 240.0) != [] and fold_candidates(_sts, {102.6e6, 106.6e6}, 121.0, 360.0, 240.0) == []   # must END inside
    assert fold_candidates(_sts, {102.6e6, 106.6e6}, 360.0, 360.0, 240.0) == [] and fold_candidates(_sts, set(), 1000.0, 360.0, 240.0) == []
    assert fold_candidates(_sts, {st for st, _ in _sts}, 0.0, 360.0, 240.0) == []
    # the fold estimate: the default before any fold, then the max of the last five measured (MadHat's 4.7 min solve + a
    # 240 s fold leaves no fold inside a 360 s budget: the production case, decided by the estimate, not by an overrun)
    _saved = list(_FOLD_SECONDS); del _FOLD_SECONDS[:]
    assert fold_estimate_s() == FOLD_EST_S and fold_candidates(_sts, {102.6e6, 106.6e6}, 282.0, 360.0) == []
    _FOLD_SECONDS.extend([130.0, 95.0, 210.0, 60.0, 70.0, 80.0]); assert fold_estimate_s() == 210.0
    assert fold_candidates(_sts, {102.6e6, 106.6e6}, 150.0, 360.0) != [] and fold_candidates(_sts, {102.6e6, 106.6e6}, 151.0, 360.0) == []
    del _FOLD_SECONDS[:]; _FOLD_SECONDS.extend(_saved)
    ran.append("two-pass planner")
    # the label scale (2026-12-19): TAI since 1970, so a label for a 2026 frame sits near 1.8e18 ns and a B against a TAI-numbered
    # PHC is the station's lateness in seconds.  Until 2026-12-19 the wire (SIGCORR v2, a double) refused a theta it could not
    # carry to 1 ns, which is how the 1980-epoch label failed live; SIGCORR v3 (Bob, 2026-12-19) carries whole seconds + ns of any
    # size, so the old-convention B now rides the wire EXACTLY, and the label scale stands on its own merit: B is lateness
    import rtcm1313 as _R
    _alfn = 996_962_571                                    # an ALFN decoded off air 2026-12-18 23:34Z
    _lab = label_gps_ns(_alfn); _tai_2026 = Fr((2026 - 1970) * 365.25 * 86400 * 10 ** 9)
    assert abs(_lab - _tai_2026) < Fr(400 * 86400 * 10 ** 9), float(_lab)                 # within a year of 2026 on the TAI scale
    _B_old = float(GPS_EPOCH_TAI_NS + 15 * 10 ** 9)                                       # what the old convention put on the wire
    _d = _R.sigcorr2_decode(_R.parse_frames(_R.sigcorr2_encode("hd:x", 106_600_000, 3, 1, _B_old, 0.0, 100.0, 0.0, 0.0, 1, 2, "FoB0", float(TF * 10 ** 9), 0.0, 0, 0, 2))[0][0])
    assert _d["version"] == 3 and _d["theta_ns"] == Fr(_B_old), _d["theta_ns"]            # v3 carries it exactly (v2 refused it)
    _R.sigcorr2_encode("hd:x", 106_600_000, 3, 1, 15e9, 0.0, 100.0, 0.0, 0.0, 1, 2, "FoB0", float(TF * 10 ** 9), 0.0, 0, 0, 2)
    assert (GPS_EPOCH_TAI_NS - 315_964_800 * 10 ** 9) == 19 * 10 ** 9
    ran.append("label scale")
    _wm_rate_selftest(); ran.append("wm rate paths")
    if not raw or not os.path.exists(raw):
        print("SKIPPED: end-to-end (needs --raw, an sc16 FM-band capture, with --fs and --fc)", flush=True)
        print(f"bbgad_hdradio selftest OK -- ran: {', '.join(ran)}; SKIPPED: end-to-end (needs --raw)", flush=True); return
    n = int(seconds * fs); mm = np.memmap(raw, np.int16, "r")[: 2 * n]
    # a FAKE capture: one X segment holding the raw, a PASSING wms record whose t_of is a linear map from an anchor
    wd = tempfile.mkdtemp(prefix="hdself_", dir="/dev/shm"); iq = os.path.join(wd, "fake.cs16"); mm.tofile(iq)
    S0 = 1_400_000_000
    # a wms record of the REAL shape (wms.solve's), so the real t_of runs: one Q anchor with the comb edge at sample 0 on the whole
    # second S0, rate exactly nominal, and one X excursion carrying a CALIBRATED band delay (so the cal branch is exercised)
    rec = {"verdict": "PASS", "why": [], "wms_id": "selftest-wms-00000000001", "device": "airspy-SELFTEST", "rate_hz": fs,
           "q": [{"i": 0, "rate": {"r": 1.0 + 3.5e-6, "r_ppm": 3.5, "sd_ppm": 0.0005}, "pps": {"edge_sample": 0.0}, "n_edge": 0.0,
                  "second": {"phc_s": S0, "edge_at": 0.0}}],
           "x": [{"i": 1, "band_delay": {"source": "cal", "ns": -3.9, "sd_ns": 2.0, "cal_id": "mini207-1218"},
                  "retune_correction": {"method": "none", "cal_id": None}}]}
    side = {"capture_id": "selftest-cap-0000000001", "rate_hz": fs, "device": "airspy-SELFTEST", "sample_type": "INT16_IQ", "site_const_version": 1,
            "segments": [{"i": 1, "role": "X", "fc_hz": fc, "start": -int(wms.SETTLE_S * fs), "end": n}], "wms": rec}
    meta = os.path.join(wd, "fake.json"); json.dump(side, open(meta, "w"))
    # the exclusivity check must FIRE on a record that mixes comb-at-X with a carried calibration, and pass the two honest forms
    for bad in ({"source": "comb_at_X", "ns": 0.0, "sd_ns": 1.0, "cal_id": "mini207-1218"}, {"source": "comb_at_X", "ns": -3.9, "sd_ns": 1.0, "cal_id": None},
                {"source": "cal", "ns": -3.9, "sd_ns": 2.0, "cal_id": None}):
        try: band_delay_of({"band_delay": bad}); raise AssertionError(f"band-delay exclusivity did not fire on {bad}")
        except ValueError: pass
    band_delay_of({"band_delay": {"source": "comb_at_X", "ns": 0.0, "sd_ns": 1.0, "cal_id": None}}); band_delay_of(rec["x"][0])
    # the rate SIGN: a receiver sampling slow by 3.5 ppm (r = 1 + 3.5e-6) makes a channel cut at the nominal rate read every frame
    # interval too short, so a station exactly on frequency reads +3500 ppb on the channel and must come out 0 against the watermark
    assert abs(frame_rate_true_ppb(3500.0, 1 + 3.5e-6)) < 0.05, frame_rate_true_ppb(3500.0, 1 + 3.5e-6)
    assert abs(frame_rate_true_ppb(0.0, 1 + 3.5e-6) + 3500.0) < 0.05
    assert verdict_code({"verdict": "FAIL", "why": ["Q0: PPS slot margin 1.2 dB < 3"]}) == "FAIL:pps"
    assert verdict_code({"verdict": "FAIL", "why": ["transport FAIL: gap"]}) == "FAIL:drop" and verdict_code({"verdict": "FAIL", "why": ["x"]}) == "FAIL:other"
    sent = []; log = os.path.join(wd, "marks.jsonl")
    cap = {"ok": True, "item": "hd-selftest", "iq": iq, "meta": meta, "device": "selftest", "fc_hz": fc}
    obs = process_capture(cap, "SelfTest", log, sent.append, wd, allow_fold=True)
    assert all(o.get("slewed") is False for o in obs)                      # the slewed case itself ran above, before the raw check
    assert obs, "no observation from the fake capture"
    # the same capture through the REAL path from a pre-written record (no sidecar solve, no wms.solve): the other arm's case, and
    # the proof that a record read back from JSON times the marks exactly as the in-memory one did
    side_nw = {k: v for k, v in side.items() if k != "wms"}; meta_nw = os.path.join(wd, "fake_nw.json"); json.dump(side_nw, open(meta_nw, "w"))
    cap_nw = dict(cap, meta=meta_nw); json.dump(dict(rec, wms_version=wms.VERSION, capture=capture_identity(cap_nw, side_nw), solved_by="other-arm"),
                                                open(os.path.join(wd, "fake_nw.wms.json"), "w"), default=float)
    obs_nw = process_capture(cap_nw, "SelfTest", log, sent.append, wd, allow_fold=True)
    assert [(o["sigclock"], o["mark_gps_ns"], o["sd_ns"]) for o in obs_nw] == [(o["sigclock"], o["mark_gps_ns"], o["sd_ns"]) for o in obs], "read record != in-memory record"
    assert json.loads(open(log + ".records.jsonl").read().splitlines()[-1]).get("wms_record") == "read"
    for fn in (meta_nw, os.path.join(wd, "fake_nw.wms.json"), os.path.join(wd, "fake_nw.wms.lock")):
        if os.path.exists(fn): os.remove(fn)
    print("shared record through the real path OK: marks from the read-back record identical to the in-memory ones", flush=True)
    # (1) wire round trip exact; (2) the mark is inside the capture's PHC span; (3) the label's remainder is 1/441 ns
    for o in obs:
        back = rtcm1313.mark_decode(rtcm1313.payload_of(rtcm1313.mark_encode(o))) if hasattr(rtcm1313, "payload_of") else None
        line = rtcm1313.mark_to_json(o); o2 = rtcm1313.mark_from_json(line)
        assert o2["label_gps_ns"] == o["label_gps_ns"] and o2["mark_gps_ns"] == o["mark_gps_ns"], "json round trip"
        assert S0 * 10 ** 9 <= o["mark_gps_ns"] <= (S0 + seconds + 1) * 10 ** 9, o["mark_gps_ns"]
        assert o["band_delay_source"] == "cal" and o["band_delay_cal_id"] == "mini207-1218" and o["receiver_serial"] == "SELFTEST", o
        if o["label_gps_ns"] is not None: assert Fr(o["label_gps_ns"]).denominator in (1, 3, 7, 9, 21, 49, 63, 147, 441), o["label_gps_ns"]
    # (4) the gate must FIRE: a fold of the strongest station at a WRONG period (tau off by 2 samples/frame) must be refused
    import hd_fold18 as H
    x = np.asarray(mm, np.float32) / 32767.0; x = x[0::2] + 1j * x[1::2]
    st = max(hd_stations(x, fs, fc), key=lambda t: t[1])[0]; y = channelize(x, fs, fc, st)
    # (fold() refines tau over +-3 samples/frame, so a wrong tau handed to it is NOT a wrong fold: build the bad case by hand)
    def plain_fold(stride_err):
        idx = np.arange(H.LF)[None, :] + np.round(np.arange(4) * (H.TF + stride_err)).astype(int)[:, None]
        return np.tile(y[idx].mean(0)[:H.TF], 4).astype(np.complex64)
    _, fb, fp, _ = nrsc5_run(plain_fold(2.0), wd, "bad"); scb = block_scatter_us(fb)
    fired = scb is None or scb[0] >= GATE_SCATTER_US or not frames_from(fb, pids_by_block_index(fb, fp))
    assert fired, f"gate did not fire on a wrong-period fold (+2 samples/frame): {scb}"
    _, gb, gp, _ = nrsc5_run(plain_fold(0.0), wd, "good"); scg_ = block_scatter_us(gb)
    assert scg_ is not None and scg_[0] < GATE_SCATTER_US and frames_from(gb, pids_by_block_index(gb, gp)), f"gate fired on a right-period fold: {scg_}"
    # (5) the records file names the path and the gate for every accepted observation
    recs = [json.loads(l) for l in open(log + ".records.jsonl")] if os.path.exists(log + ".records.jsonl") else []
    recs = [r for r in recs if not r.get("refused")]                       # refusal records carry no gate
    assert all(r.get("gate") and r.get("band_delay") and r.get("frame_rate_ppb") is not None for r in recs), recs
    assert all(r.get("comb_notch") is not None and "applied" in r["comb_notch"] and r.get("label_scale") for r in recs), "records must say whether the notch was applied"
    assert all(abs((r["frame_rate_ppb"] - r["frame_rate_ppb_chan"]) + 3500.0) < 0.5 for r in recs), [(r["frame_rate_ppb"], r["frame_rate_ppb_chan"]) for r in recs]
    assert all(r["systematic_provenance"]["chain"] == "placeholder-100ns" for r in recs)
    n_lines = sum(1 for _ in open(log)) if os.path.exists(log) else 0
    for fn in (iq, meta, log, log + ".records.jsonl"):
        if os.path.exists(fn): os.remove(fn)
    os.rmdir(wd)
    ran.append("end-to-end")
    print(f"bbgad_hdradio selftest OK -- ran: {', '.join(ran)}; {len(obs)} observation(s) from the fake capture ({[o['sigclock'] for o in obs]}), paths "
          f"{[r['path'] for r in recs]}, {n_lines} MARK line(s) written and read back exact, labels' remainders on 1/441 ns, "
          f"the +2 samples/frame fold refused (scatter {scb and round(scb[0], 2)} us) and the right-period one accepted "
          f"(scatter {round(scg_[0], 2)} us), band-delay exclusivity fired on 3 mixed records, the rate sign (r = 1 + 3.5e-6 -> -3500 ppb) and verdict classes checked, chain delay {max(abs(e) for _, e in errs):.3f} us")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="bbgad@hdradio -- HD Radio frame marks for the cold start")
    ap.add_argument("--sock", default="/run/bbgld/bbgad.sock"); ap.add_argument("--producer", default=os.uname().nodename)
    # the marks log: one rtcm1313.mark_to_json line per observation, appended; bbgad@remote tails it; "" turns it off
    ap.add_argument("--marks-log", default="/var/lib/bbgld/hdradio-marks.jsonl")
    ap.add_argument("--item-prefix", default="hd")
    ap.add_argument("--selftest", action="store_true"); ap.add_argument("--raw"); ap.add_argument("--fs", type=float, default=10e6)
    ap.add_argument("--fc", type=float, default=None, help="the raw's center frequency, Hz (required with --raw)")
    a = ap.parse_args()
    if a.selftest:
        if a.raw and a.fc is None: ap.error("--fc is required with --raw")
        _selftest(a.raw, a.fs, a.fc); sys.exit(0)
    run(a.sock, a.producer, a.marks_log or None, a.item_prefix)
