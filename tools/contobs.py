#!/usr/bin/env python3
"""contobs -- CONTINUOUS observation of one ATSC channel on one dedicated RTL-SDR (Step 1 prototype, the lead, 2026-10-11).

WHY.  The pn511 arm observes each channel for a ~2 s segment per 30 s slot across three channels: the radio is idle ~99 % of
the time, the clock has to bridge every gap (the sigma_y*T0 term of docs/design/oscillator-need-and-the-soop-floor.md) and
the pilot carrier cannot be tracked from one segment to the next (a gap can hide a cycle).  This holds ONE tune with no
retune and no gap, and reduces every second live to what the continuous-observation questions need:

  fields.jsonl   EVERY PN511 field sync (~41/s): global sample index (sub-sample, windowed-sinc on the complex corr), sigma,
  + fields_l4.c64  and j0; fields_l<K>.c64 keeps the 2K+1 complex correlation lags from j0 (v6: K=4; v5 wrote fields.c64 at K=8 --
                 renamed so a reader that hard-codes 17 lags fails instead of re-rowing), so any estimator can be rerun offline
  edges.jsonl    every PPS edge (2/s, SDP0 is a 50 % square): predicted global index; edges.f32 holds the |x|^2 window
  + edges.f32    of 2*WE samples around it, float32 -- edge timing is done OFFLINE from the windows
  pilot500.c64   (v6) the pilot mixed to DC by its MEASURED baseband offset (meta pilot_mix_hz), averaged over DEC samples (4 kHz),
                 then by a phase-continuous INTEGER NCO tracking the residual, then averaged over DEC2: 500 Hz complex64, contiguous
                 from global sample 0.  Each chunks.jsonl row carries the NCO's exact accumulator at the chunk start (nco_acc) and
                 its step (nco_step); reconstruct the pilot phase with pilot_phase(), never by unwrapping pilot500.c64 alone.
                 (v5 wrote pilot.c64 at 4 kHz with no NCO: 2.7 GB/day.  The rename makes an old loader fail loudly.)
  ties.jsonl     (v6) the PHC tie of every HF epoch, computed live by contobs_tie in a worker process (Survey's tie5)
  chunks.jsonl   one row per CHUNK: global index, host time of its first buffer, ADC peak/rms, processing time, queue depth
  raw/           one CHUNK of raw uint8 IQ per --raw-every-s of stream (retain a sample of the raw, always)
  epochs/        the full raw of a SAMPLE of HF epochs (v6: 1 per --epoch-keep-early-s for the first 24 h, then 1 per
                 --epoch-keep-s), so the live tie rows can be checked against tie5 offline
  meta.json      the operating point read back from the device, pins, tool sha256

THE TIMESTAMP IS IN THE SAMPLES.  There is no host timestamp on an RTL-SDR; global sample index is the time axis, and the
PPS edges (the PHC) and the PN511 fields (the transmitter) are both placed on it.  A USB drop is invisible to the sample
counter -- it shows as a PPS edge jumping by the lost count, and as host time running ahead of index/rate in chunks.jsonl
(both checked offline; a live 'drop' event is written when the host-time residual's floor steps by > 20 ms, followed by a
'drop_verdict' from the PN511 field grid, the sample-count witness host time cannot fake).

Holds the radio's lock (radiolock) for the whole run; touches NO pin (read-only pin dump into meta.json).

  contobs.py --serial BBG0 --chan 33 --gain 22.9 --hours 12 --out ~/contobs/run1
  contobs.py --selftest
Stop: SIGTERM/SIGINT, or touch <out>/STOP.
"""
import argparse, ctypes, hashlib, json, os, queue, shutil, signal, sys, threading, time
import numpy as np
sys.path.insert(0, os.path.expanduser("~/tools")); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pn511_core as P

FS = 2048000
BUFLEN = 262144                 # bytes per USB callback = 131072 samples, 64 ms
NBUF = 32                       # libusb buffers in flight (~2 s): absorbs the multi-second processing stalls seen on both hosts (run2: no drop with 32), and bounds where a retune lands
CHUNK = 8 * BUFLEN // 2         # 1,048,576 samples, 0.512 s
OV = 4096                       # overlap carried between chunks (correlator + edge windows)
NF = 1 << 21                    # correlation FFT length >= CHUNK + OV + len(ref)
DEC = 512                       # pilot decimation: 4 kHz (run5; at 2 kHz a -3.3 ppm dongle put the pilot on the boxcar's first null -- Survey)
W = 64                          # field search half-window, samples (31 us)
EX = 6                          # lags either side of the peak excluded from the field's noise estimate
CAND_FRAC, CAND_SPAN = 0.3, 3    # path candidates: local maxima >= 0.3 of the top within +-3 lags (Survey's reclass rule)
FAR, FAR_RUN = 1.0, 20           # samples off the prediction; that many in a row = a whole-train delay step
HF_FC, HF_GAIN = 30.048e6, 19.7  # the epoch tune (bbgld's, where comb and PPS are strong on every dongle here)
WE = 256                        # PPS edge window half-width, samples (125 us)
STEP = P.FIELD_T * FS           # samples per field (nominal)
RAW_EVERY_S = 3600.0            # one raw chunk per hour of stream (v6; was every ~10 min, 290 MB/day)
FORMAT = "contobs6"             # v6 (2026-10-18, the lead): STANDING runs.  Disk was the blocker -- run5 wrote ~17 GB/day/host
                                # (epochs/ 4.1 G + pilot.c64 1.3 G in 8.25 h) against ~6 GB free per host.  v6: the HF tie is
                                # computed LIVE (contobs_tie, a worker process) and the epoch raw kept 1 in K; the pilot is
                                # tracked by an integer NCO and written at 500 Hz (pilot500.c64); fields.c64 keeps +-KEEP_LAGS.
DEC2 = 8                        # second pilot decimation: 4 kHz -> 500 Hz
NCO_BITS = 32                   # NCO phase accumulator: cycles * 2^32 at 4 kHz.  INTEGER, logged exactly per chunk (Survey)
NCO_EVERY = 64                  # UHF chunks (~33 s) per NCO update: a narrow loop that cannot chase field sync or fades
KEEP_LAGS = 4                   # complex correlation lags kept either side of each field in fields.c64 (v5: 8; Survey: tie5/tt5
                                # never read it)
MIN_FREE_GB = 2.0               # disk guard: stop cleanly below this much free space on the output filesystem (ALL writers)
MAX_USED_FRAC = 0.78            # ...or at/above this USED fraction, measured as bbgld's budget_pass measures it (f_blocks - f_bavail)
                                # / f_blocks. bbgld evicts its OLDEST kept raw above --disk-budget (0.80), so a floor below the
                                # budget would make every contobs byte cost a kept raw sample (Hardy's review B1, 2026-10-20).
ACQ_S = 8.0                     # PPS acquisition fold length
PPS_MIN_SIGMA = 8.0             # a 201-period x 64k-phase search reaches ~6-7 sigma on NOISE (two trials, 30 ppm apart)
PPS_RETRY_S = 600.0             # back-off after a failed acquisition


def pilot_offset(x, f0_nom, span=15e3):
    """Where the pilot actually is at baseband: peak of a 2^20-point spectrum within +-span of the nominal offset.  A dongle
    clock error eps moves it by ~-eps*f_pilot (BBG2: -3.31 ppm -> +1.93 kHz at 584 MHz), so mixing by the NOMINAL offset
    loses it.  Returns (offset_hz, dB over the window median)."""
    n = 1 << 20; X = np.abs(np.fft.fft(x[:n] * np.hanning(n).astype(np.float32))) ** 2; f = np.fft.fftfreq(n, 1 / FS)
    w = np.abs(f - f0_nom) <= span; i = np.nonzero(w)[0][int(np.argmax(X[w]))]
    y0, y1, y2 = np.log(X[i - 1] + 1e-30), np.log(X[i] + 1e-30), np.log(X[i + 1] + 1e-30); d = y0 - 2 * y1 + y2
    di = 0.5 * (y0 - y2) / d if d else 0.0
    return float(f[i] + di * FS / n), float(10 * np.log10(X[i] / np.median(X[w])))


def subsample(c, j, K=8, up=64):
    """Peak of |c| to ~1/100 sample by windowed-sinc interpolation of the COMPLEX correlation (it is band-limited to
    +-0.45 fs, inside Nyquist).  Replaces a parabola on |c|, which was biased by up to ~0.3 sample toward integer lags on
    run1 (Survey, from the pilot, 2026-10-12) and 0.04 in the selftest."""
    lo, hi = max(j - K, 0), min(j + K + 1, c.size)
    k = np.arange(lo, hi); u = j + np.arange(-int(0.6 * up), int(0.6 * up) + 1) / up   # +-0.6 sample, NOT +-1: with two paths
    # 2.1 samples apart a +-1 search slid onto the merged slope toward the stronger path and the lock walked across (selftest)
    D = u[:, None] - k[None, :]
    cu = (np.sinc(D) * 0.5 * (1 + np.cos(np.pi * np.clip(D / (K + 1), -1, 1)))) @ c[lo:hi]
    m = np.abs(cu); i = int(np.argmax(m))
    if 0 < i < m.size - 1:
        d = m[i - 1] - 2 * m[i] + m[i + 1]; di = 0.5 * (m[i - 1] - m[i + 1]) / d if d else 0.0
    else: di = 0.0
    return float(u[i] + di / up)


def s_ok(seg, top, thresh=8.0):
    """Is the window's top peak a detection (same local MAD statistic as the field sigma)?"""
    far = np.abs(np.arange(seg.size) - top) > EX
    med = float(np.median(seg[far])); mad = float(np.median(np.abs(seg[far] - med))) * 1.4826 + 1e-12
    return (float(seg[top]) - med) / mad >= thresh


def candidates(mag, top):
    """Local maxima of mag >= CAND_FRAC*mag[top] within +-CAND_SPAN of top, in delay order (earliest first)."""
    lo, hi = max(top - CAND_SPAN, 1), min(top + CAND_SPAN, mag.size - 2)
    c = [k for k in range(lo, hi + 1) if mag[k] >= mag[k - 1] and mag[k] >= mag[k + 1] and mag[k] >= CAND_FRAC * mag[top]]
    return c or [top]


