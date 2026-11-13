#!/usr/bin/env python3
"""Reference-free band cycle on ONE RTL dongle, opened by SERIAL: what does this receiver, on THIS
antenna, at THIS site, hear -- levels, occupancy, availability, and how they move through the night
and across sunrise. Built for the 2026-09-27 FoB0 baseline of the two receivers that fly to FoB1.

NO WATERMARK IS ASSUMED. There is no comb and no PPS in the RF (NewHat's SDP header read zero on six
paths, 2026-09-26), so nothing here is a frequency reference: every absolute frequency is the
dongle's own TCXO (~1 ppm) plus the 22-bit DDC truncation. The measurands are the ones that survive
that -- level (with the gain and RMS recorded beside it), occupancy, duty cycle, run length -- and
they are stored per capture as a PSD, so the analysis can be re-chosen offline.

Per tune, per cycle: open the device (fresh state every time), capture ~0.5 s, Welch PSD at 1 kHz
bins, DC gated, band median, top peaks, and for ATSC tunes the pilot window. Raw uint8 IQ is kept
for every tune on 1-in-N cycles and for KEEP-tagged tunes on every cycle (lossless: the samples are
u8 scaled, so the round trip is exact and it is asserted on the first capture).

The dongle is opened once per direct-sampling branch per CYCLE (one handle at a time) and retuned in place within the branch (2026-09-29; per-tune open/close wedged the dongles four times in two nights), the SDPs and the NIC are never touched, pins and the PHC's
clock_name are READ at start and end so a reset during the run shows, and the run stops on a STOP
file, a hard UTC deadline, SIGTERM, or a derived disk floor -- whichever first.
"""
import argparse, json, os, re, shutil, signal, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

PINS = "/sys/class/ptp/ptp0/pins"
PILOT_OFFSET_HZ = 309_440.6                 # ATSC 1.0 pilot above the lower channel edge
R820T_STEPS = [0.0, 0.9, 1.4, 2.7, 3.7, 7.7, 8.7, 12.5, 14.4, 15.7, 16.6, 19.7, 20.7, 22.9, 25.4,
               28.0, 29.7, 32.8, 33.8, 36.4, 37.2, 38.6, 40.2, 42.1, 43.4, 43.9, 44.5, 48.0, 49.6]

def read_pins():
    try:
        return {p: open(os.path.join(PINS, p)).read().strip() for p in sorted(os.listdir(PINS))}
    except Exception as e:
        return {"error": repr(e)}

def read_soc_temp_c():
    """Pi SoC temperature (millidegrees in sysfs) -- a PROXY for the enclosure, logged per cycle because the PHC's XO
    moved ~3.5 ppm between outdoors and indoors (2026-09-28/30) and nobody had a temperature beside the data."""
    try:
        return int(open("/sys/class/thermal/thermal_zone0/temp").read().strip()) / 1000.0
    except Exception:
        return None

ADJ_MAX_AGE_S = 120.0

def read_adj_ppb(path):
    """The PHC's APPLIED frequency offset, in ppb, from the servo's own log -- the operating point the comb's
    sawtooth satellites are set by (f_m = 32000*frac(3906.25/(1+adj)), -125 Hz per +1 ppm), so a run that does
    not record it cannot have its satellite mask derived afterwards. tm2servo's converged log is three columns:
    elapsed_s  phase_ns  adj_ppb. Returns None -- never a guessed default -- if the file is absent or the tail
    holds no numeric row (CLAUDE.md: a default hides a broken data path behind a plausible value)."""
    if not path:
        return None
    try:
        if any(c in path for c in "*?["):                 # bbgld rotates extint-<start>.csv per (re)start: newest wins
            import glob as _g
            cands = sorted(_g.glob(path), key=os.path.getmtime)
            if not cands: return None
            path = cands[-1]
        # STALE = BROKEN: a servo that was stopped leaves a log whose last row is a plausible adj forever (NewHat,
        # 2026-10-05: tm2servo stopped 21:22Z, bbgld took the PHC, the old log kept answering). Refuse a tail older
        # than ADJ_MAX_AGE_S rather than record it as the operating point.
        if time.time() - os.path.getmtime(path) > ADJ_MAX_AGE_S:
            return None
        with open(path, "rb") as fh:
            fh.seek(0, 2); fh.seek(max(0, fh.tell() - 8192)); tail = fh.read().decode("utf-8", "replace")
        lines = tail.splitlines()
        hdr = None
        with open(path, "r", errors="replace") as fh2:
            first = fh2.readline()
        if first.startswith("#") and "applied_ppb" in first:   # bbgld extint CSV: '# t_unix,phase_ns,...,applied_ppb,...'
            hdr = [c.strip() for c in first.lstrip("# ").split()[0].split(",")]
            k = hdr.index("applied_ppb")
            for line in reversed(lines):
                f = line.strip().split(",")
                if len(f) == len(hdr) and not line.startswith("#"):
                    try: return float(f[k])
                    except ValueError: continue
            return None
        for line in reversed(lines):
            m = re.match(r"^\s*\d+\s+([-+]?\d+(?:\.\d+)?)\s+([-+]?\d+(?:\.\d+)?)\s*$", line)
            if m:
                return float(m.group(2))
    except Exception:
        return None
    return None

