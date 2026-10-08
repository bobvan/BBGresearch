#!/usr/bin/env python3
"""tinySA Ultra driver that CANNOT be opened without holding the bench lock.

WHY THE LOCK IS IN THE CONSTRUCTOR RATHER THAN IN THE CALLER.  The tinySA is one serial port,
and two concurrent openers do not get a clean error: they get

    serial.SerialException: device reports readiness to read but returned no data
                            (device disconnected or multiple access on port?)

which reads like a USB disconnect.  On 2026-09-24 two of my own scripts collided on it and the
message sent me looking for a power problem on a host whose supply had just been upgraded --
i.e. the failure mode actively points away from its cause.  A "remember to take the lock"
convention would not have helped, because the collision was between two runs I launched myself
minutes apart.  So the lock is acquired in __enter__ and the port cannot be opened outside it.

WHAT THIS INSTRUMENT IS AND IS NOT GOOD FOR, measured 2026-09-24:
  * UNIQUELY: it reaches GHz, so it carries a comb measurement far past the LFRX's 32 MHz
    ceiling -- the comb was found at n = 3125 (100 MHz) at -74.9 dBm through a 13 dB pad.
  * NOT for fine frequency: min RBW is 200 Hz, so a sub-kHz offset (the -47 Hz carrier, the
    comb's 20 mHz line positions) stays on the X310.
  * NOT for the comb's EVEN family: its floor at 3 kHz RBW is -83 to -98 dBm, and the even
    harmonics sit ~43 dB below the odd ones, i.e. BELOW that floor. A split measured against
    this floor is (odd - floor) and the duty error derived from it is manufactured from noise.
    REQUIRE the weak family to clear the floor by ~10 dB before reading a split.

SCAN OUTPUT NEEDS AN OUTMASK.  `scan start stop points` computes the sweep and prints NOTHING;
the outmask is bit 0 = frequency, bit 1 = level in dBm. So `scan lo hi pts 3` is the useful form.
"""
import sys, time, os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import glob as _glob
def _find_dev():
    """The tinySA by its by-id name, never by ttyACM number: on 2026-10-04 /dev/ttyACM2 -- this file's old default --
    was the u-blox GNSS receiver's port, and the tinySA was ACM3."""
    c = sorted(_glob.glob("/dev/serial/by-id/*tinysa*")) or sorted(_glob.glob("/dev/serial/by-id/*tinySA*"))
    return c[0] if c else "/dev/serial/by-id/usb-tinysa.org_tinySA4_400-if00"
DEV = _find_dev()


class TinySA:
    """Context manager. Takes the `tinysa` bench lock, then opens the port."""

    def __init__(self, dev=DEV, baud=115200, who="caleb", what="tinySA measurement"):
        self.dev, self.baud, self.who, self.what = dev, baud, who, what
        self.p = self._lock = None

    def __enter__(self):
        import serial
        from radiolock import radio
        self._lock = radio(self.who, self.what, device="tinysa")   # the registry name; the port path is not a resource the map knows by realpath
        self._lock.__enter__()
        try:
            self.p = serial.Serial(self.dev, self.baud, timeout=2.0)
        except Exception:
            self._lock.__exit__(None, None, None)
            raise
        time.sleep(0.2)
        self.cmd("")                     # flush to a known prompt
        return self

    def __exit__(self, *exc):
        try:
            if self.p: self.p.close()
        finally:
            if self._lock: self._lock.__exit__(*exc)
        return False

    def cmd(self, c, settle=0.35, quiet_s=6.0, deadline_s=None):
        # ABSOLUTE deadline as well as the quiet timer (Caleb, 2026-10-05): the quiet timer restarts on every byte, so a
        # tinySA left mid-transfer by a killed run dribbled bytes with no prompt and held this loop -- and the lock -- for
        # 30 min.  Raise instead; a wedged tinySA needs a power cycle, which no retry here can supply.
        deadline = time.time() + (deadline_s if deadline_s is not None else max(30.0, 4 * quiet_s))
        self.p.reset_input_buffer()
        self.p.write((c + "\r").encode())
        time.sleep(settle)
        out, t0 = b"", time.time()
        while time.time() - t0 < quiet_s:
            if time.time() > deadline:
                raise TimeoutError(f"tinySA: no prompt after {c!r} within the deadline ({len(out)} bytes received) -- "
                                   "likely wedged mid-transfer; power-cycle it")
            b = self.p.read(16384)
            if b:
                out += b; t0 = time.time()
                if out.rstrip().endswith(b"ch>"):
                    break
            else:
                time.sleep(0.03)
        s = out.decode("utf-8", "replace")
        return [l.strip() for l in s.splitlines()
                if l.strip() and l.strip() != c and not l.strip().startswith("ch>")]

    def scan(self, lo, hi, points=450, quiet_s=25.0):
        """Return (freqs, dBm) as numpy arrays, or (None, None).

        Parses BOTH fields before appending EITHER -- appending a frequency and then failing on
        its level leaves the arrays different lengths, and the mismatch surfaces much later as
        an opaque boolean-index error on an unrelated span.
        """
        import numpy as np
        rows = self.cmd(f"scan {int(lo)} {int(hi)} {int(points)} 3", settle=0.6, quiet_s=quiet_s,
                        deadline_s=60.0 + 0.4 * int(points) + 2 * quiet_s)
        f, v = [], []
        for l in rows:
            p = l.split()
            if len(p) < 2:
                continue
            try:
                ff, vv = float(p[0]), float(p[1])
            except ValueError:
                continue
            f.append(ff); v.append(vv)
        if len(v) < 2:
            return None, None
        return np.array(f), np.array(v)

    def conditions(self):
        def one(c):
            r = self.cmd(c)
            return r[-1] if r else None
        return {"instrument": "tinysa-ultra", "dev": self.dev,
                "version": one("version"), "rbw": one("rbw"),
                "attenuate": one("attenuate"), "sweep": one("sweep")}


if __name__ == "__main__":
    with TinySA(what="tinysa selftest: identity and settings only") as t:
        for k, v in t.conditions().items():
            print(f"  {k:12} {v}")
