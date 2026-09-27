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
  ubx.py <dev> valget KEY...      -- read CFG keys (hex or 0x-prefixed); prints value + size
  ubx.py <dev> valset KEY=VAL ... -- write CFG keys.  RAM only unless --persist is given
  ubx.py <dev> pvt [seconds]      -- NAV-PVT: fix type, satellites, and the time-valid flags
  ubx.py <dev> tm2on [--persist]  -- enable UBX-TIM-TM2 on THIS port, deriving the port's key
                                     offset from a message already emitting.  Needed before
                                     tm2 or tm2servo will see anything: NEITHER enables it.

TIM-TM2 IS OFF BY DEFAULT AND NOTHING IN OUR STACK TURNS IT ON.  Measured on the ZED-F9T
(FWVER=TIM 2.20) 2026-09-27: the receiver emitted TIM-TP, NAV-PVT, NAV-CLOCK and more, and no
TIM-TM2 at all.  `tm2servo.py` -- the planned FoB1 discipline -- only READS TIM-TM2, so on a
receiver in this state it would have waited forever on an error signal that was never enabled,
which is a silent failure in the direction that produces no data rather than bad data.

WHY THE KEY IS DERIVED AND NOT WRITTEN DOWN.  CFG-MSGOUT keys run I2C/UART1/UART2/USB/SPI at
consecutive IDs, so the port offset is what a recalled constant gets wrong.  `tm2on` VALGETs a
message that IS currently emitting on this port, takes the offset of whichever of its five port
keys reads nonzero, and applies that offset to TIM-TM2's base -- then re-scans to confirm
TIM-TM2 actually appeared.  A remembered key ID would be a declared constant with no
verification path, which is the class of defect that cost this project two servo failures.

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

elif cmd == "pvt":
    secs = float(sys.argv[3]) if len(sys.argv) > 3 else 6.0
    FIX = {0: "no fix", 1: "dead reckoning", 2: "2D", 3: "3D", 4: "GNSS+DR", 5: "time only"}
    n = 0
    for cls, mid, pl in reader(fd, secs):
        if (cls, mid) != (0x01, 0x07) or len(pl) < 92:
            continue
        fixType, flags, flags2, numSV = pl[20], pl[21], pl[22], pl[23]
        valid = pl[11]
        tAcc = struct.unpack("<I", pl[12:16])[0]
        print(f"  fix {FIX.get(fixType, fixType):<14} numSV {numSV:2d}  gnssFixOK {bool(flags & 1)}"
              f"  validDate {bool(valid & 1)} validTime {bool(valid & 2)}"
              f" fullyResolved {bool(valid & 4)} validMag {bool(valid & 8)}"
              f"  tAcc {tAcc} ns")
        n += 1
        if n >= 3:
            break
    if not n:
        print("  no NAV-PVT in the stream")

