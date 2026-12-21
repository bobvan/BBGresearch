#!/usr/bin/env python3
"""tsregs.py -- READ-ONLY dump of an i210/i226's PEROUT routing registers, to say which mode each SDP output is in.

  sudo python3 tsregs.py /dev/ptp0                 # read and decode TSSDP, TSAUXC, TSIM, FREQOUT0/1, TRGTTIM0/1
  sudo python3 tsregs.py /dev/ptp0 --show-target   # also print the TRGTTIM values (REFUSED on a blind host)
  python3 tsregs.py --selftest                     # decode constructed register sets; touches no hardware

It maps the card's BAR0 READ-ONLY (O_RDONLY, PROT_READ) through sysfs resource0 and reads nine 32-bit registers,
each one aligned DWORD load (a native 'I' memoryview element, never four byte reads), and each a plain register or
a mask with no read side effect (i210 datasheet 333016 §8.15 and §8.16.2; for igc the same offsets, TSSDP layout and
TSAUXC bits, DERIVED from rpi-6.18.y igc_regs.h and igc_defines.h, read by the lead 2026-12-21).  It never touches
SYSTIML/H (reading SYSTIML latches SYSTIMH and could race the driver), ICR/TSICR (read-to-clear) or AUXSTMP (reading
clears TSAUXC.AUTTx).  It writes nothing and arms nothing, and it stops (no fallback) if the mapping is refused.

BLIND SAFETY: by default TRGTTIM is printed only as zero/nonzero and whether its nanoseconds sit on the half-cycle
grid; the seconds, beside system time, would give PHC - REALTIME to the second.  --show-target prints the values and
is REFUSED on any host carrying a cold-start blind directory (/home/bob/coldstart-*).

A channel whose pin is routed to a source that TSAUXC does NOT enable, while wms sees that pin's output in the RF,
is a MISREAD by this tool, not a driver finding (Caleb).  Hardy, 2026-12-21, for Caleb's half-period test (H-SW-12).
"""
import glob, mmap, os, socket, sys

REGS = {"TSSDP": 0x003C, "TSAUXC": 0xB640, "TRGTTIML0": 0xB644, "TRGTTIMH0": 0xB648, "TRGTTIML1": 0xB64C,
        "TRGTTIMH1": 0xB650, "FREQOUT0": 0xB654, "FREQOUT1": 0xB658, "TSIM": 0xB674}
SEL = {0: "TargetTime0", 1: "TargetTime1", 2: "FreqClock0", 3: "FreqClock1"}
TSIM_BITS = ["SYS_WRAP", "TXTS", "RXTS", "TT0", "TT1", "AUTT0", "AUTT1", "TADJ"]
OK_IDS = {0x1533: "i210", 0x1536: "i210", 0x1537: "i210", 0x1538: "i210", 0x157b: "i210 (flashless)",
          0x157c: "i210 (flashless)", 0x15f2: "i225", 0x15f3: "i225", 0x125b: "i226", 0x125c: "i226", 0x125d: "i226"}
BLIND_GLOB = "/home/bob/coldstart-*"
MAP_LEN = 0x10000


