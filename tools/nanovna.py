#!/usr/bin/env python3
"""Drive a NanoVNA over its USB serial console to characterise the comb high-pass.

`nanovna-saver` is GUI-only -- no headless API -- so this talks to the device's own
shell directly.  Confirmed protocol: USB CDC (/dev/ttyACM*), text commands terminated
by CR, prompt `ch> `; `scan`/`sweep` set the range, `data 0` and `data 1` dump S11 and
S21 as "real imag" per line, `frequencies` gives the points, `cal [load|open|short|
thru|isoln|done|reset|on|off]` drives calibration, `pause`/`resume` stop and start
sweeping.

**Stock firmware sweeps 101 POINTS.**  A fine sweep across the whole band therefore has
to be taken in SEGMENTS and stitched, which is what `--segments` does.  Segment
boundaries are recorded in the output, because a stitching discontinuity would
otherwise be indistinguishable from real filter structure -- the same failure family as
every other artifact this project has chased.

WHAT WE NEED IT FOR, and the acceptance test comes from a part that already fooled us.
The current "100 MHz high-pass" measured as a LOW-pass: at 80 MHz, below its nominal
cutoff, the comb was still present at +20.89 dB while 190 and 545 MHz went absent --
loss RISING with frequency.  So the test is not "does it have a cutoff" but:

    1. does |S21| INCREASE with frequency through the cutoff?      <- catches that part
    2. is passband insertion loss small at 450-700 MHz?            <- every dB eats the
                                                                      30 dB we are buying
    3. is stopband rejection below ~100 MHz large?                 <- 99.9957% of a
                                                                      32 kHz comb's power
                                                                      is below 300 MHz
    4. is |S11| good in the passband?                              <- an unmatched filter
                                                                      makes fixture ripple,
                                                                      which is the only
                                                                      mechanism that can
                                                                      explain the even/odd
                                                                      anomaly on record

AND A FLOOR MEASUREMENT IS MANDATORY, not optional.  A NanoVNA's S21 dynamic range is
finite and falls with frequency (and on original NanoVNA/H hardware, harmonic mode
above 300 MHz is markedly worse).  If the filter's stopband rejection exceeds the
instrument's floor, the number recorded is the INSTRUMENT, not the filter.  `--floor`
sweeps with the through path broken so the floor is known, and the analysis refuses to
quote any stopband figure that sits within 6 dB of it.  A control that cannot fail is
not a control.

Usage:
    nanovna.py --info                                  identify the device first
    nanovna.py --floor  -o floor.csv                   S21 floor, ports isolated
    nanovna.py --sweep 50e3 900e6 --segments 9 -o dut.csv
    nanovna.py --analyse dut.csv --floor-file floor.csv

Calibration is NOT automated here: SOLT needs standards moved by hand between steps, and
a script that pretends to calibrate is worse than one that declines to.  Calibrate on
the device (or with nanovna-saver), leave `cal on`, and this reads the corrected data.
`--check-cal` reports whether correction is enabled so a run cannot silently be raw.
"""
import argparse, glob, json, math, sys, time

try:
    import serial
except ImportError:
    serial = None

PROMPT = b"ch> "


