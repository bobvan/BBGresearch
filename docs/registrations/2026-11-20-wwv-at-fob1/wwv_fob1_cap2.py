#!/usr/bin/env python3
"""wwv_fob1_cap2 -- timed pieces from ONE RTL-SDR on NewHat, to RAM, bytes written as they arrive (Survey, 2026-11-20).

v2 of wwv_fob1_cap.py (run 2026-11-19).  Two changes:
  1. The samples are NOT converted: the callback's unsigned bytes are joined and written.  (v1 went through complex64 and
     a 35 s piece cost about 160 MB on a 2 GB host; this costs about 35 MB.)  capture_raw() below is rtldirect.Rtl.capture()
     of main (sha a2cdfc4d0ccc9a12) copied line for line up to its join -- settle discard, cancel from a SEPARATE thread,
     hard deadline, the same report -- with the conversion dropped.
  2. A piece is described by a --plan entry  HH:MM:SS,SECS,MODE,FC,GAIN,LABEL  (UTC today; MODE 'd1'/'d2' = direct sampling
     branch 1/2, 't' = tuner; GAIN in dB for tuner mode, '-' for direct), so one invocation can alternate a tuner piece on
     a broadcast pilot with a direct-sampling piece at HF.  One open per piece, by SERIAL, closed after it.
Pieces go to OUT (default /dev/shm/wwv_fob1) as LABEL_<UTC>_pNNN.u8 (interleaved unsigned 8-bit I,Q) with a .json sidecar
written LAST.  Nothing is written to the SD card, nothing is armed, the pins are READ, nothing is deleted.
GUARDS before EVERY piece (a failed guard SKIPS the piece and logs why): OUT/HOLD exists; MemAvailable < 450 MB; /dev/shm free <
piece + 300 MB; bytes already in OUT + piece > --cap-mb (150); the start already more than 2 s past; the previous piece
FAILED (then every later piece is skipped: a wedged dongle is not opened again).
--help and --dry-run touch no hardware.  --plan-file FILE reads one entry per line."""
import sys, argparse, os, json, time, datetime, shutil
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--serial", required=True); ap.add_argument("--rate", type=float, default=250000.0)
ap.add_argument("--plan", nargs="*", default=[]); ap.add_argument("--plan-file")
ap.add_argument("--out", default="/dev/shm/wwv_fob1"); ap.add_argument("--cap-mb", type=float, default=150.0)
ap.add_argument("--tools", default=os.path.expanduser("~/bbg/prod/tools")); ap.add_argument("--dry-run", action="store_true")
a = ap.parse_args()
if not (225001 <= a.rate <= 300000 or 900001 <= a.rate <= 3200000): sys.exit("refusing --rate outside the RTL2832's two ranges")
if a.rate > 300000: sys.exit("refusing a rate above 300 kS/s on this host today (the 2026-11-19 wedge followed rapid opens at 2.048 MS/s)")
if not a.out.startswith("/dev/shm/"): sys.exit("refusing --out outside /dev/shm (SD write budget)")
entries = list(a.plan) + ([l.strip() for l in open(a.plan_file) if l.strip() and not l.startswith("#")] if a.plan_file else [])
if not entries: sys.exit("no plan")
today = datetime.datetime.now(datetime.timezone.utc).date(); plan = []
for e in entries:
    hms, secs, mode, fc, gain, label = e.split(","); secs = float(secs); fc = float(fc)
    if mode not in ("d1", "d2", "t"): sys.exit(f"bad mode in {e}")
    if fc < 1e5: sys.exit(f"refusing fc below 100 kHz in {e}: almost certainly MHz given to a Hz argument")
    if mode == "t" and not (24e6 <= fc <= 1.7e9): sys.exit(f"tuner mode outside 24 MHz to 1.7 GHz in {e}")
    if mode != "t" and fc > 14.4e6: sys.exit(f"direct sampling above 14.4 MHz in {e}")
    if secs * a.rate * 2 > 20e6: sys.exit(f"refusing a piece over 20 MB in {e}")
    if hms == "now": t = time.time() + 4.0 + sum(q["secs"] + 15.0 for q in plan)
    else:
        h, m, s = hms.split(":"); t = datetime.datetime(today.year, today.month, today.day, int(h), int(m), int(float(s)), tzinfo=datetime.timezone.utc).timestamp() + float(s) % 1
    plan.append(dict(t=t, secs=secs, mode=mode, fc=fc, gain=None if gain == "-" else float(gain), label=label))
