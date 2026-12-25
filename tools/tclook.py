#!/usr/bin/env python3
"""tclook: can a site's SoOP time codes and timing marks be HEARD well enough to time with?  A diagnostic over bbgld
captures, not an arm: it sends nothing to bbgld and needs no watermark.

Bob, 2026-12-25 (via the lead): "it's more interesting to know if we can hear those signals well enough to extract timing
information.  Can you go farther than a simple census to see if the timecodes can be heard?"  Per station, on one capture:
  FM, RDS  -- RDS groups decoded against the groups the bits could have carried (a group error rate), PI and PS; every
              clock-time (4A) group, with the minute it states and when its last bit arrived by the HOST clock
              (lateness = arrival - stated; NRSC-4-B asks the minute edge within +-0.1 s of the group's end); and whether the
              RDS bit clock is locked to the station's 19 kHz pilot (bit rate vs pilot/16, and the sd of the bit phase Psi).
  FM, HD   -- nrsc5's stock decode: PIDS decoded of seen, frames carrying an ALFN (the label), the frames' block scatter (us)
              and frame rate against THIS receiver's clock, and the label's lateness by the host clock.
  ATSC 3.0 -- bootstraps found, their residual scatter about a line (ns) against this receiver's clock, and the L1-Detail
              time field (decoded of tried) with its lateness by the host clock.
  (ATSC 1.0 PSIP STT needs >= ~7 MS/s, tools/psipstt.py; PN511 marks are tools/pn511_*.  Not here.)
WITHOUT A WATERMARK: scatter and rates are relative to the receiver's own crystal within one capture (its few-ppm offset
enters a rate, not a scatter).  Lateness is against the host's REALTIME at the capture's start (sidecar t_session_start) plus
--host-offset-s, so it is common to every station in one capture: DIFFERENCES between stations are good to the capture-start
jitter (ms), and an ABSOLUTE value is only as good as the host's UTC offset, which the output records beside it.
Reads the capture and the arms' library code only; writes one JSON line per station to --out (default stdout).
usage:
  tclook.py --iq CAP.cs16 [--meta CAP.json] [--rds MHZ,MHZ] [--hd auto|none|MHZ] [--atsc3 auto|none]
            [--host-offset-s S] [--host-offset-note TEXT] [--out FILE]
  tclook.py --selftest
"""
import argparse, json, os, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.join(HERE, "..", "src", "bbg"), os.path.join(HERE, "..", "tools")):
    if os.path.isdir(p) and p not in sys.path: sys.path.insert(0, p)
import numpy as np

VERSION = "2026-12-25-tclook2"
SB_HZ = (12000.0, 24000.0)          # comb PM sideband offsets notched by --notch sb (set by --sb-hz)
# the sample clock's delivery-state rule (Caleb's docs/measurements/2026-12-25-airspy-mini-delivery-latency-follows-the-cpu-clock.md)
RETUNE_Q_SAMPLES = 8192             # the Airspy's retune loss (wms.RETUNE_QUANTUM)
REF_S = 0.5                         # the stream's first 0.5 s, ASSUMED LOW: 14 of 14 coldstarts against the watermark; no later bin below it in 20 of 20 census-fm
BIN_S = 0.5                         # state bins: 0.5 s, >= 10 callbacks, 10th-percentile floor (HIGH's minimum is ragged)
K_ROUND_Q = 0.15                    # whole quanta = floor(offset / Q + 0.15): LOW sits at -0.03..+0.15 Q, HIGH at +0.26..0.61 Q
STATE_Q = 0.21                      # above 0.21 Q (0.28 ms at 6 MS/s, Caleb's 2.15 ms) after whole quanta a bin is HIGH


def _theil_sen(x, y):
    """Median of pairwise slopes: a drift that one state step inside a segment cannot move far."""
    sl = [(y[j] - y[i]) / (x[j] - x[i]) for i in range(len(x)) for j in range(i + 1, len(x)) if x[j] != x[i]]
    return float(np.median(sl)) if sl else 0.0
TAI_UTC_S = 37
RDS_AUTO_DB = 10.0                    # stations decoded when --rds is not given: channel level over the band median, as the census
MEM_FLOOR_GB = 0.8


def mem_gb():
    try:
        for l in open("/proc/meminfo"):
            if l.startswith("MemAvailable:"): return int(l.split()[1]) / 1048576
    except OSError: pass
    return None


def ntpq_offset(text=None):
    """-> (offset_s, note): the median offset of the peers ntpq -pn lists with a nonzero reach, in seconds to ADD to host
    REALTIME for UTC (ntpq's offset is the server's time minus ours, so +1480 ms means REALTIME is 1.48 s slow), or
    (None, why).  Each peer is good to about half its round trip; the note carries the spread and the largest delay."""
    import subprocess, statistics
    if text is None:
        try: text = subprocess.run(["ntpq", "-pn"], capture_output=True, text=True, timeout=20).stdout
        except (OSError, subprocess.SubprocessError) as e: return None, f"ntpq failed: {e}"
    offs, dels = [], []
    for l in text.splitlines():
        f = l.split()
        if len(f) < 10 or not f[6].isdigit() or f[6] == "0": continue
        try: d, o = float(f[7]), float(f[8])
        except ValueError: continue
        offs.append(o); dels.append(d)
    if not offs: return None, "ntpq: no reachable peer"
    m = statistics.median(offs)
    return m / 1e3, (f"ntpq -pn at {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}: median of {len(offs)} peers {m:+.1f} ms "
                     f"(range {min(offs):+.1f} to {max(offs):+.1f}), delays {min(dels):.0f}-{max(dels):.0f} ms, so good to about +-{max(dels) / 2:.0f} ms")


