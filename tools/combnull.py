#!/usr/bin/env python3
"""Detect the PEROUT tick-quantization NULL hazard, continuously and without a radio.

WHY THIS EXISTS
---------------
A PEROUT comb edge lands on the first SYSTIM tick at or past its target, so every
edge carries a placement error  (-target) mod D,  where D = 8*(1+adj) ns is the
SYSTIM increment.  As the target advances by per_ns each comb period that error
SAWTOOTHS at

    f_m = f_comb * frac(per_ns / (8*(1+adj)))        (aliased to <= f_comb/2)
        = 125 Hz/ppm * (distance in ppm to the nearest TIMINCA null)

When f_m is fast the error sweeps the whole [0, D) range and averages to D/2 ~ 4 ns:
a KNOWN, CONSTANT, CALIBRATABLE bias.  The dither is not noise we tolerate -- it is
the thing that makes the bias knowable.

At a NULL (frac -> 0) the sweep stops.  The error freezes at whatever value it held,
and re-freezes at a DIFFERENT value on every reboot or PEROUT re-arm.  A calibratable
4 ns constant becomes an UNKNOWN PER-BOOT CONSTANT OF UP TO 8 ns.

The hazard is SILENT.  A static offset yields clean data: good fit residual, healthy
discriminant, no anomaly anywhere.  Every gate we own passes and the answer is simply
wrong.  Hence a detector that runs always, needs no radio, and costs nothing: `adj` is
readable from the kernel and per_ns is known, so this is pure arithmetic.

Measured anchor (NewHat, 2026-09-18): crystal ~28.8 ppm, 32 kHz comb -> predicts
f_m = 4400 Hz; the comb was MEASURED at 4395 Hz.  `--selftest` re-checks that, and in
particular catches a flipped sign convention on `adj`, which would read 11600 Hz.

READ-ONLY.  clock_adjtime(modes=0) is a pure read and does not perturb ts2phc.
Touches no radio, so it needs no radiolock.
"""

import argparse, ctypes, ctypes.util, json, math, os, re, sys, time

# ---------------------------------------------------------------- kernel access

CLOCKFD = 3
ADJ_NONE = 0
_ADJ_CACHE = None   # (t, ppm) for the log fallback; see read_adj_ppm_logged

# Call glibc's clock_adjtime wrapper rather than syscall(N, ...). The raw syscall
# number is per-architecture (305 on x86_64, 266 on aarch64, ...) and hardcoding
# x86_64's produced ENOSYS on the aarch64 bench -- a failure that looks like "the
# kernel lacks this feature" rather than "you dialled the wrong number".


class Timex(ctypes.Structure):
    _fields_ = [
        ("modes", ctypes.c_uint),
        ("offset", ctypes.c_long),
        ("freq", ctypes.c_long),          # ppm scaled by 2**16
        ("maxerror", ctypes.c_long),
        ("esterror", ctypes.c_long),
        ("status", ctypes.c_int),
        ("constant", ctypes.c_long),
        ("precision", ctypes.c_long),
        ("tolerance", ctypes.c_long),
        ("time_sec", ctypes.c_long),
        ("time_usec", ctypes.c_long),
        ("tick", ctypes.c_long),
        ("ppsfreq", ctypes.c_long),
        ("jitter", ctypes.c_long),
        ("shift", ctypes.c_int),
        ("stabil", ctypes.c_long),
        ("jitcnt", ctypes.c_long),
        ("calcnt", ctypes.c_long),
        ("errcnt", ctypes.c_long),
        ("stbcnt", ctypes.c_long),
        ("tai", ctypes.c_int),
        ("_pad", ctypes.c_int * 11),
    ]