plan.sort(key=lambda p: p["t"])
for p, q in zip(plan, plan[1:]):
    if q["t"] < p["t"] + p["secs"] + 5.0: sys.exit(f"plan entries overlap or leave under 5 s between pieces near {datetime.datetime.fromtimestamp(q['t'], datetime.timezone.utc):%H:%M:%S}")
print(f"wwv_fob1_cap2: {len(plan)} piece(s) from rtl-{a.serial} at {a.rate:.0f} S/s -> {a.out}; total {sum(p['secs'] for p in plan) * a.rate * 2 / 1e6:.0f} MB")
for p in plan[:6] + ([None] if len(plan) > 8 else []) + plan[-2:] * (len(plan) > 8):
    print("   ..." if p is None else f"   {datetime.datetime.fromtimestamp(p['t'], datetime.timezone.utc):%H:%M:%S}Z  {p['secs']:5.1f} s  {p['mode']:2s}  {p['fc'] / 1e6:11.6f} MHz  gain {p['gain']}  {p['label']}")
if a.dry_run: sys.exit(0)
sys.path.insert(0, a.tools)
import ctypes, threading
import numpy as np
from radiolock import radio
import rtldirect as RD
os.makedirs(a.out, exist_ok=True); LOG = os.path.join(a.out, "cap2.log")
def log(msg):
    line = datetime.datetime.now(datetime.timezone.utc).strftime("%FT%TZ ") + msg; print(line, flush=True); open(LOG, "a").write(line + "\n")
def memavail(): return int([l for l in open("/proc/meminfo") if l.startswith("MemAvailable")][0].split()[1]) * 1024
def pins():
    o = {}
    for p in ("SDP0", "SDP1", "SDP2", "SDP3"):
        try: o[p] = open(f"/sys/class/ptp/ptp0/pins/{p}").read().strip()
        except Exception as e: o[p] = f"unreadable: {e}"
    return o