class SampleClock:
    """Input-stream sample n -> UTC (unix s).  From the sidecar's per-transfer PHC stamps when it has them (bbgld's Airspy
    worker stamps every 65,536-sample USB callback on the PHC): the stamp floor of the stream's FIRST 0.5 s, plus a whole
    number of 8,192-sample retune losses per segment, at the nominal rate plus the floor's measured drift (see __init__ for
    why) -- then PHC -> REALTIME by an offset read at analysis time (the two clocks free-run; minutes after a capture this
    costs a few ms), or PHC -> UTC by a GNSS PPS on the PHC, then REALTIME -> UTC by host_offset_s.  A callback comes after
    its samples are digitized, so the mapping is late by the delivery latency (ms) unless latency_s is given.
    Without transfers it falls back to t_session_start + n / fs, which on TimeHat's Airspy is about 0.29 s EARLY (sample 0
    arrives after the session's stamp: MEASURED 2026-12-25 on the 01:26Z census capture), and the record says which."""
    def __init__(self, side, offset_s=0.0, phc_minus_realtime_s=None, truth=None, latency_s=0.0):
        self.fs = float(side["rate_hz"]); self.off = float(offset_s); self.t0 = float(side["t_session_start"]); self.lat_s = float(latency_s)
        self.truth = None                                   # (phc_s array, phc_minus_utc_s array) once resolved, else None
        tr = side.get("transfers") or {}
        c, p = np.asarray(tr.get("count_after") or [], float), np.asarray(tr.get("phc_ns") or [], np.int64)
        self.how = "t_session_start + n / fs (sample-0 latency NOT corrected)"; self.fit = None
        if c.size >= 20 and p.size == c.size and phc_minus_realtime_s is not None:
            # slope FIXED at the nominal 1 / fs across the capture, and the intercept taken PER SEGMENT (the 0.5th percentile of
            # PHC - n / fs over that segment's own callbacks, at its midpoint after removing the within-segment drift).  CORRECTED
            # 2026-12-25 ~09:30Z: the first version took ONE intercept for the whole capture and blamed the rise of the latency
            # floor through a capture on a growing callback queue (the 01:56Z capture's "+95 ppm").  MEASURED on 20 census-fm
            # sidecars: the floor is flat within a segment (3-24 us/s) and STEPS at retunes, by exactly 8192 samples (the Airspy's
            # retune loss, wms.RETUNE_QUANTUM: 1.365 ms at 6 MS/s) at some, and ~0.56 ms at the first retune in some captures.
            # One intercept put every later segment early by its steps: nine HD label readings spanned 2.8 ms; per segment
            # they agree to 0.04 ms sd.  The global intercept is kept for captures without segments.
            # CORRECTED 2026-12-25 ~11:00Z (Caleb, MEASURED against the watermark, docs/measurements/2026-12-25-airspy-mini-
            # delivery-latency-follows-the-cpu-clock.md): the ~0.56 ms step is NOT at the retune and not a loss.  The delivery
            # latency is CPU work before the stamp, 0.491 ms + 3.305 Mcycles / f: LOW 1.87 ms while ondemand holds 2.4 GHz after
            # start-up, HIGH 2.44 ms at the stream's own ~1.7 GHz, the switch usually 4.7 s in (inside segment 0) and sometimes
            # back mid-segment.  A per-segment floor takes the LOWER state of a mixed segment, so a mark in its HIGH part would
            # be mapped 0.57 ms off.  So the intercept now comes from the stream's first 0.5 s (ASSUMED LOW: 14 of 14 coldstarts against
            # the watermark; no later bin below it in 20 of 20 census-fm) and
            # each segment adds only WHOLE quanta, read from 0.5 s bins with the state term (LOW ~0, HIGH ~0.41 Q) recorded and
            # never applied: the state is latency, not time.  The 1.6-1.9 GHz excursions inside HIGH (-0.17 to +0.12 ms) then
            # cost nothing, since only the whole-quantum count reads them.  Refused (global intercept, reason recorded) when a
            # bin sits below the reference or the count falls, neither seen in 33 captures.  Two hazards it CANNOT see (Caleb's
            # review, synthetic): a stream HIGH from its first sample is accepted and reads +0.57 ms late (stamps catch a HIGH
            # reference only if a later bin goes LOW), hence "ref_state": "assumed LOW"; and a delay over +1.16 ms above LOW
            # sustained through most of the LAST segment adds a false quantum there (k cannot fall after it), visible only in
            # that segment's k_disagree and state_q_min_max.  A per-stamp CPU clock in the sidecar would close the first.
            p0 = int(p[0]); lat = (p - p0).astype(float) / 1e9 - c / self.fs
            a_s = float(np.percentile(lat, 0.5)); x = c / self.fs
            grow = float(np.polyfit(x, lat, 1)[0]) if x.size >= 3 else None
            self.fit = {"p0_ns": p0, "a_s": a_s, "b_s_per_sample": 1.0 / self.fs, "n": int(c.size),
                        "latency_over_min_ms_p50_p95": [round((float(np.percentile(lat, 50)) - a_s) * 1e3, 3), round((float(np.percentile(lat, 95)) - a_s) * 1e3, 3)],
                        "latency_growth_us_per_s": (round(grow * 1e6, 2) if grow is not None else None), "phc_minus_realtime_s": phc_minus_realtime_s,
                        "sample0_minus_session_start_s": round(p0 / 1e9 + a_s - phc_minus_realtime_s - self.t0, 4)}
            self.fit["latency_subtracted_ms"] = round(self.lat_s * 1e3, 4)
            self._bin_states(side, c, lat)
            self.how = ("per-transfer PHC stamps (" + ("the first 0.5 s's floor plus whole retune losses per segment, nominal rate plus the floor's drift"
                        if getattr(self, "seg_ends", None) else "nominal rate, minimum-latency callback") +
                        f"; delivery latency {self.lat_s * 1e3:.3f} ms subtracted), PHC - REALTIME read at analysis, then host_offset_s")
            if truth is not None:
                self._use_truth(truth, phc_minus_realtime_s)

    def _use_truth(self, truth, phc_minus_realtime_s):
        """truth: (phc_s, frac_s) of a GNSS PPS on the PHC (truthlog: PHC stamp of each edge and its signed offset, -0.5..0.5 s).
        PHC - UTC = frac + k, the whole second k chosen against the NTP estimate (PHC - REALTIME) - host_offset_s, which must
        sit within 0.3 s of a whole second or the truth is refused.  Edges within 5 s of the capture's span are required."""
        ts, fr = truth; f = self.fit
        t_a = f["p0_ns"] / 1e9 + f["a_s"]
        sel = (ts > t_a - 5.0) & (ts < t_a + 300.0)
        if sel.sum() < 3:
            self.fit["truth"] = {"used": False, "why": f"{int(sel.sum())} PPS edges near the capture"}; return
        est = phc_minus_realtime_s - self.off               # PHC - UTC by NTP
        k = round(est - float(np.median(fr[sel]))); resid = est - (float(np.median(fr[sel])) + k)
        if abs(resid) > 0.3:
            self.fit["truth"] = {"used": False, "why": f"NTP estimate {est:+.3f} s is {resid:+.3f} s from the nearest whole-second reading"}; return
        self.truth = (ts[sel], fr[sel] + k)
        self.fit["truth"] = {"used": True, "n_edges": int(sel.sum()), "k_s": int(k), "ntp_minus_truth_s": round(resid, 4),
                             "phc_minus_utc_s_first": round(float(self.truth[1][0]), 9)}
        self.how = ("per-transfer PHC stamps (nominal rate, minimum-latency callback), then PHC -> UTC by the GNSS PPS on the PHC "
                    "(truthlog, interpolated), NTP only for the whole second; the cable and pin delay is NOT removed")

    def _bin_states(self, side, c, lat):
        """The intercept from the stream's first REF_S, plus k whole retune losses per segment (see __init__).  Each segment's
        own callbacks are binned (BIN_S, >= 10 a bin, 10th-percentile floor); a bin's offset from the reference, after the
        drift, is k quanta plus a state term; k is the segment's commonest whole-quantum count.  A segment owns the samples
        from the previous segment's end to its own end (the settle before it follows the same retune)."""
        import bisect  # noqa: F401  (used by _a)
        segs = sorted((int(x["start"]), int(x["end"]), x.get("role")) for x in (side.get("segments") or []) if "start" in x and "end" in x)
        self.seg_ends = []; self.seg_k = []
        if len(segs) < 2: return
        x = c / self.fs; Q = RETUNE_Q_SAMPLES / self.fs; m0 = x < REF_S
        if m0.sum() < 10:
            self.fit["states"] = {"used": False, "why": f"{int(m0.sum())} callbacks in the first {REF_S} s"}; return
        a_ref = float(np.percentile(lat[m0], 10)); x_ref = float(x[m0].mean()); bins, gs = [], []
        for a, b, _ in segs:
            m = (c > a) & (c <= b); xx = x[m]; L = lat[m]; bb = []
            if xx.size:
                kk = np.floor((xx - xx[0]) / BIN_S).astype(int)
                bb = [(float(xx[kk == j].mean()), float(np.percentile(L[kk == j], 10))) for j in np.unique(kk) if (kk == j).sum() >= 10]
            bins.append(bb)
            if len(bb) >= 3: gs.append(_theil_sen([u for u, _ in bb], [v for _, v in bb]))
        g = float(np.median(gs)) if gs else 0.0
        if abs(g) > 5e-5: g = 0.0                                 # over 50 us/s is not a drift we understand: do not apply it
        rows, ends, ks, why = [], [], [], []; prev = 0
        for (a, b, role), bb in zip(segs, bins):
            if not bb:
                k = prev; rows.append({"role": role, "k": k, "bins": 0})
            else:
                off = np.array([(v - a_ref - g * (u - x_ref)) / Q for u, v in bb]); kb = np.floor(off + K_ROUND_Q).astype(int)
                vals, cnt = np.unique(kb, return_counts=True); k = int(vals[np.argmax(cnt)]); fr = off - k
                rows.append({"role": role, "k": k, "bins": len(bb), "high_bins": int((fr > STATE_Q).sum()), "k_disagree": int((kb != k).sum()),
                             "state_q_min_max": [round(float(fr.min()), 3), round(float(fr.max()), 3)]})
                if fr.min() < -K_ROUND_Q: why.append(f"{role}: a bin {float(fr.min()):+.2f} Q below the reference (the first {REF_S} s was not the LOW state)")
            if k < prev: why.append(f"{role}: {k} quanta after {prev} (losses cannot be undone)")
            ends.append(b); ks.append(k); prev = k
        self.fit["states"] = {"used": not why, "ref_s": REF_S, "ref_state": "assumed LOW", "a_ref_ms_vs_global": round((a_ref - self.fit["a_s"]) * 1e3, 3),
                              "drift_us_per_s": round(g * 1e6, 2), "quantum_ms": round(Q * 1e3, 4), "segments": rows}
        if why: self.fit["states"]["why"] = why; return
        self.seg_ends, self.seg_k, self.seg_g, self.a_ref, self.x_ref, self.Q = ends, ks, g, a_ref, x_ref, Q

    def _a(self, n):
        """The intercept (with the drift term) that applies at sample n."""
        if not getattr(self, "seg_ends", None): return self.fit["a_s"]
        import bisect
        i = min(bisect.bisect_left(self.seg_ends, float(n)), len(self.seg_ends) - 1)
        return self.a_ref + self.seg_k[i] * self.Q + self.seg_g * (float(n) / self.fs - self.x_ref)

    def utc(self, n):
        if self.fit is None: return self.t0 + float(n) / self.fs + self.off
        f = self.fit
        t_phc = f["p0_ns"] / 1e9 + self._a(n) + f["b_s_per_sample"] * float(n) - self.lat_s
        if self.truth is not None:
            return t_phc - float(np.interp(t_phc, self.truth[0], self.truth[1]))
        return t_phc - f["phc_minus_realtime_s"] + self.off


