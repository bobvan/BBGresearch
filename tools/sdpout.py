#!/usr/bin/env python3
"""sdpout -- drive a periodic output (PEROUT) on an Intel NIC's SDP pin.

WHAT IT IS FOR

  * testptp's PEROUT function WITHOUT compiling the kernel's C tool.  Same ioctls, no build
    step, no kernel source tree -- useful on a Raspberry Pi where you would rather not.
  * One tool across igb (i210) and igc (i225/i226).  The ioctl surface is identical; the
    BEHAVIOUR is not, and the differences are what this refuses on.
  * REFUSES the configurations that silently produce no output, instead of arming them and
    leaving you to find out with an oscilloscope.

  Measured on igb/i210.  The divisor and alignment rules were learned on igc/i226 and the
  igc paths are carried forward, but this build has only been exercised on igb -- treat igc
  support as inherited rather than verified.

USAGE

  sdpout.py /dev/ptpN caps
  sdpout.py /dev/ptpN perout --pin 1 --chan 1 --freq 32000 [--allow-walk]
  sdpout.py /dev/ptpN perout ... --start-in-past   # opt out of alignment, and be told the bill
  sdpout.py /dev/ptpN off    --pin 1 --chan 1

WHAT IT REFUSES, AND WHY EACH ONE EXISTS

  1. AN UNALIGNED START.  Alignment is the default; `start = 0` needs --start-in-past and
     prints the predicted delay first.  On the i210 an unaligned PEROUT does not fail -- it
     starts LATE, or never.  igb_ptp.c routes HALF-periods <= 70 ms or exactly 125/250/500 ms
     to FREQOUT, which walks a past target to the present at one HALF period per 8 ns SYSTIM
     tick (29 s at 1 Hz, 57 s at 2 Hz, 10.6 DAYS at 32 kHz; was '5.3', the full-period figure, corrected 2026-12-21), and everything else (0.5 Hz, for
     one) to Target Time, where a past target NEVER fires.
     CORRECTED 2026-12-21 (Caleb), DERIVED from igb_ptp.c (upstream master and raspberrypi
     rpi-6.18.y, the hosts' kernel branch; built modules not read), not yet measured: this
     said "periods" and put 1 Hz on Target Time.  The driver halves the period before the test
     (`ns = ns >> 1`), so 1 Hz (half 500 ms) and 10 Hz (half 50 ms) are FREQOUT.  The refusal is
     unchanged; it never depended on the branch.  docs/reference/perout-on-the-i210.md.
     MEASURED 2026-12-21 05:07Z for 1 Hz on MadHat's i210 (Hardy, tools/tsregs.py, read-only):
     SDP0 routed to FreqClock0, FREQOUT0 = 500,000,000 ns, EN_TT0 = 0, TSIM.TT0 masked.

  2. --duty ON igb.  The i210 returns EOPNOTSUPP for PTP_PEROUT_DUTY_CYCLE; 50% is the only
     duty it will give.  igc supports it.  Refused BEFORE the mux is touched, because the
     ioctl fails only AFTER the pin has been muxed.

  3. A PERIOD THAT DOES NOT DIVIDE ONE SECOND.  `1e9 % per_ns != 0` walks the output against
     the PPS at exactly that many ns/s -- 450 kHz gives 2222 ns and walks 10 ns/s, sawtoothing
     through its ambiguity every 111 s.  A period LONGER than 1 s is fine if 1 s divides it.

  Every refusal is PURE: no ioctl, no mux change, nothing armed.  And any ioctl failure after
  the mux restores the pin's previous function, so a failed arming leaves no trace.

WHAT THIS TOOL CANNOT DO, AND YOU WILL WANT IT

  `off` stops the CHANNEL but does not release the PIN.  igb_pin_perout() sets a pin's TSSDP
  enable and never clears anyone else's, and the disable path touches only TSAUXC.  So
  routing is CUMULATIVE: re-muxing a channel onto a different pin ADDS an output instead of
  moving it.  Use sdprelease.py for a genuine release.

HOW THESE WERE LEARNED, WHICH IS THE LESS USEFUL HALF

  The alignment rule cost most of a day and was misdiagnosed as "a driver special case for
  1 PPS".  There is no PPS fast path -- 1 Hz is simply the one rate on the Target Time branch
  whose failure is total rather than slow, so it was the only rate that behaved consistently
  while every other rate appeared armed and did nothing.  No remote probe distinguishes
  "armed" from "armed and never going to fire"; two were built and both read flat.
  CORRECTED 2026-12-21 (Caleb), DERIVED: 1 Hz is NOT on the Target Time branch (its half-period,
  500 ms, matches).  It behaved consistently because it was always armed aligned, and aligned
  FREQOUT starts at once.  The test that settles it: 1 Hz with --start-in-past, first edge after
  ~29 s if FREQOUT, never if Target Time.  Not run: SETTLED instead by reading the registers,
  MEASURED 2026-12-21 05:07Z on MadHat (1 Hz on FreqClock0, no Target Time; see above).

  Before that, an earlier version armed the output and THEN refused on the divisor, so a
  refusal left a walking comb running.  That is why every check here is pure and runs first.

  And the earlier docstring recorded `--align` as "a measured NO-OP".  That measurement was
  real and remains true OF THE COMB'S PHASE -- any whole-second start is phase-identical when
  the period divides 1 s.  It says nothing about whether the output STARTS.  The i226 never
  failed to start, so the question was never asked, and the conclusion crossed to the i210
  with its qualifier dropped.

  Full account: docs/reference/perout-on-the-i210.md
"""
import argparse, ctypes, fcntl, os, struct, sys, time