def decode(r, show_target=False):
    out = []
    tssdp, aux, tsim = r["TSSDP"], r["TSAUXC"], r["TSIM"]
    out.append(f"TSAUXC 0x{aux:08x}: EN_TT0={aux & 1} EN_TT1={aux >> 1 & 1} EN_CLK0={aux >> 2 & 1} EN_CLK1={aux >> 5 & 1} "
               f"ST0={aux >> 4 & 1} ST1={aux >> 7 & 1} EN_TS0={aux >> 8 & 1} EN_TS1={aux >> 10 & 1} PLSG={aux >> 17 & 1}")
    out.append(f"       AUTT0={aux >> 9 & 1} AUTT1={aux >> 11 & 1} (bits 9/11: an aux timestamp latched and NOT yet read; the register locks until AUXSTMPLn/Hn is read)")
    for n in (0, 1):
        if aux >> (9 + 2 * n) & 1:
            out.append(f"       ** AUTT{n} SET: EXTTS channel {n} holds an UNREAD timestamp; if it is still set on a read seconds "
                       f"later, that channel captures nothing new (seen on TimeHat's dead interrupt, 2026-12-21) **")
    out.append("       (ST0/ST1 are bits 4/7: igb sets EN_CLKn|STn for a clock output and EN_TTn alone for target time; reserved in datasheet v3.7)")
    out.append(f"TSIM   0x{tsim:08x}: " + " ".join(f"{n}={tsim >> i & 1}" for i, n in enumerate(TSIM_BITS)))
    out.append(f"TSSDP  0x{tssdp:08x}")
    for n, (sel, en) in enumerate(((0, 2), (3, 5))):
        if tssdp >> en & 1:
            out.append(f"  AUX{n} (EXTTS channel {n}) INPUT <- SDP{tssdp >> sel & 3}; TSAUXC.EN_TS{n}={aux >> (8 + 2 * n) & 1}; "
                       f"TSIM.AUTT{n}={tsim >> (5 + n) & 1}")
        else:
            out.append(f"  AUX{n} (EXTTS channel {n}): no SDP routed (AUX{n}_TS_SDP_EN 0)")
    for sdp in range(4):
        lo, en = 6 + 3 * sdp, 8 + 3 * sdp
        if not tssdp >> en & 1:
            out.append(f"  SDP{sdp}: not a Tsync OUTPUT (TS_SDP{sdp}_EN 0)"); continue
        src = SEL[tssdp >> lo & 3]; k = src[-1]
        live = {"TargetTime0": aux & 1, "TargetTime1": aux >> 1 & 1, "FreqClock0": aux >> 2 & 1, "FreqClock1": aux >> 5 & 1}[src]
        if src.startswith("Freq"):
            hc = r["FREQOUT" + k] & 0x3FFFFFFF
            mode = "CLOCK OUTPUT (hardware, no interrupt)"
            if not aux >> (4 if k == "0" else 7) & 1: mode += " [ST" + k + " CLEAR: a third state, not the driver's FREQOUT arm]"
            extra = f"half cycle {hc} ns = {hc / 1e6:g} ms -> {1e9 / (2 * hc):g} Hz" if hc else "FREQOUT 0"
            ns = r["TRGTTIML" + k] & 0x3FFFFFFF
            if hc: extra += f"; start nsec {'on' if ns % hc == 0 else 'OFF'} the half-cycle grid"
            tt_irq = tsim >> (3 + int(k)) & 1
            extra += f"; TSIM.TT{k}={tt_irq} (expected 0 for a clock output)"
        else:
            mode = "TARGET TIME (needs the time-sync interrupt, one per edge)"
            tt_irq = tsim >> (3 + int(k)) & 1
            extra = f"TSIM.TT{k}={tt_irq} (expected 1 for target time)"
        th, tl = r["TRGTTIMH" + k], r["TRGTTIML" + k] & 0x3FFFFFFF
        extra += (f"; target {th}.{tl:09d}" if show_target else f"; target {'nonzero' if (th or tl) else 'zero'}")
        if live: warn = ""
        elif src.startswith("Target"):
            warn = (f"  ** EN_TT{k} CLEAR: target time fired and was NOT re-armed (the driver re-arms it in the interrupt), "
                    f"so this pin's output is STOPPED, unless this read fell in the microseconds between a toggle and its service **")
        else: warn = "  ** source NOT enabled in TSAUXC: if wms sees this pin's output, this read is WRONG **"
        out.append(f"  SDP{sdp}: {src} -> {mode}; {extra}{warn}")
    return out


