#!/usr/bin/env python3
"""Measure an RTL-SDR's antenna-port S11 while it is powered, tuned, and at a known gain.

WHY THIS AND NOT A BARE VNA SWEEP. Three things have to be true at once and none of them
holds by default:

  1. THE BIAS TEE MUST BE OFF *BEFORE THE CABLE GOES ON*. It is software-controlled
     (rtlsdr_set_bias_tee / GPIO -- there is no hardware switch), so its state is whatever
     the last program to touch it left behind, and it survives while the dongle stays
     powered. It puts DC on the centre conductor, and DC into a VNA port is not a
     recoverable mistake. So this script forces it off FIRST and only then asks for the
     cable: connecting before running it would defeat the whole precaution.
  2. THE TUNER MUST BE POWERED AND PROGRAMMED. An unplugged or unconfigured dongle has a
     different input impedance from a working one, so a sweep of an idle dongle answers a
     question nobody asked.
  3. THE HANDLE MUST STAY OPEN ACROSS EVERY SWEEP. Closing the device reverts the tuner
     (and re-arms the bias-tee hazard), so the dongle is opened once and HELD for the
     whole run -- which is also why one process drives both instruments rather than two
     terminals and a race.

THE QUESTION. Bob's proposal was to split one injector across two SDRs with an SMA tee,
on the reasoning that receiver inputs may be high impedance the way a scope probe is. That
works only if the input really is much higher than 50 ohm. Near 50 ohm, two on a tee
present ~25 ohm to the source and each sees a level that moves with the OTHER dongle's
gain setting.

AND A SECOND QUESTION WORTH MORE. Mismatch loss, -10*log10(1-|S11|^2), is power that never
enters the receiver at all. If BBG's input is badly matched at UHF, part of what we have
been calling a comb DRIVE deficit is really mismatch -- a third candidate alongside drive
and edges that nobody has measured, and the only one of the three that costs nothing to
fix.

THE GAIN SWEEP IS THE CONTROL, NOT A LUXURY. |S11| ~ 0 dB is what a genuine high-Z input
looks like AND what a disconnected cable looks like; a VNA cannot tell them apart. But the
R820T2's input impedance moves with its LNA gain. S11 that SHIFTS between gains is the
receiver. S11 that does not move is a passive termination, or nothing connected.

TWO CAVEATS TO CARRY INTO ANY WRITE-UP:
  * The VNA drives the input with its own test signal, and at high tuner gain the LNA may
    be compressed, so what is measured is the impedance AT THAT OPERATING POINT, not the
    small-signal one. It does not change a 50-ohm-versus-high-Z verdict; it should not be
    quoted as a small-signal figure.
  * The gain actually applied is the nearest value the tuner supports, not the one asked
    for. Both are printed and the APPLIED one is what lands in the CSV.

THE TWO INSTRUMENTS MAY NOT FIT ON ONE HOST. Measured 2026-09-16: a Pi 5 with
`usb_max_current_enable=0` budgets **600 mA across all four USB ports together**, not per
port. A NanoVNA-F V3 (which charges an internal battery over USB) and an RTL-SDR
(~280-350 mA) each fit alone and do not fit together -- plugging the dongle in alongside
the VNA dropped the VNA in the same second and started an over-current loop that
re-enumerated the dongle 103 times in four minutes. That is why this script can hold the
dongle on a DIFFERENT HOST from the VNA:

    --hold                  be the holder: open the dongle, force the bias tee off, and
                            obey a line protocol on stdin. Run this on the dongle's host.
    --holder-cmd "<cmd>"    drive the VNA locally and run <cmd> for the holder, typically
                            an ssh command. Without it the holder runs in-process, which
                            is right when both instruments share one host.

The calibration lives in RAM only (`save` wedges this instrument), so the VNA must not
have been unplugged since nanovna_cal.py ran. This checks the cal state before measuring
and refuses if it is gone.

Usage, both instruments on one host (a powered hub, or a PSU the firmware trusts):
    donglez.py --serial BBG1 --gains 0,24,40 --out bbg1

Usage, dongle on another host:
    donglez.py --gains 0,24,40 --out bbg1 \
               --holder-cmd "ssh otherhost python3 donglez.py --hold --serial BBG1"

    nanovna.py --z bbg1_g24.csv         # re-read one sweep later
"""
import argparse, ctypes, shlex, subprocess, sys, time
sys.path.insert(0, "/home/bob")
sys.path.insert(0, "/home/bob/tools")   # radiolock lives here on the bench host
sys.path.insert(0, ".")
from nanovna import NanoVNA, sweep, write_csv, read_csv, impedance