PTP_CLK_MAGIC = ord('=')
def _ioc(d, nr, size): return (d << 30) | (size << 16) | (PTP_CLK_MAGIC << 8) | nr
CAPS      = _ioc(2, 1, 80)     # _IOR,  ptp_clock_caps
PEROUT2   = _ioc(1, 12, 56)    # _IOW,  ptp_perout_request
PIN_GET2  = _ioc(3, 15, 96)    # _IOWR, ptp_pin_desc
PIN_SET2  = _ioc(1, 16, 96)    # _IOW,  ptp_pin_desc
PF_NONE, PF_EXTTS, PF_PEROUT, PF_PHYSYNC = 0, 1, 2, 3
PEROUT_DUTY_CYCLE = 1 << 1

SYSTIM_TICK_NS = 8             # i210/i226 SYSTIM increments at 125 MHz

def phc_time(fd):
    """PEROUT start times are in PHC TIME, not UTC.  Read the PHC's own clock."""
    clkid = ((~fd) << 3) | 3
    class TS(ctypes.Structure):
        _fields_ = [("tv_sec", ctypes.c_long), ("tv_nsec", ctypes.c_long)]
    t = TS()
    if ctypes.CDLL("libc.so.6", use_errno=True).clock_gettime(clkid, ctypes.byref(t)):
        raise OSError("clock_gettime on the PHC failed")
    return t.tv_sec, t.tv_nsec

def driver_name(dev):
    """Which driver backs /dev/ptpN -- 'igb', 'igc', or None if it cannot be determined."""
    try:
        link = os.path.realpath(f"/sys/class/ptp/{os.path.basename(dev)}/device/driver")
        return os.path.basename(link)
    except OSError:
        return None

def caps(fd):
    b = fcntl.ioctl(fd, CAPS, bytes(80))
    f = struct.unpack("<iiiiiiiiii10i", b)
    return dict(max_adj=f[0], n_alarm=f[1], n_ext_ts=f[2], n_per_out=f[3],
                pps=f[4], n_pins=f[5], cross_ts=f[6], adj_phase=f[7])

def pin_get(fd, index):
    b = fcntl.ioctl(fd, PIN_GET2, struct.pack("<64sIII5I", b"", index, 0, 0, 0,0,0,0,0))
    name, idx, func, chan = struct.unpack("<64sIII5I", b)[:4]
    return name.split(b"\0")[0].decode(), func, chan

