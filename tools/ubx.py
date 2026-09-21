#!/usr/bin/env python3
"""ubx -- minimal UBX framing for identifying and configuring a u-blox receiver.

Deliberately dependency-free: this runs on a bench Pi where installing pyubx2 is a decision
rather than a convenience.  Frame is 0xB5 0x62 | class | id | len(LE16) | payload | Fletcher-8
checksum over class..payload.

Usage:
  ubx.py <dev> scan [seconds]     -- what is it emitting right now, by class/id
  ubx.py <dev> ver                -- poll UBX-MON-VER and print the identity strings
  ubx.py <dev> tm2 [seconds]      -- decode UBX-TIM-TM2: the receiver's GNSS-referenced
                                     timestamp of each edge arriving on EXTINT

TIM-TM2 IS THE ERROR SIGNAL.  SDP0 drives the receiver's EXTINT, so TM2 reports where our
pulse landed in GNSS time.  Phase error = (tow of rising edge) mod 1 s, signed to +/-500 ms.

TM2 CARRIES NO qErr FIELD.  The receiver's own timestamp quantisation must be FILTERED, not
subtracted -- there is no per-sample correction to apply.  Treat accEst as the receiver's
own claim and not as our measurement uncertainty.
"""
import os, sys, termios, time, struct, select

SYNC = b"\xb5\x62"

def cksum(b):
    a = c = 0
    for x in b:
        a = (a + x) & 0xFF
        c = (c + a) & 0xFF
    return bytes((a, c))

def frame(cls, mid, payload=b""):
    body = bytes((cls, mid)) + struct.pack("<H", len(payload)) + payload
    return SYNC + body + cksum(body)

def open_raw(dev):
    fd = os.open(dev, os.O_RDWR | os.O_NOCTTY)
    try:
        a = termios.tcgetattr(fd)
        a[0] = a[1] = a[3] = 0                 # iflag, oflag, lflag: raw
        a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
        a[6][termios.VMIN] = 0; a[6][termios.VTIME] = 0
        termios.tcsetattr(fd, termios.TCSANOW, a)
    except termios.error:
        pass                                    # CDC-ACM may not support all of this
    return fd

def reader(fd, seconds, want=None):
    """Yield (cls, id, payload) for `seconds`, stopping early on `want` = (cls,id)."""
    buf = b""; end = time.time() + seconds
    while time.time() < end:
        r, _, _ = select.select([fd], [], [], max(0.0, end - time.time()))
        if not r:
            break
        buf += os.read(fd, 4096)
        while True:
            i = buf.find(SYNC)
            if i < 0 or len(buf) - i < 8:
                buf = buf[max(0, len(buf) - 4096):]; break
            if len(buf) - i < 6:
                break
            cls, mid, ln = buf[i+2], buf[i+3], struct.unpack("<H", buf[i+4:i+6])[0]
            if len(buf) - i < 8 + ln:
                break
            body = buf[i+2:i+6+ln]
            ok = cksum(body) == buf[i+6+ln:i+8+ln]
            buf = buf[i+8+ln:]
            if ok:
                yield cls, mid, body[4:]
                if want and (cls, mid) == want:
                    return

dev, cmd = sys.argv[1], sys.argv[2]
fd = open_raw(dev)

if cmd == "scan":
    secs = float(sys.argv[3]) if len(sys.argv) > 3 else 5.0
    seen = {}
    for cls, mid, pl in reader(fd, secs):
        k = (cls, mid); seen[k] = seen.get(k, 0) + 1
    print(f"  UBX messages seen in {secs:.0f} s:")
    NAMES = {(0x01,0x07):"NAV-PVT",(0x01,0x21):"NAV-TIMEUTC",(0x01,0x22):"NAV-CLOCK",
             (0x01,0x26):"NAV-TIMELS",(0x01,0x35):"NAV-SAT",(0x01,0x61):"NAV-EOE",
             (0x0d,0x01):"TIM-TP",(0x0d,0x03):"TIM-TM2",(0x0a,0x04):"MON-VER",
             (0x0a,0x09):"MON-HW",(0x0a,0x36):"MON-COMMS",(0x27,0x03):"SEC-UNIQID"}
    if not seen:
        print("    (nothing — is it in NMEA mode, or is another process holding the port?)")
    for (c, m), n in sorted(seen.items(), key=lambda x: -x[1]):
        print(f"    {c:#04x}/{m:#04x}  {NAMES.get((c,m),''):12s} x{n}")

elif cmd == "tm2":
    secs = float(sys.argv[3]) if len(sys.argv) > 3 else 12.0
    TB = {0: "receiver", 1: "GNSS", 2: "UTC"}
    rows = []
    print(f"  {'count':>7} {'base':>8} {'valid':>5} {'accEst':>8}   rising edge phase within the second")
    for cls, mid, pl in reader(fd, secs):
        if (cls, mid) != (0x0D, 0x03) or len(pl) < 28:
            continue
        ch, flags, count, wnR, wnF = struct.unpack("<BBHHH", pl[0:8])
        towMsR, towSubMsR, towMsF, towSubMsF, accEst = struct.unpack("<IIIII", pl[8:28])
        newRising = bool(flags & 0x80); timeBase = (flags >> 3) & 0x03
        valid = bool(flags & 0x40)
        ns_week = towMsR * 1_000_000 + towSubMsR
        phase = ns_week % 1_000_000_000
        signed = phase - 1_000_000_000 if phase > 500_000_000 else phase
        rows.append(signed)
        print(f"  {count:7d} {TB.get(timeBase,'?'):>8} {str(valid):>5} {accEst:6d}ns   "
              f"{phase:12d} ns  ->  {signed/1e6:+11.6f} ms from the second"
              + ("" if newRising else "   (no new rising edge)"))
    if len(rows) >= 2:
        import statistics
        d = [rows[i+1]-rows[i] for i in range(len(rows)-1)]
        print(f"\n  n={len(rows)}  mean {statistics.mean(rows)/1e6:+.6f} ms"
              f"  sd {statistics.pstdev(rows):.1f} ns"
              f"  peak-to-peak {max(rows)-min(rows)} ns")
        print(f"  successive differences: sd {statistics.pstdev(d):.1f} ns"
              f"   (drift per second = mean {statistics.mean(d):+.1f} ns)")

elif cmd == "ver":
    os.write(fd, frame(0x0A, 0x04))
    for cls, mid, pl in reader(fd, 4.0, want=(0x0A, 0x04)):
        if (cls, mid) != (0x0A, 0x04):
            continue
        sw = pl[0:30].split(b"\0")[0].decode(errors="replace")
        hw = pl[30:40].split(b"\0")[0].decode(errors="replace")
        print(f"  swVersion: {sw}")
        print(f"  hwVersion: {hw}")
        for i in range(40, len(pl), 30):
            e = pl[i:i+30].split(b"\0")[0].decode(errors="replace")
            if e: print(f"  ext:       {e}")
        break
    else:
        print("  no MON-VER reply in 4 s")
os.close(fd)