# The driver is loaded LAZILY, so the analysis half of this file imports on a host with
# no librtlsdr -- which is what lets the control table below be tested against known
# answers away from the bench.
_lib = None


def load_driver():
    global _lib
    if _lib is not None:
        return _lib
    for _n in ("librtlsdr.so.0", "librtlsdr.so.2", "librtlsdr.so"):
        try:
            _lib = ctypes.CDLL(_n); break
        except OSError:
            pass
    if _lib is None:
        sys.exit("  librtlsdr not found")
    _lib.rtlsdr_open.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_uint32]
    _lib.rtlsdr_close.argtypes = [ctypes.c_void_p]
    _lib.rtlsdr_set_sample_rate.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    _lib.rtlsdr_set_center_freq.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    _lib.rtlsdr_get_center_freq.argtypes = [ctypes.c_void_p]
    _lib.rtlsdr_get_center_freq.restype = ctypes.c_uint32
    _lib.rtlsdr_set_tuner_gain_mode.argtypes = [ctypes.c_void_p, ctypes.c_int]
    _lib.rtlsdr_set_tuner_gain.argtypes = [ctypes.c_void_p, ctypes.c_int]
    _lib.rtlsdr_get_tuner_gain.argtypes = [ctypes.c_void_p]
    _lib.rtlsdr_get_tuner_gain.restype = ctypes.c_int
    _lib.rtlsdr_get_tuner_gains.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_int)]
    _lib.rtlsdr_get_tuner_gains.restype = ctypes.c_int
    _lib.rtlsdr_set_bias_tee.argtypes = [ctypes.c_void_p, ctypes.c_int]
    _lib.rtlsdr_get_device_count.restype = ctypes.c_uint32
    _lib.rtlsdr_get_device_usb_strings.argtypes = [ctypes.c_uint32] + [ctypes.c_char_p] * 3
    return _lib


def serial_of(i):
    m = ctypes.create_string_buffer(256); p = ctypes.create_string_buffer(256)
    s = ctypes.create_string_buffer(256)
    if _lib.rtlsdr_get_device_usb_strings(i, m, p, s) != 0:
        return "?"
    return s.value.decode(errors="replace")


class DeviceGone(RuntimeError):
    """The handle went stale. Every sweep after this is of an UNKNOWN state.

    It happens: on 2026-09-16 the powered hub itself disconnected and re-enumerated
    while an SMA connector was being mated, taking the dongle from device 10 to device
    13. The old handle then returned -4 (LIBUSB_ERROR_NO_DEVICE) on every register
    access -- and the first version of this script sailed past that, swept five times,
    reported "applied 0.0 dB" for five different requested gains, and printed a verdict.
    A control that never ran must not produce a verdict."""


