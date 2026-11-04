#!/usr/bin/env python3
"""X310 GNSS-referenced ATSC pilot-offset captures, UHF ch14-36 (Survey, 2026-10-29, for the PTTI survey paper's trueness row
and ch19's -139 Hz question). Runs UNATTENDED under the caller's usrp lock.

Feed: CM-3424 out 1 RG-6 (DB8e combined) -> X310 WBX RFA, antenna RX2 (as the 10-17 TSID captures).
Per channel: tune to the channel centre (edge + 3 MHz), 10 MS/s, FIXED gain 15 dB (the WBX compresses above ~20 dB on this
feed, 10-17), capture SECS of clean samples, then (LIGHT work, the disk is the constraint):
  - mix the pilot (edge + 309,440.559 Hz) to DC using the REALISED tune, block-average by DEC -> 200 kS/s complex64;
  - keep a 0.1 s full-rate ci16 slice for level/compression checks;
  - write a JSON sidecar with the operating point and conditions() (clock/time source READ BACK).
REFUSES to run on the internal reference: a pilot offset against an unlocked TCXO is +1.35 ppm wrong (x310-clock-source-not-set).
MadHat's disk is ~75 % used (contobs stops at 78 %) and its SD card is congested, so full-rate 2 s IQ (~1.8 GB) is NOT kept:
this writes ~120 MB, to OUTDIR = /dev/shm/... (RAM), pulled to gt afterwards. NEVER point OUTDIR at the SD card.
usage: [FC_OFF_HZ=1e6] x310_pilot_cap.py OUTDIR [ch ...] [--keep-full 19,22,24,33] [--keep-full-s 2]
       (default ch 14-36; FC_OFF_HZ default 3e6 = channel centre)
       --keep-full CH,...  ALSO write the first --keep-full-s seconds (default 2, at most SECS) of the FULL-RATE capture for those
                           channels as ci16 (int16 I,Q interleaved, 4 B per complex sample: 80 MB per channel at 10 MS/s x 2 s),
                           as <base>_full<N>s.ci16 beside the narrowband files. Added 2026-11-04 (Survey) for ~100-field PN511
                           rate fits; the 0.1 s slice (4-5 fields) is too short (NOTES/ch22-step-test).
       --help is hardware-free.
       USRP_LOCK_HELD=1 to skip taking the usrp lock when the caller already holds it."""
import sys, os, json, time, contextlib
if "-h" in sys.argv or "--help" in sys.argv: print(__doc__); sys.exit(0)
sys.path.insert(0, os.path.expanduser("~/bbg/dev/tools"))
import numpy as np
from x310cap import X310
RATE, SECS, DEC, GAIN = 10e6, 2.0, 50, 15.0
FC_OFF = float(os.environ.get("FC_OFF_HZ", "3e6"))       # tune = edge + FC_OFF (default channel centre); 1e6 for the two-tune check
PIL = 309440.559
def edge(ch): return (470 + 6 * (ch - 14)) * 1e6
args = sys.argv[1:]; keep_full, keep_s = set(), 2.0
if "--keep-full" in args:
    i = args.index("--keep-full"); keep_full = {int(c) for c in args[i + 1].split(",")}; del args[i:i + 2]
if "--keep-full-s" in args:
    i = args.index("--keep-full-s"); keep_s = float(args[i + 1]); del args[i:i + 2]
assert 0 < keep_s <= SECS, ("--keep-full-s must be in (0, SECS]", keep_s, SECS)
out = args[0]; assert out.startswith("/dev/shm/"), "OUTDIR must be under /dev/shm (MadHat's SD card is congested)"; os.makedirs(out, exist_ok=True)
chans = [int(c) for c in args[1:]] or list(range(14, 37))
# refuse before any hardware if /dev/shm cannot hold the WHOLE run (Caleb, 2026-11-04: the first version sized only the keep-full
# files, but every channel also writes its narrowband .c64 and its 0.1 s ci16 slice into the same directory)
per_ch = int(SECS * RATE / DEC) * 8 + int(0.1 * RATE) * 4                       # nb200k complex64 + the 100 ms ci16 slice
need = (len(chans) * per_ch + len(keep_full & set(chans)) * int(RATE * keep_s) * 4) * 1.2
free = os.statvfs(out).f_bavail * os.statvfs(out).f_frsize
assert free > need, ("/dev/shm too small for this run", free, int(need))
if os.environ.get("USRP_LOCK_HELD") == "1": lock = contextlib.nullcontext()
else:
    from radiolock import radio; lock = radio("survey", "X310 RX2 on DB8e: GNSS-referenced pilot offsets ch14-36 (Bob)", device="usrp")