def capture_raw(RX, nsamp, bufs=16, buflen=262144, settle=0.25, timeout_factor=4.0):
    """rtldirect.Rtl.capture() without the conversion: returns (raw bytes of exactly 2*nsamp, or None, and the same report)."""
    _lib = RD._lib; need = nsamp * 2; chunks = []
    st = {"n": 0, "t0": None, "t1": None, "lens": set(), "short": 0, "total": 0, "settle_until": None, "hit": False, "forced": False}
    _lib.rtlsdr_reset_buffer(RX.dev); t_start = time.time(); st["settle_until"] = t_start + settle; enough = threading.Event()
    def _cb(buf, blen, ctx):
        now = time.time()
        if now < st["settle_until"]: return
        if st["t0"] is None: st["t0"] = now
        st["t1"] = now; st["n"] += 1; n = int(blen); st["lens"].add(n)
        if n != buflen: st["short"] += 1
        chunks.append(ctypes.string_at(buf, n)); st["total"] += n
        if st["total"] >= need and not st["hit"]: st["hit"] = True; enough.set()       # DO NOT cancel here
    th_alive = [True]
    def _canceller():
        deadline = t_start + settle + (nsamp / float(RX.rate)) * timeout_factor + 2.0
        while not enough.is_set():
            if time.time() > deadline: st["forced"] = True; break
            time.sleep(0.002)
        for _ in range(50):
            _lib.rtlsdr_cancel_async(RX.dev); time.sleep(0.02)
            if not th_alive[0]: break
    th = threading.Thread(target=_canceller, daemon=True); cb = RD.CB(_cb); th.start()
    _lib.rtlsdr_read_async(RX.dev, cb, None, bufs, buflen); th_alive[0] = False; th.join(timeout=2.0)
    raw = b"".join(chunks); chunks.clear(); got = len(raw) // 2
    rep = {"requested": nsamp, "received": got, "callbacks": st["n"], "buffer_lengths": sorted(st["lens"]), "short_buffers": st["short"], "forced_deadline": st["forced"],
           "t_first_cb": st["t0"], "t_last_cb": st["t1"]}
    if st["t0"] and st["t1"] and st["t1"] > st["t0"] and got > 0:
        span = st["t1"] - st["t0"]; delivered = got - (buflen // 2)
        rep["elapsed_s"] = span; rep["implied_rate"] = delivered / span; rep["rate_error_ppm"] = (rep["implied_rate"] / RX.rate - 1) * 1e6; rep["missing_estimate"] = span * RX.rate - delivered
    rep["clean"] = (got >= nsamp and st["short"] == 0 and not st["forced"] and abs(rep.get("rate_error_ppm", 1e9)) < 5000)
    return (raw[:need] if got >= nsamp else None), rep
failed = False
for i, p in enumerate(plan):
    t = p["t"]; nsamp = int(round(a.rate * p["secs"])); piece_bytes = 2 * nsamp; lead = 3.0
    while time.time() < t - lead - 0.5: time.sleep(min(0.5, max(0.01, t - lead - 0.5 - time.time())))
    late = time.time() - (t - lead); used = sum(os.path.getsize(os.path.join(a.out, f)) for f in os.listdir(a.out))
    why = ("an earlier piece FAILED" if failed else "HOLD present" if os.path.exists(os.path.join(a.out, "HOLD")) else
           f"MemAvailable {memavail() / 1e6:.0f} MB < 450" if memavail() < 450e6 else
           f"/dev/shm free {shutil.disk_usage('/dev/shm').free / 1e6:.0f} MB < piece + 300" if shutil.disk_usage("/dev/shm").free < piece_bytes + 300e6 else
           f"{used / 1e6:.0f} MB already in {a.out}; cap {a.cap_mb:.0f} MB" if used + piece_bytes > a.cap_mb * 1e6 else
           f"start already {late:.1f} s past" if late > 2.5 else None)
    if why: log(f"piece {i} ({p['label']}): SKIPPED ({why})"); continue
    B = os.path.join(a.out, f"{p['label']}_{datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')}_p{i:03d}")
    side = dict(label=p["label"], i=i, serial_requested=a.serial, mode=p["mode"], fc_requested_hz=p["fc"], gain_requested_db=p["gain"], rate_requested_hz=a.rate, secs=p["secs"],
                t_target=t, pins_before=pins(), mem_available_before=memavail(), host=os.uname().nodename, tools=a.tools, script="wwv_fob1_cap2.py")
    try:
        with radio("survey", f"FoB1 WWV piece {i} ({p['label']})", device=f"rtl-{a.serial}"):
            RX = RD.Rtl(serial=a.serial, rate=a.rate, freq=p["fc"], direct={"t": 0, "d1": 1, "d2": 2}[p["mode"]], gain=p["gain"] if p["mode"] == "t" else None)
            try:
                side["conditions"] = RX.conditions
                while time.time() < t - 0.30: time.sleep(0.01)
                side["t_call"] = time.time(); raw, rep = capture_raw(RX, nsamp); side["t_return"] = time.time()
            finally: RX.close()
        side["report"] = rep
        if raw is None: raise RuntimeError(f"short capture: {rep['received']} of {nsamp} samples")
        with open(B + ".u8", "wb") as fh: fh.write(raw)
        u = np.frombuffer(raw, np.uint8); ui, uq = u[0::2], u[1::2]; di = np.abs(ui.astype(np.int16) * 2 - 255); dq = np.abs(uq.astype(np.int16) * 2 - 255)
        side.update(n_samples=nsamp, adc_peak=float(max(di.max(), dq.max()) / 255.0), rail_frac=float(((ui == 0) | (ui == 255) | (uq == 0) | (uq == 255)).mean()),
                    codes_i=int(np.unique(ui).size), codes_q=int(np.unique(uq).size), mem_available_after=memavail(), pins_after=pins(),
                    file=os.path.basename(B) + ".u8", format="uint8 I,Q interleaved; x = (u - 127.5) / 127.5")
        del raw, u
        json.dump(side, open(B + ".json", "w"), indent=1)
        log(f"piece {i} ({p['label']} {p['mode']} {p['fc'] / 1e6:.6f} MHz): written  clean={rep.get('clean')}  codes {side['codes_i']}/{side['codes_q']}  peak {side['adc_peak']:.3f}  rail {side['rail_frac']:.4%}")
        if not rep.get("clean"): log(f"piece {i}: NOT CLEAN {rep}")
    except Exception as e:
        failed = True; side["error"] = repr(e); json.dump(side, open(B + ".FAILED.json", "w"), indent=1, default=str); log(f"piece {i}: FAILED {e!r}; every later piece will be skipped")
log("done")