class Dongle:
    """Open once, force the bias tee OFF, and HOLD. Gain is retuned in place."""

    def __init__(self, index, freq, rate=2.4e6):
        self.dev = ctypes.c_void_p()
        if _lib.rtlsdr_open(ctypes.byref(self.dev), index) != 0:
            sys.exit(f"  rtlsdr_open({index}) failed -- is another capture holding it?")
        rc = _lib.rtlsdr_set_bias_tee(self.dev, 0)
        if rc != 0:
            self.close()
            sys.exit(f"  !! rtlsdr_set_bias_tee returned {rc}: could NOT force the bias "
                     f"tee off.\n  DO NOT CONNECT THE VNA to this dongle.")
        print(f"  bias tee forced OFF (rc 0) -- no DC on the centre conductor")
        _lib.rtlsdr_set_sample_rate(self.dev, int(rate))
        _lib.rtlsdr_set_center_freq(self.dev, int(freq))
        _lib.rtlsdr_set_tuner_gain_mode(self.dev, 1)     # manual; 0 would be AGC
        self.freq = _lib.rtlsdr_get_center_freq(self.dev)
        if self.freq == 0:
            self.close(); sys.exit("  !! the tuner did not take a frequency")
        # Ask the tuner which gains it HAS, so the expected applied value is known in
        # advance and can be checked, rather than inferred from the readback alone --
        # get_tuner_gain returns 0 both for "0.0 dB" and for "the device is gone".
        n = _lib.rtlsdr_get_tuner_gains(self.dev, None)
        buf = (ctypes.c_int * n)()
        _lib.rtlsdr_get_tuner_gains(self.dev, buf)
        self.steps = [g / 10.0 for g in buf[:n]]
        print(f"  tuner offers {n} gain steps, {self.steps[0]:.1f} to "
              f"{self.steps[-1]:.1f} dB")

    def alive(self):
        """A liveness probe whose failure is unambiguous."""
        return _lib.rtlsdr_get_center_freq(self.dev) == self.freq

    def gain(self, want_db):
        """Set gain and PROVE it took, or raise.

        CAREFUL ABOUT WHAT THE READBACK PROVES. rtlsdr_get_tuner_gain returns a CACHED
        COPY of the request: librtlsdr sets dev->gain = gain when the tuner call succeeds
        and dev->gain = 0 when it fails. So it echoes rather than measures, and asking for
        24.0 dB -- which is not an R820T2 step -- reads back as 24.0 dB.

        Two consequences. The RETURN CODE is the real protection, and it is checked. And
        the recorded gain is only truthful because we snap to the tuner's own step list
        HERE, before asking: the readback would have happily confirmed a value the
        hardware never used.

        The readback is still worth checking, because dev->gain = 0 on failure is exactly
        what the stale-handle case produced."""
        expect = min(self.steps, key=lambda g: abs(g - want_db))
        rc = _lib.rtlsdr_set_tuner_gain(self.dev, int(round(expect * 10)))
        if rc != 0:
            raise DeviceGone(f"rtlsdr_set_tuner_gain returned {rc}"
                             + (" (-4 = NO_DEVICE: the handle is stale, the dongle "
                                "re-enumerated under us)" if rc == -4 else ""))
        time.sleep(0.2)
        got = _lib.rtlsdr_get_tuner_gain(self.dev) / 10.0
        if abs(got - expect) > 0.05:
            raise DeviceGone(f"asked for {want_db:.1f} dB, which is step {expect:.1f} dB, "
                             f"but the tuner reports {got:.1f} dB -- the gain did not take")
        if not self.alive():
            raise DeviceGone("the device stopped answering after the gain was set")
        return got

    def close(self):
        try:
            _lib.rtlsdr_set_bias_tee(self.dev, 0)
            _lib.rtlsdr_close(self.dev)
        except Exception:
            pass


# ---------------------------------------------------------------------------
# THE HOLDER. Whoever owns the dongle must keep ONE handle open for the whole
# run: closing it reverts the tuner and re-arms the bias tee. When the dongle
# and the VNA are on different hosts that holder is a separate process, spoken
# to over a line protocol on stdin/stdout. LocalHolder and RemoteHolder present
# the same three calls so the measurement code below cannot tell which it has.
# ---------------------------------------------------------------------------

