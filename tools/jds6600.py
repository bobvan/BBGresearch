#!/usr/bin/env python3
"""Koolertron GH-CJDS66 (JDS6600-class) function generator over USB serial -- the known SOURCE for the
watermark-generation plan (E1b, E6b).  Lock `fgen` is taken in __enter__: a generator setting is STATE, and two
writers on one port is how a level gets set twice and recorded once.

THE LINK, measured 2026-10-04: the protocol is register-style ASCII at 115200 8N1 -- `:rNN=\\r\\n` reads, `:wNN=v.\\r\\n`
writes, replies `:rNN=v.\\r\\n` -- but pyserial's default open ASSERTS DTR/RTS, and on this CH340 that garbles every
reply at every baud (two hours of baud-sweeping said "unknown protocol"; it was the handshake lines).  Open with
dsrdtr=False, rtscts=False and the lines set BEFORE open.  Register map per on1arf/jds6600_python registers.txt
(doclib: junce/jds6600 datasheet): 00 model, 01 serial, 20 channel enable (ch1,ch2), 21/22 waveform (0 sine,
1 square, 2 pulse, 3 triangle ...), 23/24 frequency (value in 0.01 Hz units, multiplier 0=Hz 1=kHz 2=MHz 3=mHz
4=uHz), 25/26 amplitude mV, 27/28 offset (0.01 V + 1000), 29/30 duty in 0.1 %, 31 phase.  ⚠ The Koolertron
firmware's read-back of some registers has not matched that map on first contact (2026-10-04); every write here is
followed by a read-back, and the screen is the arbiter until the map is confirmed.
"""
import sys, os, time, glob, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def _find_dev():
    c = sorted(glob.glob("/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0")) or sorted(glob.glob("/dev/serial/by-id/*1a86*"))
    return c[0] if c else "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0"

class JDS6600:
    def __init__(self, dev=None, who="caleb", what="function generator"):
        self.dev, self.who, self.what = dev or _find_dev(), who, what
        self.p = self._lock = None
    def __enter__(self):
        import serial
        from radiolock import radio
        self._lock = radio(self.who, self.what, device="fgen"); self._lock.__enter__()
        try:
            p = serial.Serial(); p.port = self.dev; p.baudrate = 115200; p.timeout = 1.5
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
    def raw(self, cmd, settle=0.5):
        self.p.reset_input_buffer(); self.p.write((cmd + "\r\n").encode()); time.sleep(settle)
        return self.p.read(512).decode("ascii", "replace").strip()
    def read(self, reg):
        r = self.raw(f":r{reg:02d}=")
        return r.split("=", 1)[1].rstrip(".") if "=" in r else r
    def write(self, reg, value, settle=0.6):
        r = self.raw(f":w{reg:02d}={value}.", settle=settle)
        return r
    # --- helpers; every one reads back ---
    def enable(self, ch1, ch2): self.write(20, f"{int(ch1)},{int(ch2)}"); return self.read(20)
    def waveform(self, ch, code): self.write(21 if ch == 1 else 22, code); return self.read(21 if ch == 1 else 22)
    def frequency_hz(self, ch, hz):
        self.write(23 if ch == 1 else 24, f"{int(round(hz * 100))},0"); return self.read(23 if ch == 1 else 24)
    def amplitude_mv(self, ch, mv): self.write(25 if ch == 1 else 26, int(round(mv))); return self.read(25 if ch == 1 else 26)
    def duty_pct(self, ch, pct): self.write(29 if ch == 1 else 30, int(round(pct * 10))); return self.read(29 if ch == 1 else 30)
    def status(self):
        return {f"r{n:02d}": self.read(n) for n in (0, 1, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 33)}

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--status", action="store_true", help="read identity and wave-mode registers (no writes)")
    ap.add_argument("--set", nargs=4, metavar=("CH", "WAVE", "HZ", "MVPP"), help="write waveform (sine|square), frequency Hz, amplitude mVpp on channel CH, enable it, read back")
    ap.add_argument("--duty", type=float, help="duty %% for the channel in --set (square only)")
    ap.add_argument("--who", default="caleb")
    a = ap.parse_args()
    with JDS6600(who=a.who, what="jds6600 cli") as g:
        if a.status or not a.set:
            for k, v in g.status().items(): print(f"  {k} = {v}")
        if a.set:
            ch, wave, hz, mv = int(a.set[0]), a.set[1], float(a.set[2]), float(a.set[3])
            code = {"sine": 0, "square": 1, "pulse": 2, "triangle": 3}[wave]
            print(f"  ch{ch} waveform -> {g.waveform(ch, code)}")
            print(f"  ch{ch} frequency -> {g.frequency_hz(ch, hz)}")
            print(f"  ch{ch} amplitude -> {g.amplitude_mv(ch, mv)}")
            if a.duty is not None: print(f"  ch{ch} duty -> {g.duty_pct(ch, a.duty)}")
            print(f"  enable -> {g.enable(ch == 1, ch == 2)}")