def pin_set(fd, index, func, chan):
    fcntl.ioctl(fd, PIN_SET2, struct.pack("<64sIII5I", b"", index, func, chan, 0,0,0,0,0))

# ---------------------------------------------------------------- pure refusals
# Every check below runs BEFORE the pin is muxed or any PEROUT ioctl is issued.

def refuse_if_walking(freq, allow_walk):
    """PURE.  Touches no hardware.  Call before claiming a pin or issuing any ioctl."""
    per_ns = round(1e9 / freq)
    if per_ns < 2:
        sys.exit("  period too short")
    # A period LONGER than 1 s cannot walk if 1 s divides it: edges still land on the
    # second grid, just every Nth second.  `1e9 % per_ns` is only meaningful below 1 s.
    slip = (1000000000 % per_ns) if per_ns <= 1000000000 else (per_ns % 1000000000)
    if slip and not allow_walk:
        amb = per_ns / 2          # odd harmonics of a square -> ambiguity is the half period
        sys.stderr.write(
            f"\n  *** REFUSING: 1e9 mod {per_ns} = {slip} ns/s.\n"
            f"      The output would WALK against the PPS at {slip} ns/s, wrapping a\n"
            f"      {amb:.1f} ns ambiguity every {amb/slip:.0f} s.  Pick a frequency whose\n"
            f"      period divides 1 s exactly, or pass --allow-walk if you mean it.\n"
            f"      Nothing has been armed.\n\n")
        sys.exit(2)
    return per_ns, slip

def refuse_if_odd_period(per_ns):
    """PURE.  The SECOND arming rule, independent of the walk check above.

    A PEROUT is programmed as a HALF-period in integer ns, so a period that divides one
    second can still be unemittable if it is ODD.  64 kHz is exactly that case: per_ns is
    15625, `1e9 % 15625 == 0` so refuse_if_walking() passes it, the half-period is 7812.5,
    the part programs 7812, and it emits 64004.096 Hz -- +64.00 ppm.

    This has to be refused HERE or not at all.  A comb-frequency error is linear in harmonic
    number, and so is every line's baseband position, so it is absorbed completely into the
    fitted frequency scale: the line-fit residual stayed at 0.3 mHz while the answer was
    64 ppm wrong.  Nothing downstream can see it.

    Rule and self-test from tools/comb_arm_guard.py (Survey, 6b2fd49); this is the call site
    it was missing.  Together the two rules give f = 2^c * 5^d with c <= 8."""
    if per_ns % 2 == 0:
        return
    emitted = 1e9 / float(per_ns - 1)
    f = 1e9 / per_ns          # what the PERIOD implies -- NOT necessarily what was requested
    sys.stderr.write(
        f"\n  *** REFUSING: per_ns={per_ns} is ODD, so its half-period is {per_ns/2} ns\n"
        f"      and cannot be programmed.  That period implies {f:g} Hz, but the part would\n"
        f"      emit ~{emitted:.3f} Hz -- {(emitted/f - 1)*1e6:+.2f} ppm, absorbed entirely\n"
        f"      into the fitted frequency scale and UNDETECTABLE downstream.\n"
        f"      Realisable comb frequencies are f = 2^c * 5^d, c <= 8:\n"
        f"      `python3 tools/comb_arm_guard.py --list` lists them.\n"
        f"      Nothing has been armed.\n\n")
    sys.exit(2)