DROP_SKIP = 16                  # chunks (~8 s) of host-time residual never used: the startup burst out of the libusb queue
DROP_WIN = 32                   # chunks per comparison: floor of the newer half vs floor of the older half
DROP_MS = 20.0                  # a floor step above this is reported
DROP_CHECK = 4                  # chunks (~2 s) after a report before the field-grid verdict: time to lose and re-acquire
LOSS_MIN = 16.0                 # samples off the grid that count as a loss.  NOT 4 (Survey's review on real data): NewHat run5's
                                # delay_step re-acquisitions landed +5.37 and +7.35 samples off the old grid, and a real loss also
                                # looks like a re-acquisition, so magnitude is the only discriminator.  Blind to 32/49566 of residues
DROP_MIN_FIELDS = 20            # fields beyond LOSS_MIN needed for 'samples_lost'
DROP_SCHEMA = 1                 # drop_verdict schema (cmc5: host_time_only no break; samples_lost: segment ends at g_last_on and
                                # resumes at g_first_off; unverified_* break)


class DropDetector:
    """Host time ahead of the sample count.  Delayed-then-bursting callbacks raise the residual TEMPORARILY; lost samples
    raise its FLOOR for good -- so compare the floor (min over 16 chunks) with the floor 16 chunks earlier.  run3's
    per-chunk step test fired 244 times on one loss, mostly on the catch-up burst.

    FALSE DROP AT 15.9 s (Survey, 2026-10-13): every run reported a ~512 ms drop at n0 = 31 * CHUNK -- ch19, ch24 and both
    wander1 dongles, at the same sample count.  31 is the FIRST chunk at which a 32-entry window can fire, and its older
    half held the startup burst out of the 32-buffer libusb queue; the PN511 field grid was continuous across it in all
    four runs (residual 0.1-0.7 sample, a real 0.51 s loss being ~0.15 field off the grid).  So the first DROP_SKIP chunks
    are never compared, and t_ref is anchored on the first chunk AFTER them."""
    def __init__(self, fs=None, chunk=None, skip=DROP_SKIP):
        self.fs, self.chunk, self.skip = fs or FS, chunk or CHUNK, skip
        self.t_ref, self.hist, self.last = None, [], -10 ** 9

    def feed(self, n0, t_first):
        ci = n0 // self.chunk
        if ci < self.skip: return None
        if self.t_ref is None: self.t_ref = t_first - n0 / self.fs
        self.hist.append(t_first - (self.t_ref + n0 / self.fs)); self.hist = self.hist[-DROP_WIN:]
        if len(self.hist) < DROP_WIN or ci - self.last <= DROP_WIN: return None
        h = DROP_WIN // 2; jump = min(self.hist[h:]) - min(self.hist[:h])
        if jump * 1e3 <= DROP_MS: return None
        self.last = ci
        return {"ev": "drop", "n0": n0, "ms": round(jump * 1e3, 1), "samples_est": int(round(jump * self.fs))}



def tie_gate(row):
    """The live tie's gate: chunks within 5 ns of a line, line residual <= 0.05 rad, and d0 refined INSIDE its grid (Survey,
    2026-10-18: a d0 peaked at the grid edge is a plausible wrong value with no other tell)."""
    return bool(max(abs(v) for v in row["chunk_dev_ns"]) <= 5 and row["rms_rad"] <= 0.05 and not row.get("d0_edge"))

