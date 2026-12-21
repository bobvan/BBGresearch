#!/usr/bin/env python3
"""tsregs.py -- READ-ONLY dump of an i210/i226's PEROUT routing registers, to say which mode each SDP output is in.

  sudo python3 tsregs.py /dev/ptp0          # read and decode TSSDP, TSAUXC, FREQOUT0/1, TRGTTIM0/1
  python3 tsregs.py --selftest              # decode a constructed register set; touches no hardware

It maps the card's BAR0 READ-ONLY (O_RDONLY, PROT_READ) through sysfs resource0 and reads seven 32-bit registers,
each a plain RW register with no read side effect (i210 datasheet 333016 §8.15).  It never touches SYSTIML/H
(reading SYSTIML latches SYSTIMH and could race the driver), ICR/TSICR (read-to-clear) or AUXSTMP (reading clears
TSAUXC.AUTTx).  It writes nothing and arms nothing.  Hardy, 2026-12-21, for Caleb's half-period test (H-SW-12).
"""
import mmap, os, struct, sys

REGS = {"TSSDP": 0x003C, "TSAUXC": 0xB640, "TRGTTIML0": 0xB644, "TRGTTIMH0": 0xB648,
        "TRGTTIML1": 0xB64C, "TRGTTIMH1": 0xB650, "FREQOUT0": 0xB654, "FREQOUT1": 0xB658}
SEL = {0: "TargetTime0", 1: "TargetTime1", 2: "FreqClock0", 3: "FreqClock1"}
OK_IDS = {0x1533: "i210", 0x1536: "i210", 0x1537: "i210", 0x1538: "i210", 0x157b: "i210 (flashless)",
          0x157c: "i210 (flashless)", 0x15f2: "i225", 0x15f3: "i225", 0x125b: "i226", 0x125c: "i226", 0x125d: "i226"}


def decode(r):
    out = []
    tssdp, aux = r["TSSDP"], r["TSAUXC"]
    out.append(f"TSAUXC 0x{aux:08x}: EN_TT0={aux & 1} EN_TT1={aux >> 1 & 1} EN_CLK0={aux >> 2 & 1} EN_CLK1={aux >> 5 & 1} "
               f"EN_TS0={aux >> 8 & 1} EN_TS1={aux >> 10 & 1} PLSG={aux >> 17 & 1}")
    out.append(f"TSSDP  0x{tssdp:08x}")
    for sdp, (lo, en) in enumerate(((6, 8), (9, 11), (12, 14), (15, 17))):
        e = tssdp >> en & 1; s = tssdp >> lo & 3
        if not e:
            out.append(f"  SDP{sdp}: not a Tsync OUTPUT (TS_SDP{sdp}_EN 0)"); continue
        src = SEL[s]; live = {"TargetTime0": aux & 1, "TargetTime1": aux >> 1 & 1,
                              "FreqClock0": aux >> 2 & 1, "FreqClock1": aux >> 5 & 1}[src]
        extra = ""
        if src.startswith("Freq"):
            hc = r["FREQOUT" + src[-1]] & 0x3FFFFFFF
            extra = f", half cycle {hc} ns = {hc / 1e6:g} ms -> {1e9 / (2 * hc):g} Hz" if hc else ", FREQOUT 0"
        else:
            k = src[-1]; extra = f", target {r['TRGTTIMH' + k]}.{r['TRGTTIML' + k] & 0x3FFFFFFF:09d} (interrupt-driven: one per edge)"
        mode = "CLOCK OUTPUT (hardware, no interrupt)" if src.startswith("Freq") else "TARGET TIME (needs the time-sync interrupt)"
        out.append(f"  SDP{sdp}: {src} -> {mode}; source enabled in TSAUXC: {'yes' if live else 'NO'}{extra}")
    return out


def read_hw(ptp):
    dev = os.path.realpath(f"/sys/class/ptp/{os.path.basename(ptp)}/device")
    ven = int(open(os.path.join(dev, "vendor")).read(), 16); did = int(open(os.path.join(dev, "device")).read(), 16)
    if ven != 0x8086 or did not in OK_IDS:
        sys.exit(f"refusing: {dev} is {ven:04x}:{did:04x}, not a known i210/i225/i226")
    print(f"{ptp} -> {dev} ({OK_IDS[did]}, 8086:{did:04x})")
    fd = os.open(os.path.join(dev, "resource0"), os.O_RDONLY | os.O_SYNC)
    try:
        m = mmap.mmap(fd, 0x10000, mmap.MAP_SHARED, mmap.PROT_READ)
        r = {k: struct.unpack_from("<I", m, off)[0] for k, off in REGS.items()}
        if all(v == 0xFFFFFFFF for v in r.values()):
            sys.exit("every register reads 0xFFFFFFFF: the card is OFF THE BUS (PCIe link lost?), not a measurement")
        m.close()
    finally:
        os.close(fd)
    return r


def selftest():
    # SDP0 = FreqClock0 at 500 ms (stock 1 Hz), SDP1 = FreqClock1 at 15.625 us (32 kHz comb), SDP2 an input
    tssdp = (1 << 8) | (2 << 6) | (1 << 11) | (3 << 9)
    r = dict(TSSDP=tssdp, TSAUXC=(1 << 2) | (1 << 5) | (1 << 8), TRGTTIML0=0, TRGTTIMH0=0, TRGTTIML1=0, TRGTTIMH1=0,
             FREQOUT0=500_000_000, FREQOUT1=15_625)
    d = decode(r); txt = "\n".join(d); print(txt)
    assert "SDP0: FreqClock0 -> CLOCK OUTPUT" in txt and "500 ms -> 1 Hz" in txt and "32000 Hz" in txt and "SDP2: not" in txt
    # the patched-driver case: SDP0 on TargetTime0, EN_TT0 set
    r2 = dict(r, TSSDP=(1 << 8) | (0 << 6), TSAUXC=1, TRGTTIMH0=1766, TRGTTIML0=500_000_000)
    t2 = "\n".join(decode(r2)); print(t2)
    assert "SDP0: TargetTime0 -> TARGET TIME" in t2 and "1766.500000000" in t2
    # a disabled source is flagged
    t3 = "\n".join(decode(dict(r, TSAUXC=0))); assert "source enabled in TSAUXC: NO" in t3
    print("tsregs selftest OK")


if __name__ == "__main__":
    if "--selftest" in sys.argv or "-h" in sys.argv or "--help" in sys.argv or len(sys.argv) < 2:
        if "--selftest" not in sys.argv: print(__doc__); sys.exit(0)
        selftest(); sys.exit(0)
    for line in decode(read_hw(sys.argv[1])): print(line)