def refuse_if_not_realised(freq, per_ns):
    """PURE.  The THIRD arming rule: did we actually get the frequency that was asked for?

    `per_ns = round(1e9/freq)` silently snaps any request within half a nanosecond of a
    realisable period onto that period.  The result passes BOTH other rules -- the period
    divides one second and is even -- while emitting something else:

        32000.4 Hz -> per_ns 31250 -> emits 32000.0000 Hz, -12.50 ppm

    and it is invisible downstream by exactly the route that made 64 kHz invisible: the
    error is linear in harmonic number, so it is absorbed into the fitted frequency scale.
    The difference is that 64 kHz lies about the PERIOD and this lies about the REQUEST --
    the analysis uses the number the operator typed, and the part emits a different one.

    The window is +-0.5 ns around every valid period, so it is narrow and nobody types
    32000.4 on purpose.  It is guarded anyway because the cost of missing it is a silent
    ppm-level scale error and the cost of checking it is one comparison.

    Found by Survey (413585a) while fixing the error-reporting order in comb_arm_guard;
    the same hole was here.  Runs LAST: when a request both walks and is unrealised, the
    walk is the more useful diagnosis, and when it is odd, the parity rule names the cause."""
    realised = 1e9 / float(per_ns)
    if abs(realised / float(freq) - 1.0) < 1e-12:
        return
    ppm = (realised / float(freq) - 1.0) * 1e6
    sys.stderr.write(
        f"\n  *** REFUSING: {freq:g} Hz is not realisable as an integer-ns period.\n"
        f"      The nearest is per_ns={per_ns}, which emits {realised:.4f} Hz --\n"
        f"      {ppm:+.2f} ppm from the request.  That error is absorbed entirely into the\n"
        f"      fitted frequency scale and is UNDETECTABLE downstream, so it is refused here\n"
        f"      rather than discovered as a scale offset weeks later.\n"
        f"      Ask for {realised:g} Hz if that is what you meant, or see\n"
        f"      `python3 tools/comb_arm_guard.py --list` for the realisable set.\n"
        f"      Nothing has been armed.\n\n")
    sys.exit(2)

def refuse_if_duty_unsupported(duty, drv):
    """PURE.  igb returns EOPNOTSUPP for PTP_PEROUT_DUTY_CYCLE -- catch it before the mux."""
    if duty is None or drv != "igb":
        return
    sys.stderr.write(
        f"\n  *** REFUSING --duty on {drv}: the i210 does not implement\n"
        f"      PTP_PEROUT_DUTY_CYCLE and the ioctl returns EOPNOTSUPP.  50% is the only\n"
        f"      duty this part will give you.  (The i226/igc does support it.)\n"
        f"      Refused here rather than at the ioctl, because the ioctl fails AFTER the\n"
        f"      pin has been muxed.  Nothing has been armed.\n\n")
    sys.exit(2)

def catchup_seconds(phc_sec, per_ns):
    """Cost of a start time at 0: the part walks to the present one HALF period per SYSTIM tick.

    FREQOUT holds the toggle interval, i.e. half the period -- MEASURED 2026-09-14: 4 Hz
    unaligned took 118.1 s against 114.5 s predicted this way (+3.1%).  The first version of
    this used the full period and was wrong by exactly 2x, which cost a bad call on a 10 Hz
    test that was abandoned 24 s before it would have fired."""
    return phc_sec * SYSTIM_TICK_NS / (per_ns / 2)

def refuse_if_start_in_past(fd, per_ns, start_in_past):
    """Reads the PHC clock (harmless); changes no output state.  Run before the mux."""
    psec, _ = phc_time(fd.fileno())
    cost = catchup_seconds(psec, per_ns)
    if not start_in_past:
        return
    sys.stderr.write(
        f"\n  *** --start-in-past: arming with start = 0, {psec} s behind the PHC.\n"
        f"      Estimated catch-up before the first edge appears: {cost:,.0f} s"
        f" ({cost/86400:.2f} days).\n"
        f"      Measured 2026-09-14 on the i210: 2 Hz took >30 s against {catchup_seconds(psec, 500000000):.0f} s predicted.\n"
        f"      Proceeding because you asked.\n\n")

# ---------------------------------------------------------------- arming

