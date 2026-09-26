#!/usr/bin/env python3
"""Is the ledger's rank-3 VOR row our own comb? One toggle settles it.

THE SUSPICION. `opportunistic-bands-survey` (2026-09-01) reports 112.0001 MHz at 41.4 dB as
"the most promising non-broadcast candidate", and the ledger ranks VOR third on it. But:

  * there is NO VOR on 112.0 MHz in this region -- nearest are Pullman 112.10 and Joliet 112.30;
  * 112.000 MHz is EXACTLY harmonic 3500 of the 32 kHz comb;
  * the detection sat 100 Hz off a round MHz, read through an X310 then running on its internal
    TCXO at +1.35 ppm (= +-151 Hz at 112 MHz), so the offset is what an exactly-on-frequency
    INTERNAL source looks like;
  * every other line that survey reported in 108-137 MHz sits exactly on a 100 kHz grid;
  * and the same document already calls 120.0000 and 125.0000 "almost certainly internal".

SDP pin state was not logged before 2026-09-20, so the comb state that day is unrecoverable
from the record. It has to be measured now.

⚠ THE BAND PLAN SUPPLIES ITS OWN CONTROL, WHICH IS WHY THIS TEST IS CHEAP AND STRONG.
Against the 32 kHz comb:

    112.00  h=3500.0000  ON GRID   <- the suspect; a comb line lands exactly here
    108.40  h=3387.5000  MID-GRID  <- DPA Du Page, a REAL off-air VOR, not our injector
    110.00  h=3437.5000  MID-GRID  <- the survey's other "VOR" line
    111.60  h=3487.5000  MID-GRID  <- IKK Kankakee, real

Mid-grid points are empty BY CONSTRUCTION whatever the comb's duty cycle, so DPA is both a real
signal and a control position in the same capture. The verdict is a 2x2: the suspect tracks the
comb and DPA does not -> 112.0 is ours and the ledger row falls; neither tracks -> 112.0 is real
and something else explains it; both track -> the toggle is moving something other than the comb
and nothing may be concluded.

⚠ 110.00 IS MID-GRID FOR A 32 kHz COMB but ON GRID for a 100 kHz one. If the 2026-09-01 comb was
50 kHz PEROUT (100 kHz usable spacing, per `i226-phc-injector`), BOTH survey lines were on grid
then while only one is now. So a null at 110.0 today does not clear it for that day.

TWO TRAPS ALREADY PAID FOR, both from 2026-09-22:
  * TUNE +0.7 MHz, NEVER +0.3. This dongle has an internal spur at a fixed +300.664 kHz baseband
    offset; parking a target beside it manufactured a stable 30 dB "signal" that vanished with
    the comb and was neither.
  * VHF IS TUNER MODE (direct=0), not direct sampling -- 112 MHz is far above the 14.4 MHz
    Nyquist. So gain and ADC headroom matter; the peak is recorded with every row.
"""
import sys, os, glob, json, time, argparse
import numpy as np
sys.path.insert(0, "/home/bob")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

COMB = 32000.0
CHANNELS = [                       # id, name, MHz, is it a real navaid?
    ("DPA", "Du Page",        108.40, True),
    ("---", "survey line",    110.00, False),
    ("IKK", "Kankakee",       111.60, True),
    ("***", "SUSPECT",        112.00, False),
    ("PMM", "Pullman",        112.10, True),
    ("JOT", "Joliet",         112.30, True),
    ("OBK", "Northbrook",     113.00, True),
    ("CGT", "Chicago Hts",    114.20, True),
]


def grid_position(f_hz, comb=COMB):
    q = f_hz / comb
    r = abs(q - round(q))
    if r < 1e-6:
        return "ON-GRID"
    if abs(r - 0.5) < 1e-6:
        return "MID-GRID"
    return "off-grid"