class Proc:
    """Everything that turns a chunk into records.  No hardware, so the selftest drives it with synthetic chunks."""
    def __init__(self, out, fc, pilot_hz, ref, write=True, uhf_pps=True, keep_lags=KEEP_LAGS, tie=None, raw_every_s=RAW_EVERY_S,
                 min_free_gb=MIN_FREE_GB, max_used_frac=MAX_USED_FRAC):
        self.out, self.write, self.uhf_pps, self.kl = out, write, uhf_pps, keep_lags
        self.tie = tie or {}                                      # fc, eps0_ppm, pilot_hz, s, keep_early_s, keep_s, early_for_s, pool
        self.raw_every = max(1, int(round(raw_every_s * FS / CHUNK))); self.min_free = min_free_gb * 1e9; self.stop_reason = None
        self.max_used = max_used_frac
        self.nco_acc, self.nco_step = 0, 0; self.nco_buf = []; self.pilot_hz = pilot_hz
        self.ties_pending = []; self.epn = 0; self.ep_keep = False; self.ep_keep_next = 0
        self.ref = ref.astype(np.complex64); self.conjR = np.conj(np.fft.fft(ref, NF))
        self.f0 = pilot_hz - fc                                   # pilot at baseband, nominal
        k = np.arange(CHUNK)
        self.mix = np.exp(-2j * np.pi * self.f0 * k / FS).astype(np.complex64)
        self.dcyc = (self.f0 * CHUNK / FS) % 1.0; self.cyc = 0.0
        self.n0 = 0; self.xtail = np.zeros(OV, np.complex64); self.etail = np.zeros(OV, np.float32)
        self.fpred = None; self.fmiss = 0; self.fstep = STEP; self.gprev = None; self.nfar = 0; self.good = []
        self.wit_good, self.wit_epoch, self.drops = [], [], []   # field-grid witness for drop reports: good g, epoch relocks
        self.startup_at = (DROP_SKIP + DROP_WIN) * CHUNK          # one-off verdict on the span the DropDetector cannot see
        self.trans = []; self.mode = "uhf"; self.ep = []; self.relock = False
        self.acq = []; self.epred = None; self.pps_next = 0; self.half = FS / 2.0; self.ek = 0; self.ewin = []
        self.rec = {"fields": [], "edges": [], "chunks": [], "events": [], "ties": []}
        self.pilot = []; self.edgebuf = []
        if write:
            os.makedirs(os.path.join(out, "raw"), exist_ok=True)
            self.fh = {n: open(os.path.join(out, n + ".jsonl"), "a") for n in ("fields", "edges", "chunks", "events", "ties")}
            self.fp = open(os.path.join(out, "pilot500.c64"), "ab"); self.fe = open(os.path.join(out, "edges.f32"), "ab")
            self.ff = open(os.path.join(out, f"fields_l{keep_lags}.c64"), "ab")   # the lag count IN THE NAME (Caleb, 10-18): foldamp/
            # oos/slope read fields.c64 as reshape(-1,17), which SILENTLY re-rows a +-4 file whenever its row count is a multiple of 17

    def emit(self, kind, row):
        line = json.dumps(row)                    # serialise in the selftest too: a numpy scalar in a row killed the first live run
        if self.write: self.fh[kind].write(line + "\n")
        else: self.rec[kind].append(row)

    # ---- PN511 field syncs ------------------------------------------------------------------------------------------
    def fields(self, xx, base, mode="uhf"):
        """Acquire with one full FFT correlation; then correlate DIRECTLY over +-W lags at each predicted field (~400x less
        work than the full-chunk FFT, which ran at 2x real time on a Pi 5).  sigma = peak over the median of the window's lags
        outside +-EX of the peak (MAD-scaled).

        CONSISTENT-PATH PICKER (run3, 2026-10-12).  At FoB1 ch33 arrives on two paths 2.11 samples (1.031 us) apart, within
        1 dB of each other in half the fields (Survey), so an argmax picks a path by coin toss.  Candidates are the local
        maxima >= CAND_FRAC of the top within +-CAND_SPAN lags of it.  ACQUISITION locks the EARLIEST candidate (assumed the
        direct path -- an assumption, recorded); TRACKING takes the candidate NEAREST the prediction, never the highest.
        A field more than FAR samples off the prediction is logged (far=1) and does not move the prediction; FAR_RUN of them
        in a row is a whole-train delay step -- a possible transmitter switch (WMAQ main->aux is up to ~8 us) -- logged as an
        event, and the lock re-acquires on the earliest candidate.

        Outside UHF (an HF epoch, or a chunk straddling a retune) the prediction is carried forward by the measured field
        step and nothing is searched, so an epoch neither loses the lock nor counts misses."""
        end = self.n0 + CHUNK; L = self.ref.size
        if mode != "uhf":
            if self.fpred is not None:
                if len(self.good) >= 50:                     # bridge the gap on a FITTED step: the running estimate is
                    gg = np.array(self.good[-400:])           # noisy enough to put ~0.4 sample of error into a 6 s gap
                    self.fstep = float(np.polyfit(np.round((gg - gg[0]) / self.fstep), gg, 1)[0]); self.good = []
                while self.fpred + W + L < end: self.fpred += self.fstep
            return
        if self.fpred is None:
            mag = np.abs(np.fft.ifft(np.fft.fft(xx, NF) * self.conjR)[:xx.size])
            med = float(np.median(mag)); mad = float(np.median(np.abs(mag - med))) * 1.4826 + 1e-12
            k = OV + int(np.argmax(mag[OV:]))
            if float(mag[k] - med) / mad < 12.0: return
            c = candidates(mag, k); k = c[0]                         # the EARLIEST path
            self.fpred = float(base + k); self.gprev = None; self.nfar = 0
            self.emit("events", {"ev": "field_acquire", "g": self.fpred, "sigma": round(float(mag[k] - med) / mad, 1), "ncand": len(c),
                                 "rule": "earliest candidate"})
        while self.fpred + W + L < end:
            loc = int(round(self.fpred)) - base
            if loc - W < 0: self.fpred += self.fstep; continue
            cc = np.correlate(xx[loc - W: loc + W + L], self.ref, "valid"); seg = np.abs(cc)
            top = int(np.argmax(seg)); c = candidates(seg, top)
            relock = self.relock and s_ok(seg, top)
            if relock: j = c[0]       # first field after an epoch: EARLIEST path again (a retune moves the sample count ~2 us,
            else: j = min(c, key=lambda q: abs(q - W - (self.fpred - round(self.fpred))))   # farther than the path spacing)
            far = np.abs(np.arange(seg.size) - j) > EX
            med = float(np.median(seg[far])); mad = float(np.median(np.abs(seg[far] - med))) * 1.4826 + 1e-12
            s = (float(seg[j]) - med) / mad
            g = base + loc - W + subsample(cc, j)
            KL = self.kl; j0 = max(j - KL, 0); lags = np.zeros(2 * KL + 1, np.complex64); lags[:min(cc.size, j + KL + 1) - j0] = cc[j0:j + KL + 1]
            row = {"g": round(g, 4), "s": round(s, 1), "j0": base + loc - W + j0}
            if j != top: row["alt"] = 1
            if len(c) > 1: row["rdb"] = round(20 * float(np.log10((seg[c[0]] + 1e-12) / (seg[c[-1]] + 1e-12))), 2)
            off = g - self.fpred
            if relock:
                self.relock = False; self.nfar = 0; self.wit_epoch.append(g)
                self.emit("events", {"ev": "epoch_shift", "g": round(g, 3), "off_samples": round(off, 3), "off_ns": round(off / FS * 1e9, 1),
                                     "ncand": len(c), "note": "field train across the epoch: the retunes' sample-count shift (cf. bbgld closure)"})
                row["relock"] = 1; self.emit("fields", row)
                if self.write: self.ff.write(lags.tobytes())
                self.gprev = None; self.good = []; self.fpred = g + self.fstep; self.fmiss = 0; continue
            if abs(off) > FAR and s >= 8.0:
                row["far"] = 1; self.nfar += 1
                if self.nfar >= FAR_RUN:
                    self.emit("events", {"ev": "delay_step", "g": round(g, 1), "off_samples": round(off, 2),
                                         "note": "whole-train step: possible transmitter switch; re-acquiring on the earliest path"})
                    self.fpred = None; self.nfar = 0
                    self.emit("fields", row)
                    if self.write: self.ff.write(lags.tobytes())
                    return
            else: self.nfar = 0
            self.emit("fields", row)
            if self.write: self.ff.write(lags.tobytes())
            if s >= 8.0 and "far" not in row:
                if self.gprev is not None:
                    nfld = round((g - self.gprev) / self.fstep)
                    if 1 <= nfld <= 4: self.fstep += 0.02 * ((g - self.gprev) / nfld - self.fstep)
                self.gprev = g; self.fpred = g + self.fstep; self.fmiss = 0; self.good.append(g); self.wit_good.append(g)
                if len(self.good) > 2000: self.good = self.good[-400:]
            else:
                self.fpred += self.fstep; self.fmiss += 1
                if self.fmiss >= 40:
                    self.emit("events", {"ev": "field_lost", "g": round(g, 1)}); self.fpred = None; self.fmiss = 0; return

    # ---- PPS edges ---------------------------------------------------------------------------------------------------
    def acquire_pps(self):
        """Fold the 16x-decimated envelope at the DONGLE's half-second (period searched +-100 ppm), as pps_sigma does,
        but return WHERE the edge is.  Returns (sigma, global index of an edge, half-period in samples).
        HAZARD: the period search will lock onto ANY periodic structure in the envelope -- a synthetic PN511 burst train did
        it at 24.5 sigma with no PPS present -- so a hit is a candidate; the edge windows that follow are the evidence."""
        e = np.concatenate([a for _, a in self.acq]); g0 = self.acq[0][0]
        e = e - np.median(e); t = np.arange(e.size, dtype=np.float64); best = (0.0, None, None)
        for d in np.linspace(-100e-6, 100e-6, 201):
            half = (FS / 16 / 2.0) * (1 + d); nb = int(half)
            ph = np.clip((t % half).astype(np.int64), 0, nb - 1)
            prof = np.bincount(ph, weights=e, minlength=nb)[:nb] / np.maximum(np.bincount(ph, minlength=nb)[:nb], 1)
            med = np.median(prof); mad = np.median(np.abs(prof - med)) * 1.4826 or 1e-30
            j = int(np.argmax(prof)); s = float((prof[j] - med) / mad)
            if s > best[0]: best = (s, g0 + 16 * j + 8, half * 16)
        return best

    def edges(self, ee, base):
        end = self.n0 + CHUNK
        if self.epred is None:
            if self.n0 < max(FS, self.pps_next): return               # skip the first second; honour the back-off
            m = (ee.size - OV) // 16 * 16
            self.acq.append((self.n0, ee[OV:OV + m].reshape(-1, 16).mean(1)))
            if len(self.acq) * CHUNK < ACQ_S * FS: return
            s, g, half = self.acquire_pps(); self.acq = []
            self.emit("events", {"ev": "pps_acquire", "sigma": round(s, 1), "g": g, "half": half})
            if s < PPS_MIN_SIGMA or g is None:              # back off: the search costs ~6 s of CPU, and a PPS that is absent at
                self.pps_next = self.n0 + PPS_RETRY_S * FS    # this tune (NewHat BBG0 at UHF, 2026-10-11) stays absent
                self.emit("events", {"ev": "pps_weak", "sigma": round(s, 1), "retry_g": self.pps_next}); return
            self.half = half; self.epred = float(g)
            while self.epred < base + WE: self.epred += self.half
        while self.epred + WE < end:
            loc = int(round(self.epred)) - base
            if loc - WE >= 0:
                win = ee[loc - WE: loc + WE].astype(np.float32)
                self.emit("edges", {"k": self.ek, "g": round(self.epred, 2), "gi": base + loc - WE})
                if self.write: self.fe.write(win.tobytes())
                else: self.edgebuf.append(win)
                self.ewin.append(win); self.ek += 1
                if len(self.ewin) >= 16: self.retrack()
            self.epred += self.half

    def retrack(self):
        """Re-centre on the mean of the last 16 windows -- only when it is prominent, so noise cannot walk it off."""
        m = np.mean(self.ewin, axis=0); self.ewin = []
        sm = np.convolve(m, np.ones(8) / 8, "same"); med = np.median(sm); mad = np.median(np.abs(sm - med)) * 1.4826 or 1e-30
        j = int(np.argmax(sm)); prom = float((sm[j] - med) / mad); off = j - WE
        if prom >= 6.0 and abs(off) > 2:
            self.epred += off; self.half += off / 16.0
            self.emit("events", {"ev": "pps_retrack", "off": off, "prom": round(prom, 1), "half": round(self.half, 3)})

    # ---- tune state and HF epochs -----------------------------------------------------------------------------------
    def schedule(self, kind, lo, hi):
        """A retune to `kind` ('hf' or 'uhf') took effect somewhere in stream samples [lo, hi).  The caller knows lo exactly
        (samples consumed + queued when it issued the command) and bounds hi by the USB queue depth."""
        self.trans.append((kind, int(lo), int(hi)))
        self.emit("events", {"ev": "transition", "to": kind, "lo": int(lo), "hi": int(hi)})

    def classify(self, pp):
        """uhf / hf / mixed from the STREAM POSITION against the scheduled transitions -- NOT from the signal: on run3's first
        trial the pilot-power test called every HF chunk 'uhf', because at 30 MHz the comb is so strong that its leakage
        into the 2 kHz pilot filter rivals the real pilot at UHF.  pp is still recorded per chunk as a diagnostic."""
        n0, end = self.n0, self.n0 + CHUNK; st = "uhf"
        for kind, lo, hi in self.trans:
            if end <= lo: break
            if n0 < hi: st = "mixed"; break
            st = kind
        if st != self.mode: self.emit("events", {"ev": "mode", "n0": n0, "from": self.mode, "to": st})
        if st == "uhf" and self.mode != "uhf": self.relock = True
        self.mode = st; return st

    def epoch(self, mode, x, raw):
        """Collect the all-HF chunks of an epoch; when it ends, hand them to the TIE (contobs_tie, Survey's tie5 ported) and
        the comb/PPS summary, in a worker process when one is configured (never in the capture path: the tie is ~10-30 s of
        CPU).  The full raw of the epoch is written only for a SAMPLE of epochs (v6 retention; run5 kept all, 4.1 GB/night)."""
        if mode == "hf":
            if not self.ep:                                          # first all-HF chunk of a new epoch: decide retention now
                t = self.n0 / FS; early = t < self.tie.get("early_for_s", 86400.0)
                self.ep_keep = self.n0 >= self.ep_keep_next
                if self.ep_keep:
                    self.ep_keep_next = self.n0 + int((self.tie.get("keep_early_s", 3600.0) if early else self.tie.get("keep_s", 21600.0)) * FS)
            self.ep.append(raw if raw is not None else x)                # raw u8 (2 B/sample) crosses to the worker, not complex64
            if self.write and raw is not None and self.ep_keep:
                os.makedirs(os.path.join(self.out, "epochs"), exist_ok=True)
                with open(os.path.join(self.out, "epochs", f"{self.n0:014d}.u8"), "wb") as f: f.write(raw)
            return
        if not self.ep: return
        n = len(self.ep); start = self.n0 - n * CHUNK; self.epn += 1
        eps = self.eps_now()
        info = {"n0_end": self.n0, "chunks": n, "secs": round(n * CHUNK / FS, 2), "epoch_index": self.epn, "raw_kept": bool(self.ep_keep),
                "eps_used_ppm": eps * 1e6}                                # FULL precision: the same-eps rerun check needs it exactly
        args = (self.ep, start, self.tie.get("fc", HF_FC), eps, self.tie.get("s", 1)); self.ep = []
        pool = self.tie.get("pool")
        if pool is not None: self.ties_pending.append((pool.submit(_epoch_work, *args), info))
        else: self._tie_done(_epoch_work(*args), info)

    def eps_now(self):
        """The dongle's scale error now: the start-of-run pilot measurement plus what the NCO has tracked since (a positive
        NCO frequency means the pilot sits HIGHER at baseband, i.e. the dongle runs SLOW: eps = -df/f_pilot)."""
        return self.tie.get("eps0_ppm", 0.0) * 1e-6 - (self.nco_step * 4000.0 / 2 ** NCO_BITS) / self.pilot_hz

    def _tie_done(self, res, info):
        row, summ = res
        self.emit("events", {"ev": "epoch", **info, **summ})
        row = {**row, **info}
        if "skip" not in row:                                         # tt5's gate, the NUMBERS persisted beside the verdict
            row["gate_chunk_dev_ns"] = max(abs(v) for v in row["chunk_dev_ns"]); row["gate_ok"] = tie_gate(row)
        self.emit("ties", row)

    def poll_ties(self, wait=False):
        keep = []
        for fut, info in self.ties_pending:
            if wait or fut.done():
                try: self._tie_done(fut.result(timeout=120 if wait else 0), info)
                except Exception as e: self.emit("events", {"ev": "tie_error", **info, "error": f"{type(e).__name__}: {e}"})
            else: keep.append((fut, info))
        self.ties_pending = keep

    # ---- pilot: integer NCO, 500 Hz out ------------------------------------------------------------------------------
    def pilot_stage(self, p, mode):
        """p: this chunk's 4 kHz pilot (fixed first-stage mix).  Rotate by the NCO -- exact integer accumulator, step changed
        only at a chunk boundary, phase-continuous across every change -- and average DEC2 -> 500 Hz.  The NCO is updated
        every NCO_EVERY UHF chunks from the residual's lag-1 phase at 500 Hz, and only when that lag is COHERENT (|lag| > 0.5 of
        sum |z_k||z_k-1|), so a fade or noise never moves it; an HF epoch empties the buffer.  Returns (p500, acc_at_start, step).
        (A pilot-level gate, NCO_MIN_DB, was described here and never applied: removed with its unused level, Survey's review
        2026-10-20.  The coherence test is the gate in force, and every nco / nco_hold event carries its coh.)"""
        M = 1 << NCO_BITS; m = np.arange(p.size, dtype=np.int64)
        acc0, step = self.nco_acc, self.nco_step
        cyc = ((acc0 + step * m) % M).astype(np.float64) / M
        q = (p * np.exp(-2j * np.pi * cyc).astype(np.complex64)).reshape(-1, DEC2).mean(1).astype(np.complex64)
        self.nco_acc = (acc0 + step * p.size) % M
        if mode == "uhf":
            self.nco_buf.append(q)
            if len(self.nco_buf) >= NCO_EVERY:
                z = np.concatenate(self.nco_buf); self.nco_buf = []
                lag = np.sum(z[1:] * np.conj(z[:-1])); f_res = float(np.angle(lag)) / (2 * np.pi) * (4000.0 / DEC2)
                coh = float(np.abs(lag) / (np.sum(np.abs(z[1:]) * np.abs(z[:-1])) + 1e-30))  # a fade or noise gives coh << 1
                if coh > 0.5:
                    self.nco_step += int(round(f_res / 4000.0 * M))
                    self.emit("events", {"ev": "nco", "n0": self.n0 + CHUNK, "f_res_hz": round(f_res, 4), "nco_hz": round(self.nco_step * 4000.0 / M, 4),
                                         "coh": round(coh, 3)})
                else: self.emit("events", {"ev": "nco_hold", "n0": self.n0 + CHUNK, "f_res_hz": round(f_res, 4), "coh": round(coh, 3)})
        else: self.nco_buf = []
        return q, acc0, step

    # ---- one chunk ---------------------------------------------------------------------------------------------------
    def drop_open(self, ev):
        """Take a DropDetector report: emit it, and judge it from the field grid DROP_CHECK chunks later."""
        self.emit("events", ev); self.drops.append(dict(ev, due=self.n0 + DROP_CHECK * CHUNK))

    def drop_check(self):
        """Survey's check, live: the good fields in the span, as a phase on the field grid ((g - g0) mod fstep).  A real loss
        of k samples splits them into two clusters, k mod STEP apart (the far ones re-acquired after field_lost or a
        delay_step); a host-time-only artefact leaves one.  The report can lag the loss by up to DROP_WIN chunks, so the
        span starts there.  BOUNDS, printed with every verdict: a loss whose residue k mod STEP is within LOSS_MIN of a whole
        field is invisible here (LOSS_MIN sits above the 5-7 sample re-acquisition offsets run5 showed, so a re-acquisition
        is not a loss), a loss before the field lock is acquired is invisible to the startup verdict, and a span
        holding an HF epoch is not judged (the retunes shift the count by a few samples)."""
        keep = []
        for d in self.drops:
            if self.n0 < d["due"]: keep.append(d); continue
            lo, hi = d.get("lo", d["n0"] - DROP_WIN * CHUNK), self.n0
            g = np.array([x for x in self.wit_good if lo <= x < hi]); expect = (hi - lo) / STEP
            row = {"ev": "drop_verdict", "schema": DROP_SCHEMA, "n0": d["n0"], "span": [int(lo), int(hi)], "good_fields": int(g.size),
                   "expected_fields": round(expect), "loss_min_samples": LOSS_MIN, "fstep": round(float(self.fstep), 4)}
            if d.get("samples_est") is not None:
                r = d["samples_est"] % STEP; row["est_residue_samples"] = round(min(r, STEP - r), 1)
            if d.get("startup"): row["startup"] = 1
            if any(lo <= x < hi for x in self.wit_epoch): row["verdict"] = "unverified_epoch"
            elif g.size < 0.3 * expect: row["verdict"] = "unverified_no_lock"
            else:
                ph = (g - g[0] + self.fstep / 2) % self.fstep - self.fstep / 2
                out = np.abs(ph) > LOSS_MIN
                row["off_fields"] = int(out.sum()); row["resid_sd"] = round(float(np.std(ph[~out])), 3)
                if out.sum() >= DROP_MIN_FIELDS:
                    row["verdict"] = "samples_lost"; row["grid_offset_samples"] = round(float(np.median(ph[out])), 2)
                    i = int(np.argmax(out))                                   # the loss lies BETWEEN these two: the tracker misses
                    row["g_last_on"] = round(float(g[i - 1]), 3) if i else None  # ~40 fields before it re-acquires, so the first
                    row["g_first_off"] = round(float(g[i]), 3)               # off-grid field lags the loss by ~1-2 s (selftest)
                else: row["verdict"] = "host_time_only"
            self.emit("events", row)
        self.drops = keep
        if self.startup_at is not None: return                           # the startup verdict needs everything since acquisition
        lo = self.n0 - 2 * DROP_WIN * CHUNK                               # bound the witness lists
        self.wit_good = [x for x in self.wit_good if x >= lo]; self.wit_epoch = [x for x in self.wit_epoch if x >= lo]

    def chunk(self, x, t_host, qdepth=0, raw=None):
        t0 = time.time(); base = self.n0 - OV
        xx = np.concatenate([self.xtail, x]); e = (x.real * x.real + x.imag * x.imag).astype(np.float32)
        ee = np.concatenate([self.etail, e])
        rot = np.complex64(np.exp(-2j * np.pi * self.cyc))
        p = ((x * self.mix) * rot).reshape(-1, DEC).mean(1).astype(np.complex64)
        self.cyc = (self.cyc + self.dcyc) % 1.0
        pp = float(np.mean(np.abs(p) ** 2)); mode = self.classify(pp)
        self.fields(xx, base, mode)
        if mode == "uhf" and self.uhf_pps: self.edges(ee, base)
        self.epoch(mode, x, raw); self.poll_ties()
        q, acc0, step = self.pilot_stage(p, mode)
        if self.write: self.fp.write(q.tobytes())
        else: self.pilot.append(q)
        ci = self.n0 // CHUNK
        if raw is not None and self.write and ci % self.raw_every == 0:
            with open(os.path.join(self.out, "raw", f"{self.n0:014d}.u8"), "wb") as f: f.write(raw)
        self.emit("chunks", {"n0": self.n0, "mode": mode, "pp": float(f"{pp:.3e}"), "t": round(t_host, 4), "peak": round(float(np.sqrt(e.max())), 4),
                             "rms": round(float(np.sqrt(e.mean())), 4), "ms": round((time.time() - t0) * 1e3, 1), "q": qdepth,
                             "nco_acc": int(acc0), "nco_step": int(step)})
        self.xtail = x[-OV:].copy(); self.etail = e[-OV:].copy(); self.n0 += CHUNK
        if self.startup_at is not None and self.n0 >= self.startup_at:   # STARTUP VERDICT (Survey): the detector cannot report
            self.startup_at = None                                    # before chunk 47, and run5 did drop a buffer at its start;
            self.drops.append({"n0": self.n0, "lo": 0, "due": 0, "startup": True})   # judge acquisition-to-now on the grid alone
        self.drop_check()
        if self.write and ci % 20 == 0:
            for f in (*self.fh.values(), self.fp, self.fe, self.ff): f.flush()
        if self.write and ci % 100 == 0:                                  # DISK GUARD: the filesystem's free space, so every
            why, free, used = disk_verdict(os.statvfs(self.out), self.min_free, self.max_used)   # writer on the host counts
            if why and self.stop_reason is None:
                self.stop_reason = f"disk_low: {why}"
                self.emit("events", {"ev": "STOP_DISK_LOW", "why": why, "free_gb": round(free / 1e9, 3), "used_frac": round(used, 4),
                                     "min_free_gb": self.min_free / 1e9, "max_used_frac": self.max_used,
                                     "note": "stopping cleanly: the run ends here, nothing is deleted"})