def perout(fd, chan, freq, duty, start_in_past, per_ns, start_ns_override=None):
    if start_in_past:
        start_s = 0
    else:
        psec, pns = phc_time(fd.fileno())
        sysd = psec - int(time.time())
        print(f"  PHC now {psec}.{pns:09d}   system-PHC offset {sysd:+d} s")
        if abs(sysd) > 2:
            print("  NOTE: PHC is NOT near UTC -- start time is in PHC time, as it must be.")
            print("        A whole PHC second is NOT a whole UTC second on this host.")
        start_s = psec + 2
    # *** DISABLE FIRST, ALWAYS. RE-ARMING AN ENABLED CHANNEL IS A NO-OP. ***
    # MEASURED 2026-09-22 on this i210: with SDP0 already running, re-issuing
    # PTP_PEROUT_REQUEST2 with a different `start` changed NOTHING -- start_ns=0 and
    # start_ns=500000000 both left the rising edge at -500.0000 ms. Disable the channel
    # first and the same two requests give no rising edge at all, and +50.0 ns. The
    # driver keeps the original start time and ignores the new one.
    #
    # THIS IS A HOLE UNDER RULE 1, not a detail. "Arm the pins, then prove from the RF"
    # assumes arming does something. On an already-armed pin it does not, so a pin left
    # at a WRONG PHASE by an earlier arming stays wrong through every later arm -- while
    # the RF proof passes, because the signal is genuinely there. Presence was proved and
    # phase was not. That is how SDP0 sat 5.0000 ms late for hours with `2 0` in every
    # provenance record.
    disable = struct.pack("<qIIqIIIIqII", 0, 0, 0, 0, 0, 0, chan, 0, 0, 0, 0)
    try:
        fcntl.ioctl(fd, PEROUT2, disable)
    except OSError:
        pass
    time.sleep(0.05)

    flags, on_s, on_ns = 0, 0, 0
    if duty is not None:
        on_ns = int(per_ns * duty / 100.0); flags |= PEROUT_DUTY_CYCLE

    # START SPECIFIES THE FALLING EDGE, NOT THE RISING ONE.  On igb/igc the `start`
    # field of PTP_PEROUT_REQUEST is the start of LOW, so start_nsec=0 puts the FALLING
    # edge on the whole second and the RISING edge half a period later.  At 1 Hz that is
    # the classic 500 ms offset; at 32 kHz it is 15.6 us, which silently breaks the
    # "comb epoch is structurally zero" property that makes a fringe intercept a path
    # delay rather than an uninterpretable constant.
    #
    # Root cause and fix are PePPAR-Fix's (2026-04-12, `500ms PEROUT root cause`), found
    # by comparing against SatPulse, which applies startOff = Period/2 for BOTH igb and
    # igc.  They verified it on MadHat: TICC errors fell from 500 ms to sub-4 ns.
    #
    # MEASURED HERE 2026-09-20 before the fix: TICC #4 put our SDP0 edge 497.5002 ms from
    # the lab GPS PPS, stable to 1.5 us over 349 s -- i.e. 500 ms of this bug minus the
    # 2.4998 ms ts2phc phase error, which ts2phc's own log independently reported as
    # +-2.51 ms.  Two instruments, four digits.
    # --start-ns overrides the half-period default, so the START-field convention can be
    # MEASURED on the hardware in front of us instead of inherited. 2026-09-22: the
    # half-period default put the rising edge at -500 ms on this host, i.e. exactly the
    # offset it exists to remove, so the convention needs re-testing rather than trusting.
    start_ns = per_ns // 2 if start_ns_override is None else int(start_ns_override)
    start_s += start_ns // 1000000000          # carry, for periods longer than 2 s
    start_ns %= 1000000000
    fcntl.ioctl(fd, PEROUT2, struct.pack("<qIIqIIIIqII",
        start_s, start_ns, 0, per_ns // 1000000000, per_ns % 1000000000, 0,
        chan, flags, on_s, on_ns, 0))
    print(f"  period {per_ns} ns = {1e9/per_ns:.4f} Hz   "
          f"duty {'50% (only option on igb)' if duty is None else str(duty)+'%'}")
    print(f"  1 s / period = {1e9/per_ns:.6f} cycles -> INTEGER, an edge lands on every "
          f"whole second")
    if start_s:
        print(f"  start at PHC second {start_s} + {start_ns} ns (half a period: the START "
              f"field is the FALLING edge, so this puts the RISING edge on the second)")
    else:
        print(f"  start at 0 -- UNALIGNED, first edge delayed by the catch-up above")

