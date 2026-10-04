#!/usr/bin/env python3
"""Koolertron GH-CJDS66-GA = JUNCTEK JDS8000-series function generator over USB serial -- the known SOURCE for the
watermark-generation plan (E1b, E6b).  Lock `fgen` is taken in __enter__: a generator setting is STATE, and two
writers on one port is how a level gets set twice and recorded once.

THE LINK (measured 2026-10-04): register-style ASCII at 115200 8N1 -- `:rNN=0.\\r\\n` reads, `:wNN=v.\\r\\n` writes,
replies `:rNN=v.\\r\\n` -- but pyserial's default open ASSERTS DTR/RTS, and on this CH340 that garbles every reply at
every baud (two hours of baud-sweeping said "unknown protocol"; it was the handshake lines).  Open with dsrdtr=False,
rtscts=False and the lines set LOW before open.

THE MAP (read back 2026-10-04 with the screen showing CH1 10 MHz sine 5.000 Vpp, CH2 at its 10 kHz boot default):
the JDS6600 map SHIFTED DOWN BY TEN -- 00 model (60), 01 serial, 02 firmware triple; 10 output enable "ch1,ch2";
11/12 waveform (000 sine); 13/14 frequency as 12 digits in mHz plus a unit/range flag ("010000000000,1" = 10 MHz,
"000010000000,0" = 10 kHz); 15/16 amplitude in mV ("05000" = 5.000 Vpp); 17/18 offset ("1000" = 0 V by the family's
+1000 convention); 19/20 duty in 0.01 % ("5000" = 50.00 %); 21/22 phase; 24-33 system; 40-74 modulation/sweep/burst/
counter; 80-86 unknown; 97 a 32-entry calibration table.  Three fields confirmed against the screen (13, 14, 15);
the rest are the family convention and are marked INFERRED until a screen change is read back.
⚠ WRITES ARE UNVERIFIED and gated behind `allow_writes=True`.  The first-contact writes on 2026-10-04 used the
JDS6600 numbering (20-31), which here lands on duty/phase/system registers; the unit then appeared powered off.
"""
import sys, os, time, glob, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

REG = {  # name -> (ch1, ch2) register numbers; None where single
    "model": (0, None), "serial": (1, None), "firmware": (2, None),
    "enable": (10, None), "waveform": (11, 12), "frequency": (13, 14), "amplitude_mv": (15, 16),
    "offset": (17, 18), "duty": (19, 20), "phase": (21, 22),
}
VERIFIED_READ = {0, 1, 2, 13, 14, 15}      # matched the screen on 2026-10-04; everything else is INFERRED
WAVE = {"sine": 0, "square": 1, "pulse": 2, "triangle": 3}   # family convention, INFERRED

def _find_dev():
    c = sorted(glob.glob("/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0")) or sorted(glob.glob("/dev/serial/by-id/*1a86*"))
    return c[0] if c else "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0"

class JDS8000:
    def __init__(self, dev=None, who="caleb", what="function generator", allow_writes=False):
        self.dev, self.who, self.what, self.allow_writes = dev or _find_dev(), who, what, allow_writes
        self.p = self._lock = None
    def __enter__(self):
        import serial
        from radiolock import radio
        self._lock = radio(self.who, self.what, device="fgen"); self._lock.__enter__()
        try:
            p = serial.Serial(); p.port = self.dev; p.baudrate = 115200; p.timeout = 0.6
            p.dsrdtr = False; p.rtscts = False; p.dtr = False; p.rts = False      # BEFORE open: the whole trick
            p.open(); time.sleep(1.5); p.reset_input_buffer(); self.p = p
        except Exception:
            self._lock.__exit__(None, None, None); raise
        return self
    def __exit__(self, *exc):
        try:
            if self.p: self.p.close()
        finally:
            if self._lock: self._lock.__exit__(*exc)
        return False
    def raw(self, cmd, settle=0.35):
        self.p.reset_input_buffer(); self.p.write((cmd + "\r\n").encode()); time.sleep(settle)
        return self.p.read(512).decode("ascii", "replace").strip()
    def read(self, reg):
        r = self.raw(f":r{reg:02d}=0.")
        return r.split("=", 1)[1].rstrip(".") if "=" in r else r
    def write(self, reg, value, settle=0.6):
        if not self.allow_writes:
            raise PermissionError("JDS8000 writes are unverified; construct with allow_writes=True and read back against the screen")
        return self.raw(f":w{reg:02d}={value}.", settle=settle)
    @staticmethod
    def parse_frequency(v):
        """'010000000000,1' -> (Hz, flag).  12 digits in mHz; flag meaning not yet established."""
        d, _, flag = v.partition(","); return int(d) / 1000.0, flag
    def channel(self, ch):
        i = 0 if ch == 1 else 1
        hz, flag = self.parse_frequency(self.read(REG["frequency"][i]))
        return {"waveform": self.read(REG["waveform"][i]), "frequency_hz": hz, "freq_flag": flag,
                "amplitude_mvpp": int(self.read(REG["amplitude_mv"][i])),
                "offset_raw": self.read(REG["offset"][i]), "duty_raw": self.read(REG["duty"][i]), "phase_raw": self.read(REG["phase"][i])}
    def status(self):
        return {"model": self.read(0), "serial": self.read(1), "firmware": self.read(2), "enable": self.read(10),
                "ch1": self.channel(1), "ch2": self.channel(2)}
    def dump(self, lo=0, hi=100):
        """Every answering register, raw -- the record to keep beside a measurement."""
        out = {}
        for n in range(lo, hi):
            r = self.raw(f":r{n:02d}=0.")
            if r and r != f":r{n:02d}=0.": out[n] = r
        return out

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--status", action="store_true", help="identity, enable and both channels (reads only)")
    ap.add_argument("--dump", action="store_true", help="every answering register r00-r99, raw (reads only)")
    ap.add_argument("--who", default="caleb")
    a = ap.parse_args()
    with JDS8000(who=a.who, what="jds8000 cli") as g:
        if a.dump:
            for n, r in g.dump().items(): print(f"  {r}")
        else:
            for k, v in g.status().items(): print(f"  {k} = {v}")