def read_adj_ppm_logged(max_age_s=120.0):
    """Fallback for non-root callers: recover adj from ts2phc's own log.

    /dev/ptp0 is root-only, but the capture tools run as an ordinary user, so
    without this every record would stamp UNKNOWN and the detector would be
    decorative.

    ts2phc's logged `freq` is the NEGATIVE of what clock_adjtime reports. Verified
    2026-09-19 on NewHat, same instant, same magnitude: the log read -28650 ppb
    while the kernel read +28.6496 ppm. Taking the log's sign at face value
    predicts f_m = 11540 Hz where the kernel's predicts 4445 Hz against 4395
    measured -- so the sign flip is not cosmetic.

    Refuses a stale line rather than returning a confidently wrong number: if
    ts2phc dies, its last log line stays readable forever.
    """
    import subprocess, time as _t
    # Cache briefly. This is called once per captured record -- potentially tens of
    # thousands of times overnight -- and each call forks journalctl. The servo moves
    # ~0.1 ppm over MINUTES, so a few seconds of staleness costs nothing, while an
    # uncached call puts a fork (and a possible journald stall) inside the capture
    # loop. Short timeout for the same reason: a diagnostic must never be able to
    # hold up the measurement it is annotating.
    global _ADJ_CACHE
    nowt = _t.time()
    if _ADJ_CACHE is not None and nowt - _ADJ_CACHE[0] < 5.0:
        return _ADJ_CACHE[1]
    out = subprocess.run(
        ["journalctl", "-t", "ts2phc", "-n", "1", "-o", "short-unix", "--no-pager"],
        capture_output=True, text=True, timeout=3).stdout.strip()
    if not out:
        raise OSError(2, "no ts2phc log lines")
    m = re.search(r"freq\s+([-+]?\d+)", out)
    if not m:
        raise OSError(2, f"no freq in ts2phc line: {out[:80]}")
    ts = float(out.split()[0])
    age = _t.time() - ts
    if age > max_age_s:
        raise OSError(2, f"ts2phc log line is {age:.0f}s stale (>{max_age_s:.0f})")
    val = -int(m.group(1)) / 1000.0           # ppb, negated -> ppm
    _ADJ_CACHE = (nowt, val)
    return val


def read_adj_ppm(ptp_dev="/dev/ptp0"):
    """Currently applied PHC frequency correction, in ppm. Read-only.

    Prefers the kernel; falls back to ts2phc's log when not root (see above).
    """
    try:
        return _read_adj_kernel(ptp_dev)
    except PermissionError:
        return read_adj_ppm_logged()


def _read_adj_kernel(ptp_dev="/dev/ptp0"):
    libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
    if not hasattr(libc, "clock_adjtime"):
        raise OSError(38, "glibc has no clock_adjtime wrapper")
    libc.clock_adjtime.argtypes = [ctypes.c_int, ctypes.POINTER(Timex)]
    libc.clock_adjtime.restype = ctypes.c_int
    fd = os.open(ptp_dev, os.O_RDONLY)
    try:
        clockid = ctypes.c_int((~fd << 3) | CLOCKFD)
        tx = Timex()
        tx.modes = ADJ_NONE
        ctypes.set_errno(0)
        rc = libc.clock_adjtime(clockid, ctypes.byref(tx))
        if rc < 0:
            e = ctypes.get_errno()
            raise OSError(e, f"clock_adjtime({ptp_dev}): {os.strerror(e)}")
        # rc >= 0 is a valid TIME_* state, not an error.
        return tx.freq / 65536.0
    finally:
        os.close(fd)


# ---------------------------------------------------------------- the arithmetic

def null_state(per_ns, adj_ppm, f_comb=None, block_s=0.109):
    """Where we sit relative to the nearest TIMINCA null.

    per_ns MUST come from the record, never a run-time guess -- a PEROUT period
    cannot be read back from the hardware (see the newhat-sdp-map memory).
    """
    if f_comb is None:
        f_comb = 1e9 / per_ns
    ticks = per_ns / (8.0 * (1.0 + adj_ppm * 1e-6))
    frac = ticks % 1.0
    fold = min(frac, 1.0 - frac)                  # aliased fractional rate
    f_m = f_comb * fold

    # nearest null: the adj that makes ticks/period an integer
    m = round(ticks)
    adj_null = (per_ns / (8.0 * m) - 1.0) * 1e6 if m else float("nan")
    dist_ppm = abs(adj_ppm - adj_null)
    spacing_ppm = 8.0 / per_ns * 1e6

    cycles = f_m * block_s
    if cycles < 30:
        verdict, why = "DEAD", "static offset: unknown per-boot bias up to 8 ns"
    elif cycles < 100:
        verdict, why = "MARGINAL", "dither too slow to average cleanly in a block"
    else:
        verdict, why = "OK", "dither averages to a known 4 ns bias"

    # secondary: does a LOW sawtooth harmonic land on a comb-grid midpoint,
    # where the on-grid-vs-mid-grid discriminant lives?  Only LOW k matters:
    # sawtooth harmonics fall as 1/k, so by k~8 (-18 dB) the line is already
    # inside the comb's own noise pedestal (19-25 dB below its lines) and cannot
    # move the discriminant.  Warning on high k would cry wolf constantly --
    # our own healthy operating point has k=40 sitting 4 Hz off a midpoint.
    KMAX = 8
    kmid, kmid_sep, kmid_db = None, None, None
    for k in range(1, KMAX + 1):
        sep = abs(((k * frac) % 1.0) - 0.5) * f_comb   # Hz from the midpoint
        if sep < 5.0:                                  # within a few analysis bins
            kmid, kmid_sep, kmid_db = k, sep, -20 * math.log10(k) if k > 1 else 0.0
            break

    return {
        "per_ns": per_ns, "f_comb_hz": f_comb, "adj_ppm": adj_ppm,
        "ticks_per_period": ticks, "frac": frac,
        "f_m_hz": f_m, "block_s": block_s, "cycles_per_block": cycles,
        "nearest_null_adj_ppm": adj_null, "dist_to_null_ppm": dist_ppm,
        "null_spacing_ppm": spacing_ppm,
        "structural": "NULL AT adj=0" if per_ns % 8 == 0 else "ok",
        "midpoint_harmonic": kmid, "midpoint_sep_hz": kmid_sep,
        "midpoint_rel_db": kmid_db,
        "verdict": verdict, "why": why,
    }