def disk_verdict(st, min_free, max_used):
    """(reason or None, free bytes, used fraction) for a statvfs result.  `used` is bbgld's own measure (budget_pass), so the
    two daemons agree on what 80 % means; `free` is what a non-root writer can still use."""
    free = st.f_bavail * st.f_frsize; used = (st.f_blocks - st.f_bavail) / st.f_blocks
    if free < min_free: return f"{free / 1e9:.2f} GB free < {min_free / 1e9:.1f} GB", free, used
    if max_used is not None and used >= max_used:
        return f"used {used * 100:.2f} % >= {max_used * 100:.0f} % (below bbgld's disk budget, which would evict kept raw)", free, used
    return None, free, used


def _as_iq(c):
    if isinstance(c, (bytes, bytearray)):
        u = np.frombuffer(c, np.uint8).astype(np.float32); return ((u[0::2] - 127.5) + 1j * (u[1::2] - 127.5)).astype(np.complex64) / 127.5
    return c


TIE_K0 = 4                      # the PRIMARY tie window: all-HF chunks 4-7, FIXED and chosen before any data (Survey: run5 used
                                # exactly 4-7 in 139/139 MadHat and 140/140 NewHat epochs).  NOT data-chosen: picking the window
                                # by its own line residual and then gating on that residual makes the gate measure nothing.