def hold_main(a):
    """Be the holder. Prints READY once the bias tee is off, then obeys stdin."""
    load_driver()
    index = resolve(a.serial)
    from radiolock import radio as _radio
    with _radio("caleb", f"donglez.py --hold {a.serial}", resource=f"rtl={a.serial}"):
        d = Dongle(index, a.tune)
        try:
            print(f"READY {a.serial} {d.freq}", flush=True)
            for line in sys.stdin:
                w = line.split()
                if not w or w[0] == "quit":
                    break
                if w[0] == "gain":
                    try:
                        print(f"GAIN {d.gain(float(w[1])):.1f}", flush=True)
                    except DeviceGone as e:
                        print(f"ERR {e}", flush=True)
                elif w[0] == "steps":
                    print("STEPS " + ",".join(f"{g:.1f}" for g in d.steps), flush=True)
                elif w[0] == "check":
                    print("ALIVE" if d.alive() else "GONE", flush=True)
                else:
                    print(f"ERR unknown {w[0]!r}", flush=True)
        finally:
            d.close()
    print("BYE", flush=True)


class LocalHolder:
    """Both instruments on one host -- hold the dongle in this process."""

    def __init__(self, serial, tune):
        self.serial = serial
        load_driver()
        index = resolve(serial)
        # LOCK FIRST, THEN OPEN. The first version opened the dongle and took the lock
        # afterwards, which leaves a window where another agent's capture and this one
        # both hold the device.
        from radiolock import radio as _radio
        self.lock = _radio("caleb", f"donglez.py S11 on {serial}",
                           resource=f"rtl={serial}")
        self.lock.__enter__()
        try:
            self.d = Dongle(index, tune)
        except BaseException:
            self.lock.__exit__(None, None, None); raise
        self.freq = self.d.freq

    def gain(self, want):
        return self.d.gain(want)

    def check(self):
        if not self.d.alive():
            sys.exit("  !! the dongle stopped answering DURING the sweep. That sweep is "
                     "of an unknown state -- discard it and start again.")

    @property
    def steps(self):
        return self.d.steps

    def close(self):
        self.d.close()
        self.lock.__exit__(None, None, None)


class RemoteHolder:
    """Dongle on another host. The child holds the handle; we hold the VNA.

    If the child dies the handle closes and the tuner reverts, so every reply is
    checked and a missing one is fatal rather than assumed."""

    def __init__(self, cmd):
        self.cmd = cmd
        print(f"  holder: {cmd}")
        self.p = subprocess.Popen(shlex.split(cmd), stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, text=True, bufsize=1)
        line = self._line()
        if not line.startswith("READY"):
            sys.exit(f"  !! holder did not come up: {line!r}")
        _, self.serial, freq = line.split()
        self.freq = int(freq)
        self.p.stdin.write("steps\n"); self.p.stdin.flush()
        self.steps = [float(x) for x in self._line().split(None, 1)[1].split(",")]

    def _line(self):
        line = self.p.stdout.readline().strip()
        if not line:
            sys.exit("  !! the holder exited. Its dongle handle is closed, so the tuner "
                     "state is gone -- nothing measured after this would be at a known "
                     "gain.")
        return line

    def gain(self, want):
        self.p.stdin.write(f"gain {want}\n"); self.p.stdin.flush()
        line = self._line()
        if not line.startswith("GAIN"):
            sys.exit(f"  !! holder said {line!r}")
        return float(line.split()[1])

    def check(self):
        self.p.stdin.write("check\n"); self.p.stdin.flush()
        line = self._line()
        if line != "ALIVE":
            sys.exit(f"  !! the dongle stopped answering DURING the sweep ({line!r}). "
                     f"That sweep is of an unknown state -- discard it and start again.")

    def close(self):
        try:
            self.p.stdin.write("quit\n"); self.p.stdin.flush()
            self.p.wait(timeout=10)
        except Exception:
            self.p.kill()


