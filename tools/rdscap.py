#!/usr/bin/env python3
"""Capture FM-band windows from one RTL-SDR to raw uint8 IQ with a per-callback host-time record, for rdsct.py.

Each window is one file  <out>/rds_<fc MHz>.u8  plus  rds_<fc MHz>.json  holding the operating point, every USB
callback's (cumulative sample count, host time), the host's timesyncd status before and after, and the ADC headroom
measured from the data itself (fraction of samples at 0 or 255, and the peak), so the result can be judged later.

Bench rules this follows: holds the radiolock for the WHOLE run (lock what you depend on); opens by SERIAL and reads it
back; one open per run with retunes; cancels from a separate thread with a hard deadline (rtldirect's pattern); writes
nothing outside --out.  `--help` touches no hardware.

usage: rdscap.py --serial BBG1 [--out /dev/shm/DIR] [--fc 89.0,91.0,...] [--secs 185] [--gain 19.7] [--rate 2400000]

SD WRITE BUDGET (docs/design/sd-write-budget.md, rule 2): raw IQ goes to RAM, never the SD card. 2.4 MS/s is 4.8 MB/s,
and writing it to a Pi's card from the libusb callback dropped samples SILENTLY in 7 of 10 windows on 2026-11-06
(docs/reference/rtlsdr-gotchas.md). --out defaults to /dev/shm/rds and must be on a tmpfs unless --allow-disk is given;
pull each window off the host and delete it before the next (one 185 s window is 888 MB).
"""
import argparse, json, os, subprocess, sys, threading, time, ctypes


def timesync():
    try:
        return subprocess.run(["timedatectl", "timesync-status"], capture_output=True, text=True, timeout=5).stdout
    except Exception as ex:
        return f"unavailable: {ex!r}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--serial", required=True)
    ap.add_argument("--out", default="/dev/shm/rds")
    ap.add_argument("--allow-disk", action="store_true", help="permit a non-tmpfs --out (breaks the SD write budget)")
    ap.add_argument("--fc", default=",".join(f"{f:.1f}" for f in range(89, 108, 2)))
    ap.add_argument("--secs", type=float, default=185.0)
    ap.add_argument("--gain", type=float, default=19.7)
    ap.add_argument("--rate", type=int, default=2400000)
    ap.add_argument("--settle", type=float, default=1.0)
    ap.add_argument("--who", default="survey")
    a = ap.parse_args()                                         # --help exits here, before any hardware import

    out_real = os.path.realpath(a.out)
    fstype = None
    for line in open("/proc/mounts"):
        dev, mnt, typ = line.split()[:3]
        if (out_real + "/").startswith(mnt.rstrip("/") + "/") and (fstype is None or len(mnt) > len(fstype[0])):
            fstype = (mnt, typ)
    if (fstype is None or fstype[1] != "tmpfs") and not a.allow_disk:
        sys.exit(f"refusing --out {a.out}: on {fstype}, not tmpfs. Raw IQ goes to RAM (SD write budget); "
                 "use /dev/shm/..., or --allow-disk to override knowingly.")
    import numpy as np
    import rtldirect as R                                       # the side copy shipped beside this file
    from radiolock import radio
    os.makedirs(a.out, exist_ok=True)
    fcs = [float(x) * 1e6 for x in a.fc.split(",")]
    buflen = 262144; nbuf = 16
    with radio(a.who, f"RDS CT capture, {len(fcs)} FM windows x {a.secs:.0f} s", device=f"rtl-{a.serial}"):
        rtl = R.Rtl(serial=a.serial, rate=a.rate, freq=int(fcs[0]), direct=0, gain=a.gain, agc=0)
        try:
            for fc in fcs:
                rtl.retune(int(fc))
                base = os.path.join(a.out, f"rds_{fc/1e6:.1f}")
                ts_before = timesync()
                need = int(a.secs * rtl.rate) * 2
                st = dict(total=0, counts=[], times=[], hit=False, forced=False, discard=0, settle_until=None,
                          hist=np.zeros(256, np.int64))
                f = open(base + ".u8", "wb")
                enough = threading.Event()
                R._lib.rtlsdr_reset_buffer(rtl.dev)
                t_start = time.time(); st["settle_until"] = t_start + a.settle

                def _cb(buf, blen, ctx):
                    now = time.time()
                    n = int(blen)
                    if now < st["settle_until"] or st["hit"]:
                        return
                    data = ctypes.string_at(buf, n)
                    f.write(data)
                    st["total"] += n
                    st["counts"].append(st["total"] // 2); st["times"].append(now)
                    if len(st["counts"]) <= 40:                 # headroom from the first ~2 s, measured from the data
                        st["hist"] += np.bincount(np.frombuffer(data, np.uint8), minlength=256)
                    if st["total"] >= need:
                        st["hit"] = True; enough.set()

                def _cancel():
                    deadline = t_start + a.settle + a.secs * 1.5 + 5.0
                    while not enough.is_set():
                        if time.time() > deadline: st["forced"] = True; break
                        time.sleep(0.01)
                    for _ in range(100):
                        R._lib.rtlsdr_cancel_async(rtl.dev); time.sleep(0.02)
                        if not alive[0]: break

                alive = [True]
                th = threading.Thread(target=_cancel, daemon=True); th.start()
                cb = R.CB(_cb)
                R._lib.rtlsdr_read_async(rtl.dev, cb, None, nbuf, buflen)
                alive[0] = False; th.join(timeout=3.0); f.close()
                h = st["hist"]; ns = int(h.sum())
                side = dict(serial=rtl.serial, rate_hz=rtl.rate, freq_hz=rtl.freq, freq_requested_hz=int(fc),
                            gain_db=rtl.gain, gain_requested_db=a.gain, conditions=rtl.conditions, xtal_hz=rtl.xtal_hz,
                            secs_requested=a.secs, samples=st["total"] // 2, forced_deadline=st["forced"],
                            cb_counts=st["counts"], cb_times=st["times"], buflen=buflen,
                            adc_clip_fraction=float((h[0] + h[255]) / ns) if ns else None,
                            adc_peak_code_span=[int(np.flatnonzero(h)[0]), int(np.flatnonzero(h)[-1])] if ns else None,
                            timesync_before=ts_before, timesync=timesync(), host=os.uname().nodename,
                            tool="rdscap.py", t_written=time.time())
                json.dump(side, open(base + ".json", "w"))
                print(f"{fc/1e6:6.1f} MHz  {side['samples']/rtl.rate:6.1f} s  clip {side['adc_clip_fraction']:.2e}  "
                      f"codes {side['adc_peak_code_span']}  forced {st['forced']}", flush=True)
        finally:
            rtl.close()


if __name__ == "__main__":
    main()