def load_truth(path):
    """truthlog CSV (kind,host_ns,phc_sec,phc_nsec,off_ns,detail) -> (phc_s, frac_s) arrays of the GNSS PPS edges: the PHC's
    stamp of each edge and PHC minus the nearest whole second (positive = PHC ahead).  None if the file has no edges."""
    ts, fr = [], []
    for ln in open(path):
        f = ln.rstrip("\n").split(",")
        if len(f) >= 5 and f[0] == "pps" and f[2] and f[3] and f[4]:
            ts.append(int(f[2]) + int(f[3]) / 1e9); fr.append(int(f[4]) / 1e9)
    return (np.asarray(ts), np.asarray(fr)) if ts else None


def phc_minus_realtime(side):
    """-> seconds, PHC - CLOCK_REALTIME now, for the PHC the capture names (sidecar ptp.path, checked against its clock_name);
    None if it cannot be read.  The median of 7 reads, each bracketed by two REALTIME reads."""
    pt = side.get("ptp") or {}; path = pt.get("path")
    if not path: return None
    try:
        nm = open(f"/sys/class/ptp/{os.path.basename(path)}/clock_name").read().strip()
        if pt.get("clock_name") and nm != pt["clock_name"]: return None
        fd = os.open(path, os.O_RDONLY)
    except OSError: return None
    try:
        cid = ((~fd) << 3) | 3; d = []
        for _ in range(7):
            a = time.clock_gettime_ns(time.CLOCK_REALTIME); q = time.clock_gettime_ns(cid); b = time.clock_gettime_ns(time.CLOCK_REALTIME)
            d.append(q - (a + b) // 2)
        return float(np.median(d)) / 1e9
    finally: os.close(fd)


def look_rds(mm, a, b, fs, fc, st, clk, pilot=True):
    import bbgad_rds as R, wms as W
    D = R.decim_for(fs); fs_ch = fs / D
    y = R.mix_decimate(lambda lo, hi: W.iq(mm, a + lo, a + hi), b - a, st - fc, fs, D)
    dec = R.decode_rds(y, fs_ch); del y
    g = dec["groups"]; possible = int(dec["bits"].size) // 104
    pis = {}
    for _, blk in g: pis[blk[0]] = pis.get(blk[0], 0) + 1
    pi = max(pis, key=pis.get) if pis else None
    ps = None
    try:
        import bbgad_census as C
        ps = C.rds_summary(g).get("ps")
    except Exception: pass
    cts = []
    for k0, ct, p in R.ct_groups(g):
        n_in = a + D * dec["bit_end_ch"](k0 + 103)
        arr = clk.utc(n_in); stated = ct.get("utc_unix")
        cts.append({"stated_utc": (time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime(stated)) if stated is not None else None),
                    "local_offset_h": ct.get("local_offset_h"), "invalid": ct.get("invalid"), "copy": ct.get("copy"), "pi": f"{p:04X}",
                    "lateness_s": (None if stated is None else round(arr - stated, 4))})
    t_a, t_b = clk.utc(a), clk.utc(b)
    minutes_crossed = int(np.floor(t_b / 60) - np.floor(t_a / 60))
    out = {"kind": "rds", "f_hz": int(round(st)), "pi": (f"{pi:04X}" if pi is not None else None), "ps": ps, "n_groups": len(g),
           "groups_possible": possible, "group_ok_frac": (round(len(g) / possible, 3) if possible else None),
           "bit_quality": round(float(dec["bit_quality"]), 2), "pilot_hz": round(float(dec["pilot_hz"]), 4),
           "minute_edges_in_capture": minutes_crossed, "ct": cts, "n_ct": len(cts)}
    if pilot and len(g) >= 4:
        try:
            cen = np.arange(1.0, (b - a) / fs - 1.0, 0.5) * dec["fs_ch"]
            sm = R.chain_summary(R.pilot_chain(dec, cen), dec["fs_ch"], dec["pilot_hz"] / 16)
            out["pilot_lock"] = {k: (round(float(v), 4) if isinstance(v, (float, np.floating)) else v) for k, v in sm.items()
                                 if k in ("n", "bit_vs_pilot16_ppm", "Psi_mean", "Psi_sd", "bit_vs_pilot16_ppm_line")}
        except Exception as e:
            out["pilot_lock"] = {"error": f"{type(e).__name__}: {e}"}
    return out