def _epoch_work(chunks, start, fc, eps, s_sign):
    """The epoch's work, in a worker process.  PRIMARY: Survey's tie on the FIXED window, all-HF chunks TIE_K0..TIE_K0+3
    (run5's).  DIAGNOSTIC, never the primary: per-chunk taus of every all-HF chunk and every 4-window's line residual
    (contobs_tie.best_window) -- for finding WHAT disturbs an epoch (the 10-18 trial: chunks 9-15 bad, 0-8 clean) -- and,
    only when the primary fails the gate, a labelled 'fallback' tie on the best window, which a reduction may exclude or
    report separately.  Plus v5's comb/PPS summary on up to 5.5 s.  Returns (tie row, summary dict)."""
    from contobs_tie import tie_epoch, best_window
    oom_first()                                                    # a SPAWNED worker does not inherit the parent's adj reliably: set it
    summ = {}; n = len(chunks); get = lambda k: _as_iq(chunks[k])            # ONE chunk at a time: NewHat has 2 GB
    x = None
    try:
        if n < TIE_K0 + 4: raise ValueError(f"{n} all-HF chunks (< {TIE_K0 + 4} for the fixed window)")
        k0 = TIE_K0
        x = np.concatenate([get(k) for k in range(k0, k0 + 4)])
        row, _ = tie_epoch(x, start + k0 * CHUNK, FS, CHUNK, fc, eps, s_sign)
        row.update(tie_chunks_n0=int(start + k0 * CHUNK), window_k0=k0, window_rule="fixed")
        bk, score, tcs = best_window(get, n, FS, CHUNK, fc, eps, s_sign)
        row.update(diag_window_maxres_ns=[round(v, 3) for v in score], diag_chunk_tau_ns=tcs, diag_best_k0=bk)
        if "skip" not in row and not tie_gate(row) and bk != k0:              # ONE gate definition, d0_edge included (Survey)
            fb, _ = tie_epoch(np.concatenate([get(k) for k in range(bk, bk + 4)]), start + bk * CHUNK, FS, CHUNK, fc, eps, s_sign)
            row["fallback"] = {**fb, "gate_ok": ("skip" not in fb and tie_gate(fb)),   # the WHOLE row, so a reduction can gate it (Caleb)
                               "tie_chunks_n0": int(start + bk * CHUNK), "window_k0": bk, "window_rule": "fallback: min max |chunk tau - line|, DATA-CHOSEN"}
    except Exception as e:
        row = {"skip": f"tie_error {type(e).__name__}: {e}", "n0": int(start)}
    try:
        from uhfcombfold import fold_scores
        if x is None: x = np.concatenate([get(k) for k in range(min(4, n))])
        sc, _ = fold_scores(x, FS, fc)                              # v6: on the tie's 4 chunks (2.1 s), not 5.5 s -- the FFT
        summ.update(comb32k=round(sc[32000.0], 1), rival30k=round(sc[30000.0], 1), rival34k=round(sc[34000.0], 1), summary_secs=round(x.size / FS, 2))
        del x                                                       # temporaries cost ~300 MB at 5.5 s (measured 10-18)
        # PPS parity is NOT computed live in v6: on 5.5 s it costs ~400 MB of float64 temporaries (measured 10-18: worker peak 582 MB
        # with it, on a 2 GB host beside bbgld).  The PPS evidence live is the tie row's sdp0_rise_sample; parity is run OFFLINE on
        # the retained epoch raw (require_signals.pps_parity_db, unchanged), so nothing about the estimator changes.
        summ["pps_parity"] = "offline on retained epochs/ raw (v6)"
    except Exception as e:
        summ["summary_error"] = f"{type(e).__name__}: {e}"
    return row, summ