def render(s):
    L = []
    L.append(f"  comb {s['f_comb_hz']/1000:.4g} kHz   per_ns {s['per_ns']}   "
             f"adj {s['adj_ppm']:+.4f} ppm")
    L.append(f"  frac {s['frac']:.6f}   f_m {s['f_m_hz']:.1f} Hz   "
             f"{s['cycles_per_block']:.0f} cycles per {s['block_s']*1000:.0f} ms block")
    L.append(f"  nearest null at adj {s['nearest_null_adj_ppm']:+.2f} ppm  "
             f"-> {s['dist_to_null_ppm']:.2f} ppm away  "
             f"(nulls every {s['null_spacing_ppm']:.1f} ppm)")
    if s["structural"] != "ok":
        L.append("  ** per_ns is a multiple of 8 ns: this comb sits ON the null "
                 "whenever the discipline is good. Structurally unsafe. **")
    if s["midpoint_harmonic"]:
        L.append(f"  ** PM harmonic k={s['midpoint_harmonic']} "
                 f"({s['midpoint_rel_db']:+.0f} dB rel. fundamental) is "
                 f"{s['midpoint_sep_hz']:.1f} Hz from a comb-grid midpoint: the "
                 f"on-grid/mid-grid discriminant is compromised (fit residual is NOT, "
                 f"which is why residual is the primary gate) **")
    L.append(f"  VERDICT {s['verdict']} -- {s['why']}")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--per-ns", type=int, default=31250,
                    help="PEROUT half/period in ns, FROM THE RECORD (default 31250 = 32 kHz)")
    ap.add_argument("--ptp", default="/dev/ptp0")
    ap.add_argument("--block-s", type=float, default=0.109,
                    help="analysis block length the verdict is judged against")
    ap.add_argument("--adj-ppm", type=float,
                    help="use this adj instead of reading the PHC (for what-if)")
    ap.add_argument("--watch", type=float, metavar="SEC",
                    help="poll forever every SEC seconds")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true",
                    help="check the arithmetic against the measured NewHat comb")
    a = ap.parse_args()

    if a.selftest:
        s = null_state(31250, 28.8, block_s=0.109)
        ok = abs(s["f_m_hz"] - 4400) < 10
        print(f"  NewHat 2026-09-18: 32 kHz comb, crystal ~28.8 ppm")
        print(f"    predicted f_m {s['f_m_hz']:.1f} Hz   measured 4395 Hz   "
              f"{'PASS' if ok else 'FAIL'}")
        if not ok:
            print("    (11600 Hz here means the adj sign convention is flipped)")
        return 0 if ok else 1

    def once():
        adj = a.adj_ppm if a.adj_ppm is not None else read_adj_ppm(a.ptp)
        s = null_state(a.per_ns, adj, block_s=a.block_s)
        if a.json:
            print(json.dumps({"t": time.time(), **s}), flush=True)
        else:
            print(render(s) + "\n", flush=True)
        return s

    if a.watch:
        while True:
            try:
                once()
            except OSError as e:
                print(f"  read failed: {e}", file=sys.stderr, flush=True)
            time.sleep(a.watch)
    else:
        s = once()
        return {"OK": 0, "MARGINAL": 1, "DEAD": 2}[s["verdict"]]


if __name__ == "__main__":
    sys.exit(main() or 0)
