#!/usr/bin/env python3
"""contobs -- CONTINUOUS observation of one ATSC channel on one dedicated RTL-SDR (Step 1 prototype, the lead, 2026-10-11).

WHY.  The pn511 arm observes each channel for a ~2 s segment per 30 s slot across three channels: the radio is idle ~99 % of
the time, the clock has to bridge every gap (the sigma_y*T0 term of docs/design/oscillator-need-and-the-soop-floor.md) and
the pilot carrier cannot be tracked from one segment to the next (a gap can hide a cycle).  This holds ONE tune with no
retune and no gap, and reduces every second live to what the continuous-observation questions need:

  fields.jsonl   EVERY PN511 field sync (~41/s): global sample index (sub-sample, windowed-sinc on the complex corr), sigma,
  + fields.c64   and j0; fields.c64 keeps the 2*KL+1 complex correlation lags from j0, so any estimator can be rerun offline
  edges.jsonl    every PPS edge (2/s, SDP0 is a 50 % square): predicted global index; edges.f32 holds the |x|^2 window
  + edges.f32    of 2*WE samples around it, float32 -- edge timing is done OFFLINE from the windows
  pilot.c64      the pilot mixed to DC by its NOMINAL baseband frequency and averaged over DEC samples: 2 kHz complex64,
                 contiguous from global sample 0 (Survey: >= 2 kHz keeps the 47 Hz ch24 step unaliased)
  chunks.jsonl   one row per CHUNK: global index, host time of its first buffer, ADC peak/rms, processing time, queue depth
  raw/           one CHUNK of raw uint8 IQ every RAW_EVERY chunks (retain a sample of the raw, always)
  meta.json      the operating point read back from the device, pins, tool sha256

THE TIMESTAMP IS IN THE SAMPLES.  There is no host timestamp on an RTL-SDR; global sample index is the time axis, and the
PPS edges (the PHC) and the PN511 fields (the transmitter) are both placed on it.  A USB drop is invisible to the sample
counter -- it shows as a PPS edge jumping by the lost count, and as host time running ahead of index/rate in chunks.jsonl
(both checked offline; a live 'suspect_drop' row is written when the host-time residual steps by > 20 ms).

Holds the radio's lock (radiolock) for the whole run; touches NO pin (read-only pin dump into meta.json).

  contobs.py --serial BBG0 --chan 33 --gain 22.9 --hours 12 --out ~/contobs/run1
  contobs.py --selftest
Stop: SIGTERM/SIGINT, or touch <out>/STOP.
"""
import argparse, ctypes, hashlib, json, os, queue, signal, sys, threading, time
import numpy as np
sys.path.insert(0, os.path.expanduser("~/tools")); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pn511_core as P

FS = 2048000
BUFLEN = 262144                 # bytes per USB callback = 131072 samples, 64 ms
CHUNK = 8 * BUFLEN // 2         # 1,048,576 samples, 0.512 s
OV = 4096                       # overlap carried between chunks (correlator + edge windows)
NF = 1 << 21                    # correlation FFT length >= CHUNK + OV + len(ref)
DEC = 1024                      # pilot decimation: 2 kHz
W = 64                          # field search half-window, samples (31 us)
EX = 6                          # lags either side of the peak excluded from the field's noise estimate
KL = 8                          # complex correlation lags kept either side of each field peak (fields.c64)
WE = 256                        # PPS edge window half-width, samples (125 us)
STEP = P.FIELD_T * FS           # samples per field (nominal)
RAW_EVERY = 1200                # ~10 min
ACQ_S = 8.0                     # PPS acquisition fold length
PPS_MIN_SIGMA = 8.0             # a 201-period x 64k-phase search reaches ~6-7 sigma on NOISE (two trials, 30 ppm apart)
PPS_RETRY_S = 600.0             # back-off after a failed acquisition