class NanoVNA:
    def __init__(self, port=None, baud=115200, timeout=2.0):
        if serial is None:
            sys.exit("  pyserial not installed:  pip install pyserial")
        if port is None:
            cand = sorted(glob.glob("/dev/ttyACM*")) + sorted(glob.glob("/dev/ttyUSB*"))
            if not cand:
                sys.exit("  no /dev/ttyACM* or /dev/ttyUSB* found -- is the NanoVNA plugged in "
                         "and powered on?")
            port = cand[0]
        self.port = port
        # write_timeout matters as much as timeout: if the device stops draining its
        # USB OUT endpoint, an unguarded write() blocks FOREVER. That is what wedged a
        # calibration run for 37 minutes -- the read deadline below was never reached
        # because the script never got past the write.
        self.ser = serial.Serial(port, baud, timeout=timeout, write_timeout=5.0)
        time.sleep(0.2)
        self.ser.reset_input_buffer()

    class Unresponsive(RuntimeError):
        pass

    def cmd(self, s, settle=0.0, required=False):
        """Send one command, return everything up to the next prompt, echo stripped.

        `required=True` raises Unresponsive instead of returning a partial or empty
        string. An earlier version always returned quietly, so a caller printing "done"
        could not tell a completed command from a dead device -- and did not."""
        self.ser.reset_input_buffer()
        try:
            self.ser.write((s + "\r").encode())
            self.ser.flush()
        except Exception as e:
            raise self.Unresponsive(f"write of {s!r} failed: {e}")
        if settle:
            time.sleep(settle)
        buf = b""
        deadline = time.time() + 90   # an 801-point 30-900 MHz sweep measures 10.9 s
        while PROMPT not in buf and time.time() < deadline:
            chunk = self.ser.read(4096)
            if not chunk:
                time.sleep(0.02)
                continue
            buf += chunk
        if PROMPT not in buf:
            msg = (f"no prompt after {s!r} within the deadline -- the device has stopped "
                   f"responding. Power-cycle it; a wedged NanoVNA does not recover on its own.")
            if required:
                raise self.Unresponsive(msg)
            sys.stderr.write("  !! " + msg + "\n")
        out = buf.split(PROMPT)[0].decode(errors="replace").replace("\r", "")
        lines = out.split("\n")
        if lines and lines[0].strip() == s.strip():      # device echoes the command
            lines = lines[1:]
        return "\n".join(l for l in lines if l.strip() != "")

    def alive(self):
        """Cheap liveness probe -- does the shell answer at all?"""
        try:
            return bool(self.cmd("version", required=True).strip())
        except self.Unresponsive:
            return False

    def identify(self):
        """Model and firmware decide the usable range AND the S21 dynamic range, so this
        is recorded with every measurement rather than assumed."""
        return {"port": self.port,
                "info": self.cmd("info"),
                "version": self.cmd("version")}

    def cal_state(self):
        return self.cmd("cal")

    def segment(self, f0, f1, points=101):
        """One 101-point sweep.  Returns (freqs, s11, s21) as lists of floats/complex."""
        self.cmd(f"scan {int(f0)} {int(f1)} {int(points)}", settle=0.1)
        freqs = [float(x) for x in self.cmd("frequencies").split() if x.strip()]
        s11 = self._cplx(self.cmd("data 0"))
        s21 = self._cplx(self.cmd("data 1"))
        n = min(len(freqs), len(s11), len(s21))
        if n == 0:
            sys.exit(f"  no data returned for {f0/1e6:.3f}-{f1/1e6:.3f} MHz -- check the link")
        return freqs[:n], s11[:n], s21[:n]

    @staticmethod
    def _cplx(text):
        out = []
        for line in text.split("\n"):
            p = line.split()
            if len(p) >= 2:
                try:
                    out.append(complex(float(p[0]), float(p[1])))
                except ValueError:
                    pass
        return out

    def close(self):
        try:
            self.ser.close()
        except Exception:
            pass


def db(z):
    a = abs(z)
    return 20 * math.log10(a) if a > 0 else -200.0


def deg(z):
    return math.degrees(math.atan2(z.imag, z.real))


def sweep(vna, f0, f1, nseg, points, label):
    """Segmented + stitched.  Segment boundaries are recorded: a stitching step is
    indistinguishable from filter structure unless you can see where the joins are."""
    rows, bounds = [], []
    edges = [f0 * (f1 / f0) ** (i / nseg) for i in range(nseg + 1)]   # log-spaced segments
    for i in range(nseg):
        a, b = edges[i], edges[i + 1]
        print(f"    segment {i+1}/{nseg}: {a/1e6:9.3f} - {b/1e6:9.3f} MHz", flush=True)
        fs, s11, s21 = vna.segment(a, b, points)
        bounds.append(fs[0])
        for f, r, t in zip(fs, s11, s21):
            # PHASE IS KEPT. Magnitude alone is enough for a filter's insertion loss, and
            # useless for a one-port: impedance needs the complex reflection coefficient.
            rows.append((f, db(r), db(t), deg(r), deg(t)))
    rows.sort()
    return rows, bounds


def write_csv(path, rows, meta):
    with open(path, "w") as fh:
        fh.write("# " + json.dumps(meta) + "\n")
        fh.write("freq_hz,s11_db,s21_db,s11_deg,s21_deg\n")
        for row in rows:
            f, r, t = row[0], row[1], row[2]
            rp, tp = (row[3], row[4]) if len(row) >= 5 else (0.0, 0.0)
            fh.write(f"{f:.0f},{r:.3f},{t:.3f},{rp:.2f},{tp:.2f}\n")
    print(f"  wrote {len(rows)} points -> {path}")