ap = argparse.ArgumentParser()
ap.add_argument("dev"); ap.add_argument("cmd", choices=["caps", "perout", "off"])
ap.add_argument("--pin", type=int, default=0); ap.add_argument("--chan", type=int, default=0)
ap.add_argument("--freq", type=float, default=32000.0); ap.add_argument("--duty", type=float)
ap.add_argument("--align", action="store_true",
                help="accepted and ignored: alignment is now the default")
ap.add_argument("--start-in-past", action="store_true",
                help="arm with start=0 (the old default).  On the i210 the output does not "
                     "appear until the part has walked ~1.79e9 s at one period per 8 ns tick")
ap.add_argument("--start-ns", type=int, default=None,
                help="override the start field (default: half a period). Use to MEASURE "
                     "which edge the START field names on this part.")
ap.add_argument("--allow-walk", action="store_true",
                help="arm even if the period does not divide 1 s (the output will walk)")
a = ap.parse_args()

import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__)))
from phcguard import require_writable; require_writable(a.dev)   # host-declared off-limits PHC (TimeHat)
fd = open(a.dev, "rb+", buffering=0)
drv = driver_name(a.dev)
c = caps(fd)
if a.cmd == "caps":
    print(f"  driver     {drv}")
    for k, v in c.items(): print(f"  {k:10s} {v}")
    sys.exit(0)
if c["n_pins"] == 0: sys.exit("  this clock has NO programmable pins")

# ⚠ DELIBERATE ORDER (Caleb's review of dfb522d, 2026-12-03): `off` exits BEFORE the no-output guard below, so a
# pin that a hand sysfs write left driving can always be stopped. Do not move the guard above this branch.
if a.cmd == "off":
    # Releasing the pin mux does NOT stop the channel -- disable the channel first.
    try:
        fcntl.ioctl(fd, PEROUT2, struct.pack("<qIIqIIIIqII", 0,0,0, 0,0,0, a.chan, 0, 0,0,0))
        print(f"  chan {a.chan} period 0 -> disabled")
    except OSError as e:
        print(f"  WARNING: could not disable chan {a.chan}: {e}")
    pin_set(fd, a.pin, PF_NONE, 0); print(f"  pin {a.pin} -> none"); sys.exit(0)

if a.align:
    print("  NOTE: --align is now the default and is ignored; pass --start-in-past to opt out.")

# --- all refusals happen here, before the mux is touched ---------------------
from phcguard import require_output_allowed; require_output_allowed(a.dev, [a.pin], "sdpout")   # bridged/no-output pins (LonSky)
per_ns, _ = refuse_if_walking(a.freq, a.allow_walk)
refuse_if_odd_period(per_ns)
refuse_if_not_realised(a.freq, per_ns)
refuse_if_duty_unsupported(a.duty, drv)
refuse_if_start_in_past(fd, per_ns, a.start_in_past)

try:
    name, prev_func, prev_chan = pin_get(fd, a.pin)
except OSError:
    name, prev_func, prev_chan = f"pin{a.pin}", PF_NONE, 0
print(f"  setting {name} (pin {a.pin}) -> perout chan {a.chan}   [driver {drv}]")
pin_set(fd, a.pin, PF_PEROUT, a.chan)
try:
    perout(fd, a.chan, a.freq, a.duty, a.start_in_past, per_ns, a.start_ns)
except OSError as e:
    pin_set(fd, a.pin, prev_func, prev_chan)
    sys.exit(f"\n  *** arming FAILED: {e}\n"
             f"      pin {a.pin} restored to func={prev_func} chan={prev_chan}.\n")
print("  running.")
