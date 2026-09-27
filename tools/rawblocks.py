#!/usr/bin/env python3
"""Raw-retaining block capture on ONE RTL dongle, opened by SERIAL. No analysis in the loop.

Every block's IQ is saved (complex64 .npy) so the estimator can be chosen and re-chosen
offline -- the reduction is the irreversible step, so this tool does not do it. Per-block
JSONL carries the operating point (actual LO, actual gain, adc_peak, clip_frac, clean,
short_buffers) beside the data, never a verdict alone. Pins are logged before and after.

Disk floor is DERIVED from the block size (20 blocks' worth), not declared -- a declared
floor goes stale when the retention policy changes and this tool retains everything.
"""
import argparse, json, os, shutil, signal, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rtldirect import Rtl, serial_of, _lib          # same module combrun.py uses
from radiolock import radio as _radio               # same lock combrun.py takes

PINS = "/sys/class/ptp/ptp0/pins"

def read_pins():
    try:
        return {p: open(os.path.join(PINS, p)).read().strip() for p in sorted(os.listdir(PINS))}
    except Exception as e:
        return {"error": repr(e)}

def read_phc_identity():
    """clock_name identifies the CARD, not the host: the two I210-T1s swapped hosts ~2026-09-22 and no
    run record could say so (Caleb, 2026-09-27). Read it, never recall it; None if the sysfs node is absent."""
    try:
        return open(os.path.join(os.path.dirname(PINS), "clock_name")).read().strip()
    except Exception:
        return None

def find_index(serial):
    _lib.rtlsdr_get_device_count.restype = __import__("ctypes").c_uint
    n = _lib.rtlsdr_get_device_count()
    hits = [i for i in range(n) if serial_of(i) == serial]
    if len(hits) != 1:
        sys.exit(f"!! {len(hits)} dongles with serial {serial!r} among {n} -- refusing to guess")
    return hits[0], n

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--serial", required=True)
    ap.add_argument("--tune", type=float, required=True)
    ap.add_argument("--rate", type=float, default=2.4e6)
    ap.add_argument("--nsamp", type=int, default=1 << 21)
    ap.add_argument("--gain", type=float, default=20.7)
    ap.add_argument("--period", type=float, default=20.0)
    ap.add_argument("--blocks", type=int, default=0, help="stop after N blocks (0 = use --hours)")
    ap.add_argument("--hours", type=float, default=1.0)
    ap.add_argument("--out", required=True, help="output DIRECTORY")
    ap.add_argument("--note", default="", help="conditions to record verbatim (other dongle's state, pads, antenna)")
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    block_bytes = a.nsamp * 8                                  # complex64
    floor_bytes = 20 * block_bytes                             # derived, not declared
    idx, ndev = find_index(a.serial)
    meta = {"kind": "meta", "t": time.time(), "serial": a.serial, "index": idx, "ndev": ndev,
            "tune_req_hz": a.tune, "rate_hz": a.rate, "nsamp": a.nsamp, "gain_req": a.gain,
            "period_s": a.period, "blocks": a.blocks, "hours": a.hours, "direct": 0,
            "block_bytes": block_bytes, "floor_bytes": floor_bytes, "note": a.note,
            "pins_before": read_pins(), "phc_clock_name": read_phc_identity(), "argv": sys.argv}
    stop = {"flag": False}
    def _sig(*_): stop["flag"] = True
    signal.signal(signal.SIGTERM, _sig); signal.signal(signal.SIGINT, _sig)

    jl = os.path.join(a.out, "blocks.jsonl")
    with _radio("survey", f"rawblocks.py {a.serial} @ {a.tune/1e6:.3f} MHz", resource=f"rtl={a.serial}"), \
         open(jl, "a") as fh:
        fh.write(json.dumps(meta) + "\n"); fh.flush()
        print(f"  {a.serial} is index {idx} of {ndev}; tune {a.tune/1e6:.6f} MHz, {a.rate/1e6:.2f} MS/s, "
              f"{a.nsamp} samp/block ({block_bytes/1e6:.0f} MB), every {a.period:.0f} s; floor {floor_bytes/1e6:.0f} MB",
              flush=True)
        t_end = time.time() + a.hours * 3600
        cyc = 0
        while not stop["flag"]:
            if a.blocks and cyc >= a.blocks: break
            if not a.blocks and time.time() >= t_end: break
            t_next = time.time() + a.period
            free = shutil.disk_usage(a.out).free
            if free < floor_bytes:
                fh.write(json.dumps({"kind": "abort", "t": time.time(), "why": "disk",
                                     "free_bytes": free, "floor_bytes": floor_bytes}) + "\n")
                print(f"ABORT: {free/1e6:.0f} MB free < derived floor {floor_bytes/1e6:.0f} MB", flush=True)
                break
            rec = {"kind": "blk", "cyc": cyc, "t": time.time()}
            r = None
            try:
                import inspect
                kw = {"rate": a.rate, "freq": a.tune, "direct": 0, "gain": a.gain}
                agc_supported = "agc" in inspect.signature(Rtl.__init__).parameters
                if agc_supported: kw["agc"] = 0                 # command the RTL2832U digital AGC OFF when the driver can
                r = Rtl(idx, **kw)
                rec.update({"fc_hz": float(r.freq), "rate_hz": float(r.rate), "gain_db": r.gain,
                            "direct": r.direct,
                            # pre-f422b75 rtldirect never bound rtlsdr_set_agc_mode: state UNKNOWN and unreadable
                            "agc_mode": (0 if agc_supported else "NOT COMMANDED (pre-f422b75 rtldirect)")})
                x, rep = r.capture(a.nsamp)
                rec["rep"] = {k: rep.get(k) for k in ("clean", "short_buffers", "forced_deadline", "why") if k in rep}
                if x is not None:
                    x = np.asarray(x, dtype=np.complex64)
                    rec["n"] = int(x.size)
                    rec["adc_peak"] = float(max(np.abs(x.real).max(), np.abs(x.imag).max()))
                    rec["clip_frac"] = float(np.mean((np.abs(x.real) >= 1.0) | (np.abs(x.imag) >= 1.0)))
                    fp = os.path.join(a.out, f"blk_{cyc:05d}.npy")
                    np.save(fp, x); rec["npy"] = os.path.basename(fp)
            except Exception as e:
                rec["err"] = repr(e)[:300]
            finally:
                if r is not None:
                    try: r.close()
                    except Exception as e: rec["close_err"] = repr(e)[:120]
            fh.write(json.dumps(rec) + "\n"); fh.flush()
            print(f"  blk {cyc:4d}  clean={rec.get('rep',{}).get('clean')}  pk={rec.get('adc_peak')}  "
                  f"clip={rec.get('clip_frac')}  gain={rec.get('gain_db')}  {rec.get('err','')}", flush=True)
            cyc += 1
            dt = t_next - time.time()
            if dt > 0 and not stop["flag"]: time.sleep(dt)
        fh.write(json.dumps({"kind": "end", "t": time.time(), "blocks": cyc, "pins_after": read_pins(),
                             "stopped_by_signal": stop["flag"]}) + "\n")
    print(f"  done: {cyc} blocks -> {a.out}", flush=True)

if __name__ == "__main__":
    main()