def read_csv(path):
    meta, rows = {}, []
    for line in open(path):
        if line.startswith("#"):
            try:
                meta = json.loads(line[1:].strip())
            except Exception:
                pass
            continue
        if line.startswith("freq"):
            continue
        p = line.strip().split(",")
        if len(p) >= 5:
            rows.append((float(p[0]), float(p[1]), float(p[2]),
                         float(p[3]), float(p[4])))
        elif len(p) >= 3:      # older files carry magnitude only
            rows.append((float(p[0]), float(p[1]), float(p[2])))
    return rows, meta


def impedance(rows, probes, z0=50.0):
    """One-port report: is this input near 50 ohm, or high-Z as a tee-split would need?"""
    if len(rows[0]) < 5:
        sys.exit("  this CSV has no phase columns -- re-sweep with the current tool")
    print(f"\n  {'f MHz':>8} {'|S11| dB':>9} {'phase':>8} {'|Z| ohm':>9} "
          f"{'R':>8} {'X':>9}  reading")
    for fp in probes:
        f, m, _t, ph, _tp = min(rows, key=lambda r: abs(r[0] - fp))
        g = 10 ** (m / 20.0) * complex(math.cos(math.radians(ph)), math.sin(math.radians(ph)))
        if abs(1 - g) < 1e-9:
            print(f"  {f/1e6:8.1f}  open circuit"); continue
        z = z0 * (1 + g) / (1 - g)
        if m > -1.0:
            # |S11| ~ 0 dB means fully reflective, and that is EXACTLY what a genuine
            # high-Z input looks like -- the case a tee split would need. It is also what
            # a disconnected cable looks like. Phase separates open-like from short-like,
            # but NOT a real high-Z input from nothing at all.
            if abs(ph) < 45:
                rd = f"OPEN-like (Z~{abs(z):.0f} ohm) -- high-Z OR nothing connected"
            elif abs(abs(ph) - 180) < 45:
                rd = "SHORT-like -- shorted or a cable fault"
            else:
                rd = f"fully reflective, phase {ph:+.0f} deg -- reactive"
        elif m > -6.0:
            rd = "badly matched"
        elif m > -10.0:
            rd = "poorly matched"
        else:
            rd = "reasonably matched"
        print(f"  {f/1e6:8.1f} {m:9.2f} {ph:8.1f} {abs(z):9.1f} {z.real:8.1f} "
              f"{z.imag:+9.1f}  {rd}")
    print()
    print("  A tee split to two receivers needs inputs MUCH higher than 50 ohm, the way a")
    print("  scope probe is. Near 50 ohm, two on a tee present ~25 ohm to the source and")
    print("  each sees a level that moves with the other one's gain setting.")
    print()
    print("  IF ANY ROW READS OPEN-LIKE: that is ambiguous on its own -- a real high-Z")
    print("  input and an unplugged cable are identical to a VNA. Separate them by")
    print("  POWERING the dongle and changing its TUNER GAIN between sweeps. The R820T2's")
    print("  input impedance moves with its LNA gain, so S11 that SHIFTS with gain is the")
    print("  receiver; S11 that does not move at all is a passive termination or nothing.")
    print()
    print("  Mismatch loss = -10*log10(1-|S11|^2): how much injected power never gets in.")
    for fp in probes:
        f, m, _t, _ph, _tp = min(rows, key=lambda r: abs(r[0] - fp))
        g2 = 10 ** (m / 10.0)
        ml = -10 * math.log10(max(1 - g2, 1e-12))
        print(f"    {f/1e6:8.1f} MHz: {ml:5.2f} dB never enters the receiver")


def at(rows, f):
    """Nearest measured point to f."""
    return min(rows, key=lambda r: abs(r[0] - f))