def subsample(c, j, K=8, up=64):
    """Peak of |c| to ~1/100 sample by windowed-sinc interpolation of the COMPLEX correlation (it is band-limited to
    +-0.45 fs, inside Nyquist).  Replaces a parabola on |c|, which was biased by up to ~0.3 sample toward integer lags on
    run1 (Survey, from the pilot, 2026-10-12) and 0.04 in the selftest."""
    lo, hi = max(j - K, 0), min(j + K + 1, c.size)
    k = np.arange(lo, hi); u = j + np.arange(-up, up + 1) / up
    D = u[:, None] - k[None, :]
    cu = (np.sinc(D) * 0.5 * (1 + np.cos(np.pi * np.clip(D / (K + 1), -1, 1)))) @ c[lo:hi]
    m = np.abs(cu); i = int(np.argmax(m))
    if 0 < i < m.size - 1:
        d = m[i - 1] - 2 * m[i] + m[i + 1]; di = 0.5 * (m[i - 1] - m[i + 1]) / d if d else 0.0
    else: di = 0.0
    return float(u[i] + di / up)


class Proc:
    """Everything that turns a chunk into records.  No hardware, so the selftest drives it with synthetic chunks."""
    def __init__(self, out, fc, pilot_hz, ref, write=True):
        self.out, self.write = out, write
        self.ref = ref.astype(np.complex64); self.conjR = np.conj(np.fft.fft(ref, NF))
        self.f0 = pilot_hz - fc                                   # pilot at baseband, nominal
        k = np.arange(CHUNK)
        self.mix = np.exp(-2j * np.pi * self.f0 * k / FS).astype(np.complex64)
        self.dcyc = (self.f0 * CHUNK / FS) % 1.0; self.cyc = 0.0
        self.n0 = 0; self.xtail = np.zeros(OV, np.complex64); self.etail = np.zeros(OV, np.float32)
        self.fpred = None; self.fmiss = 0
        self.acq = []; self.epred = None; self.pps_next = 0; self.half = FS / 2.0; self.ek = 0; self.ewin = []
        self.rec = {"fields": [], "edges": [], "chunks": [], "events": []}
        self.pilot = []; self.edgebuf = []
        if write:
            os.makedirs(os.path.join(out, "raw"), exist_ok=True)
            self.fh = {n: open(os.path.join(out, n + ".jsonl"), "a") for n in ("fields", "edges", "chunks", "events")}
            self.fp = open(os.path.join(out, "pilot.c64"), "ab"); self.fe = open(os.path.join(out, "edges.f32"), "ab")
            self.ff = open(os.path.join(out, "fields.c64"), "ab")

    def emit(self, kind, row):
        line = json.dumps(row)                    # serialise in the selftest too: a numpy scalar in a row killed the first live run
        if self.write: self.fh[kind].write(line + "\n")
        else: self.rec[kind].append(row)

    # ---- PN511 field syncs ------------------------------------------------------------------------------------------
    def fields(self, xx, base):
        """Acquire with one full FFT correlation; then correlate DIRECTLY over +-W lags at each predicted field (~400x less
        work -- the full-chunk FFT ran at 2x real time on a Pi 5, 2026-10-11 trial).  sigma = peak over the median of the
        same window's lags outside +-EX of the peak (MAD-scaled), so it is a per-field local statistic."""
        end = self.n0 + CHUNK; L = self.ref.size
        if self.fpred is None:
            mag = np.abs(np.fft.ifft(np.fft.fft(xx, NF) * self.conjR)[:xx.size])
            med = float(np.median(mag)); mad = float(np.median(np.abs(mag - med))) * 1.4826 + 1e-12
            k = OV + int(np.argmax(mag[OV:]))
            if float(mag[k] - med) / mad < 12.0: return
            self.fpred = float(base + k); self.emit("events", {"ev": "field_acquire", "g": self.fpred, "sigma": round(float(mag[k] - med) / mad, 1)})
        while self.fpred + W + L < end:
            loc = int(round(self.fpred)) - base
            if loc - W < 0: self.fpred += STEP; continue
            cc = np.correlate(xx[loc - W: loc + W + L], self.ref, "valid"); seg = np.abs(cc)
            j = int(np.argmax(seg)); far = np.abs(np.arange(seg.size) - j) > EX
            med = float(np.median(seg[far])); mad = float(np.median(np.abs(seg[far] - med))) * 1.4826 + 1e-12
            s = (float(seg[j]) - med) / mad
            g = base + loc - W + subsample(cc, j)
            j0 = max(j - KL, 0); lags = np.zeros(2 * KL + 1, np.complex64); lags[:min(cc.size, j + KL + 1) - j0] = cc[j0:j + KL + 1]
            self.emit("fields", {"g": round(g, 4), "s": round(s, 1), "j0": base + loc - W + j0})
            if self.write: self.ff.write(lags.tobytes())
            if s >= 8.0: self.fpred = g + STEP; self.fmiss = 0
            else:
                self.fpred += STEP; self.fmiss += 1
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

    # ---- one chunk ---------------------------------------------------------------------------------------------------
    def chunk(self, x, t_host, qdepth=0, raw=None):
        t0 = time.time(); base = self.n0 - OV
        xx = np.concatenate([self.xtail, x]); e = (x.real * x.real + x.imag * x.imag).astype(np.float32)
        ee = np.concatenate([self.etail, e])
        self.fields(xx, base)
        self.edges(ee, base)
        rot = np.complex64(np.exp(-2j * np.pi * self.cyc))
        p = ((x * self.mix) * rot).reshape(-1, DEC).mean(1).astype(np.complex64)
        self.cyc = (self.cyc + self.dcyc) % 1.0
        if self.write: self.fp.write(p.tobytes())
        else: self.pilot.append(p)
        ci = self.n0 // CHUNK
        if raw is not None and self.write and ci % RAW_EVERY == 0:
            with open(os.path.join(self.out, "raw", f"{self.n0:014d}.u8"), "wb") as f: f.write(raw)
        self.emit("chunks", {"n0": self.n0, "t": round(t_host, 4), "peak": round(float(np.sqrt(e.max())), 4),
                             "rms": round(float(np.sqrt(e.mean())), 4), "ms": round((time.time() - t0) * 1e3, 1), "q": qdepth})
        self.xtail = x[-OV:].copy(); self.etail = e[-OV:].copy(); self.n0 += CHUNK
        if self.write and ci % 20 == 0:
            for f in (*self.fh.values(), self.fp, self.fe, self.ff): f.flush()