def resolve(serial):
    """Find a dongle BY SERIAL. The USB index is not stable -- index 0 used to be
    BBG2 and is now BBG0 -- and opening the wrong radio is a silent failure."""
    n = _lib.rtlsdr_get_device_count()
    found = {serial_of(i): i for i in range(n)}
    print(f"  {n} rtl-sdr device(s): " + ", ".join(f"{s!r}@{i}" for s, i in found.items()))
    if serial not in found:
        sys.exit(f"  !! no dongle with serial {serial!r}. Refusing to guess.")
    print(f"  using {serial!r} at index {found[serial]}")
    return found[serial]


def ask(prompt):
    try:
        return input(prompt)
    except (EOFError, KeyboardInterrupt):
        print("\n\n  ABORTED.")
        sys.exit(130)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port")
    ap.add_argument("--serial", default="BBG1",
                    help="which dongle(s), BY SERIAL, comma-separated. The USB index is "
                         "not stable -- index 0 used to be BBG2 and is now BBG0 -- so the "
                         "serial is what is resolved, locked, and recorded. Give several "
                         "to measure them against ONE calibration (see below).")
    # Real R820T2 steps, read off this tuner: 0.0 0.9 1.4 2.7 3.7 7.7 8.7 12.5 14.4 15.7
    # 16.6 19.7 20.7 22.9 25.4 28.0 29.7 32.8 33.8 36.4 37.2 38.6 40.2 42.1 43.4 43.9
    # 44.5 48.0 49.6. The default names five of them spanning the whole range, because
    # the control is "does S11 MOVE", and the widest lever gives it the best chance.
    ap.add_argument("--gains", default="0.0,12.5,25.4,37.2,49.6",
                    help="requested tuner gains in dB; the APPLIED value is recorded, "
                         "since the tuner snaps to its own discrete steps")
    ap.add_argument("--tune", type=float, default=545e6,
                    help="where the tuner sits during the sweep (UHF comb line by default)")
    ap.add_argument("--range", nargs=2, type=float, default=[1e6, 900e6])
    ap.add_argument("--points", type=int, default=801)
    ap.add_argument("--out", default="dongle")
    ap.add_argument("--probes", default="80,190,521,545")
    ap.add_argument("--hold", action="store_true",
                    help="be the holder: open the dongle, force its bias tee off, and "
                         "obey a line protocol on stdin. Run this on the DONGLE's host.")
    ap.add_argument("--calibrate", action="store_true",
                    help="run the SOLT walkthrough first, in THIS session. Needed because "
                         "the cal lives in RAM: `save` wedges this instrument and is never "
                         "issued, so the cal dies whenever the VNA loses power.")
    ap.add_argument("--holder-cmd",
                    help="run this command as the holder instead of holding the dongle "
                         "in-process -- typically an ssh command, for when the dongle and "
                         "the VNA cannot share one host's USB power budget.")
    a = ap.parse_args()
    if a.hold:
        return hold_main(a)
    serials = [x.strip() for x in a.serial.split(",") if x.strip()]
    gains = [float(g) for g in a.gains.split(",")]
    f0, f1 = a.range
    probes = [float(x) * 1e6 for x in a.probes.split(",")]

    # ONE CALIBRATION, EVERY DONGLE. Two units measured in separate sessions carry two
    # separate calibrations, and a difference between them could be either the units or
    # the two cals. Swapped against a single in-RAM cal, the calibration is common mode
    # and a difference is the hardware. That is only possible because the hub lets the
    # dongle be swapped without disturbing the VNA -- unplug the VNA and the cal dies.
    v = NanoVNA(a.port)
    # Stamped into every CSV so files from ONE calibration can be told from files that
    # merely look alike. Cross-dongle comparison is only valid within a single cal_session.
    cal_id = f"{int(time.time())}"
    per_dongle = {}
    try:
        if a.calibrate:
            calibrate(v, f0, f1, a.points)
        st = v.cmd("cal", required=True).strip()
        print(f"\n  VNA cal state: {st!r}")
        if "cal'ed" not in st:
            sys.exit("  !! the VNA is not calibrated. Re-run with --calibrate."
                     "\n  (Do NOT use nanovna_cal.py --high: it issues `save`, which "
                     "wedges this instrument.)")
        got = v.cmd("sweep", required=True).strip().split()
        if len(got) >= 2 and (abs(float(got[0]) - f0) > 1e3 or abs(float(got[1]) - f1) > 1e3):
            # A NanoVNA calibration binds to the range it was taken over. Used anywhere
            # else the device silently substitutes INTERPOLATION for correction, and still
            # reports "cal'ed". A SOL-only cal over a junk range was found here doing
            # exactly that after a power interruption: "load open short cal'ed",
            # 915 MHz to MINUS 30 MHz.
            sys.exit(f"  !! the loaded cal is over {got[0]}-{got[1]} Hz but we sweep "
                     f"{f0:.0f}-{f1:.0f}. That is interpolation, not correction."
                     f"\n  Re-run with --calibrate.")
        if len(serials) > 1:
            print(f"  measuring {len(serials)} dongles against THIS ONE calibration: "
                  + ", ".join(serials))
            print("  Do NOT unplug the VNA between them -- the calibration is in RAM only.")

        for si, serial in enumerate(serials):
            print("\n  " + "=" * 68)
            print(f"  DONGLE {si+1}/{len(serials)}: {serial}")
            print("  " + "=" * 68)
            # THE BIAS TEE GOES OFF BEFORE THE CABLE GOES ON. Its state is whatever the
            # last program to touch it left behind and it persists while the dongle is
            # powered, so the holder starts -- and reports the tee off -- FIRST.
            ask(f"  Plug in {serial} with its antenna port NOT yet connected to the VNA,"
                f"\n  then press Enter ")
            cmd = a.holder_cmd.replace("{serial}", serial) if a.holder_cmd else None
            h = RemoteHolder(cmd) if cmd else LocalHolder(serial, a.tune)
            rows_by_gain = []
            try:
                if h.serial != serial:
                    sys.exit(f"  !! asked for {serial!r} but the holder opened "
                             f"{h.serial!r}. Refusing -- this is the silent failure.")
                print(f"  {h.serial} tuned to {h.freq/1e6:.3f} MHz, manual gain mode")
                ask(f"\n  Now connect VNA PORT 1 to {serial}'s ANTENNA port, "
                    f"then press Enter ")
                applied = []
                for gi, want in enumerate(gains):
                    got = h.gain(want)
                    print(f"\n  --- {serial}: gain requested {want:.1f} dB, "
                          f"applied {got:.1f} dB ---")
                    applied.append(got)
                    rows, _ = sweep(v, f0, f1, 1, a.points, "dongle")
                    passive_check(rows, serial, got)
                    # The tuner is checked AFTER the sweep too. A dongle that fell off
                    # the bus mid-sweep gives a perfectly clean-looking CSV of the wrong
                    # thing, and nothing downstream could ever tell.
                    h.check()
                    # Named by INDEX and by the REQUESTED gain, never by the applied one.
                    # The first version named files by the applied gain; when the tuner
                    # was not being programmed at all, five sweeps returned 0.0 dB and
                    # all five wrote one file, each silently destroying the last.
                    path = f"{a.out}_{serial}_{gi}_req{want:.0f}_got{got:.0f}.csv"
                    write_csv(path, rows, {
                        "dut": "rtl-sdr antenna port", "dongle": serial,
                        "gain_req_db": want, "gain_applied_db": got,
                        "tuned_hz": int(h.freq), "bias_tee": "off, forced",
                        "f0": f0, "f1": f1, "points": a.points,
                        "holder": cmd or "in-process", "cal_session": cal_id,
                        "cal": "in-RAM SOLT, not saved to flash", "t": time.time()})
                    rows_by_gain.append((got, path, rows))
                if len(set(round(x, 1) for x in applied)) < len(set(
                        round(min(h.steps, key=lambda g: abs(g - w)), 1) for w in gains)):
                    sys.exit(f"  !! the applied gains {applied} do not span as many "
                             f"distinct steps as the requested ones do.\n"
                             f"  The gain control did not vary, so the control did NOT "
                             f"run -- and a control that did not run must not be given a "
                             f"verdict.")
            finally:
                h.close()
            per_dongle[serial] = rows_by_gain
    finally:
        v.close()

    for serial, rows_by_gain in per_dongle.items():
        for got, path, rows in rows_by_gain:
            print(f"\n  ===== {serial} at applied gain {got:.1f} dB  ({path}) =====")
            impedance(rows, probes)
        print(f"\n  ##### {serial}: the gain control #####")
        control(rows_by_gain, probes)

    if len(per_dongle) > 1:
        across(per_dongle, probes)
    return