def analyse(rows, floor_rows=None):
    print(f"\n  points {len(rows)}   {rows[0][0]/1e6:.3f} - {rows[-1][0]/1e6:.3f} MHz\n")
    checks = []

    # -- the acceptance test that catches the part which already fooled us ------------
    print("  === 1. does loss DECREASE with frequency through cutoff? ===")
    print("      (the current part fails here: it passed 80 MHz and killed 190/545)")
    probes = [80e6, 190e6, 521e6, 545e6]
    vals = []
    for f in probes:
        fm, s11, s21 = at(rows, f)
        vals.append(s21)
        print(f"      {f/1e6:7.1f} MHz   S21 {s21:+8.2f} dB   S11 {s11:+8.2f} dB")
    monotone = all(vals[i] <= vals[i + 1] + 0.5 for i in range(len(vals) - 1))
    checks.append(("high-pass shape", monotone,
                   "S21 rises with frequency" if monotone
                   else "S21 does NOT rise monotonically -- this is the failure mode of the "
                        "part already rejected"))

    # -- passband loss eats directly into the 30 dB the pad removal buys --------------
    print("\n  === 2. passband insertion loss, 450-700 MHz ===")
    pb = [r for r in rows if 450e6 <= r[0] <= 700e6]
    if pb:
        worst = min(pb, key=lambda r: r[2])
        mean = sum(r[2] for r in pb) / len(pb)
        print(f"      mean {mean:+.2f} dB, worst {worst[2]:+.2f} dB at {worst[0]/1e6:.1f} MHz")
        print(f"      -> net UHF gain vs today's 30 dB pad: {30 + mean:+.1f} dB")
        checks.append(("passband loss", worst[2] > -3.0,
                       f"worst {worst[2]:+.2f} dB" +
                       ("" if worst[2] > -3.0 else "  -- more than 3 dB of the 30 dB is lost here")))
    else:
        print("      no points in 450-700 MHz")

    # -- stopband, with the floor check that makes it meaningful ---------------------
    print("\n  === 3. stopband rejection below 100 MHz ===")
    sb = [r for r in rows if r[0] <= 100e6]
    if sb:
        best = max(sb, key=lambda r: -r[2])
        print(f"      deepest {best[2]:+.2f} dB at {best[0]/1e6:.3f} MHz")
        if floor_rows:
            ff = at(floor_rows, best[0])[2]
            head = best[2] - ff
            print(f"      instrument floor there: {ff:+.2f} dB   headroom {head:+.2f} dB")
            if head < -3.0:
                # A real sweep CANNOT read below its own floor.  Seeing it means the floor
                # file does not belong to this measurement -- different cal, cable, power or
                # segmentation -- so the comparison is meaningless rather than merely tight.
                checks.append(("stopband is real, not the floor", False,
                               f"measurement reads {-head:.1f} dB BELOW the stated floor, which "
                               "is physically impossible -- the floor file does not match this "
                               "run (different cal/cable/power?). Re-take the floor."))
            else:
                ok = head > 6.0
                checks.append(("stopband is real, not the floor", ok,
                               f"{head:+.1f} dB above the floor" if ok else
                               "WITHIN 6 dB OF THE INSTRUMENT FLOOR -- this measures the VNA, "
                               "not the filter; do not quote it"))
        else:
            print("      !! no floor file given -- this number may be the instrument, not the")
            print("         filter. Run --floor and pass --floor-file before quoting it.")
            checks.append(("stopband is real, not the floor", False,
                           "no floor measurement supplied"))

    # -- match, because an unmatched filter makes the ripple we already chased --------
    print("\n  === 4. passband match (unmatched -> fixture ripple) ===")
    if pb:
        worst11 = max(pb, key=lambda r: r[1])
        print(f"      worst S11 {worst11[1]:+.2f} dB at {worst11[0]/1e6:.1f} MHz")
        checks.append(("passband match", worst11[1] < -10.0,
                       f"worst {worst11[1]:+.2f} dB" +
                       ("" if worst11[1] < -10.0 else "  -- poorer than -10 dB; expect ripple")))

    # -- turn our own calculation into a measurement ---------------------------------
    print("\n  === 5. measured total power vs today's 30 dB flat pad ===")
    print("      comb harmonic power goes as 1/n^2 over odd n; weight it by measured |S21|^2")
    f0 = 32e3
    TOT = math.pi ** 2 / 8            # sum of 1/n^2 over ODD n -- the WHOLE comb
    fmin, fmax = rows[0][0], rows[-1][0]
    s_lo = 10 ** (at(rows, fmin)[2] / 10.0)
    bands = [(f0, fmin, "below the sweep (modelled)"), (fmin, 30e6, "1-30 MHz"),
             (30e6, 100e6, "30-100 MHz"), (100e6, 300e6, "100-300 MHz"),
             (300e6, fmax, "300 MHz - top")]
    parts, passed, out_of_band = [], 0.0, 0.0
    for lo, hi, lbl in bands:
        acc = 0.0
        for n in range(1, int(fmax / f0) + 1, 2):
            f = n * f0
            if not (lo <= f < hi):
                continue
            # Below the sweep the filter is UNMEASURED. Pin it at the lowest measured
            # value -- conservative, since a high-pass only rejects harder as f falls.
            t = s_lo if f < fmin else 10 ** (at(rows, f)[2] / 10.0)
            acc += (1.0 / (n * n)) * t
        parts.append((lbl, acc)); passed += acc
        if hi <= fmin:
            out_of_band += acc

    # THE BUG THIS REPLACES: the first version normalised by IN-BAND power only, which
    # for a 1-900 MHz sweep is 1.265% of a 32 kHz comb. Dropping 98.7% of the weight
    # inverted the answer -- it reported the filter passing MORE power than the pad when
    # it passes far less. Normalise by the WHOLE comb.
    rel = 10 * math.log10(passed / TOT)
    opt = 10 * math.log10(max(passed - out_of_band, 1e-30) / TOT)
    print(f"      filter passes {rel:+.2f} dB of total comb power "
          f"(optimistic bound {opt:+.2f} dB if the unmeasured tail is truly negligible)")
    print(f"      a 30 dB flat pad passes -30.00 dB")
    print(f"      -> filter delivers {rel + 30:+.2f} dB relative to the pad "
          f"({'LESS' if rel < -30 else 'MORE'} total power into the front end)")
    print("\n      where the power that reaches the front end comes from:")
    for lbl, acc in parts:
        print(f"        {lbl:<28} {acc / passed * 100:6.2f}%")
    checks.append(("total power vs the pad", rel < -30,
                   f"{rel + 30:+.1f} dB vs the pad" if rel < -30 else
                   f"{rel + 30:+.1f} dB -- the filter passes MORE power than the pad it replaces"))

    print("\n  === verdict ===")
    allok = True
    for name, ok, detail in checks:
        print(f"      [{'PASS' if ok else 'FAIL'}] {name}: {detail}")
        allok &= ok
    return allok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port")
    ap.add_argument("--info", action="store_true", help="identify the device and exit")
    ap.add_argument("--check-cal", action="store_true")
    ap.add_argument("--sweep", nargs=2, type=float, metavar=("F0", "F1"))
    ap.add_argument("--floor", action="store_true",
                    help="S21 floor sweep -- BREAK THE THROUGH PATH FIRST")
    ap.add_argument("--segments", type=int, default=9)
    ap.add_argument("--points", type=int, default=101, help="stock firmware maximum is 101")
    ap.add_argument("-o", "--out")
    ap.add_argument("--analyse", help="analyse a CSV instead of sweeping")
    ap.add_argument("--floor-file")
    ap.add_argument("--z", help="one-port impedance report on a CSV (dongle input, etc.)")
    ap.add_argument("--probes", default="80,190,521,545",
                    help="MHz, comma separated, for the impedance report")
    a = ap.parse_args()

    if a.z:
        rows, meta = read_csv(a.z)
        print(f"  {a.z}: {len(rows)} points, "
              f"{rows[0][0]/1e6:.3f} - {rows[-1][0]/1e6:.1f} MHz")
        impedance(rows, [float(x) * 1e6 for x in a.probes.split(",")])
        sys.exit(0)
    if a.analyse:
        rows, meta = read_csv(a.analyse)
        if meta:
            print(f"  measured with: {meta.get('device', {}).get('version', '?')}")
        fl = read_csv(a.floor_file)[0] if a.floor_file else None
        sys.exit(0 if analyse(rows, fl) else 1)

    vna = NanoVNA(a.port)
    try:
        ident = vna.identify()
        print(f"  port {ident['port']}")
        for k in ("info", "version"):
            for line in ident[k].split("\n"):
                print(f"    {line}")
        if a.info:
            return
        cal = vna.cal_state()
        print(f"  cal state: {cal}")
        if "off" in cal.lower():
            print("  !! CORRECTION IS OFF -- calibrate before measuring, or the numbers are raw")
        if a.check_cal:
            return
        if not a.sweep and not a.floor:
            ap.error("give --sweep F0 F1, or --floor, or --analyse")
        f0, f1 = (a.sweep if a.sweep else (50e3, 900e6))
        if a.floor:
            print("\n  FLOOR SWEEP -- the through path must be BROKEN (DUT removed, ports open).")
            print("  Anything this reads is the instrument, not a filter.\n")
        rows, bounds = sweep(vna, f0, f1, a.segments, a.points,
                             "floor" if a.floor else "dut")
        meta = {"device": ident, "cal": cal, "kind": "floor" if a.floor else "dut",
                "f0": f0, "f1": f1, "segments": a.segments, "points": a.points,
                "segment_edges_hz": bounds, "t": time.time()}
        out = a.out or ("floor.csv" if a.floor else "dut.csv")
        write_csv(out, rows, meta)
    finally:
        vna.close()


if __name__ == "__main__":
    main()
