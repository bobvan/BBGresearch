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
⚠ WRITES: r13 (CH1 frequency, 12 digits in mHz + carried flag), r11 (CH1 waveform 0/1/2/3) and r19 (CH1 duty, 0.01 %, pulse only) VERIFIED 2026-10-04 by read-back AND by the tinySA seeing the output change; every other register's write is still INFERRED.  All writes gated behind `allow_writes=True`.  The first-contact writes on 2026-10-04 used the
JDS6600 numbering (20-31), which here lands on duty/phase/system registers; the unit then appeared powered off.
"""
import sys, os, time, glob, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

REG = {  # name -> (ch1, ch2) register numbers; None where single
    "model": (0, None), "serial": (1, None), "firmware": (2, None),
    "enable": (10, None), "waveform": (11, 12), "frequency": (13, 14), "amplitude_mv": (15, 16),
    "offset": (17, 18), "duty": (19, 20), "phase": (21, 22),
}
VERIFIED_READ = {0, 1, 2, 11, 13, 14, 15, 19}
VERIFIED_WRITE = {11, 13, 19}       # each confirmed by read-back AND by the tinySA seeing the output change, 2026-10-04      # matched the screen on 2026-10-04; everything else is INFERRED
WAVE = {"sine": 0, "square": 1, "pulse": 2, "triangle": 3}   # RF-VERIFIED 2026-10-04 (harmonic ladders); duty (r19) acts on PULSE only, square is fixed 50 %

def _find_dev():
    c = sorted(glob.glob("/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0")) or sorted(glob.glob("/dev/serial/by-id/*1a86*"))
    return c[0] if c else "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0"

class JDS8000:
    def __init__(self, dev=None, who="caleb", what="function generator", allow_writes=False):
        self.dev, self.who, self.what, self.allow_writes = dev or _find_dev(), who, what, allow_writes
        self.fd = None; self._lock = None
    def __enter__(self):
        from radiolock import radio
        self._lock = radio(self.who, self.what, device="fgen"); self._lock.__enter__()
        try:
            self._open_minimal_pulse()
        except Exception:
            self._lock.__exit__(None, None, None); raise
        return self
    def _open_minimal_pulse(self):
        """Open so that the modem-line pulse the kernel makes at open is as short as possible, and never repeat it.
        SUPERSEDED HYPOTHESIS (2026-10-04, five power-offs): a CH340 modem line is wired to the unit's POWER KEY -- FALSIFIED the same day: the unit died with USB unplugged and survives every serial stimulus on an isolated DC supply; the AC path is the suspect.  Kept as hygiene.  Original reasoning:, so DTR/RTS asserted
        is a key press.  The kernel asserts both at EVERY tty open; pyserial lowers them tens of ms later -- a press near
        the debounce threshold that sometimes registers (two survivals, three deaths), and held asserted (the TICC/HUPCL
        recipe) it is a long press: certain power-off.  So: raw os.open, TIOCMBIC within microseconds, HUPCL cleared so
        close moves nothing, raw-fd I/O (no pyserial open, which would be a second pulse), and ONE open per working
        session."""
        import os, fcntl, termios, struct
        fd = os.open(self.dev, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        try:
            fcntl.ioctl(fd, termios.TIOCMBIC, struct.pack("I", termios.TIOCM_DTR | termios.TIOCM_RTS))   # FIRST thing after open
            a = termios.tcgetattr(fd)
            a[0] = 0; a[1] = 0; a[3] = 0                                   # raw: no iflag/oflag/lflag processing
            a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL             # 8N1, no HUPCL, no CRTSCTS
            a[4] = a[5] = termios.B115200; a[6][termios.VMIN] = 0; a[6][termios.VTIME] = 0
            termios.tcsetattr(fd, termios.TCSANOW, a); termios.tcflush(fd, termios.TCIOFLUSH)
        except Exception:
            os.close(fd); raise
        self.fd = fd; time.sleep(1.5); self._drain()
    def _drain(self):
        import os, termios
        try: termios.tcflush(self.fd, termios.TCIFLUSH)
        except Exception: pass
    def _read_until_quiet(self, settle, total=0.6):
        import os, select
        buf = b""; t_end = time.time() + total
        while time.time() < t_end:
            r, _, _ = select.select([self.fd], [], [], 0.05)
            if r:
                try: buf += os.read(self.fd, 512)
                except BlockingIOError: pass
            elif buf and buf.endswith(b"\n"): break
        return buf
    def __exit__(self, *exc):
        import os
        try:
            if getattr(self, "fd", None) is not None: os.close(self.fd); self.fd = None
        finally:
            if self._lock: self._lock.__exit__(*exc)
        return False
    def raw(self, cmd, settle=0.35):
        import os
        self._drain(); os.write(self.fd, (cmd + "\r\n").encode())
        return self._read_until_quiet(settle).decode("ascii", "replace").strip()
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
    ap.add_argument("--hold", type=float, default=0, help="keep the port open this many seconds after the reads (one open per session)")
    ap.add_argument("--who", default="caleb")
    a = ap.parse_args()
    with JDS8000(who=a.who, what="jds8000 cli") as g:
        if a.dump:
            for n, r in g.dump().items(): print(f"  {r}")
        else:
            for k, v in g.status().items(): print(f"  {k} = {v}")
        if a.hold: print(f"  holding the port open {a.hold:.0f} s"); time.sleep(a.hold)