def passive_check(rows, serial, gain):
    """Free standing-wave sanity on the DUT sweep itself -- no standards needed.

    This is the one calibration test that costs the operator nothing, so it runs on every
    sweep whether or not the cal was taken this session. It is the test that caught the
    bad calibration originally: a SOL-only cal over the wrong range put ALL 101 points
    above |S11| = 1, which is impossible for something that only reflects.

    But a powered dongle is NOT purely passive, so this reports rather than aborts. The
    R820T2 runs a local oscillator, and LO leakage back out of the antenna port can add
    energy at specific frequencies -- which would push |S11| above 1 honestly. Either
    reading is worth having: a few isolated spikes are the tuner talking back, while a
    broad excess is the calibration."""
    over = [(f, m) for f, m, _t, _p, _tp in rows if m > 0.18]     # ~1.02 in magnitude
    if not over:
        return
    worst = max(over, key=lambda t: t[1])
    frac = len(over) / len(rows)
    print(f"    NOTE: {len(over)} of {len(rows)} points have |S11| > 1 "
          f"(worst {worst[1]:+.2f} dB at {worst[0]/1e6:.1f} MHz)")
    if frac > 0.10:
        print("    That is BROAD -- a passive network cannot reflect more than it")
        print("    receives, so this points at the calibration, not the dongle. Re-run")
        print("    with --calibrate before believing any of these numbers.")
    else:
        print(f"    Narrow ({frac*100:.1f}% of points). A powered tuner is not passive:")
        print(f"    this is most likely LO leakage out of {serial}'s antenna port at")
        print(f"    gain {gain:.1f} dB, which is a real finding rather than a cal fault.")