def look_hd(mm, a, b, fs, fc, st, lvl, clk, workdir, loc=None, notch_mode="auto"):
    """loc: bbgad_hdradio.locate_comb's result for this segment; when it finds the comb the lines are notched in the copy the
    decoder sees, exactly as the HD arm does (a comb in the FM band costs nrsc5 most of its locks: MEASURED 12-18 on MadHat)."""
    import bbgad_hdradio as H
    y = H.channelize_stream(mm, a, b, fs, fc, st)
    notch = None
    if loc is not None:
        apply = loc["contrast_db"] >= H.NOTCH_MIN_DB and loc["second_phase_margin_db"] >= H.NOTCH_MIN_DB
        apply = {"auto": apply, "force": True, "sb": True, "off": False}[notch_mode]   # force/sb: at the best phase whatever its margin
        notch = {"applied": bool(apply), "mode": notch_mode, "contrast_db": loc["contrast_db"], "line_phase_hz": loc["line_phase_hz"],
                 "second_phase_margin_db": loc.get("second_phase_margin_db"), "lines_over_3db": loc.get("lines_over_3db")}
        if apply:
            ph = (loc["line_phase_hz"] - (st - fc)) % H.COMB_HZ
            y, nl = H.notch_comb(y, float(H.FS), ph); notch["n_lines_in_channel"] = nl
            if notch_mode == "sb":                         # also the edge-sawtooth PM sideband families at +-f_m (Hardy, 12-25):
                for off in SB_HZ:                          # 12 and 24 kHz on TimeHat's i226 at adj 0 (Caleb, 12-08/12-18)
                    for sg in (1, -1):
                        y, _ = H.notch_comb(y, float(H.FS), (ph + sg * off) % H.COMB_HZ)
                notch["sideband_offsets_hz"] = list(SB_HZ)
    dec, base = H.stock_decode(y, workdir, f"tcl{int(st) // 1000}", level_db=lvl); del y
    out = {"kind": "hd", "f_hz": int(round(st)), "hd_screen_db": round(float(lvl), 1), "sis_name": (base.get("sis") or {}).get("name"),
           "n_pids_ok": base["n_pids_ok"], "n_pids": base["n_pids"], "lock_frac": (round(base["lock_frac"], 3) if base["lock_frac"] is not None else None),
           "alfn_across": base.get("alfn_across"), "decoded": bool(dec), "comb_notch": notch}
    if dec:
        fr = dec["frame"]; n_in = a + H.chan_to_input(fr["abs"] + fr["slope"], fs)
        lab = None if fr.get("alfn") is None else float(H.label_gps_ns(fr["alfn"])) / 1e9      # TAI s since 1970
        arr = clk.utc(n_in) + TAI_UTC_S
        out.update(n_frames=dec.get("n_frames"), frame_has_alfn=fr.get("alfn") is not None, blk_scatter_us=dec.get("blk_scatter_us"),
                   frame_rate_ppb_vs_receiver=dec.get("frame_rate_ppb_chan"), frame_rate_sd_ppb=dec.get("frame_rate_sd_ppb_chan"),
                   label_lateness_s=(None if lab is None else round(arr - lab, 4)))
    return out


def look_atsc1(mm, a, b, fs, fc, clk, max_s=3.0):
    """ATSC 1.0 by tools/psipstt.py: the 8-VSB demod's field syncs (the PN511 marks: found against the fields the span holds)
    and every PSIP STT section, with the UTC it states and its lateness (arrival - stated, the sign of the other looks; psipstt's
    own error_s is stated - arrival).  STT states an INTEGER second, so one lateness bounds the station only to a 1 s window.
    Needs fs >= ~7 MS/s (the whole channel); max_s caps the span (the demod holds several copies of it)."""
    import psipstt as P, bbgad_atsc3 as A3, wms as W
    ch = A3.tv_channel(fc); n = min(b - a, int(fs * max_s))
    x = W.iq(mm, a, a + n); x = x - np.mean(x)
    out = {"kind": "atsc1", "ch": ch, "fc_hz": int(round(fc)), "span_s": round(n / fs, 3), "fields_possible": int(n / fs / 0.0242)}
    try:
        diag, stts = P.decode(x, fs, fc, ch, clk.utc(a), log=lambda *a_: None)
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"; return out
    # the demod's tracker accepts a sync peak > 3x its 80-sample local median, which NOISE passes about one field in ten (13 of
    # 124 in this selftest's noise): so "heard" is the longest consecutive run covering >= 80 % of the span's fields, and the
    # median peak and the receiver-clock rate the syncs imply (a real station gives the receiver's own offset) are kept beside it
    ff = diag.get("fields_found") or 0; pkl = diag.get("sync_peak_over_local") or []
    out.update(pn511_heard=bool(ff >= 0.8 * out["fields_possible"]), sync_peak_median=(round(float(np.median(pkl)), 1) if pkl else None),
               rx_clock_ppm_from_syncs=(round(float(diag["rx_clock_ppm"]), 3) if diag.get("rx_clock_ppm") is not None else None))
    out.update(fields_found=diag.get("fields_found"), rs=diag.get("rs"), n_stt=len(stts),
               stt=[{"crc_ok": t.get("crc_ok"), "gps_utc_offset": t.get("gps_utc_offset"),
                     "stated_utc": (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t["utc_unix"])) if t.get("utc_unix") is not None else None),
                     "lateness_s": (None if t.get("error_s") is None else round(-float(t["error_s"]), 4))} for t in stts])
    return out