def read_phc_identity():
    """clock_name identifies the CARD, not the host (the two I210-T1s swapped hosts ~2026-09-22)."""
    try:
        return open(os.path.join(os.path.dirname(PINS), "clock_name")).read().strip()
    except Exception:
        return None

def atsc_edge_hz(ch):
    if 2 <= ch <= 4:   return (54 + 6 * (ch - 2)) * 1e6
    if 5 <= ch <= 6:   return (76 + 6 * (ch - 5)) * 1e6
    if 7 <= ch <= 13:  return (174 + 6 * (ch - 7)) * 1e6
    if 14 <= ch <= 36: return (470 + 6 * (ch - 14)) * 1e6
    raise ValueError(ch)

def plan(direct_branch, hf, lf=None):
    """The tune list for one dongle. Each entry: (label, fc_hz, direct, keep_raw_every_cycle, kind).
    ATSC tunes sit 0.5 MHz ABOVE the pilot so the pilot lands at -500 kHz: inside the 2.048 MS/s span,
    clear of the DC spike and of the decimation-filter roll-off."""
    P = []
    if direct_branch and lf:
        # WWVB 60 kHz (and the LF time stations) sit inside the 10 % edge gate of the 1.0 MHz tune, so they
        # need their own tune: at 0.3 MHz WWVB lands at -240 kHz offset, well inside the valid span, and its
        # real-signal image (-60 kHz absolute) at -360 kHz -- distinguishable. Raw kept every cycle.
        P.append(("LF/WWVB", lf, direct_branch, True, "lf"))
    if direct_branch:
        P.append(("MF 0-2 MHz", 1.0e6, direct_branch, True, "mf"))
        for f in hf:
            P.append((f"HF {f/1e6:g} MHz", f, direct_branch, f in (5e6, 10e6), "hf"))
    for f in range(89, 108, 2):
        P.append((f"FM {f} MHz", f * 1e6, 0, False, "fm"))
    for f in (109, 111, 113, 115, 117, 121, 127, 133):
        P.append((f"VOR/air {f} MHz", f * 1e6, 0, False, "air"))
    P.append(("NOAA 162.475", 162.475e6, 0, False, "noaa"))
    for ch in list(range(7, 14)) + list(range(14, 37)):
        pil = atsc_edge_hz(ch) + PILOT_OFFSET_HZ
        P.append((f"ATSC ch{ch}", pil + 0.5e6, 0, ch == 22, f"atsc:{ch}"))
    for f in (731, 739, 751, 875, 885, 930, 1955, 1975):
        P.append((f"cell/pager {f} MHz", f * 1e6, 0, False, "cell"))
    return P

def kind_from_label(lab):
    """Kind tag for a --tunes entry from its label, matching plan()'s tags; 'custom' when nothing matches."""
    m = re.match(r"ATSC ch(\d+)$", lab)
    if m: return f"atsc:{m.group(1)}"
    for pre, k in (("LF", "lf"), ("MF", "mf"), ("HF", "hf"), ("FM", "fm"), ("VOR", "air"), ("NOAA", "noaa"), ("cell", "cell")):
        if lab.startswith(pre): return k
    return "custom"