with lock:
    X = X310(rate=RATE, freq=edge(22) + 3e6, antenna="RX2", subdev_match="WBX")   # external 10 MHz/PPS; raises SystemExit if not locked
    cond = X.conditions(); print("conditions", json.dumps(cond, default=str), flush=True)
    assert str(cond.get("clock_source")) == "external", ("refusing: clock source", cond.get("clock_source"))
    try:
        for ch in chans:
            fc = edge(ch) + FC_OFF; X.set_freq_checked(fc); fr = float(X.freq)
            X.set_ifgr(X.gain_max - GAIN); time.sleep(0.2)
            x = rep = None
            for attempt in range(3):
                x, rep = X.capture(int(RATE * SECS))
                if x is not None and rep["clean"]: break
                print(f"ch{ch} attempt {attempt}: not clean ({rep.get('overflows')} overflows)", flush=True); time.sleep(1.0)
            if x is None or not rep["clean"]: print(f"ch{ch}: NO CLEAN CAPTURE", flush=True); continue
            fs = float(X.rate); n = (len(x) // DEC) * DEC
            pk = float(np.max(np.abs(np.r_[x.real[:n], x.imag[:n]])))
            off = (edge(ch) + PIL) - fr                                   # pilot at baseband, nominal, from the REALISED tune
            nb = np.empty(n // DEC, np.complex64); B = 1_000_000                # chunked: ~200 MB peak, not ~800 MB
            for i0 in range(0, n, B):
                i1 = min(n, i0 + B); t = np.arange(i0, i1, dtype=np.float64) / fs
                nb[i0 // DEC:i1 // DEC] = (x[i0:i1] * np.exp(-2j * np.pi * off * t).astype(np.complex64)).reshape(-1, DEC).mean(1)
            base = os.path.join(out, f"x310p_ch{ch}_fo{FC_OFF/1e6:g}")
            nb.tofile(base + "_nb200k.c64")
            sl = x[:int(0.1 * fs)]; iq = np.empty(2 * len(sl), np.int16); iq[0::2] = np.round(np.clip(sl.real, -1, 1) * 32767); iq[1::2] = np.round(np.clip(sl.imag, -1, 1) * 32767)
            iq.tofile(base + "_full100ms.ci16")
            if ch in keep_full:                                       # the full-rate record for long PN511 rate fits
                nk = min(int(keep_s * fs), len(x)); xk = x[:nk]; ik = np.empty(2 * nk, np.int16)
                ik[0::2] = np.round(np.clip(xk.real, -1, 1) * 32767); ik[1::2] = np.round(np.clip(xk.imag, -1, 1) * 32767)
                ik.tofile(base + f"_full{keep_s:g}s.ci16")
            meta = {"ch": ch, "fc_req": fc, "fc_realised": fr, "fs": fs, "dec": DEC, "fs_nb": fs / DEC, "pilot_nominal_hz": edge(ch) + PIL,
                    "pilot_baseband_nominal_hz": off, "secs": n / fs, "gain_db": GAIN, "adc_peak": pk, "rms": float(np.std(x[:n])),
                    "clean": rep["clean"], "overflows": rep.get("overflows"), "keep_full_s": (keep_s if ch in keep_full else None), "t": time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()),
                    "feed": "DB8e combined -> CM-3424 out 1 (RG-6, 4-5 m) -> X310 WBX RFA RX2, no notch, no pad", "conditions": cond}
            json.dump(meta, open(base + ".json", "w"), default=str)
            print(f"ch{ch} fc {fr:.0f} peak {pk:.3f} rms {meta['rms']:.4f} clean {rep['clean']}", flush=True)
    finally: X.close()