def calibrate(v, f0, f1, points):
    """SOLT in THIS session, and never `save`.

    `save <slot>` wedges this NanoVNA-F V3 -- reproduced twice at 801 points, all four
    standards captured, `cal done` ok, and `save 1` never answered again; only a power
    cycle recovers it. A SOLT calibration is LIVE IN RAM the moment `cal done` returns, and
    `save` only persists it across power cycles. So calibrate and measure back to back and
    the broken path is never exercised. The cost is that the cal dies with the VNA's power,
    which is exactly what happened when the USB rail collapsed.
    """
    from nanovna_cal import step, verify
    print(f"\n  CALIBRATING {f0/1e6:.3f} - {f1/1e6:.1f} MHz, {points} points")
    print("  This erases the calibration on the instrument. Nothing is written to flash.")
    if ask("  type 'yes' to proceed: ").strip().lower() != "yes":
        sys.exit("  nothing changed.")
    v.cmd(f"sweep {int(f0)} {int(f1)} {points}", settle=0.3, required=True)
    time.sleep(1.0)
    print(f"    device reports: {v.cmd('sweep', required=True)}")
    v.cmd("cal reset", settle=0.3, required=True)
    time.sleep(0.5)
    step(v, "open",  "OPEN standard on PORT 1", f0, f1)
    step(v, "short", "SHORT standard on PORT 1", f0, f1)
    step(v, "load",  "50 ohm LOAD on PORT 1", f0, f1)
    step(v, "thru",  "PORT 1 to PORT 2 with the THRU", f0, f1,
         "S11 does not need this, but taking it now means the same session can also "
         "measure a filter without recalibrating")
    print("\n    applying 'cal done' ...", end="", flush=True)
    v.cmd("cal done", settle=0.3, required=True)
    time.sleep(1.0)
    st = v.cmd("cal", required=True).strip()
    print(f" ok   cal state: {st!r}")
    if "cal'ed" not in st:
        sys.exit(f"  !! cal state reads {st!r} -- the calibration did not take")
    print("    NOT saving to flash, deliberately.")
    if not verify(v, f0, f1):
        sys.exit("  Calibration failed verification. Not measuring against it.")