def analyse(x, fs, fc, kind, nfft=2048, dc_bins=3, ntop=10):
    """Welch PSD (Hann, 50% overlap-free segments), dB(P) = 10log10(mean |X|^2 / nfft). Returns the
    summary dict and the PSD in dB as float16. DC (+-dc_bins) is masked from every statistic."""
    n = (x.size // nfft) * nfft
    seg = x[:n].reshape(-1, nfft) * np.hanning(nfft).astype(np.float32)
    psd = (np.abs(np.fft.fftshift(np.fft.fft(seg, axis=1), axes=1)) ** 2).mean(axis=0) / nfft
    db = 10 * np.log10(psd + 1e-30)
    f = fc + np.fft.fftshift(np.fft.fftfreq(nfft, 1 / fs))
    mid = nfft // 2
    valid = np.ones(nfft, bool); valid[mid - dc_bins: mid + dc_bins + 1] = False
    edge = int(nfft * 0.1); valid[:edge] = False; valid[-edge:] = False        # decimation roll-off
    med = float(np.median(db[valid]))
    out = {"median_dbp": med, "dc_dbp": float(db[mid]), "rbw_hz": float(fs / nfft), "nfft": nfft, "window": "hann",
           "occupied_frac_6db": float(np.mean(db[valid] > med + 6)),
           "occupied_frac_12db": float(np.mean(db[valid] > med + 12))}
    # local maxima >= 6 dB over the median, best first
    d = np.where(valid, db, -np.inf)
    lm = (d[1:-1] > d[:-2]) & (d[1:-1] >= d[2:]) & (d[1:-1] > med + 6)
    idx = np.nonzero(lm)[0] + 1
    idx = idx[np.argsort(d[idx])[::-1]][:ntop]
    out["peaks"] = [[float(f[i]), round(float(db[i] - med), 2), round(float(db[i]), 2)] for i in idx]
    if kind == "lf":
        out["stations"] = {}
        for name, fst in (("WWVB", 60e3), ("WWVB_image", -60e3), ("MSF_DCF77_60_77.5k", 77.5e3), ("CHU_3.33_alias", None)):
            if fst is None: continue
            w = (np.abs(f - fst) <= 2e3) & valid
            if w.any():
                j = int(np.argmax(np.where(w, db, -np.inf)))
                out["stations"][name] = {"expected_hz": fst, "peak_hz": float(f[j]), "over_median_db": round(float(db[j] - med), 2), "dbp": round(float(db[j]), 2)}
    if kind.startswith("atsc:"):
        ch = int(kind.split(":")[1]); pil = atsc_edge_hz(ch) + PILOT_OFFSET_HZ
        w = (np.abs(f - pil) <= 5e3) & valid
        if w.any():
            j = int(np.argmax(np.where(w, db, -np.inf)))
            out["pilot"] = {"expected_hz": pil, "peak_hz": float(f[j]), "over_median_db": round(float(db[j] - med), 2),
                            "dbp": round(float(db[j]), 2), "n_bins": int(w.sum())}
        inb = (f >= atsc_edge_hz(ch)) & (f <= atsc_edge_hz(ch) + 6e6) & valid
        out["channel_mean_over_median_db"] = round(float(10 * np.log10(np.mean(psd[inb]) + 1e-30) - med), 2) if inb.any() else None
    return out, db.astype(np.float16)

def to_u8(x):
    """Exact inverse of rtldirect's (u8 - 127.5)/127.5 scaling."""
    v = np.empty(2 * x.size, np.float32); v[0::2] = x.real; v[1::2] = x.imag
    return np.clip(np.round(v * 127.5 + 127.5), 0, 255).astype(np.uint8)

def from_u8(u):
    """rtldirect's own expression, verbatim (complex64 divided by a real): a real-valued inverse rounds
    differently in the last ulp and a bitwise comparison against it FAILS on live samples (2026-09-27)."""
    a = u.astype(np.float32)
    return ((a[0::2] - 127.5) + 1j * (a[1::2] - 127.5)).astype(np.complex64) / 127.5

def roundtrip_exact(x):
    """True iff x came from u8 samples under rtldirect's scaling: the un-scaled values sit on integers
    (model check) AND re-decoding the bytes reproduces x bit for bit (file check)."""
    v = np.empty(2 * x.size, np.float32); v[0::2] = x.real; v[1::2] = x.imag
    w = v * 127.5 + 127.5
    if np.abs(w - np.round(w)).max() > 1e-2: return False
    return np.array_equal(from_u8(to_u8(x)), x)

def gain_for_cycle(gain_cycle, cyc, default):
    """The requested tuner gain for cycle `cyc`: item cyc %% len of --gains, else the fixed --gain."""
    return gain_cycle[cyc % len(gain_cycle)] if gain_cycle else default


def raw_arms(gain_cycle, raw_every, raw_phase, ncyc=1000):
    """How many of the first ncyc cycles keep raw at EACH gain arm, on the run-local count. A grid raw_phase aliases the same
    way, so main() refuses gcd(len(gains), raw_every) > 1 in BOTH paths. A zero is the coprime-interleave trap: raw at one
    gain only, invisible in the totals."""
    n = len(gain_cycle) if gain_cycle else 1
    out = [0] * n
    for c in range(ncyc):
        if raw_phase is None and c % raw_every == 0: out[c % n] += 1
    return out


def selftest():
    fs, fc = 2.048e6, 519.0e6 + 0.5e6 - 0.0
    ch = 22; pil = atsc_edge_hz(ch) + PILOT_OFFSET_HZ; fc = pil + 0.5e6
    n = 1 << 20; t = np.arange(n) / fs; rng = np.random.default_rng(1)
    x = (rng.standard_normal(n) + 1j * rng.standard_normal(n)).astype(np.complex64) * 0.01
    x += (0.05 * np.exp(2j * np.pi * (pil - fc) * t)).astype(np.complex64)          # pilot at -500 kHz
    x += (0.02 * np.exp(2j * np.pi * (300e3) * t)).astype(np.complex64)             # a second tone
    x += (0.3 + 0j)                                                                  # a DC spike, must be gated
    s, db = analyse(x, fs, fc, f"atsc:{ch}")
    assert s["pilot"] and abs(s["pilot"]["peak_hz"] - pil) <= 1e3 and s["pilot"]["over_median_db"] > 20, s.get("pilot")
    assert all(abs(p[0] - fc) > 5e3 for p in s["peaks"]), "DC leaked into the peak list"
    assert abs(s["peaks"][0][0] - pil) <= 1e3 and abs(s["peaks"][1][0] - (fc + 300e3)) <= 1e3, s["peaks"][:2]
    assert s["occupied_frac_6db"] < 0.02, s["occupied_frac_6db"]
    assert s["rbw_hz"] == 1000.0, "RBW must be recorded BESIDE every peak figure (a CW peak scales with RBW, the median does not)"
    # an LF tune finds a 60 kHz tone at -240 kHz offset and reports it as WWVB, image slot separate
    fc_lf = 0.3e6; xl = (rng.standard_normal(n) + 1j * rng.standard_normal(n)).astype(np.complex64) * 0.01
    xl += (0.05 * np.exp(2j * np.pi * (60e3 - fc_lf) * t)).astype(np.complex64)
    sl, _ = analyse(xl, fs, fc_lf, "lf")
    assert abs(sl["stations"]["WWVB"]["peak_hz"] - 60e3) <= 1e3 and sl["stations"]["WWVB"]["over_median_db"] > 20, sl["stations"]
    assert sl["stations"]["WWVB_image"]["over_median_db"] < 10, sl["stations"]["WWVB_image"]
    # the raw retention path must be lossless on real u8-scaled samples
    u = rng.integers(0, 256, 2 * 4096, dtype=np.uint8)
    xr = from_u8(u); assert np.array_equal(to_u8(xr), u), "u8 round trip not exact"
    assert roundtrip_exact(xr) and not roundtrip_exact(xr * 0.999), "roundtrip_exact must pass real samples and FAIL rescaled ones"
    # --gains alternates by cycle and covers both arms equally over any even span; no --gains means the fixed gain
    gc = [29.7, 19.7]; seq = [gain_for_cycle(gc, c, 99.0) for c in range(306)]
    assert seq[:4] == [29.7, 19.7, 29.7, 19.7] and seq.count(29.7) == seq.count(19.7) == 153, seq[:6]
    assert gain_for_cycle(None, 7, 29.7) == 29.7 and gain_for_cycle([14.4], 5, 0.0) == 14.4
    # raw retention must cover EVERY gain arm: an even raw_every against a 2-arm --gains keeps raw at one gain only
    assert 0 in raw_arms(gc, 2, None) and 0 in raw_arms(gc, 4, None) and 0 not in raw_arms(gc, 1, None) and 0 not in raw_arms(gc, 3, None)
    assert raw_arms(None, 10, None) == [100]
    # a step-down on clip picks the next lower real tuner step
    assert step_down(29.7) == 28.0 and step_down(0.0) == 0.0
    # the plan has no duplicate tunes and every ATSC pilot is inside the span at -500 kHz
    for br in (1, 2):
        P = plan(br, [2.5e6, 5e6, 7.5e6, 10e6, 12.5e6]); assert len({p[1] for p in P}) == len(P)
        for lab, f, d, k, kind in P:
            if kind.startswith("atsc:"):
                assert abs((atsc_edge_hz(int(kind[5:])) + PILOT_OFFSET_HZ) - (f - 0.5e6)) < 1
    import calendar; assert time.strftime("%H:%M", time.gmtime(calendar.timegm(time.strptime("2026-09-27T12:15", "%Y-%m-%dT%H:%M")))) == "12:15"
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".log", delete=False) as fh:
        fh.write("=== supervisor: starting tm2servo run 36000 at 2026-09-30T21:47:47Z ===\n")
        fh.write("   1315       -211    +27242.7  \n   1333       -180    +27240.6  \n")
        alog = fh.name
    assert read_adj_ppb(alog) == 27240.6, read_adj_ppb(alog)
    with open(alog, "a") as fh: fh.write("Traceback (most recent call last):\n  File x\n")
    assert read_adj_ppb(alog) == 27240.6, "a non-numeric tail must not hide the last real row"
    assert read_adj_ppb("/nonexistent/servo.log") is None and read_adj_ppb(None) is None
    os.unlink(alog)
    print(f"selftest OK: pilot {s['pilot']['over_median_db']} dB over median at {s['pilot']['peak_hz']:.0f}, "
          f"DC {s['dc_dbp']:.1f} dB(P) gated, {len(plan(2,[5e6,10e6]))} tunes in a Q-branch plan")