def pilot_phase(p500, chunks, chunk=CHUNK):
    """Reconstruct the pilot phase (radians, continuous) at 500 Hz from pilot500.c64 and the chunks.jsonl rows' exact NCO
    state.  The result is what v5's unwrap(angle(pilot.c64)) was, at 500 Hz -- the fixed first-stage mix (meta
    pilot_mix_hz) is still to be added by the caller, exactly as before.  Returns (global sample index of each output
    centre, phase).

    phase = unwrap(angle(p500)) + 2*pi * (NCO cycles, NEVER wrapped).  CONTINUOUS ONLY WITHIN A UHF STRETCH: across an HF
    epoch the residual is noise, so its unwrap adds a random whole number of turns there (the NCO term stays exact); callers
    re-anchor per UHF segment, as tt6 does (phase - phase[0] per segment).  Never difference this phase across an epoch.
    ASSUMES the pilot drifts < 250 Hz between NCO updates (< ~7.6 Hz/s at NCO_EVERY); the worst measured warm-up is ~2.3 Hz/s.
    Faster than that, the NCO's own f_res aliases too (Survey).
    Only the RESIDUAL is unwrapped: the NCO tracks the
    pilot, so the residual stays within a step of 0 Hz, far inside the +-250 Hz a 500 Hz series can unwrap.  The NCO's own
    phase comes from an exact integer turn count, acc_0 + sum(step_j * samples per chunk), checked against every logged
    acc.  FIXED 2026-10-23 (Survey, from her NCO test on NewHat-BBG0-ch33-20261022T043143Z): the first version unwrapped
    angle(p500) + 2*pi*(nco mod 1), the FULL phase at 500 Hz.  A cold start's warm-up drift took that NewHat run's NCO
    to -448 Hz; past +-250 Hz the unwrap aliased (absolute frequency off by n*500 Hz) and slipped at each crossing, which
    broke the two-site chain in tt6 (54 blocks).  The selftest's +47 Hz step never left the band."""
    M = 1 << NCO_BITS; per = chunk // DEC // DEC2; n = p500.size // per * per; nb = n // per; np4 = chunk // DEC
    # NCO state is attached by POSITION: one missing or duplicated chunk row would give every later block the wrong acc/step,
    # a phase error unwrap absorbs as a plausible slip (Survey, 10-18).  So the rows must be exactly contiguous: RAISE otherwise.
    assert len(chunks) >= nb, (len(chunks), nb)
    bad = [i for i, c in enumerate(chunks[:nb]) if c["n0"] != i * chunk]
    assert not bad, f"chunk rows not contiguous at {bad[:5]}"
    acc = np.array([c["nco_acc"] for c in chunks[:nb]], np.int64); stp = np.array([c["nco_step"] for c in chunks[:nb]], np.int64)
    A = acc[0] + np.concatenate([[0], np.cumsum(stp[:-1] * np.int64(np4))])     # unwrapped accumulator at each chunk start;
    # int64 headroom: ~1e12 per chunk at a 450 Hz NCO, so ~54 days to 2^63 -- ample for 24 h segments (Caleb)
    mis = np.nonzero(A % M != acc)[0]
    assert mis.size == 0, f"NCO accumulator does not follow its own steps at chunk rows {mis[:5].tolist()}"
    j = np.arange(per, dtype=np.float64); mcen = j * DEC2 + (DEC2 - 1) / 2.0     # centre of each block, in 4 kHz samples
    cyc = ((A // M).astype(np.float64)[:, None] + ((A % M).astype(np.float64)[:, None] + stp.astype(np.float64)[:, None] * mcen[None, :]) / M)
    gidx = (np.arange(nb)[:, None] * chunk + (j[None, :] + 0.5) * DEC * DEC2).ravel()
    # FLOAT64 before the unwrap: np.angle of complex64 is float32, and a float32 running sum over thousands of radians drifts
    # (0.04 rad in 20 s at a 120 Hz residual; caught by the ramp selftest, 2026-10-23)
    return gidx, np.unwrap(np.angle(p500[:n]).astype(np.float64)) + 2 * np.pi * cyc.ravel()


def _reader(serial, fc, gain, dq, cq):
    """THE USB READER, IN ITS OWN PROCESS.  It does nothing but enqueue buffers and obey retune commands, so no processing
    can starve it.  In run3 the ctypes callback shared a process with the processing; a large FFT in the epoch summary held
    the GIL past the 2 s libusb queue and ~1.49 M samples were lost on NewHat (host time stepped +727 ms for good)."""
    import rtldirect as R
    signal.signal(signal.SIGINT, signal.SIG_IGN); signal.signal(signal.SIGTERM, signal.SIG_IGN)   # the parent stops us via cq
    try: rx = R.Rtl(rate=FS, freq=fc, gain=gain, serial=serial)   # by SERIAL, read back from the handle (rtldirect.open_by_serial)
    except Exception as e:
        dq.put(("error", time.time(), {"error": f"{type(e).__name__}: {e}"})); return
    dq.put(("cond", time.time(), {"conditions": rx.conditions, "xtal_hz": rx.xtal_hz, "fc_rb": float(rx.freq)}))
    st = {"short": 0, "n": 0}
    def _cb(buf, blen, ctx):
        st["n"] += 1
        if blen != BUFLEN: st["short"] += 1
        dq.put(("buf", time.time(), ctypes.string_at(buf, blen)))
    cb = R.CB(_cb)
    R._lib.rtlsdr_reset_buffer(rx.dev)
    th = threading.Thread(target=lambda: R._lib.rtlsdr_read_async(rx.dev, cb, None, NBUF, BUFLEN), daemon=True); th.start()
    try:
        while True:
            try: cmd = cq.get(timeout=0.5)
            except queue.Empty:
                if not th.is_alive(): dq.put(("dead", time.time(), {"callbacks": st["n"]})); break
                continue
            if cmd[0] == "stop": break
            if cmd[0] == "tune":
                _, f, g = cmd; n_before = st["n"]; t0 = time.time()
                R._lib.rtlsdr_set_center_freq(rx.dev, int(f)); R._lib.rtlsdr_set_tuner_gain(rx.dev, int(round(g * 10)))
                dq.put(("tuned", t0, {"callbacks_before": n_before, "short_total": st["short"], "dt_ms": round((time.time() - t0) * 1e3, 1),
                                      "fc_readback": int(R._lib.rtlsdr_get_center_freq(rx.dev)),
                                      "gain_readback_db": R._lib.rtlsdr_get_tuner_gain(rx.dev) / 10.0}))
    finally:
        for _ in range(50):
            R._lib.rtlsdr_cancel_async(rx.dev); time.sleep(0.02)
            if not th.is_alive(): break
        th.join(2.0); rx.close()
        dq.put(("closed", time.time(), {"callbacks": st["n"], "short": st["short"]}))


def _librtlsdr_id():
    """Which librtlsdr this run loaded (Survey: an orientation flip is a code-drift tell -- record the build beside s)."""
    try:
        import rtldirect as R
        real = None                                                   # the soname (librtlsdr.so.0) is not a path: read the
        for l in open("/proc/self/maps"):                             # mapping actually loaded
            if "librtlsdr" in l and "/" in l: real = os.path.realpath(l.split()[-1]); break
        return {"lib": real, "sha256": hashlib.sha256(open(real, "rb").read()).hexdigest() if real and os.path.exists(real) else None}
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}


def oom_first():
    """Volunteer to be the OOM killer's FIRST victim (oom_score_adj 1000; raising it needs no privilege, and children inherit
    it).  NewHat has 2 GB: on 2026-10-18 the contobs selftest was OOM-killed there twice.  bbgld survived, but the kernel
    picks by score, and a research logger must never be the reason a production clock's daemon dies."""
    try:
        with open("/proc/self/oom_score_adj", "w") as f: f.write("1000")
        return True
    except OSError:
        return False


def run(a):
    import multiprocessing as mp
    oom_first()
    import rtldirect as R
    from radiolock import radio
    pilot = P.channel_edge(a.chan) + P.PILOT_OFFSET; fc = pilot + 0.5e6
    os.makedirs(a.out, exist_ok=True)       # the reader opens BY SERIAL (an index is a position; MadHat 2026-10-12)
    stop = threading.Event()
    for s_ in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP): signal.signal(s_, lambda *_: stop.set())
    with radio("lead", f"contobs ch{a.chan} continuous", device=f"rtl-{a.serial}"):
        ctx = mp.get_context("fork"); dq = ctx.Queue(); cq = ctx.Queue()
        rd = ctx.Process(target=_reader, args=(a.serial, fc, a.gain, dq, cq), daemon=True); rd.start()
        kind, _, info = dq.get(timeout=20)
        if kind != "cond": sys.exit(f"reader could not open {a.serial}: {info}")
        fc_rb = info["fc_rb"]
        pins = {}
        for p in ("SDP0", "SDP1", "SDP2", "SDP3"):
            try: pins[p] = open(f"/sys/class/ptp/ptp0/pins/{p}").read().split()
            except OSError: pass
        meta = {"tool": "contobs.py", "sha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest(), "host": os.uname()[1],
                "serial": a.serial, "chan": a.chan, "pilot_nominal_hz": pilot, "fc_req_hz": fc, **info["conditions"],
                "xtal_hz": info["xtal_hz"], "gain_req_db": a.gain, "CHUNK": CHUNK, "DEC": DEC, "WE": WE, "OV": OV, "FS": FS, "NBUF": NBUF,
                "reader": "separate process (run4+)", "format": FORMAT, "DEC2": DEC2, "NCO_BITS": NCO_BITS, "NCO_EVERY": NCO_EVERY,
                "pilot_file": "pilot500.c64", "keep_lags": a.keep_lags, "fields_lags_file": f"fields_l{a.keep_lags}.c64", "raw_every_s": a.raw_every_s, "min_free_gb": a.min_free_gb, "max_used_frac": a.max_used_frac,
                "tie": {"s_fixed": a.tie_s, "code": "contobs_tie.py", "sha256": hashlib.sha256(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "contobs_tie.py"), "rb").read()).hexdigest(),
                        "chunks": f"FIXED all-HF chunks {TIE_K0}-{TIE_K0 + 3} of each epoch (primary); a data-chosen fallback window is labelled per row", "k0": TIE_K0, "keep_early_s": a.epoch_keep_early_s, "keep_s": a.epoch_keep_s, "early_for_s": 86400.0},
                "librtlsdr": _librtlsdr_id(),
                "pins_driver_state": pins, "epoch": {"every_s": a.epoch_every, "hold_s": a.epoch_hold, "fc_hz": HF_FC, "gain_db": a.hf_gain},
                "path_rule": "earliest candidate at acquisition, then nearest the prediction (assumed direct)", "start_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        json.dump(meta, open(os.path.join(a.out, "meta.json"), "w"), indent=1)
        ref = P.reference(FS, fc_rb, pilot, [(fc_rb - pilot - 0.45 * FS, fc_rb - pilot + 0.45 * FS)])
        first, t_first0 = [], None                                 # one chunk to find the pilot before choosing the mix
        while sum(len(c) for c in first) < 2 * CHUNK:
            kind, t, b = dq.get(timeout=20)
            if kind != "buf" or t < time.time() - 1e9: continue
            if t_first0 is None: t_first0 = t
            first.append(b)
        u0 = np.frombuffer(b"".join(first)[:2 * CHUNK], np.uint8).astype(np.float32)
        x0 = ((u0[0::2] - 127.5) + 1j * (u0[1::2] - 127.5)).astype(np.complex64) / 127.5
        f0_nom = pilot - fc_rb; f0_meas, f0_db = pilot_offset(x0, f0_nom)
        meta.update(pilot_mix_hz=f0_meas, pilot_mix_nominal_hz=f0_nom, pilot_mix_db=round(f0_db, 1),
                    dongle_eps_ppm_from_pilot=round(-(f0_meas - f0_nom) / pilot * 1e6, 3))
        json.dump(meta, open(os.path.join(a.out, "meta.json"), "w"), indent=1)
        if f0_db < 20: sys.exit(f"pilot not found: {f0_db:.1f} dB at {f0_meas:.1f} Hz (nominal {f0_nom:.1f})")
        from concurrent.futures import ProcessPoolExecutor
        pool = ProcessPoolExecutor(max_workers=1, mp_context=mp.get_context("spawn"))  # the tie: never in the capture path.  SPAWN,
        # not fork: by the first epoch this process has queue feeder threads (and numpy's BLAS pool), and a fork can inherit a held lock
        tie = {"fc": HF_FC, "eps0_ppm": meta["dongle_eps_ppm_from_pilot"], "s": a.tie_s, "keep_early_s": a.epoch_keep_early_s,
               "keep_s": a.epoch_keep_s, "early_for_s": 86400.0, "pool": pool}
        pr = Proc(a.out, fc_rb, fc_rb + f0_meas, ref, uhf_pps=a.uhf_pps, keep_lags=a.keep_lags, tie=tie, raw_every_s=a.raw_every_s,
                  min_free_gb=a.min_free_gb, max_used_frac=a.max_used_frac)   # mix at the MEASURED pilot offset
        pr.emit("events", {"ev": "pilot_mix", "f0_meas_hz": round(f0_meas, 2), "f0_nominal_hz": round(f0_nom, 2), "db": round(f0_db, 1)})
        t_end = time.time() + a.hours * 3600; t_settle = time.time() + 0.5
        # HF EPOCHS (Bob 2026-10-12): every --epoch-every s retune to HF_FC for --epoch-hold s, where comb and PPS tie the sample
        # count to the PHC.  The ADC clock keeps running, so the field lock carries across (the retunes shift the count ~-1 us
        # each, measured per epoch); the tuner LO re-locks, so the pilot's cycle count does NOT.  Which samples are which tune
        # is read from the stream POSITION (Proc.schedule/classify).
        ep_due = time.time() + a.epoch_first if a.epoch_every > 0 else float("inf"); ep_back = None
        acc, t_first = list(first), t_first0
        t_settle = 0.0                                             # the settle was spent finding the pilot
        dd = DropDetector()
        def retune(f, g, what):
            lo = pr.n0 + sum(len(c) for c in acc) // 2 + dq.qsize() * (BUFLEN // 2)    # consumed + queued
            cq.put(("tune", f, g))
            pr.schedule("hf" if what == "retune_hf" else "uhf", lo, lo + (NBUF + 2) * (BUFLEN // 2))   # + the libusb queue
            pr.emit("events", {"ev": what, "t": round(time.time(), 3), "n0_consumed": pr.n0, "q": dq.qsize()})
        try:
            while not stop.is_set() and time.time() < t_end and not os.path.exists(os.path.join(a.out, "STOP")) and pr.stop_reason is None:
                now = time.time()
                if ep_back is None and now >= ep_due: retune(HF_FC, a.hf_gain, "retune_hf"); ep_back = now + a.epoch_hold
                elif ep_back is not None and now >= ep_back:
                    retune(fc_rb, a.gain, "retune_uhf"); ep_back = None; ep_due = now + a.epoch_every
                try: kind, t, b = dq.get(timeout=2.0)
                except queue.Empty:
                    pr.emit("events", {"ev": "no_data_2s", "t": time.time(), "reader_alive": rd.is_alive()})
                    if not rd.is_alive(): break
                    continue
                if kind != "buf":
                    pr.emit("events", {"ev": "reader_" + kind, "t": round(t, 3), **b})
                    if kind == "dead": break
                    continue
                if t < t_settle: continue
                if not acc: t_first = t
                acc.append(b)
                if sum(len(c) for c in acc) < 2 * CHUNK: continue
                raw = b"".join(acc); acc = [raw[2 * CHUNK:]] if len(raw) > 2 * CHUNK else []   # CARRY any excess: trimming it
                raw = raw[:2 * CHUNK]                                     # dropped a buffer at run5's start
                u = np.frombuffer(raw, np.uint8).astype(np.float32)
                x = ((u[0::2] - 127.5) + 1j * (u[1::2] - 127.5)).astype(np.complex64) / 127.5
                ev = dd.feed(pr.n0, t_first)                              # DropDetector: why the first 16 chunks are skipped
                if ev: pr.drop_open(ev)
                pr.chunk(x, t_first, dq.qsize(), raw)
        finally:
            cq.put(("stop",)); t_stop = time.time() + 5
            while time.time() < t_stop:
                try:
                    kind, t, b = dq.get(timeout=0.5)
                    if kind == "closed": pr.emit("events", {"ev": "reader_closed", **b}); break
                except queue.Empty:
                    if not rd.is_alive(): break
            rd.join(3.0)
            if rd.is_alive(): rd.terminate()
            pr.poll_ties(wait=True); pool.shutdown(wait=True)
            pr.emit("events", {"ev": "stop", "t": time.time(), "n_samples": pr.n0, "reason": pr.stop_reason or "normal"})
            for f in (*pr.fh.values(), pr.fp, pr.fe, pr.ff): f.close()


def _selftest_disk():
    """B1 (Hardy, 2026-10-20), FIRED on NewHat's own numbers: 30.83 GB card, 6.67 GB available, 1.30 GB root-reserved.  The
    absolute floor alone passes at 78.4 % used; the used-fraction floor stops it before bbgld's 80 % budget would evict raw."""
    from types import SimpleNamespace as NS
    fr = 4096; GB = 1e9 / fr
    st = lambda total, avail: NS(f_frsize=fr, f_blocks=int(total * GB), f_bavail=int(avail * GB))
    newhat = st(30.83, 6.67)                                                   # 78.4 % used by bbgld's measure
    assert disk_verdict(newhat, 3.0e9, None)[0] is None                        # control: the old rule alone does NOT stop here
    why, free, used = disk_verdict(newhat, 3.0e9, 0.78)
    assert why and "used" in why and abs(used - 0.7837) < 1e-3, (why, used)   # the new rule does, below 80 %
    assert disk_verdict(st(30.83, 7.5), 3.0e9, 0.78)[0] is None                # 75.7 %: runs
    assert "GB free" in disk_verdict(st(30.83, 2.5), 3.0e9, 0.99)[0]           # the absolute floor still fires on its own
    print("selftest OK -- disk: at NewHat's 78.4 % used the absolute 3 GB floor alone runs on; the used-fraction floor (0.78, "
          "below bbgld's 0.80 budget) stops it; 75.7 % runs; 2.5 GB free stops on the absolute floor")


def _selftest():
    """Synthetic stream: PN511 field syncs every STEP, a 50 % square PPS (edge impulses at a half-second that is 30 ppm off
    nominal), the pilot tone at its nominal baseband frequency, noise.  Fires: every field found to < 0.3 sample; PPS
    acquired and every edge window centred within 5 samples; pilot phase CONTINUOUS across chunk boundaries (per-chunk
    mean phase sd < 0.01 rad, and equal to the injected 0.7 rad) -- the chunk-rotation bookkeeping is the bug this exists to catch."""
    _selftest_disk()
    rng = np.random.default_rng(1)
    pilot = P.channel_edge(33) + P.PILOT_OFFSET; fc = float(int(pilot + 0.5e6))   # the device reads back an INTEGER tune,
    # so f0 has a fractional part and the per-chunk rotation is exercised (with f0 = -500000 exactly it is a no-op and a
    # frozen rotation PASSED this test -- caught by firing it, 2026-10-11)
    ref = P.reference(FS, fc, pilot, [(fc - pilot - 0.45 * FS, fc - pilot + 0.45 * FS)])
    nch = 44; N = nch * CHUNK
    x = (rng.normal(size=N) + 1j * rng.normal(size=N)).astype(np.complex64) * 0.05
    n = np.arange(N); x += (0.05 * np.exp(2j * np.pi * (pilot - fc) * n / FS + 0.7j)).astype(np.complex64)
    f_true = 12345.25 + np.arange(int((N - 20000) / STEP)) * STEP
    for g in f_true:
        i = int(np.floor(g)); fr = g - i
        sh = np.fft.ifft(np.fft.fft(ref, 512) * np.exp(-2j * np.pi * np.fft.fftfreq(512) * fr))[:ref.size]
        x[i:i + ref.size] += (0.15 * sh / np.abs(ref).max()).astype(np.complex64)   # ~noise power, as 8-VSB field sync is: at
        # 0.6 the burst train itself folded to a 24.5-sigma 'PPS' with no PPS present (the search locks onto ANY periodic envelope)
    x_nopps = x.copy()
    half = FS / 2 * (1 + 30e-6); e_true = 333333.0 + np.arange(int((N - 400000) / half)) * half
    for g in e_true: x[int(g) - 2:int(g) + 3] += 0.8
    pr = Proc(None, fc, pilot, ref, write=False)
    for c in range(nch): pr.chunk(x[c * CHUNK:(c + 1) * CHUNK], 0.0)
    got = np.array([r["g"] for r in pr.rec["fields"] if r["s"] >= 8])
    err = np.array([np.min(np.abs(f_true - g)) for g in got])
    near = np.array([f_true[np.argmin(np.abs(f_true - g))] for g in got]); serr = got - near
    fb = np.floor((near % 1.0) * 5).astype(int)                       # bias by the TRUE fractional sample (Survey, run1: a
    bias = [float(np.mean(serr[fb == b])) for b in range(5) if np.any(fb == b)]   # parabola on |corr| pulled +-0.3 sample)
    assert got.size >= 0.95 * np.sum(f_true < pr.n0 - W), (got.size, f_true.size)
    assert np.percentile(err, 99) < 0.3, np.percentile(err, 99)
    assert max(abs(b) for b in bias) < 0.03, ("sub-sample bias by true fraction", [round(b, 3) for b in bias])
    ev = [r for r in pr.rec["events"] if r["ev"] == "pps_acquire"]; assert ev and ev[0]["sigma"] > 6, pr.rec["events"]
    gs = [r["g"] for r in pr.rec["edges"]]
    err_e = [np.min(np.abs(e_true - (g + int(np.argmax(w)) - WE))) for g, w in zip(gs, pr.edgebuf) if g < e_true[-1] - WE]
    rt = [r for r in pr.rec["events"] if r["ev"] == "pps_retrack"]
    assert rt, "the retrack branch never ran"
    assert len(err_e) > 20 and max(err_e[-10:]) <= 5, err_e      # a 5-sample impulse's argmax: +-2 width +-1 rounding + noise; the
    # requirement is that tracking keeps the edge deep inside +-WE, and offline timing uses the window, not this argmax
    off = [int(np.argmax(w)) - WE for g, w in zip(gs, pr.edgebuf) if g < e_true[-1] - WE]
    ph = np.array([np.angle(p.mean()) for p in pr.pilot])          # one phase per chunk: noise averaged, a boundary bug is not
    assert np.std(ph) < 0.01 and abs(ph.mean() - 0.7) < 0.05, (np.std(ph), ph.mean())
    # ---- v6 pilot NCO: reconstruction exact through a +47 Hz step (ch24), the loop converges, and HF never moves it ----
    def nco_run(noise, ramp=False):
        pn = Proc(None, fc, pilot, ref, write=False); per4 = CHUNK // DEC; nc = 400; t4 = (np.arange(nc * per4) + 0.5) / (FS / DEC)
        fz = np.where(t4 < 110.0, 30.0, 77.0)
        if ramp: fz = 30.0 - 2.45 * t4                  # a cold start's warm-up: 30 -> -472 Hz, crossing -250 Hz (NewHat 10-22)
        phz = 2 * np.pi * np.cumsum(fz) / (FS / DEC) + 0.3     # true pilot phase at 4 kHz
        rn = np.random.default_rng(5)
        p4 = (np.exp(1j * phz) + noise * (rn.normal(size=phz.size) + 1j * rn.normal(size=phz.size))).astype(np.complex64)
        qs, rows = [], []
        for c in range(nc):
            if c == 300:                                                   # an HF epoch: noise only, must not move the NCO
                st0, acc_keep = pn.nco_step, pn.nco_acc
                for _ in range(80): pn.pilot_stage((0.05 * rn.normal(size=per4)).astype(np.complex64), "hf")
                assert pn.nco_step == st0, "an HF chunk moved the NCO"
                pn.nco_acc = acc_keep        # the synthetic pilot has no gap here; a live epoch's gap is in the logged acc anyway
            q, acc0, step = pn.pilot_stage(p4[c * per4:(c + 1) * per4], "uhf"); qs.append(q); rows.append({"n0": c * CHUNK, "nco_acc": acc0, "nco_step": step})
            pn.n0 += CHUNK
        gi, phr = pilot_phase(np.concatenate(qs), rows)
        try: pilot_phase(np.concatenate(qs), rows[:5] + rows[6:]); raise RuntimeError("a missing chunk row was NOT caught")
        except AssertionError: pass                                     # it must RAISE, never mis-row
        bad = [dict(r) for r in rows]; bad[7]["nco_acc"] = (bad[7]["nco_acc"] + (1 << 31)) % (1 << NCO_BITS)   # n0 contiguous,
        try: pilot_phase(np.concatenate(qs), bad); raise RuntimeError("a corrupted nco_acc was NOT caught")      # one acc wrong:
        except AssertionError as e: assert "does not follow its own steps" in str(e), e   # it must be the ACC check that fires (Caleb)
        tru = np.interp(gi / DEC - 0.5, np.arange(phz.size), phz)          # true phase at each output centre
        perr = (phr - tru) - np.median(phr - tru)
        if ramp:                                     # CONTROL: the first version's full-phase unwrap must FAIL on this run
            per = CHUNK // DEC // DEC2; mc = np.arange(per) * DEC2 + (DEC2 - 1) / 2.0; M = 1 << NCO_BITS
            a0 = np.array([r["nco_acc"] for r in rows], np.float64)[:, None]; s0 = np.array([r["nco_step"] for r in rows], np.float64)[:, None]
            old = np.unwrap((np.angle(np.concatenate(qs)).reshape(-1, per) + 2 * np.pi * (((a0 + s0 * mc) % M) / M)).ravel())
            oerr = (old - tru) - np.median(old - tru)
            return perr, pn.nco_step * 4000.0 / (1 << NCO_BITS), float(np.max(np.abs(oerr)))
        return perr, pn.nco_step * 4000.0 / (1 << NCO_BITS), [r for r in pn.rec["events"] if r["ev"] == "nco"]
    perrR, ncoR, old_err = nco_run(0.0, ramp=True)
    assert ncoR < -250 and np.max(np.abs(perrR)) < 2e-3 and old_err > 1.0, ("NCO past -250 Hz", ncoR, float(np.max(np.abs(perrR))), old_err)
    perr0, _, _ = nco_run(0.0)
    perr, nco_end, upd = nco_run(0.05)
    # noiseless: the bookkeeping is EXACT (the only error left is the 8-sample average's centre-phase at the step instant);
    # with noise: the rms is the averaging's own noise, 0.05/sqrt(8) = 0.0177 rad -- a max would be a 4-sigma tail
    assert np.max(np.abs(perr0)) < 2e-3, ("pilot reconstruction, noiseless", float(np.max(np.abs(perr0))))
    assert np.sqrt(np.mean(perr ** 2)) < 1.15 * 0.05 / np.sqrt(8), ("pilot reconstruction rms", float(np.sqrt(np.mean(perr ** 2))))
    assert abs(nco_end - 77.0) < 0.5 and len(upd) >= 4, (nco_end, len(upd))
    pr2 = Proc(None, fc, pilot, ref, write=False)                      # no PPS: one failed acquisition, then the back-off holds
    for c in range(nch): pr2.chunk(x_nopps[c * CHUNK:(c + 1) * CHUNK], 0.0)
    weak = [r for r in pr2.rec["events"] if r["ev"] == "pps_weak"]
    assert len(weak) == 1 and not pr2.rec["edges"], pr2.rec["events"]
    # ---- run3: two paths 2.112 samples apart, the LATER one 0.4 dB stronger (FoB1 ch33), and a 6 s HF epoch mid-stream ----
    rng = np.random.default_rng(2); nch3 = 40; N3 = nch3 * CHUNK; DLY = 2.112
    y = (rng.normal(size=N3) + 1j * rng.normal(size=N3)).astype(np.complex64) * 0.05
    n3 = np.arange(N3); y += (0.05 * np.exp(2j * np.pi * (pilot - fc) * n3 / FS + 0.7j)).astype(np.complex64)
    t3 = 23456.6 + np.arange(int((N3 - 20000) / STEP)) * STEP
    t3 = np.where(t3 > 32 * CHUNK, t3 - 4.0, t3)                      # the retunes' sample-count shift across the epoch
    for g in t3:
        for gg, amp in ((g, 0.15), (g + DLY, 0.15 * 10 ** (0.4 / 20) * np.exp(2.5j))):   # the echo at another carrier phase,
            # as on air (Survey: a dip of 0.53-0.66 between the peaks); in phase the lobes merge and the earlier path is unresolvable
            i = int(np.floor(gg)); fr = gg - i
            sh = np.fft.ifft(np.fft.fft(ref, 512) * np.exp(-2j * np.pi * np.fft.fftfreq(512) * fr))[:ref.size]
            y[i:i + ref.size] += (amp * sh / np.abs(ref).max()).astype(np.complex64)
    e0, e1 = 20 * CHUNK, 32 * CHUNK                                  # the "HF epoch": no pilot, no fields
    y[e0:e1] = ((rng.normal(size=e1 - e0) + 1j * rng.normal(size=e1 - e0)) * 0.05).astype(np.complex64)
    p3 = Proc(None, fc, pilot, ref, write=False)
    p3.schedule("hf", e0 - 300000, e0); p3.schedule("uhf", e1 - 300000, e1)    # transitions land inside these brackets
    for c in range(nch3): p3.chunk(y[c * CHUNK:(c + 1) * CHUNK], 0.0)
    acq = [r for r in p3.rec["events"] if r["ev"] == "field_acquire"]; lost = [r for r in p3.rec["events"] if r["ev"] in ("field_lost", "delay_step")]
    ep = [r for r in p3.rec["events"] if r["ev"] == "epoch"]
    assert len(acq) == 1 and not lost, p3.rec["events"]               # the epoch neither loses nor re-acquires the lock
    sh = [r for r in p3.rec["events"] if r["ev"] == "epoch_shift"]
    assert len(sh) == 1 and abs(sh[0]["off_samples"] + 4.0) < 0.3, sh  # and the shift across it is MEASURED
    assert ep and ep[0]["chunks"] == 11 and ep[0]["secs"] > 5, ep        # chunk 19 straddles the hf bracket -> mixed
    tl = p3.rec["ties"]                                                  # v6: one tie row per epoch, its gate numbers persisted
    assert len(tl) == 1 and tl[0]["epoch_index"] == 1 and tl[0]["tie_chunks_n0"] == 24 * CHUNK and tl[0]["window_rule"] == "fixed" \
        and tl[0]["n0_end"] == 31 * CHUNK and tl[0]["nlines"] == 0 and "gate_chunk_dev_ns" in tl[0] and len(tl[0]["diag_window_maxres_ns"]) == 11 - 3, tl
    assert tl[0]["gate_ok"] is False and tl[0]["s"] == 1, tl          # noise, no comb: the gate must FAIL it
    good = {"chunk_dev_ns": [0.1, -0.2], "rms_rad": 0.01}
    assert tie_gate(good) and tie_gate({**good, "d0_edge": False}) and not tie_gate({**good, "d0_edge": True})   # edge alone fails
    g3 = np.array([r["g"] for r in p3.rec["fields"] if r["s"] >= 8 and not r.get("far")])
    nfar = sum(1 for r in p3.rec["fields"] if r.get("far"))
    d3 = np.array([g - t3[np.argmin(np.abs(t3 - g))] for g in g3])   # error against the EARLIER path
    late = float(np.mean(d3 > 1.0))
    after = g3 > e1; assert after.sum() > 100, after.sum()
    assert late < 0.01 and abs(float(np.median(d3))) < 0.3 and float(np.mean(d3[after] > 1.0)) < 0.01, (late, np.median(d3))
    alt = sum(1 for r in p3.rec["fields"] if r.get("alt"))
    assert alt > 0.3 * g3.size and nfar < 0.05 * g3.size, (alt, nfar, g3.size)                        # the argmax WAS the later path, and was not taken
    # ---- drop detector (Survey 2026-10-13): the startup burst must NOT fire; a real floor step must, once ----
    def drops(skip, steps):
        d = DropDetector(skip=skip); out = []
        for ci in range(200):
            off = (-0.512 if ci < 10 else 0.0) + sum(v for c0, v in steps if ci >= c0)   # chunks 0-9 out of the libusb queue
            ev = d.feed(ci * CHUNK, 1000.0 + ci * CHUNK / FS + off)
            if ev: out.append((ci, ev["ms"]))
        return out
    old = drops(0, []); assert old and old[0][0] == 31 and abs(old[0][1] - 512) < 1, old      # the old detector's false drop, reproduced
    assert drops(DROP_SKIP, []) == [], drops(DROP_SKIP, [])                                     # ... and gone
    real = drops(DROP_SKIP, [(100, 0.3)]); assert len(real) == 1 and 100 <= real[0][0] <= 100 + DROP_WIN and abs(real[0][1] - 300) < 1, real
    # ---- the field-grid witness: a real sample loss is judged lost, an unbroken stream host-time-only ----
    LOSS = 100000; assert min(LOSS % STEP, STEP - LOSS % STEP) > 10 * FAR, LOSS % STEP          # not a whole number of fields
    verdicts = {}
    for name, xs in (("lost", np.concatenate([x[:22 * CHUNK], x[22 * CHUNK + LOSS:]])), ("ok", x)):
        pw = Proc(None, fc, pilot, ref, write=False); pw.startup_at = 40 * CHUNK                 # the stream is 44 chunks
        for c in range(len(xs) // CHUNK):
            if c == 26: pw.drop_open({"ev": "drop", "n0": pw.n0, "ms": 48.8, "samples_est": LOSS})
            pw.chunk(xs[c * CHUNK:(c + 1) * CHUNK], 0.0)
        vv = [r for r in pw.rec["events"] if r["ev"] == "drop_verdict"]; assert len(vv) == 2, pw.rec["events"]
        verdicts[name] = [r for r in vv if not r.get("startup")][0]; verdicts[name + "_startup"] = [r for r in vv if r.get("startup")][0]
    assert verdicts["lost"]["verdict"] == "samples_lost" and verdicts["ok"]["verdict"] == "host_time_only", verdicts
    assert verdicts["lost_startup"]["verdict"] == "samples_lost" and verdicts["ok_startup"]["verdict"] == "host_time_only", verdicts
    v = verdicts["lost"]; assert 22 * CHUNK - 3 * STEP <= v["g_last_on"] < 22 * CHUNK <= v["g_first_off"], v   # brackets the LOSS, not the report
    p3.startup_at = None; p3.drops.append({"ev": "drop", "n0": 34 * CHUNK, "ms": 50.0, "samples_est": LOSS, "due": 0}); p3.drop_check()   # span holds the epoch
    pn = Proc(None, fc, pilot, ref, write=False); pn.n0 = 40 * CHUNK; pn.startup_at = None                                      # no field lock at all
    pn.drops.append({"ev": "drop", "n0": 36 * CHUNK, "ms": 50.0, "samples_est": LOSS, "due": 0}); pn.drop_check()
    assert [r["verdict"] for r in p3.rec["events"] + pn.rec["events"] if r["ev"] == "drop_verdict"] == ["unverified_epoch", "unverified_no_lock"]
    xo = (rng.normal(size=CHUNK) + 1j * rng.normal(size=CHUNK)).astype(np.complex64) * 0.05
    xo += (0.05 * np.exp(2j * np.pi * (pilot - fc + 1930.4) * np.arange(CHUNK) / FS)).astype(np.complex64)
    fo, fdb = pilot_offset(xo, pilot - fc)
    assert abs(fo - (pilot - fc + 1930.4)) < 0.5 and fdb > 20, (fo - (pilot - fc), fdb)   # finds an off-nominal pilot (BBG2)
    print(f"selftest OK -- {got.size} fields (p99 err {np.percentile(err, 99):.3f} sample, worst bias by fraction {max(abs(b) for b in bias):.3f}), PPS acquired at "
          f"{ev[0]['sigma']:.0f} sigma, {len(off)} edge windows (last 10 within {max(err_e[-10:]):.0f} samples of truth), "
          f"{len(rt)} retrack(s), NCO: pilot rebuilt to {np.max(np.abs(perr0)):.1e} rad max noiseless / {np.sqrt(np.mean(perr**2)):.4f} rms noisy (floor 0.0177) through a +47 Hz step, loop ends at {nco_end:.2f} Hz (truth 77), "
          f"HF chunks leave it alone; no-PPS stream backs off after one search ({weak[0]['sigma']} sigma), pilot per-chunk phase sd {np.std(ph):.4f} rad (truth 0.700, got {ph.mean():.3f}) across {nch} chunk boundaries; TWO-PATH + EPOCH: {g3.size} fields "
          f"locked to the earlier path (median {np.median(d3):+.3f} sample, {late:.1%} on the later, {alt} where argmax was the later), "
          f"{nfar} flagged far (not used), one acquisition across a {ep[0]['secs']} s HF epoch, shift across it {sh[0]['off_samples']:+.2f} (truth -4.00); pilot found {fo - (pilot - fc):+.1f} Hz off nominal (truth +1930.4); "
          f"DROPS: old detector's false drop at chunk {old[0][0]} ({old[0][1]} ms) reproduced and suppressed, real +300 ms step "
          f"reported once at chunk {real[0][0]}; field grid judges a {LOSS}-sample loss {verdicts['lost']['verdict']} "
          f"(grid offset {verdicts['lost'].get('grid_offset_samples')} samples, bracket {v['g_last_on']:.0f}..{v['g_first_off']:.0f} around the loss at {22 * CHUNK}, startup verdicts {verdicts['lost_startup']['verdict']}/{verdicts['ok_startup']['verdict']}, truth +-{min(LOSS % STEP, STEP - LOSS % STEP):.1f}) and the unbroken stream {verdicts['ok']['verdict']} ({verdicts['ok']['off_fields']} fields off the grid)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--serial", default="BBG0"); ap.add_argument("--chan", type=int, default=33)
    ap.add_argument("--gain", type=float, default=22.9); ap.add_argument("--hours", type=float, default=12.0)
    ap.add_argument("--out", default=None); ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--epoch-every", type=float, default=300.0, help="s between HF epochs (0 = none)")
    ap.add_argument("--epoch-hold", type=float, default=10.0, help="s at HF per epoch (>= ~8 so >= 5 s are all-HF after the ~2 s USB queue)")
    ap.add_argument("--epoch-first", type=float, default=60.0, help="s before the first epoch")
    ap.add_argument("--hf-gain", type=float, default=HF_GAIN)
    ap.add_argument("--keep-lags", type=int, default=KEEP_LAGS, help="complex correlation lags kept either side of each field")
    ap.add_argument("--raw-every-s", type=float, default=RAW_EVERY_S, help="s of stream per retained raw chunk")
    ap.add_argument("--epoch-keep-early-s", type=float, default=3600.0, help="full epoch raw kept once per this, for the first 24 h")
    ap.add_argument("--epoch-keep-s", type=float, default=21600.0, help="... and once per this after that")
    ap.add_argument("--tie-s", type=int, choices=(1, -1), default=1, help="spectrum orientation for the tie: run5 measured +1 at both sites (Survey)")
    ap.add_argument("--min-free-gb", type=float, default=MIN_FREE_GB, help="stop cleanly below this much free space")
    ap.add_argument("--max-used-frac", type=float, default=MAX_USED_FRAC,
                    help="...or at this used fraction (bbgld's measure); keep it BELOW bbgld's --disk-budget")
    ap.add_argument("--uhf-pps", action="store_true", help="search for the PPS in the UHF stream (absent on BBG0 and BBG2; the search costs ~4 s of CPU)")
    a = ap.parse_args()
    if a.selftest: _selftest()
    else:
        if not a.out: sys.exit("--out is required")
        run(a)
