#!/usr/bin/env python3
"""wwv_fob1_cap -- timed direct-sampling pieces from ONE RTL-SDR on NewHat, to RAM (Survey, 2026-11-19, for the lead to run).

Takes one piece per --start time (UTC, HH:MM:SS today), each SECS long, from the dongle with --serial on direct-sampling
--branch, tuned to --fc, at --rate.  Each piece is written to OUT (default /dev/shm/wwv_fob1) as LABEL_<UTC>_pNN.u8
(interleaved unsigned 8-bit I,Q, exactly what the converter gave) with a .json sidecar written LAST (its presence means
the piece is complete).  Nothing is written to the SD card.  Nothing is armed, established or re-armed: the pins are READ.
It never deletes anything (the follower on gt removes pulled pieces).

GUARDS, checked before EVERY piece; a failed guard skips that piece and logs why:
  * OUT/HOLD exists                                  -> skip (a manual stop)
  * MemAvailable < 450 MB                            -> skip
  * /dev/shm free < piece + 300 MB                   -> skip
  * bytes already in OUT + piece > --cap-mb (150)    -> skip (the follower has fallen behind)
  * the start time is already more than 2 s past     -> skip (never start late: the seconds must match the other site)
The radiolock for rtl-<serial> is held for each piece only, by holder 'survey'.  One open per piece, by SERIAL, closed after.
--help and --dry-run touch no hardware.   usage: see --help"""
import sys, argparse, os, json, time, datetime, shutil
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--serial", required=True); ap.add_argument("--branch", type=int, choices=[1, 2], required=True)
ap.add_argument("--fc", type=float, required=True, help="Hz"); ap.add_argument("--rate", type=float, default=250000.0)
ap.add_argument("--secs", type=float, required=True); ap.add_argument("--label", required=True)
ap.add_argument("--start", nargs="+", required=True, help="UTC start times today, HH:MM:SS (or 'now' for one immediate piece)")
ap.add_argument("--out", default="/dev/shm/wwv_fob1"); ap.add_argument("--cap-mb", type=float, default=150.0)
ap.add_argument("--tools", default=os.path.expanduser("~/bbg/prod/tools")); ap.add_argument("--dry-run", action="store_true")
a = ap.parse_args()
if a.fc < 1e5: sys.exit("refusing --fc below 100 kHz: almost certainly MHz given to a Hz argument")
if not (225001 <= a.rate <= 300000 or 900001 <= a.rate <= 3200000): sys.exit("refusing --rate outside the RTL2832's two ranges")
if not a.out.startswith("/dev/shm/"): sys.exit("refusing --out outside /dev/shm (SD write budget)")
nsamp = int(round(a.rate * a.secs)); piece_bytes = nsamp * 2
if piece_bytes > 60e6: sys.exit(f"refusing a piece of {piece_bytes} bytes (limit 60 MB)")
today = datetime.datetime.now(datetime.timezone.utc).date()
def when(s):
    if s == "now": return time.time() + 1.0
    h, m, sec = s.split(":"); return datetime.datetime(today.year, today.month, today.day, int(h), int(m), int(float(sec)), tzinfo=datetime.timezone.utc).timestamp() + float(sec) % 1