def control(rows_by_gain, probes):
    if len(rows_by_gain) > 1:
        print("\n  === THE CONTROL: does S11 move with tuner gain? ===")
        print("  Movement means we are measuring the receiver's own input. No movement")
        print("  means a passive termination or nothing connected -- which a VNA alone")
        print("  cannot tell apart from a genuine high-Z input.\n")
        hdr = " ".join(f"{'g=' + format(g, '.0f'):>9}" for g, _, _ in rows_by_gain)
        print(f"  {'f MHz':>8} {hdr} {'spread':>8}")
        for fp in probes:
            vals = [min(r, key=lambda x: abs(x[0] - fp))[1] for _, _, r in rows_by_gain]
            print(f"  {fp/1e6:8.1f} " + " ".join(f"{x:9.2f}" for x in vals)
                  + f" {max(vals)-min(vals):8.2f}")
        print("\n  A spread of a few tenths of a dB is measurement noise. A dB or more is")
        print("  the LNA, and settles that the dongle -- not the cable -- is what we swept.")
        worst = max(max(vals) - min(vals) for vals in
                    ([min(r, key=lambda x: abs(x[0] - fp))[1] for _, _, r in rows_by_gain]
                     for fp in probes))
        print(f"\n  VERDICT: largest spread {worst:.2f} dB -> " + (
            "the RECEIVER (S11 tracks the LNA)" if worst >= 1.0 else
            "NOT distinguishable from a passive termination or an unplugged cable"))


def across(per_dongle, probes):
    """Compare dongles AT MATCHED GAIN, against the one calibration they share.

    This is the comparison the single-session swap buys. Two units measured in two
    sessions differ by units + calibration and the two cannot be separated; here the
    calibration is common mode, so a difference is the hardware."""
    print("\n  " + "=" * 68)
    print("  ACROSS DONGLES, one shared calibration -- differences here are the hardware")
    print("  " + "=" * 68)
    names = list(per_dongle)
    # match on APPLIED gain: the tuners snap to their own steps and need not agree
    common = set(round(g, 1) for g, _, _ in per_dongle[names[0]])
    for n in names[1:]:
        common &= set(round(g, 1) for g, _, _ in per_dongle[n])
    if not common:
        print("  no gain was applied identically on every dongle -- nothing to compare.")
        return
    for g in sorted(common):
        print(f"\n  applied gain {g:.1f} dB")
        print(f"  {'f MHz':>8} " + " ".join(f"{n:>10}" for n in names) + f" {'spread':>8}")
        for fp in probes:
            vals = []
            for n in names:
                rows = next(r for gg, _, r in per_dongle[n] if round(gg, 1) == g)
                vals.append(min(rows, key=lambda x: abs(x[0] - fp))[1])
            print(f"  {fp/1e6:8.1f} " + " ".join(f"{x:10.2f}" for x in vals)
                  + f" {max(vals)-min(vals):8.2f}")
    print("\n  Mismatch loss is what this is for: -10*log10(1-|S11|^2) is power that never")
    print("  enters the receiver. A dongle that is several dB worse matched at UHF is")
    print("  losing comb drive before the LNA ever sees it -- which would be part of the")
    print("  deficit we have been attributing to the injector and the edge rate.")


if __name__ == "__main__":
    main()