def line_level(x, rate, f_bb, halfwidth=5000.0, guard=(8e3, 25e3)):
    """Level at f_bb over the local median floor, in dB, plus the offset and an edge flag.

    ⚠ THE WINDOW IS +-5 kHz BECAUSE THE RECEIVER'S OWN CLOCK MOVES THE LINE, and the first
    version of this file used +-300 Hz, which covers only +-2.7 ppm at 112 MHz. An RTL TCXO
    runs 1-50 ppm, so a 10 ppm dongle puts a line 1120 Hz out and the tool would have reported
    NOTHING HERE on a signal 40 dB over the floor. Caught before the run, not after.

    +-5 kHz is still safe on both sides: VOR channels are 50 kHz apart and comb lines 32 kHz
    apart, so the window cannot reach a neighbour of either kind. The guard annulus starts
    beyond the search window and stops short of the nearest comb line."""
    n = 1 << int(np.floor(np.log2(x.size)))
    X = np.fft.fft(np.asarray(x[:n], dtype=np.complex128) * np.hanning(n))
    P = X.real**2 + X.imag**2
    binhz = rate / n
    k0 = int(round(f_bb / binhz))
    hw = max(int(halfwidth / binhz), 3)
    g0, g1 = max(int(guard[0] / binhz), hw + 20), int(guard[1] / binhz)
    sig = P[(np.arange(k0 - hw, k0 + hw + 1)) % n]
    ann = np.concatenate([P[(np.arange(k0 - g1, k0 - g0)) % n],
                          P[(np.arange(k0 + g0, k0 + g1)) % n]])
    fl = float(np.median(ann))
    m = int(np.argmax(sig))
    return (10 * np.log10(float(sig.max()) / max(fl, 1e-30)),
            (m - hw) * binhz, bool(m <= 1 or m >= sig.size - 2))


def pins():
    out = {}
    for p in sorted(glob.glob("/sys/class/ptp/ptp0/pins/SDP*")):
        out[os.path.basename(p)] = open(p).read().strip()
    return out


def sweep(idx, rate, gain, nblk, secs, phase):
    from rtldirect import Rtl
    rows = {}
    for cid, name, mhz, real in CHANNELS:
        f = mhz * 1e6
        lv, offs, pk, edge = [], [], [], 0
        for b in range(nblk):
            RX = Rtl(index=idx, rate=rate, freq=f + 700e3, direct=0, gain=gain)
            try:
                x, _ = RX.capture(int(rate * secs)); lo = float(RX.freq)
            finally:
                RX.close()
            pk.append(float(np.abs(x).max()))
            d, o, e = line_level(x, rate, f - lo)
            lv.append(d); offs.append(o); edge += int(e)
        rows[f"{mhz:.2f}"] = dict(
            cid=cid, name=name, mhz=mhz, real=real, grid=grid_position(f),
            db=float(np.median(lv)), sd=float(np.std(lv)),
            off=float(np.median(offs)), off_spread=float(max(offs) - min(offs)),
            adc_peak=float(np.median(pk)), n=nblk, n_edge=edge, phase=phase,
            ppm=float(np.median(offs)) / (mhz * 1e6) * 1e6)
        r = rows[f"{mhz:.2f}"]
        print(f"  {phase:8s} {cid:4s} {mhz:7.2f} {r['grid']:9s} {r['db']:7.2f} dB "
              f"(sd {r['sd']:.2f})  off {r['off']:+8.1f} Hz ({r['ppm']:+6.2f} ppm)  "
              f"ADC {r['adc_peak']:.2f}"
              f"{'  SPUR? offset spread %.2f Hz' % r['off_spread'] if nblk > 2 and r['off_spread'] < 0.05 else ''}",
              flush=True)
    return rows