def run(a):
    import rtldirect as R
    from radiolock import radio
    pilot = P.channel_edge(a.chan) + P.PILOT_OFFSET; fc = pilot + 0.5e6
    idx = [i for i in range(R._lib.rtlsdr_get_device_count()) if R.serial_of(i) == a.serial]
    if len(idx) != 1: sys.exit(f"serial {a.serial}: found at {idx}")
    os.makedirs(a.out, exist_ok=True)
    stop = threading.Event()
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP): signal.signal(s, lambda *_: stop.set())
    with radio("lead", f"contobs ch{a.chan} continuous", device=f"rtl-{a.serial}"):
        rx = R.Rtl(index=idx[0], rate=FS, freq=fc, gain=a.gain)
        fc_rb = float(rx.freq)
        pins = {}
        for p in ("SDP0", "SDP1", "SDP2", "SDP3"):
            try: pins[p] = open(f"/sys/class/ptp/ptp0/pins/{p}").read().split()
            except OSError: pass
        meta = {"tool": "contobs.py", "sha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest(), "host": os.uname()[1],
                "serial": a.serial, "chan": a.chan, "pilot_nominal_hz": pilot, "fc_req_hz": fc, **rx.conditions,
                "xtal_hz": rx.xtal_hz, "gain_req_db": a.gain, "CHUNK": CHUNK, "DEC": DEC, "WE": WE, "OV": OV, "FS": FS,
                "pins_driver_state": pins, "start_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        json.dump(meta, open(os.path.join(a.out, "meta.json"), "w"), indent=1)
        ref = P.reference(FS, fc_rb, pilot, [(fc_rb - pilot - 0.45 * FS, fc_rb - pilot + 0.45 * FS)])
        pr = Proc(a.out, fc_rb, pilot, ref)
        q = queue.Queue(); st = {"lens": set(), "short": 0}
        def _cb(buf, blen, ctx):
            if blen != BUFLEN: st["short"] += 1
            q.put((time.time(), ctypes.string_at(buf, blen)))
        cb = R.CB(_cb)
        R._lib.rtlsdr_reset_buffer(rx.dev)
        th = threading.Thread(target=lambda: R._lib.rtlsdr_read_async(rx.dev, cb, None, 32, BUFLEN), daemon=True); th.start()
        t_end = time.time() + a.hours * 3600; t_settle = time.time() + 0.5
        acc, t_first, t_ref, last_res, short_seen = [], None, None, None, 0
        try:
            while not stop.is_set() and time.time() < t_end and not os.path.exists(os.path.join(a.out, "STOP")):
                try: t, b = q.get(timeout=2.0)
                except queue.Empty:
                    pr.emit("events", {"ev": "no_data_2s", "t": time.time()}); continue
                if t < t_settle: continue
                if st["short"] != short_seen:
                    pr.emit("events", {"ev": "short_buffer", "t": t, "n": st["short"]}); short_seen = st["short"]
                if not acc: t_first = t
                acc.append(b)
                if sum(len(c) for c in acc) < 2 * CHUNK: continue
                raw = b"".join(acc); acc = []
                if len(raw) != 2 * CHUNK:
                    pr.emit("events", {"ev": "misaligned", "bytes": len(raw)}); raw = raw[:2 * CHUNK]
                u = np.frombuffer(raw, np.uint8).astype(np.float32)
                x = ((u[0::2] - 127.5) + 1j * (u[1::2] - 127.5)).astype(np.complex64) / 127.5
                if t_ref is None: t_ref = t_first - pr.n0 / FS
                res = t_first - (t_ref + pr.n0 / FS)                     # host time ahead of the sample count
                if last_res is not None and res - last_res > 0.020:
                    pr.emit("events", {"ev": "suspect_drop", "n0": pr.n0, "step_ms": round((res - last_res) * 1e3, 1)})
                last_res = res if last_res is None else min(res, last_res + 0.002)   # follow slow drift, keep steps visible
                pr.chunk(x, t_first, q.qsize(), raw)
        finally:
            for _ in range(50):
                R._lib.rtlsdr_cancel_async(rx.dev); time.sleep(0.02)
                if not th.is_alive(): break
            th.join(2.0); rx.close()
            pr.emit("events", {"ev": "stop", "t": time.time(), "n_samples": pr.n0})
            for f in (*pr.fh.values(), pr.fp, pr.fe, pr.ff): f.close()


def _selftest():
    """Synthetic stream: PN511 field syncs every STEP, a 50 % square PPS (edge impulses at a half-second that is 30 ppm off
    nominal), the pilot tone at its nominal baseband frequency, noise.  Fires: every field found to < 0.3 sample; PPS
    acquired and every edge window centred within 5 samples; pilot phase CONTINUOUS across chunk boundaries (per-chunk
    mean phase sd < 0.01 rad, and equal to the injected 0.7 rad) -- the chunk-rotation bookkeeping is the bug this exists to catch."""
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
    pr2 = Proc(None, fc, pilot, ref, write=False)                      # no PPS: one failed acquisition, then the back-off holds
    for c in range(nch): pr2.chunk(x_nopps[c * CHUNK:(c + 1) * CHUNK], 0.0)
    weak = [r for r in pr2.rec["events"] if r["ev"] == "pps_weak"]
    assert len(weak) == 1 and not pr2.rec["edges"], pr2.rec["events"]
    print(f"selftest OK -- {got.size} fields (p99 err {np.percentile(err, 99):.3f} sample, worst bias by fraction {max(abs(b) for b in bias):.3f}), PPS acquired at "
          f"{ev[0]['sigma']:.0f} sigma, {len(off)} edge windows (last 10 within {max(err_e[-10:]):.0f} samples of truth), "
          f"{len(rt)} retrack(s), no-PPS stream backs off after one search ({weak[0]['sigma']} sigma), pilot per-chunk phase sd {np.std(ph):.4f} rad (truth 0.700, got {ph.mean():.3f}) across {nch} chunk boundaries")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--serial", default="BBG0"); ap.add_argument("--chan", type=int, default=33)
    ap.add_argument("--gain", type=float, default=22.9); ap.add_argument("--hours", type=float, default=12.0)
    ap.add_argument("--out", default=None); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest: _selftest()
    else:
        if not a.out: sys.exit("--out is required")
        run(a)