def look_atsc3(mm, a, b, fs, fc, clk):
    import bbgad_atsc3 as A3, atsc3_label as LB, wms as W
    ch = A3.tv_channel(fc)
    marks = A3.find_marks_stream(mm, a, b, fs); fit, gate = A3.analyse_channel(None, fs, marks=marks)
    out = {"kind": "atsc3", "ch": ch, "fc_hz": int(round(fc)), "n_bootstraps": len(marks), "accepted": bool(gate.get("accepted")),
           "gate_why": gate.get("why")}
    if fit:
        out.update(resid_sd_ns=round(fit["resid_sd_ns"], 1), q_median=round(fit["q_median"], 1),
                   frame_rate_ppb_vs_receiver=round(float(fit.get("rate_chan_ppb", float("nan"))), 1))
        lab = LB.label_for_mark(lambda lo, hi: W.iq(mm, a + lo, min(a + hi, b)), fs, fit, marks, ch)
        out.update(l1d_decoded=lab.get("n_l1d"), l1_tried=lab.get("n_tried"), label=bool(lab.get("label_gps_ns") is not None), label_why=lab.get("why"))
        if lab.get("label_gps_ns") is not None:
            n_in = a + A3.bs_to_input(fit["a"], fs)
            out["label_lateness_s"] = round(clk.utc(n_in) + TAI_UTC_S - lab["label_gps_ns"] / 1e9, 4)
    return out


def join_same_fc(segs):
    """Consecutive X segments at the SAME frequency -> one span, settle samples included.  bbgld's radio worker holds a whole
    tune in memory (~14.4 B per sample: a single 65 s tune at 6 MS/s OOM-killed it on TimeHat, 2026-12-25 01:45:48Z), so a long
    look is captured as several tunes at one fc; the Airspy stream is continuous across a retune (call_count against
    phc_call_ns agrees to 0.8 ms, the 01:26Z census sidecar), so the join is one continuous record.  A retune to the same
    frequency re-locks the PLL and may glitch the samples at a joint: an RDS group there fails its checkwords, and the joints
    are recorded ('joints', input samples) so a mark near one can be judged."""
    out = []
    for g in segs:
        q = (g.get("role") or "").upper().startswith("Q")
        if out and not q and not out[-1].get("_q") and float(g["fc_hz"]) == float(out[-1]["fc_hz"]):
            m = out[-1]; m["joints"] = m.get("joints", []) + [int(g["start"]) - int(g.get("settle_n") or 0)]
            m["joined"] = m.get("joined", [m["i"]]) + [g["i"]]; m["end"] = g["end"]
        else:
            out.append(dict(g, _q=q))
    return out