def find_dongle(serial):
    """Index of the dongle with this serial, or a clear failure naming what IS present.

    The bare `next(...)` this replaces raised StopIteration with no message when the named
    receiver was absent -- and receivers have been swapped four times in two days, so absent
    is the normal case rather than the exceptional one. A factory-default serial of
    `00000001` means either an unwritten dongle or one that has not been physically replugged
    since its EEPROM was written (see `rtlsdr-two-receiver-traps`); both are ambiguous and
    neither can be locked until it has a registry entry."""
    from rtldirect import serial_of, _lib
    present = {}
    for i in range(_lib.rtlsdr_get_device_count()):
        present[serial_of(i)] = i
    if serial in present:
        return present[serial]
    raise SystemExit(
        f"receiver {serial!r} is not on this host.\n"
        f"  present: {sorted(present) or '(none)'}\n"
        f"  Pass --serial with one of those, and check it has a radios.json entry -- an\n"
        f"  unregistered receiver cannot be locked, and an unlocked capture is how a\n"
        f"  neighbour's campaign gets corrupted silently.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--serial", default="BBG0")
    ap.add_argument("--gain", type=float, default=30.0)
    ap.add_argument("--rate", type=float, default=2.4e6)
    ap.add_argument("--blocks", type=int, default=5)
    ap.add_argument("--secs", type=float, default=1.0)
    ap.add_argument("--ptp-dev", dest="dev", default="/dev/ptp0")
    ap.add_argument("--out", default="/home/bob/vor_comb_check.json")
    A = ap.parse_args()
    import require_signals as RS
    # BEFORE ANYTHING TOUCHES A PIN. The restore at the bottom of this function is in a
    # `finally`, and a `finally` does not run on SIGTERM without this -- which is exactly how
    # the comb was left down across the shared bench on 2026-09-24. This guard was added to
    # the two HF tools that day and not propagated here; found 2026-09-24 when Caleb asked
    # whether our restore branches had ever actually executed.
    RS.install_unwind_handlers()
    from radiolock import radio as _radio
    from rtldirect import serial_of, _lib
    sd_ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sdpout.py")

    p0 = pins(); on0 = p0.get("SDP1", "0 0").split()[0] == "2"
    print(f"pins as found: {p0}   comb_on={on0}")
    idx = find_dongle(A.serial)
    out = {"_asfound": p0, "_meta": dict(gain=A.gain, rate=A.rate, blocks=A.blocks,
                                         secs=A.secs, comb=COMB, t=time.time())}
    with _radio("bbgresearch-survey-11", "VOR comb-coincidence: SDP1 toggled", device="comb"), \
         _radio("bbgresearch-survey-11", "VOR comb-coincidence", resource=f"rtl={A.serial}"):
        try:
            for tag, arm in (("OFF1", False), ("ON", True), ("OFF2", False)):
                RS.arm(A.dev, 1, 1, COMB, sdpout=sd_) if arm else RS.off(A.dev, 1, 1, sdpout=sd_)
                time.sleep(1.5)
                assert (pins().get("SDP1", "0 0").split()[0] == "2") == arm, \
                    f"SDP1 did not reach the {tag} state -- refusing"
                out[tag] = sweep(idx, A.rate, A.gain, A.blocks, A.secs, f"comb-{tag}")
        finally:
            RS.arm(A.dev, 1, 1, COMB, sdpout=sd_) if on0 else RS.off(A.dev, 1, 1, sdpout=sd_)
            p1 = pins(); out["_restored"] = p1
            print(f"\nRESTORED {p1}  ({'matches as-found' if p1 == p0 else '*** MISMATCH ***'})")
    json.dump(out, open(A.out, "w"), indent=1)

    print(f"\n{'chan':>7} {'grid':9} {'OFF1':>8} {'ON':>8} {'OFF2':>8} {'delta':>8}  verdict")
    for cid, name, mhz, real in CHANNELS:
        k = f"{mhz:.2f}"
        a, b, c = out["OFF1"][k], out["ON"][k], out["OFF2"][k]
        d = b["db"] - max(a["db"], c["db"])
        if abs(a["db"] - c["db"]) > 3.0:
            v = "BRACKET FAILED -- something else moved"
        elif d > 6.0:
            v = "*** TRACKS THE COMB -- this line is OURS ***"
        elif b["db"] > 8.0:
            v = "present and comb-independent -- real signal"
        else:
            v = "nothing here"
        print(f"{mhz:7.2f} {a['grid']:9} {a['db']:8.2f} {b['db']:8.2f} {c['db']:8.2f} "
              f"{d:+8.2f}  {v}")
    print(f"\nwrote {A.out}")