starts = sorted(when(s) for s in a.start)
print(f"wwv_fob1_cap: {len(starts)} piece(s) of {a.secs} s ({piece_bytes/1e6:.1f} MB each) from rtl-{a.serial} direct={a.branch} at {a.fc/1e6:.6f} MHz, {a.rate:.0f} S/s -> {a.out}")
for t in starts: print("   start", datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%H:%M:%S.%f")[:-3], "Z")
if a.dry_run: sys.exit(0)
sys.path.insert(0, a.tools)
import numpy as np
from radiolock import radio
from rtldirect import Rtl
os.makedirs(a.out, exist_ok=True); LOG = os.path.join(a.out, a.label + "_cap.log")
def log(msg):
    line = datetime.datetime.now(datetime.timezone.utc).strftime("%FT%TZ ") + msg; print(line, flush=True); open(LOG, "a").write(line + "\n")
def memavail(): return int([l for l in open("/proc/meminfo") if l.startswith("MemAvailable")][0].split()[1]) * 1024
def pins():
    o = {}
    for p in ("SDP0", "SDP1", "SDP2", "SDP3"):
        try: o[p] = open(f"/sys/class/ptp/ptp0/pins/{p}").read().strip()
        except Exception as e: o[p] = f"unreadable: {e}"
    return o
for i, t in enumerate(starts):
    lead = 3.0                                                     # open the device this long before the start
    while time.time() < t - lead - 0.5: time.sleep(min(0.5, t - lead - 0.5 - time.time()))
    late = time.time() - (t - lead)
    used = sum(os.path.getsize(os.path.join(a.out, f)) for f in os.listdir(a.out))
    why = ("HOLD present" if os.path.exists(os.path.join(a.out, "HOLD")) else
           f"MemAvailable {memavail()/1e6:.0f} MB < 450" if memavail() < 450e6 else
           f"/dev/shm free {shutil.disk_usage('/dev/shm').free/1e6:.0f} MB < piece + 300" if shutil.disk_usage("/dev/shm").free < piece_bytes + 300e6 else
           f"{used/1e6:.0f} MB already in {a.out}; cap {a.cap_mb:.0f} MB" if used + piece_bytes > a.cap_mb * 1e6 else
           f"start already {late - 0:.1f} s past" if late > 2.0 + 0.5 else None)
    if why: log(f"piece {i}: SKIPPED ({why})"); continue
    B = os.path.join(a.out, f"{a.label}_{datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')}_p{i:02d}")
    side = dict(label=a.label, i=i, serial_requested=a.serial, branch_requested=a.branch, fc_requested_hz=a.fc, rate_requested_hz=a.rate,
                secs=a.secs, t_target=t, pins_before=pins(), mem_available_before=memavail(), host=os.uname().nodename, tools=a.tools)
    try:
        with radio("survey", f"FoB1 WWV piece {i}", device=f"rtl-{a.serial}"):
            RX = Rtl(serial=a.serial, rate=a.rate, freq=a.fc, direct=a.branch, gain=None)
            try:
                side["conditions"] = RX.conditions
                while time.time() < t - 0.30: time.sleep(0.01)      # capture() discards 0.25 s after its reset
                side["t_call"] = time.time(); x, rep = RX.capture(nsamp); side["t_return"] = time.time()
            finally: RX.close()
        u = np.empty(2 * len(x), np.uint8); u[0::2] = np.clip(np.round(x.real * 127.5 + 127.5), 0, 255); u[1::2] = np.clip(np.round(x.imag * 127.5 + 127.5), 0, 255)
        u.tofile(B + ".u8")
        side.update(report={k: (v if isinstance(v, (int, float, str, bool, type(None))) else str(v)) for k, v in rep.items()}, n_samples=int(len(x)),
                    adc_peak=float(np.abs(x).max()), rms=float(np.sqrt(np.mean(np.abs(x) ** 2))), codes_i=int(np.unique(u[0::2]).size), codes_q=int(np.unique(u[1::2]).size),
                    pins_after=pins(), file=os.path.basename(B) + ".u8", format="uint8 I,Q interleaved; x = (u - 127.5) / 127.5")
        json.dump(side, open(B + ".json", "w"), indent=1)
        log(f"piece {i}: written {os.path.basename(B)}  clean={rep.get('clean')}  codes {side['codes_i']}/{side['codes_q']}  peak {side['adc_peak']:.3f}  rms {side['rms']:.4f}")
    except Exception as e:
        side["error"] = repr(e); json.dump(side, open(B + ".FAILED.json", "w"), indent=1); log(f"piece {i}: FAILED {e!r}")
log("done")