def set_gain(r, g):
    """Set the tuner gain on an OPEN handle (rtldirect has no setter); the readback is librtlsdr's cached echo."""
    from rtldirect import _lib
    _lib.rtlsdr_set_tuner_gain_mode(r.dev, 1)
    _lib.rtlsdr_set_tuner_gain(r.dev, int(round(g * 10)))
    r.gain = _lib.rtlsdr_get_tuner_gain(r.dev) / 10.0
    r.conditions["tuner_gain_db"] = r.gain
    return r.gain

def step_down(g):
    lower = [s for s in R820T_STEPS if s < g - 1e-6]
    return lower[-1] if lower else g

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--serial", required=True)
    ap.add_argument("--direct-branch", type=int, required=True, help="2 = Q (Blog V3), 1 = I (NESDR SMArt v5), 0 = none")
    ap.add_argument("--antenna", required=True, help="recorded VERBATIM as a claim, e.g. '72 cm telescoping whip (per Bob, unverified)'")
    ap.add_argument("--hf", default="2.5,5,7.5,10,12.5", help="HF tunes in MHz for the direct branch")
    ap.add_argument("--lf", type=float, default=None, help="LF tune in MHz on the direct branch (0.3 puts WWVB 60 kHz at -240 kHz); off by default")
    ap.add_argument("--tunes", default=None, help="REPLACE the built-in plan with an explicit list 'label@MHz[@direct[@keep]]', comma-separated, e.g. 'ATIS ORD@135.4,ATIS MDW@132.75@0@1' -- for a targeted campaign such as the airband voice-weather survey")
    ap.add_argument("--gain", type=float, default=29.7)
    ap.add_argument("--gains", default=None, help="ALTERNATE the tuner gain by cycle: comma list, cycle n uses item n %% len for every "
                    "tuner-mode tune (e.g. '29.7,19.7' for a gain-step A/B interleaved through the night). Overrides --gain. "
                    "The readback is librtlsdr's cached echo, so verify the step FROM THE DATA (rms)")
    ap.add_argument("--rate", type=float, default=2.048e6)
    ap.add_argument("--nsamp", type=int, default=1 << 20)
    ap.add_argument("--period", type=float, default=240.0, help="seconds between cycle STARTS")
    ap.add_argument("--raw-every", type=int, default=10, help="keep raw for every tune on 1-in-N cycles")
    ap.add_argument("--raw-phase", type=int, default=None, help="if set, a cycle keeps full raw when its UTC GRID SLOT "
                    "int(round(t_start/period)) %% raw-every == raw-phase -- survives restarts and skipped slots, and pairs "
                    "with bbgld's keep_every_k on another host (default: run-local cycle count)")
    ap.add_argument("--until", default=None, help="hard UTC deadline, e.g. 2026-09-27T12:15")
    ap.add_argument("--cycles", type=int, default=0)
    ap.add_argument("--out", required=True)
    ap.add_argument("--note", default="")
    ap.add_argument("--who", default="survey")
    ap.add_argument("--floor-mb", type=float, default=None, help="disk floor in MB, overriding the derived max(2 GB, 50 raw); "
                    "for a small RAM --out (e.g. a 1 GB /dev/shm) where the derived floor exceeds the whole filesystem")
    ap.add_argument("--adj-log", default=None, help="servo log to read the PHC's applied adj (ppb) from, per cycle")
    ap.add_argument("--dead-after", type=int, default=12, help="consecutive sample-less captures that make the run ABORT and EXIT (a dead process is what every watch sees; a run cycling on failures is not)")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--dry", action="store_true", help="print the plan and exit")
    a = ap.parse_args()
    if a.selftest: selftest(); return
    hf = [float(v) * 1e6 for v in a.hf.split(",") if v.strip()]
    P = plan(a.direct_branch, hf, a.lf * 1e6 if a.lf else None)
    if a.tunes:
        P = []
        for item in a.tunes.split(","):
            parts = [x.strip() for x in item.split("@")]
            lab, f = parts[0], float(parts[1]) * 1e6; d = int(parts[2]) if len(parts) > 2 else 0; keep = bool(int(parts[3])) if len(parts) > 3 else False
            # kind: explicit 5th field, else inferred from the label so a --tunes plan gets the SAME per-capture analysis
            # as the built-in one (an 'ATSC chNN' entry tagged 'custom' records NO pilot metrics -- found 2026-10-05 on
            # BBG3's first light, where firstlight_check then reported '0 of 0 pilots' over 30 ATSC captures)
            kind = parts[4] if len(parts) > 4 else kind_from_label(lab)
            P.append((lab, f, d, keep, kind))
        assert len({x[1] for x in P}) == len(P), "duplicate tune frequencies in --tunes"
    if a.gains:                                          # BEFORE --dry and any hardware, so the refusal is testable off-host
        # BOTH raw paths alias the same way: the run-local cyc %% raw_every, and the grid slot %% raw_every (slot = cyc +
        # const when no period is skipped) -- so refuse on gcd > 1 whichever is used (Caleb: the raw_phase path was unguarded)
        import math
        gc0 = [float(v) for v in a.gains.split(",")]; ra = raw_arms(gc0, a.raw_every, None)
        print(f"  raw kept per gain arm over 1000 cycles: {dict(zip(gc0, ra))}", flush=True)
        if 0 in ra or math.gcd(len(gc0), a.raw_every) > 1: sys.exit(f"!! --gains {gc0} with --raw-every {a.raw_every}: raw would be kept at ONE gain only "
                             "(gcd > 1, the coprime-interleave trap) -- use an odd --raw-every or --raw-every 1")
    if a.dry:
        for i, (lab, f, d, k, kind) in enumerate(P): print(f"{i:3d} {lab:22s} {f/1e6:10.4f} MHz direct={d} keep={k} {kind}")
        print(len(P), "tunes"); return

    from rtldirect import Rtl, serial_of, _lib
    from radiolock import radio as _radio
    import ctypes
    _lib.rtlsdr_get_device_count.restype = ctypes.c_uint
    ndev = _lib.rtlsdr_get_device_count()
    hits = [i for i in range(ndev) if serial_of(i) == a.serial]
    if len(hits) != 1: sys.exit(f"!! {len(hits)} dongles with serial {a.serial!r} among {ndev} -- refusing to guess")
    idx = hits[0]
    os.makedirs(os.path.join(a.out, "raw"), exist_ok=True)
    stopfile = os.path.join(os.path.dirname(a.out.rstrip("/")), "STOP")
    t_until = None
    if a.until:
        import calendar
        t_until = calendar.timegm(time.strptime(a.until, "%Y-%m-%dT%H:%M"))     # the string is UTC; mktime would apply local DST
    raw_bytes = 2 * a.nsamp
    floor_bytes = max(2_000_000_000, 50 * raw_bytes)              # derived: 50 raw captures, never under 2 GB
    if a.floor_mb is not None:                                      # explicit override (I/O only): small RAM targets
        floor_bytes = int(a.floor_mb * 1e6)
    gain_cycle = [float(v) for v in a.gains.split(",")] if a.gains else None
    if gain_cycle:
        assert all(g >= 0 for g in gain_cycle) and len(gain_cycle) >= 1, gain_cycle
    gains = {i: (gain_cycle[0] if gain_cycle else a.gain) for i in range(len(P))}
    meta = {"kind": "meta", "t": time.time(), "serial": a.serial, "index": idx, "ndev": ndev, "host": os.uname().nodename,
            "antenna_claim": a.antenna, "direct_branch": a.direct_branch, "rate_hz": a.rate, "nsamp": a.nsamp,
            "gain_req": a.gain, "gain_cycle": gain_cycle, "period_s": a.period, "raw_every": a.raw_every, "until": a.until, "stopfile": stopfile,
            "floor_bytes": floor_bytes, "note": a.note, "reference": "NONE -- no comb, no PPS in the RF; frequencies are the dongle TCXO + DDC grid",
            "pins_before": read_pins(), "phc_clock_name": read_phc_identity(), "soc_temp_c_start": read_soc_temp_c(),
            "adj_log": a.adj_log, "adj_ppb_start": read_adj_ppb(a.adj_log),
            "plan": [{"i": i, "label": l, "fc_hz": f, "direct": d, "keep": k, "kind": kind} for i, (l, f, d, k, kind) in enumerate(P)],
            "argv": sys.argv}
    stop = {"flag": False, "why": None}
    def _sig(signum, *_): stop["flag"] = True; stop["why"] = f"signal {signum}"
    signal.signal(signal.SIGTERM, _sig); signal.signal(signal.SIGINT, _sig)
    jl = os.path.join(a.out, "scan.jsonl")
    with _radio(a.who, f"nightscan.py {a.serial} {len(P)} tunes every {a.period:.0f} s", device=f"rtl-{a.serial}"), open(jl, "a") as fh:
        fh.write(json.dumps(meta) + "\n"); fh.flush()
        print(f"  {a.serial} is index {idx} of {ndev}; {len(P)} tunes; cycle every {a.period:.0f} s; until {a.until}; STOP={stopfile}", flush=True)
        cyc = 0; roundtrip_checked = False; dead_streak = 0
        t0 = time.time()                                       # cycle grid anchor: cycles start at t0 + n*period
        handles = {}; opens = {}; reopens = {}                 # per direct-sampling branch: 0 (tuner) / 1 / 2
        while not stop["flag"]:
            if a.cycles and cyc >= a.cycles: stop["why"] = "cycles"; break
            if t_until and time.time() >= t_until: stop["why"] = "deadline"; break
            if os.path.exists(stopfile): stop["why"] = "STOP file"; break
            free = shutil.disk_usage(a.out).free
            if free < floor_bytes:
                fh.write(json.dumps({"kind": "abort", "t": time.time(), "why": "disk", "free_bytes": free, "floor_bytes": floor_bytes}) + "\n")
                stop["why"] = "disk floor"; break
            # next GRID tick after now, not now+period: a cycle that overruns (gain search, slow host) used to lock
            # its overrun in as a permanent lag against a sibling host launched on the same boundary -- run12
            # 2026-10-05, BBG0 +62..68 s and NESDR1 +15..21 s behind MadHat from cycle 2 on, tight within a cycle
            slot = int(round(time.time() / a.period))           # UTC grid slot of this cycle's start
            t_next = t0 + a.period * (int((time.time() - t0) // a.period) + 1)
            psds = {}
            g_cyc = gain_for_cycle(gain_cycle, cyc, None)
            if gain_cycle:                                     # each cycle STARTS at its arm's gain (a clip step-down is per cycle)
                for i in gains: gains[i] = g_cyc
            for i, (lab, f, d, keep, kind) in enumerate(P):
                if stop["flag"] or os.path.exists(stopfile): break
                rec = {"kind": "cap", "cyc": cyc, "i": i, "label": lab, "t": time.time(), "kind_tag": kind, "gain_req_cycle": g_cyc}
                r = None
                try:
                    # ONE OPEN PER BRANCH PER CYCLE (rtldirect.retune, Caleb 2026-09-29): the dongles wedged after
                    # 2,000-9,200 opens on four occasions with per-tune open/close; retune on the open handle spends
                    # ~2 opens per cycle instead of ~64. A capture that returns nothing closes and
                    # reopens that branch's handle once (counted), which is also the experiment that separates a
                    # per-open hazard from a per-capture one.
                    attempts = []
                    for _try in range(5):
                        r = handles.get(d)
                        if r is None:
                            # ONE HANDLE AT A TIME: a dongle cannot be opened twice (usb_claim_interface -6 killed the
                            # first open-once run, 2026-09-30 03:32Z), so close the other branch's handle before
                            # opening this one -- the plan groups tunes by branch, so this is ~2 opens per cycle
                            for kb, hb in list(handles.items()):
                                if hb is not None and kb != d:
                                    try: hb.close()
                                    except Exception: pass
                                    handles[kb] = None
                            r = Rtl(idx, rate=a.rate, freq=f, direct=d, gain=(gains[i] if d == 0 else None), agc=0)
                            handles[d] = r; opens[d] = opens.get(d, 0) + 1
                        else:
                            r.retune(f)
                            if d == 0: set_gain(r, gains[i])
                        x, rep = r.capture(a.nsamp)
                        clip = float(np.mean((np.abs(x.real) >= 1.0) | (np.abs(x.imag) >= 1.0))) if x is not None else None
                        attempts.append([r.gain, clip])
                        if x is None:
                            # dead capture: drop this handle, reopen once for the next attempt
                            try: r.close()
                            except Exception: pass
                            handles[d] = None; reopens[d] = reopens.get(d, 0) + 1; rec["reopened"] = reopens[d]
                            if _try >= 1: break
                            continue
                        if d != 0 or clip <= 1e-4 or gains[i] <= 0.0 or _try == 4: break   # keep the LAST capture even if it still clips
                        gains[i] = step_down(gains[i])                             # clipped: step DOWN and recapture now
                    if g_cyc is not None and d == 0: rec["gain_stepped"] = bool(abs(r.gain - g_cyc) > 0.05)   # APPLIED != requested
                    rec.update({"fc_hz": float(r.freq), "rate_hz": float(r.rate), "direct": r.direct, "gain_db": r.gain,
                                "xtal_hz": r.xtal_hz, "agc_commanded": 0, "gain_attempts": attempts,
                                "opens_this_branch": opens.get(d), "reopens_this_branch": reopens.get(d, 0)})
                    rec["rep"] = {k: rep.get(k) for k in ("clean", "short_buffers", "forced_deadline", "why") if k in rep}
                    if x is not None:
                        x = np.asarray(x, dtype=np.complex64)
                        rec["n"] = int(x.size)
                        rec["rms"] = float(np.sqrt(np.mean(np.abs(x) ** 2)))
                        rec["adc_peak"] = float(max(np.abs(x.real).max(), np.abs(x.imag).max()))
                        rec["clip_frac"] = float(np.mean((np.abs(x.real) >= 1.0) | (np.abs(x.imag) >= 1.0)))
                        s, db = analyse(x, float(r.rate), float(r.freq), kind)
                        rec.update(s); psds[str(i)] = db
                        if keep or ((slot % a.raw_every == a.raw_phase) if a.raw_phase is not None else (cyc % a.raw_every == 0)):
                            u = to_u8(x)
                            if not roundtrip_checked:
                                assert roundtrip_exact(x), "u8 round trip not exact on live samples"
                                roundtrip_checked = True; rec["roundtrip_asserted"] = True
                            fp = os.path.join(a.out, "raw", f"c{cyc:04d}_t{i:02d}.u8"); u.tofile(fp); rec["raw"] = os.path.relpath(fp, a.out)
                except Exception as e:
                    rec["err"] = repr(e)[:300]
                    # an exception on the open handle (retune failure, claim error) is a reason to reopen next time
                    try:
                        if handles.get(d) is not None: handles[d].close()
                    except Exception: pass
                    handles[d] = None
                fh.write(json.dumps(rec) + "\n"); fh.flush()
                # LIVENESS: 2026-09-27 both dongles went silent (forced_deadline, zero samples, no exception) and the
                # run cycled for 5 h writing failures that a line count read as data. N in a row -> abort and EXIT.
                dead_streak = 0 if "rms" in rec else dead_streak + 1
                if dead_streak >= a.dead_after:
                    fh.write(json.dumps({"kind": "abort", "t": time.time(), "why": f"{dead_streak} consecutive captures without samples",
                                         "last": rec.get("rep"), "pins": read_pins()}) + "\n"); fh.flush()
                    print(f"ABORT: {dead_streak} consecutive captures without samples (last rep {rec.get('rep')}) -- dongle or USB stack is dead; exiting", flush=True)
                    stop["flag"] = True; stop["why"] = "dead captures"; break
            if psds:
                np.savez(os.path.join(a.out, f"psd_c{cyc:04d}.npz"), fc=np.array([P[int(k)][1] for k in psds]), idx=np.array([int(k) for k in psds]),
                         db=np.stack([psds[k] for k in psds]))
            fh.write(json.dumps({"kind": "cycle", "cyc": cyc, "t": time.time(), "gain_req_cycle": g_cyc, "soc_temp_c": read_soc_temp_c(),
                                 "adj_ppb": read_adj_ppb(a.adj_log), "tunes_ok": len(psds)}) + "\n"); fh.flush()
            print(f"  cycle {cyc} done at {time.strftime('%H:%M:%SZ', time.gmtime())}: {len(psds)}/{len(P)} tunes, SoC {read_soc_temp_c()} C", flush=True)
            cyc += 1
            while not stop["flag"] and time.time() < t_next:
                if os.path.exists(stopfile) or (t_until and time.time() >= t_until): break
                time.sleep(1.0)
        for hnd in handles.values():
            try:
                if hnd is not None: hnd.close()
            except Exception: pass
        fh.write(json.dumps({"kind": "end", "t": time.time(), "cycles": cyc, "why": stop["why"], "pins_after": read_pins(),
                             "phc_clock_name_after": read_phc_identity(), "gains_final": gains,
                             "opens_per_branch": opens, "reopens_per_branch": reopens}) + "\n")
        print(f"  end: {cyc} cycles, stop = {stop['why']}; pins_after {read_pins()}", flush=True)

if __name__ == "__main__":
    main()