elif cmd in ("valget", "valset", "tm2on"):
    # CFG-VALGET 0x06/0x8B, CFG-VALSET 0x06/0x8A, ACK-ACK 0x05/0x01, ACK-NAK 0x05/0x00.
    # A key's storage size is bits 28-30 of the key ID: 1=bit, 2=1 byte, 3=2, 4=4, 5=8.
    SIZE = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8}
    args = sys.argv[3:]
    persist = "--persist" in args
    args = [a for a in args if a != "--persist"]
    LAYERS = 0b111 if persist else 0b001          # RAM | BBR | Flash, or RAM only

    def keysize(k):
        return SIZE.get((k >> 28) & 0x07, 1)

    def _valget_batch(keys):
        pl = struct.pack("<BBH", 0, 0, 0) + b"".join(struct.pack("<I", k) for k in keys)
        os.write(fd, frame(0x06, 0x8B, pl))
        out, nak = {}, False
        for cls, mid, p in reader(fd, 3.0):
            if (cls, mid) == (0x05, 0x00) and len(p) >= 2 and p[0] == 0x06 and p[1] == 0x8B:
                nak = True; break
            if (cls, mid) != (0x06, 0x8B):
                continue
            b, i = p[4:], 0
            while i + 4 <= len(b):
                k = struct.unpack("<I", b[i:i+4])[0]; i += 4
                n = keysize(k)
                if i + n > len(b):
                    break
                out[k] = int.from_bytes(b[i:i+n], "little"); i += n
            break
        return out, nak

    def valget(keys):
        """Return {key: int}, querying ONE KEY PER REQUEST.

        ⚠ WHY NOT BATCHED. u-blox VALGET rejects the WHOLE request if ANY single key is invalid --
        it answers ACK-NAK and returns no values at all. The first version of this sent every key in
        one frame and reported "NOT RETURNED" per key, so ONE bad key in eleven made all eleven look
        individually absent. Asked for the 11 CFG-TP keys on 2026-09-27 it reported every one
        missing, which reads as "the whole group is unsupported" when it means "at least one of your
        eleven guesses was wrong". A batched request turns a per-key answer into a batch verdict --
        the aggregation-hides-the-signal shape, in a protocol rather than in a plot.

        One request per key is slower and each answer is unambiguous. The batch NAK is still
        surfaced, because "this key is invalid" is a genuinely useful answer.
        """
        out, bad = {}, []
        for k in keys:
            got, nak = _valget_batch([k])
            if k in got:
                out[k] = got[k]
            elif nak:
                bad.append(k)
        valget.rejected = bad
        return out

    def valset(pairs):
        """One VALSET per key so a NAK names the key that failed, not the batch."""
        ok = {}
        for k, v in pairs:
            pl = struct.pack("<BBH", 0, LAYERS, 0) + struct.pack("<I", k) \
                 + int(v).to_bytes(keysize(k), "little")
            os.write(fd, frame(0x06, 0x8A, pl))
            ok[k] = None
            for cls, mid, p in reader(fd, 3.0):
                if (cls, mid) == (0x05, 0x01) and len(p) >= 2 and p[0] == 0x06 and p[1] == 0x8A:
                    ok[k] = True; break
                if (cls, mid) == (0x05, 0x00) and len(p) >= 2 and p[0] == 0x06 and p[1] == 0x8A:
                    ok[k] = False; break
        return ok

    if cmd == "valget":
        got = valget([int(a, 16) for a in args])
        rej = set(getattr(valget, "rejected", []))
        for a in args:
            k = int(a, 16)
            if k in got:
                print(f"  {k:#010x}  = {got[k]}  ({keysize(k)} byte)")
            elif k in rej:
                print(f"  {k:#010x}  REJECTED by the receiver (ACK-NAK) -- this key is not valid "
                      f"on this firmware")
            else:
                print(f"  {k:#010x}  no reply (timeout), not a NAK -- retry")

    elif cmd == "valset":
        pairs = [(int(a.split("=")[0], 16), int(a.split("=")[1], 0)) for a in args]
        r = valset(pairs)
        for k, v in pairs:
            print(f"  {k:#010x} = {v}  ->  " +
                  {True: "ACK", False: "NAK", None: "NO REPLY"}[r[k]] +
                  ("  (RAM+BBR+Flash)" if persist else "  (RAM only -- lost on reset)"))

    else:                                          # tm2on
        # NAV-PVT is emitting on this port, so its five port keys pin the port offset.
        PVT_I2C, TM2_I2C = 0x20910006, 0x20910178
        pvt = valget([PVT_I2C + i for i in range(5)])
        PORTS = ("I2C", "UART1", "UART2", "USB", "SPI")
        print("  CFG-MSGOUT-UBX_NAV_PVT_* (the port probe -- NAV-PVT is emitting here):")
        for i, nm in enumerate(PORTS):
            k = PVT_I2C + i
            print(f"    {nm:<6} {k:#010x} = {pvt.get(k, '?')}")
        live = [i for i in range(5) if pvt.get(PVT_I2C + i, 0)]
        if len(live) != 1:
            sys.exit(f"  CANNOT derive the port: {len(live)} of NAV-PVT's port keys are nonzero "
                     f"({[PORTS[i] for i in live]}).  Refusing to guess -- pass the key to "
                     f"valset explicitly.")
        off = live[0]
        print(f"  -> this port is {PORTS[off]} (offset {off})")
        tm2k = TM2_I2C + off
        before = valget([tm2k]).get(tm2k)
        print(f"  CFG-MSGOUT-UBX_TIM_TM2_{PORTS[off]} = {tm2k:#010x}, currently {before}")
        if before == 1:
            print("  already enabled -- nothing to do")
        else:
            r = valset([(tm2k, 1)])
            print(f"  set to 1 -> " + {True: "ACK", False: "NAK", None: "NO REPLY"}[r[tm2k]]
                  + ("  (RAM+BBR+Flash, survives reset)" if persist
                     else "  (RAM ONLY -- lost on the next reset; re-run with --persist"
                          " to make it permanent)"))
        # CONFIRM FROM THE STREAM, not from the ACK.  An ACK says the receiver accepted a
        # write; only seeing 0x0d/0x03 arrive says the message is actually being emitted.
        seen = 0
        for cls, mid, p in reader(fd, 6.0):
            if (cls, mid) == (0x0D, 0x03):
                seen += 1
        print(f"  CONFIRM: {seen} TIM-TM2 message(s) in 6 s of stream")
        if seen:
            print("    -> ENABLED and emitting")
        elif before == 1:
            # CONFIGURED-BUT-SILENT IS A DIFFERENT DIAGNOSIS FROM A REFUSED WRITE, and the
            # first version of this line reported the second for the first -- it would have
            # sent someone to re-check a config key that was already correct.
            print("    -> the key was ALREADY 1 and no write was attempted, so this is NOT a"
                  " failed write.\n"
                  "       TIM-TM2 is enabled and silent, which means NO EXTINT EDGE HAS BEEN"
                  " TIMESTAMPED:\n"
                  "       suspect the pulse is not reaching the EXTINT pin (or the receiver has"
                  " no time base yet).")
        else:
            print("    -> STILL ABSENT after the write -- the write did not take effect")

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