def look(iq_path, meta_path=None, rds=None, hd="auto", atsc3="auto", off_s=0.0, off_note=None, workdir=None, log=print, hd_max=4, atsc1="auto", channels=None, notch_mode="auto", atsc1_max_s=3.0, truth=None, latency_s=0.0):
    import wms as W
    mm, side = W.load_capture(iq_path, meta_path); fs = float(side["rate_hz"]); recs = []
    clk = SampleClock(side, off_s, phc_minus_realtime(side), truth=truth, latency_s=latency_s)
    base = {"tool": VERSION, "capture_id": side.get("capture_id"), "iq_name": os.path.basename(iq_path), "item": side.get("item"), "bench_state_id": side.get("bench_state_id"), "pins_cmd": side.get("pins_cmd"),
            "device": side.get("device"), "host": side.get("host"), "rate_hz": fs, "t_session_start": side.get("t_session_start"),
            "host_offset_s": off_s, "host_offset_note": off_note, "time_scale": "host REALTIME + host_offset_s (UTC); TAI = UTC + 37 s",
            "sample_clock": clk.how, "sample_clock_fit": clk.fit}
    log(f"  sample clock: {clk.how}; {clk.fit}")
    wd = workdir or tempfile.mkdtemp(prefix="tclook_", dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
    for seg in join_same_fc(side["segments"]):
        if (seg.get("role") or "").upper().startswith("Q"): continue
        fc = float(seg["fc_hz"]); a = int(seg["start"]) + int(W.SETTLE_S * fs); b = int(seg["end"])
        if seg.get("joined"): log(f"  {fc / 1e6:.3f} MHz: segments {seg['joined']} joined into one span of {(b - a) / fs:.1f} s")
        g = mem_gb()
        if g is not None and g < MEM_FLOOR_GB:
            recs.append(dict(base, kind="skipped", fc_hz=fc, why=f"memory {g:.2f} GB")); continue
        if 87.5e6 <= fc <= 108.5e6:
            import bbgad_rds as R, bbgad_hdradio as H
            look_x = W.iq(mm, a, min(b, a + (1 << 20)))
            half = 0.43 * fs - 110e3
            if rds is not None:                                         # [] = none; None = every channel over RDS_AUTO_DB
                sts = [f for f in rds if abs(f - fc) <= half]
            else:
                sts = [st for st, lvl in R.channel_levels(look_x, fs, fc) if lvl >= RDS_AUTO_DB and abs(st - fc) <= half]
            hds = [] if hd == "none" else [(st, lvl) for st, lvl in H.hd_stations(look_x, fs, fc) if abs(st - fc) <= half
                                           and (hd == "auto" or any(abs(st - f) < 50e3 for f in hd))]
            loc = H.locate_comb(look_x, fs) if hds or hd == "auto" else None
            if hd == "auto" and hd_max is not None:                    # the screen passes weak false positives: decode the strongest
                hds = sorted(hds, key=lambda t: -t[1])[:hd_max]
            del look_x
            for st in sorted(sts):
                t0 = time.monotonic(); r = dict(base, **look_rds(mm, a, b, fs, fc, st, clk), seg=seg.get("i"), joints=seg.get("joints"), fc_hz=fc, elapsed_s=None)
                r["elapsed_s"] = round(time.monotonic() - t0, 1); recs.append(r)
                log(f"  RDS {st / 1e6:.1f}: PI {r['pi']} {r['ps']!r} groups {r['n_groups']}/{r['groups_possible']}, CT {r['n_ct']} of "
                    f"{r['minute_edges_in_capture']} minute edges {[c['lateness_s'] for c in r['ct']]}, pilot lock {r.get('pilot_lock')}")
            for st, lvl in sorted(hds):
              for mode in (("off", "auto", "force") if notch_mode == "both" else (notch_mode,)):   # both: un-notched, the arm's rule, forced (an A/B on one capture; sb is
                                                                                                         # NOT in it: its notches remove ~31 % of the channel and kill HD alone, 06:08Z control)
                if mode == "force" and notch_mode == "both" and ((recs[-1].get("comb_notch") or {}).get("applied")): continue   # auto already notched
                t0 = time.monotonic(); r = dict(base, **look_hd(mm, a, b, fs, fc, st, lvl, clk, wd, loc=loc, notch_mode=mode), seg=seg.get("i"), joints=seg.get("joints"), fc_hz=fc)
                r["elapsed_s"] = round(time.monotonic() - t0, 1); recs.append(r)
                log(f"  HD {st / 1e6:.1f}: {r['sis_name']!r} PIDS {r['n_pids_ok']}/{r['n_pids']}, decoded {r['decoded']}, frames {r.get('n_frames')}, "
                    f"scatter {r.get('blk_scatter_us')} us, label lateness {r.get('label_lateness_s')} s, notch {mode} -> {(r.get('comb_notch') or {}).get('applied')}")
        else:
            import bbgad_atsc3 as A3
            if A3.tv_channel(fc) is None or (channels and A3.tv_channel(fc) not in channels): continue
            if (atsc1 == "auto" and fs >= 7e6) or atsc1 == "force":      # force: below 7 MS/s the channel's edges are cut; a test
                t0 = time.monotonic(); r = dict(base, **look_atsc1(mm, a, b, fs, fc, clk, max_s=atsc1_max_s), seg=seg.get("i")); r["elapsed_s"] = round(time.monotonic() - t0, 1)
                recs.append(r)
                log(f"  ATSC 1.0 ch{r['ch']}: field syncs {r.get('fields_found')}/{r['fields_possible']} heard {r.get('pn511_heard')} peak {r.get('sync_peak_median')} rx {r.get('rx_clock_ppm_from_syncs')} ppm, RS {r.get('rs')}, STT {r.get('n_stt')} "
                    f"lateness {[t['lateness_s'] for t in r.get('stt', [])]} {r.get('error', '')}")
            if atsc3 != "none":
                t0 = time.monotonic(); r = dict(base, **look_atsc3(mm, a, b, fs, fc, clk), seg=seg.get("i")); r["elapsed_s"] = round(time.monotonic() - t0, 1)
                recs.append(r)
                log(f"  ATSC 3.0 ch{r['ch']}: {r['n_bootstraps']} bootstraps, resid {r.get('resid_sd_ns')} ns, L1D {r.get('l1d_decoded')}/{r.get('l1_tried')}, "
                    f"label lateness {r.get('label_lateness_s')} s")
    return recs


def _selftest():
    """Through a FAKE bbgld capture: rdsct's synthetic FM station (a 4A group per minute whose END is ct_error after the minute),
    as int16 IQ with one X segment and a sidecar whose t_session_start is the synthetic t0.  The RDS look must find the station's
    PI, every clock-time group with its stated minute, and the lateness to within 1 ms of the truth (the host-clock path, with no
    watermark), and it must carry a stated host offset straight into the lateness."""
    import rdsct, wms as W
    fs = 2.4e6; ct_err = 0.0371
    x, truth, t0 = rdsct.synth(fs=fs, secs=70.0, f_off=-420e3, ct_error=ct_err, snr_db=30.0)
    wd = tempfile.mkdtemp(prefix="tclook_selftest_", dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
    try:
        s16 = np.empty(2 * x.size, np.int16); s16[0::2] = np.round(x.real * 8000); s16[1::2] = np.round(x.imag * 8000)
        iq = os.path.join(wd, "20261225T000000_airspy-SELFTEST_tc.cs16"); s16.tofile(iq); del s16
        fc = 101.1e6 + 420e3
        side = {"capture_id": "selftest:tc", "rate_hz": fs, "sample_type": "INT16_IQ", "iq_shared": True, "device": "airspy-SELFTEST",
                "t_session_start": t0, "segments": [{"i": 0, "role": "X-fm", "fc_hz": fc, "start": 0, "end": int(x.size)}]}
        meta = iq[:-5] + ".json"; json.dump(side, open(meta, "w"))
        try: mm, sd_ = W.load_capture(iq, meta)
        except Exception as e:
            print(f"  (wms.load_capture refused the fake sidecar: {type(e).__name__}: {e}); adjust the fake", flush=True); raise
        for off in (0.0, 1.5):
            recs = look(iq, meta, rds=[101.1e6], hd="none", atsc3="none", off_s=off, workdir=wd, log=lambda *a_: None)
            r = [r for r in recs if r["kind"] == "rds"][0]
            assert r["pi"] == "1234" and r["n_ct"] == len(truth) >= 1, (r["pi"], r["n_ct"], len(truth))
            for c, tr in zip(r["ct"], truth):
                late_true = tr["t_end"] - tr["utc_unix"] + off
                assert abs(c["lateness_s"] - late_true) < 1e-3, (c, late_true)
            print(f"  RDS look, host offset {off:+.1f} s: PI {r['pi']}, groups {r['n_groups']}/{r['groups_possible']}, CT {r['n_ct']} "
                  f"lateness {[c['lateness_s'] for c in r['ct']]} s (truth {[round(t['t_end'] - t['utc_unix'] + off, 4) for t in truth]}), "
                  f"pilot lock {r.get('pilot_lock')}", flush=True)
            assert r.get("pilot_lock", {}).get("n", 0) >= 100 and abs(r["pilot_lock"]["bit_vs_pilot16_ppm"]) < 0.05, r.get("pilot_lock")
        sample = """     remote           refid      st t when poll reach   delay   offset   jitter
===============================================================================
 162.159.200.123 10.146.8.4       3 8   53   64    7  82.0052 1484.481   8.9634
 3.134.129.152   129.6.15.32      2 8   53   64    7  67.9428 1482.822   5.9826
 50.116.42.84    32.142.238.110   2 8   50   64    0 102.2262 -9999.0   16.5952
 194.58.203.197  .PPS.            1 8   44   64    7 186.2409 1475.339   4.1691"""
        o, note = ntpq_offset(sample)
        assert abs(o - 1.482822) < 1e-9 and "3 peers" in note, (o, note)      # the unreachable peer (reach 0) is left out
        assert ntpq_offset("")[0] is None
        print(f"  ntpq parse: {note}", flush=True)
        # the sample clock: synthetic transfers whose callbacks come 3-12 ms after their last sample PLUS a queue that grows
        # 95 us/s (the 01:56Z census capture's signature), a receiver 4.2 ppm fast of the PHC, sample 0 0.29 s after the session
        # stamp, PHC 2.3 ms ahead of REALTIME: n -> UTC late by about the minimum latency, never by the queue
        rng = np.random.default_rng(3); fs_ = 6e6; T0 = 1798161960.0449; s0 = T0 + 0.29; pmr = 0.0023
        cnt = np.arange(1, 2001) * 65536.0; tt = cnt / (fs_ * (1 + 4.2e-6))
        phc = (s0 + pmr + tt + 0.003 + 95e-6 * tt + rng.uniform(0, 0.009, cnt.size)) * 1e9
        sd2 = {"rate_hz": fs_, "t_session_start": T0, "transfers": {"count_after": cnt.tolist(), "phc_ns": [int(v) for v in phc]}}
        ck = SampleClock(sd2, 1.4957, pmr)
        for n in (0, 3e7, 1.3e8):
            err = ck.utc(n) - (s0 + n / (fs_ * (1 + 4.2e-6)) + 1.4957)
            assert 0.0025 < err < 0.0040, (n, err)
        assert abs(ck.fit["sample0_minus_session_start_s"] - 0.2930) < 0.001 and abs(ck.fit["latency_growth_us_per_s"] - 95) < 15, ck.fit
        assert SampleClock(sd2, 0.0, None).fit is None                # no PHC read -> the stated fallback
        # delivery states and retune losses (2026-12-25, Caleb's latency page): latency 1.868 ms (LOW) for the first 3.7 s (as in the
        # restart captures, so whole HIGH bins fall inside segment 0, where k must still read 0), then
        # 2.435 ms (HIGH) but LOW again from 17 to 20 s (mid-segment, as in the restart captures), a +0.12 ms excursion from 9.0
        # to 9.5 s, 0-50 us jitter and a 2 % tail of +0.3 ms; 8192 samples lost at the retunes into the 3rd and 5th segments
        # (at the previous segment's END); PHC 5 ppm fast.  With latency_s = 1.868 ms the mapping must be right to 50 us
        # everywhere, HIGH or LOW, and the global intercept must miss the two losses.
        seg5 = [{"role": f"X{i}", "start": int(i * 3.25e7 + 131072), "end": int(i * 3.25e7 + 131072 + 3e7)} for i in range(5)]
        cnt5 = np.arange(1, 2481) * 65536.0
        def lost5(n): return 8192.0 * ((np.asarray(n) > seg5[1]["end"]).astype(float) + (np.asarray(n) > seg5[3]["end"]))
        def lat5(tt, high_first=False):
            hi = (tt > 3.7) & ~((tt > 17) & (tt < 20))
            if high_first: hi = tt < 3.0
            return (np.where(hi, 2.435e-3, 1.868e-3) + np.where((tt > 9.0) & (tt < 9.5), 1.2e-4, 0.0) + rng.uniform(0, 5e-5, tt.size)
                    + (rng.random(tt.size) < 0.02) * 3e-4)
        tt5 = (cnt5 + lost5(cnt5)) / fs_
        def side5(L): return {"rate_hz": fs_, "t_session_start": T0, "segments": seg5,
                              "transfers": {"count_after": cnt5.tolist(), "phc_ns": [int(v) for v in (s0 + pmr + tt5 * (1 + 5e-6) + L) * 1e9]}}
        sd5 = side5(lat5(tt5)); c5 = SampleClock(sd5, 1.4957, pmr, latency_s=1.868e-3)   # the synthetic's LOW floor is 1.868 + jitter
        st5 = c5.fit["states"]
        assert st5["used"] and [r["k"] for r in st5["segments"]] == [0, 0, 1, 1, 2], st5
        assert st5["segments"][0]["high_bins"] >= 2 and 0 < st5["segments"][3]["high_bins"] < st5["segments"][3]["bins"], st5   # seg 0 ends HIGH; seg 3 is mixed
        for n in [1e5, 2.8e7, 3.0e7, 6.3e7, 6.6e7, 1.05e8, 1.1e8, 1.18e8, 1.3e8, 1.55e8]:   # LOW, HIGH, excursion, mixed, after each loss
            true = s0 + (n + float(lost5(n))) / fs_ * (1 + 5e-6) + 1.4957
            assert abs(c5.utc(n) - true) < 5e-5, (n, c5.utc(n) - true, st5)
        n4 = 0.5 * (seg5[4]["start"] + seg5[4]["end"])
        glob4 = c5.fit["p0_ns"] / 1e9 + c5.fit["a_s"] + n4 / fs_ - 1.868e-3 - pmr + 1.4957
        assert c5.utc(n4) - glob4 > 0.0025, "the global intercept must miss the two losses"
        c5b = SampleClock(side5(lat5(tt5, high_first=True)), 1.4957, pmr)       # HIGH first, LOW later: the reference is wrong -> refused
        assert c5b.fit["states"]["used"] is False and not getattr(c5b, "seg_ends", None), c5b.fit["states"]
        print(f"  delivery states: quanta {[r['k'] for r in st5['segments']]}, HIGH bins {[r['high_bins'] for r in st5['segments']]}, "
              f"drift {st5['drift_us_per_s']} us/s; HIGH-first reference refused ({c5b.fit['states']['why'][0][:40]}...)", flush=True)
        # truth: PHC - UTC = -1.470360 s exactly; NTP says -1.487 (17 ms off, as on TimeHat 12-25); the mapping must follow truth
        tp0 = ck.fit["p0_ns"] / 1e9 + ck.fit["a_s"]; tts = np.arange(tp0 - 10, tp0 + 120, 1.0) + 0.5296
        ttr = (tts, np.full(tts.size, -0.470360))
        ct = SampleClock(sd2, 1.4957, pmr, truth=ttr)
        assert ct.truth is not None and ct.fit["truth"]["k_s"] == -1, ct.fit["truth"]
        want = (tp0 + 600000 / sd2["rate_hz"]) + 1.470360
        assert abs(ct.utc(600000) - want) < 1e-9, (ct.utc(600000), want)
        cbad = SampleClock(sd2, 1.4957 + 0.45, pmr, truth=ttr)       # NTP 0.45 s off a whole second: refused, NTP path kept
        assert cbad.truth is None and cbad.fit["truth"]["used"] is False
        cfar = SampleClock(sd2, 1.4957, pmr, truth=(tts + 5000, ttr[1]))   # no edges near the capture: refused
        assert cfar.truth is None
        print("  truth: whole second from NTP, fraction from the PPS; refused when NTP is 0.45 s off or the edges are elsewhere", flush=True)
        print(f"  sample clock: {ck.fit}", flush=True)
        # the ATSC 1.0 wrapper on noise at 10 MS/s: no field syncs, no STT, and no exception escapes
        nz = (np.random.default_rng(5).normal(size=(2, int(1e7))) * 300).astype(np.int16)
        iq2 = os.path.join(wd, "20261225T000100_airspy-SELFTEST_tc-psip.cs16"); np.stack([nz[0], nz[1]], 1).ravel().tofile(iq2); del nz
        meta2 = iq2[:-5] + ".json"
        json.dump({"capture_id": "selftest:psip", "rate_hz": 1e7, "sample_type": "INT16_IQ", "device": "airspy-SELFTEST", "t_session_start": 1.8e9,
                   "segments": [{"i": 0, "role": "X-ch31", "fc_hz": 575e6, "start": 0, "end": int(1e7)}]}, open(meta2, "w"))
        r1 = [r for r in look(iq2, meta2, atsc3="none", workdir=wd, log=lambda *a_: None) if r["kind"] == "atsc1"]
        assert len(r1) == 1 and r1[0]["ch"] == 31 and not r1[0].get("n_stt") and r1[0]["pn511_heard"] is False, r1
        print(f"  ATSC 1.0 on noise: {({k: r1[0].get(k) for k in ('ch', 'fields_found', 'fields_possible', 'pn511_heard', 'sync_peak_median', 'n_stt', 'error')})}", flush=True)
        jj = join_same_fc([{"i": 0, "role": "Q", "fc_hz": 30e6, "start": 10, "end": 100},
                           {"i": 1, "role": "X-a", "fc_hz": 90e6, "start": 110, "end": 200, "settle_n": 10},
                           {"i": 2, "role": "X-b", "fc_hz": 90e6, "start": 210, "end": 300, "settle_n": 10},
                           {"i": 3, "role": "X-c", "fc_hz": 95e6, "start": 310, "end": 400, "settle_n": 10}])
        assert [(g["i"], g["start"], g["end"], g.get("joined"), g.get("joints")) for g in jj] == \
            [(0, 10, 100, None, None), (1, 110, 300, [1, 2], [200]), (3, 310, 400, None, None)], jj
        print("selftest PASS", flush=True)
    finally:
        for fn in os.listdir(wd): os.remove(os.path.join(wd, fn))
        os.rmdir(wd)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--iq"); ap.add_argument("--meta")
    ap.add_argument("--rds", help="comma-separated MHz to decode, or none (default: every channel >= 10 dB over the band median)")
    ap.add_argument("--hd", default="auto", help="auto (every station that screens), none, or comma-separated MHz")
    ap.add_argument("--hd-max", type=int, default=4, help="with --hd auto, decode only the N stations that screen strongest")
    ap.add_argument("--atsc3", default="auto", choices=("auto", "none"))
    ap.add_argument("--notch", default="auto", choices=("auto", "force", "off", "sb", "both"), help="HD comb notch: the arm's rule, always, never, always plus the PM sideband families (sb; destroys HD by itself), or both (off, auto, force unless auto notched)")
    ap.add_argument("--sb-hz", default="12000,24000", help="comb PM sideband offsets for --notch sb, Hz (TimeHat's i226 at adj 0: 12000,24000)")
    ap.add_argument("--atsc1", default="auto", choices=("auto", "none", "force"), help="PSIP STT and field syncs (auto: when fs >= 7 MS/s)")
    ap.add_argument("--latency-ms", type=float, default=0.0, help="the receiver's LOW-state delivery latency, subtracted from every stamp-derived time; 0 (default) leaves them late by it.  it must be LOW's 10th percentile, the reference's own convention: Airspy Mini 2E9C7DD7 on TimeHat 1.856 ms at 2.4 GHz [M, Caleb] (1.868 is the median); other Minis [D] (docs/measurements/2026-12-25-airspy-mini-delivery-latency-follows-the-cpu-clock.md)")
    ap.add_argument("--truth", help="truthlog CSV of a GNSS PPS on the PHC: PHC -> UTC through it (NTP only for the whole second)")
    ap.add_argument("--atsc1-max-s", type=float, default=3.0, help="ATSC 1.0 span per channel (s); about 4 min of Pi 5 per second at 6 MS/s")
    ap.add_argument("--channels", help="comma-separated TV channels to look at (default: every TV segment)")
    ap.add_argument("--host-offset-s", type=float, default=0.0, help="add to host REALTIME to get UTC (state its source in --host-offset-note)")
    ap.add_argument("--host-offset-note"); ap.add_argument("--host-offset-ntpq", action="store_true",
                                                         help="take the host offset from ntpq -pn now (median of reachable peers)")
    ap.add_argument("--out"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest: return _selftest()
    if not a.iq: ap.error("--iq is required (or --selftest)")
    global SB_HZ; SB_HZ = tuple(float(v) for v in a.sb_hz.split(","))
    rds = None if not a.rds else ([] if a.rds == "none" else [float(v) * 1e6 for v in a.rds.split(",")])
    hd = a.hd if a.hd in ("auto", "none") else [float(v) * 1e6 for v in a.hd.split(",")]
    off, note = a.host_offset_s, a.host_offset_note
    if a.host_offset_ntpq:
        off, note = ntpq_offset()
        if off is None: sys.exit(f"--host-offset-ntpq: {note}")
    print(f"host offset {off:+.4f} s ({note})", flush=True)
    recs = look(a.iq, a.meta, rds=rds, hd=hd, atsc3=a.atsc3, off_s=off, off_note=note, hd_max=a.hd_max, atsc1=a.atsc1,
                channels=([int(c) for c in a.channels.split(",")] if a.channels else None), notch_mode=a.notch, atsc1_max_s=a.atsc1_max_s,
                truth=(load_truth(a.truth) if a.truth else None), latency_s=a.latency_ms / 1e3)
    fh = open(a.out, "a") if a.out else sys.stdout
    for r in recs: fh.write(json.dumps(r, default=str) + "\n")
    if a.out: fh.close()


if __name__ == "__main__":
    main()