def read_hw(ptp, show_target):
    if show_target and glob.glob(BLIND_GLOB):
        sys.exit(f"refusing --show-target: {socket.gethostname()} carries a cold-start blind directory ({BLIND_GLOB}); "
                 f"TRGTTIM beside system time gives PHC - REALTIME")
    dev = os.path.realpath(f"/sys/class/ptp/{os.path.basename(ptp)}/device")
    ven = int(open(os.path.join(dev, "vendor")).read(), 16); did = int(open(os.path.join(dev, "device")).read(), 16)
    if ven != 0x8086 or did not in OK_IDS:
        sys.exit(f"refusing: {dev} is {ven:04x}:{did:04x}, not a known i210/i225/i226")
    s, e, _f = (int(x, 16) for x in open(os.path.join(dev, "resource")).readline().split())
    bar_len = e - s + 1 if e else 0
    print(f"{ptp} -> BDF {os.path.basename(dev)}  {OK_IDS[did]} 8086:{did:04x}  BAR0 length 0x{bar_len:x}  host {socket.gethostname()}")
    if bar_len < MAP_LEN:
        sys.exit(f"refusing: BAR0 length 0x{bar_len:x} < 0x{MAP_LEN:x}")
    try:
        fd = os.open(os.path.join(dev, "resource0"), os.O_RDONLY | os.O_SYNC)
    except OSError as ex:
        sys.exit(f"stopped: cannot open resource0 read-only ({ex}); nothing read, nothing changed")
    try:
        try:
            m = mmap.mmap(fd, MAP_LEN, mmap.MAP_SHARED, mmap.PROT_READ)
        except (OSError, ValueError) as ex:
            sys.exit(f"stopped: the kernel refused a read-only map of BAR0 ({ex}); nothing read, nothing changed")
        mv = memoryview(m).cast("I")
        assert mv.itemsize == 4, mv.itemsize
        r = {k: int(mv[off // 4]) for k, off in REGS.items()}          # one aligned 32-bit load per register
        mv.release(); m.close()
    finally:
        os.close(fd)
    if all(v == 0xFFFFFFFF for v in r.values()):
        sys.exit("every register reads 0xFFFFFFFF: the card is OFF THE BUS (PCIe link lost?), not a measurement")
    return r


def selftest():
    # stock i210: SDP0 = FreqClock0 at 500 ms (1 Hz), SDP1 = FreqClock1 at 15.625 us (32 kHz); TT masks clear
    tssdp = (1 << 8) | (2 << 6) | (1 << 11) | (3 << 9)
    tssdp |= (2 << 0) | (1 << 2)                                            # AUX0 <- SDP2 (bbgld's EXTINT)
    r = dict(TSSDP=tssdp, TSAUXC=(1 << 2) | (1 << 4) | (1 << 5) | (1 << 7) | (1 << 8), TRGTTIML0=0, TRGTTIMH0=1766, TRGTTIML1=0,
             TRGTTIMH1=1766, FREQOUT0=500_000_000, FREQOUT1=15_625, TSIM=0b11)
    t = "\n".join(decode(r)); print(t)
    assert "SDP0: FreqClock0 -> CLOCK OUTPUT" in t and "500 ms -> 1 Hz" in t and "32000 Hz" in t and "SDP2: not" in t
    assert "TSIM.TT0=0 (expected 0" in t and "on the half-cycle grid" in t
    assert "AUX0 (EXTTS channel 0) INPUT <- SDP2; TSAUXC.EN_TS0=1" in t and "AUX1 (EXTTS channel 1): no SDP" in t
    assert "ST0 CLEAR" not in t and "ST0 CLEAR" in "\n".join(decode(dict(r, TSAUXC=r["TSAUXC"] & ~(1 << 4))))
    assert "1766" not in t and "target nonzero" in t, "TRGTTIM seconds must stay hidden by default"
    assert "1766.000000000" in "\n".join(decode(r, show_target=True))
    # an OFF-grid start (the grid mechanism): nsec not a multiple of the half cycle
    assert "OFF the half-cycle grid" in "\n".join(decode(dict(r, TRGTTIML0=123_456_789)))
    # the patched-driver case: SDP0 on TargetTime0 with EN_TT0 and TSIM.TT0 set
    t2 = "\n".join(decode(dict(r, TSSDP=(1 << 8), TSAUXC=1, TSIM=1 << 3))); print(t2)
    assert "SDP0: TargetTime0 -> TARGET TIME" in t2 and "TSIM.TT0=1 (expected 1" in t2
    # a routed but disabled source is flagged as a possible MISREAD
    assert "this read is WRONG" in "\n".join(decode(dict(r, TSAUXC=0)))          # a FreqClock source disabled: a misread
    # the SDP3 field position (SEL 16:15, EN 17)
    assert "SDP3: FreqClock1" in "\n".join(decode(dict(r, TSSDP=(1 << 17) | (3 << 15))))
    # the dead-interrupt signature (TimeHat 2026-12-21: TSAUXC 0x3a0): AUTT0 latched, EN_TT0 clear
    t3 = "\n".join(decode(dict(r, TSSDP=(1 << 8) | (1 << 17) | (3 << 15), TSAUXC=0x3a0, TSIM=0x2a))); print(t3)
    assert "AUTT0=1 AUTT1=0" in t3 and "AUTT0 SET" in t3 and "EN_TT0 CLEAR" in t3 and "this read is WRONG" not in t3
    assert "AUTT0 SET" not in "\n".join(decode(r))
    print("tsregs selftest OK")


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--selftest" in a: selftest(); sys.exit(0)
    if not a or "-h" in a or "--help" in a or not a[0].startswith("/dev/ptp"):
        print(__doc__); sys.exit(0)
    for line in decode(read_hw(a[0], "--show-target" in a), "--show-target" in a): print(line)
