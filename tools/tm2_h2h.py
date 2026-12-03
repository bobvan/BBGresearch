#!/usr/bin/env python3
"""tm2_h2h.py -- log UBX-TIM-TM2 from several u-blox receivers at once, raw fields to CSV.

The lead, 2026-12-03, for the F9P / F10N head-to-head on LonSky.  Read-only on the receivers:
it sends nothing.  Each receiver's EXTINT is driven by the same lab PPS, so each row is one
receiver's GNSS-referenced timestamp of that PPS edge.  Analysis is separate (tm2_h2h_analyse.py).

  tm2_h2h.py --out DIR --minutes M NAME=DEV[@BAUD] ...
"""
import argparse, os, select, struct, sys, termios, time

def open_raw(dev, baud):
    fd = os.open(dev, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    try:
        a = termios.tcgetattr(fd)
        a[0] = a[1] = a[3] = 0
        a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
        if baud:
            sp = getattr(termios, f"B{baud}")
            a[4] = a[5] = sp
        a[6][termios.VMIN] = 0; a[6][termios.VTIME] = 0
        termios.tcsetattr(fd, termios.TCSANOW, a)
    except termios.error:
        pass
    return fd

def frames(buf):
    """Yield (cls, id, payload, consumed) for complete, checksum-valid UBX frames in buf."""
    i = 0
    while True:
        j = buf.find(b"\xb5\x62", i)
        if j < 0 or len(buf) - j < 8:
            return
        cls, mid, ln = buf[j+2], buf[j+3], struct.unpack("<H", buf[j+4:j+6])[0]
        if ln > 2048:
            i = j + 2; continue
        end = j + 6 + ln + 2
        if len(buf) < end:
            return
        a = b = 0
        for x in buf[j+2:j+6+ln]:
            a = (a + x) & 0xFF; b = (b + a) & 0xFF
        if (a, b) == (buf[end-2], buf[end-1]):
            yield cls, mid, buf[j+6:j+6+ln], end
        i = end if (a, b) == (buf[end-2], buf[end-1]) else j + 2

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True); ap.add_argument("--minutes", type=float, required=True)
    ap.add_argument("--label", default="run")
    ap.add_argument("rx", nargs="+", help="NAME=DEV[@BAUD]")
    g = ap.parse_args()                       # --help ends here, before any device is opened
    os.makedirs(g.out, exist_ok=True)
    rxs = []
    for s in g.rx:
        name, rest = s.split("=", 1)
        dev, baud = (rest.split("@") + [None])[:2]
        rxs.append(dict(name=name, dev=dev, fd=open_raw(dev, int(baud) if baud else None), buf=b""))
    path = os.path.join(g.out, f"tm2-{g.label}-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.csv")
    f = open(path, "w")
    f.write("host_t,rx,count,flags,wnR,towMsR,towSubMsR,wnF,towMsF,towSubMsF,accEst_ns\n")
    # MONOTONIC: a wall-clock step ended the first run early (12-03)
    t_end = time.monotonic() + 60 * g.minutes; n = {r["name"]: 0 for r in rxs}
    while time.monotonic() < t_end:
        r_ready, _, _ = select.select([r["fd"] for r in rxs], [], [], 1.0)
        for r in rxs:
            if r["fd"] not in r_ready:
                continue
            try:
                chunk = os.read(r["fd"], 4096)
            except BlockingIOError:
                continue
            r["buf"] += chunk; used = 0
            for cls, mid, pl, end in frames(r["buf"]):
                used = end
                if (cls, mid) == (0x0D, 0x03) and len(pl) >= 28:
                    ch, flags, count, wnR, wnF = struct.unpack("<BBHHH", pl[0:8])
                    towMsR, towSubMsR, towMsF, towSubMsF, acc = struct.unpack("<IIIII", pl[8:28])
                    f.write(f"{time.time():.3f},{r['name']},{count},{flags},{wnR},{towMsR},{towSubMsR},"
                            f"{wnF},{towMsF},{towSubMsF},{acc}\n")
                    n[r["name"]] += 1
            r["buf"] = r["buf"][used:] if used else r["buf"][-4096:]
        f.flush()
    f.close()
    print("saved", path, n)

if __name__ == "__main__":
    main()
