#!/usr/bin/env python3
r"""Does the 7 dB comb pad still leave the weak channel its data-field recovery?

PRE-REGISTERED by Survey, 2026-09-18, BEFORE the measurement. Their metric, their
prediction, their decision rule; recorded here so it cannot be adjusted afterwards.

WHY IT MATTERS.  Bob moved the comb pad 13 dB -> 7 dB today, putting 6 dB more
comb into the chain.  7 dB was chosen on comb-quality grounds alone (2.8 dB more
comb at UHF, half the fit residual, 3.5x better clock scatter).  The constraint
that ruled out FULL drive was different: the comb's own broadband pedestal cost
the weaker of two channels its data-field recovery entirely.  That side has never
been measured at 7 dB.

WHAT WE HAVE

    comb pad   ch22            ch26
    30 dB      20.2 sigma      13.5 sigma, 78/82 blocks
    13 dB      18.3 sigma      14.4 sigma, 54/54
    7 dB       ?               ?
    0 dB       16.5 sigma      7.5 sigma, 0/36      <- the failure

THE TWO CHANNELS DO DIFFERENT JOBS.  **ch26 is the measurement** -- it is the one
that flipped between settings, so it is the only one carrying information about
where the boundary lies.  **ch22 is the control**: strong enough that it should
not flip, so if it does, something other than the pedestal has changed.

PREDICTION (Survey).  The pedestal sat ~9 dB above receiver noise at 0 dB pad and
was buried at 13 dB.  If it scales with comb drive, 7 dB leaves it ~2 dB above
noise, costing ~1 dB of sigma.  Expect **ch22 at 17-18 sigma, ch26 at 12-14
sigma, both detecting on essentially every block**.

DECISION RULE -- RESTATED BY SURVEY 2026-09-19 FOR SHORT BLOCKS, still before
any data.  The original rule said "above ~12 sigma with NO lost blocks", written
for 2 s blocks carrying ~37 field syncs.  At 109 ms there are 4-5 slots per block
and a block scoring 0/4 is a routine fluctuation, not a channel going away, so
"lost blocks" is not a meaningful event at this length.  Judge in AGGREGATE:

  * ch26 SAFE at 7 dB if the POOLED slot-detection fraction (total slots detected
    / total slots, over the whole run) stays above ~0.9 AND the median of the
    per-block best-sigma distribution sits above ~12.
  * ch26 TOO HOT if the pooled fraction falls below ~0.6 OR the median best-sigma
    drops under ~10.  Then 13 dB is the settled compromise and the extra 2.8 dB
    of UHF comb is not worth a channel.
  * ch22 unchanged as the control.  If it moves materially, suspect something
    other than the pedestal.

Two mechanical consequences of 4-5 slots, expected and not faults:
  * `jitter_ns` returns None on most blocks -- score() needs >=6 slots above
    threshold for its rejecting line fit.
  * `median` is computed over very few slots, so USE `best` as the per-block
    statistic and let the block count do the averaging.

COMB-OFF BRACKETING.  At 13 dB the pedestal was "buried at the noise statistic",
which is a bound and not a value.  Comb-off blocks turn it into a measured level
and let us test the linear-scaling assumption the prediction rests on.  They are
taken at the START ONLY, with the comb's return verified immediately -- an
unattended comb restart at dawn risks losing the morning if it fails, and the
value of an end bracket does not justify that.
"""
import argparse, json, os, subprocess, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import combcompress as cc
from radiolock import radio
from rtldirect import Rtl, serial_of

# MEASURED 2026-09-18: rtldirect's async capture RUNS AWAY above 2^19 samples.
# The ring is 16 x 262144 bytes = 2.1 Msamples, and asking for a sizeable
# fraction of it means rtlsdr_cancel_async does not take effect -- a request for
# 2^20 delivered 118,226,944 samples and left the dongle wedged badly enough to
# need a USB re-enumeration.  2^19 (218 ms at 2.4 MS/s) is the largest size
# measured clean; 2^18 was the size the lossless-capture work characterised.
# Do not raise --nsamp past 2^19 without re-measuring this.
MAX_CLEAN_NSAMP = 1 << 19

PILOT_OFFSET = 309440.559          # above the channel's lower band edge
CHANNELS = {22: 518e6, 26: 542e6}  # lower edges


def comb(state, dev="/dev/ptp0", pin=1, chan=1, freq=32000):
    """Turn the injected comb off or back on.  Returns True on success."""
    here = os.path.dirname(os.path.abspath(__file__))
    cmd = (["sudo", "python3", os.path.join(here, "sdpout.py"), dev, "perout",
            "--pin", str(pin), "--chan", str(chan), "--freq", str(freq)]
           if state else
           ["sudo", "python3", os.path.join(here, "sdpout.py"), dev, "off",
            "--pin", str(pin), "--chan", str(chan)])
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        return r.returncode == 0
    except Exception:
        return False


def block(index, rate, fc, gain, nsamp, nfft, comb_hz, pn511):
    """One capture: PN511 score plus the comb pedestal.  Never raises."""
    out = {"fc_req": fc, "gain_req": gain}
    try:
        r = Rtl(index, rate=rate, freq=fc, direct=0, gain=gain)
    except Exception as e:
        out["why"] = f"open failed: {e}"
        return out
    try:
        x, rep = r.capture(nsamp)
        out["fc"] = float(r.freq); out["rate"] = float(r.rate)
        out["gain"] = r.gain; out["clean"] = bool(rep.get("clean"))
        if x is None:
            out["why"] = "capture failed"
            return out
        pilot = fc + PILOT_OFFSET
        if pn511:
            try:
                s = pn511(x, r.rate, r.freq, pilot)
                out["pn511"] = s
            except Exception as e:
                out["pn511"] = None
                out["pn511_why"] = str(e)
        # the pedestal: mid-grid level is the control that is empty for ANY duty
        try:
            w = np.asarray(x[:nfft], dtype=np.complex128) * np.hanning(nfft)
            P = 20 * np.log10(np.abs(np.fft.fftshift(np.fft.fft(w))) + 1e-20)
            out["floor_db"] = float(np.median(P))
            g = cc.fit_grid(P, r.freq, r.rate, nfft, comb=comb_hz)
            if g:
                S, b0, nl, rms = g
                on, mid, non, nmid, _ = cc.on_and_mid(P, nfft, S, b0)
                out["on_db"] = on; out["mid_db"] = mid
                out["discriminant_db"] = (on - mid) if (on is not None and mid is not None) else None
                out["n_lines"] = int(nl); out["grid_resid_hz"] = rms * r.rate / nfft
            else:
                out["on_db"] = out["mid_db"] = None
        except Exception as e:
            out["pedestal_why"] = str(e)
        return out
    finally:
        try:
            r.close()
        except Exception:
            pass


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--index", type=int, default=0)
    ap.add_argument("--device", default="rtl-BBG0")
    ap.add_argument("--rate", type=float, default=2.4e6)
    ap.add_argument("--gain", type=float, default=40.2)
    ap.add_argument("--nsamp", type=int, default=1 << 19)
    ap.add_argument("--nfft", type=int, default=1 << 18)
    ap.add_argument("--comb", type=float, default=32000.0)
    ap.add_argument("--period-s", type=float, default=25.0)
    ap.add_argument("--hours", type=float, default=8.0)
    ap.add_argument("--comb-off-blocks", type=int, default=3)
    ap.add_argument("--config", default="pad7")
    ap.add_argument("--out", default="desense7.jsonl")
    ap.add_argument("--who", default="caleb")
    ap.add_argument("--what", default="pre-registered 7 dB desense check (Survey's design)")
    a = ap.parse_args()
    if a.nsamp > MAX_CLEAN_NSAMP:
        raise SystemExit(f"--nsamp {a.nsamp} exceeds the measured safe limit "
                         f"{MAX_CLEAN_NSAMP}; the capture runs away and wedges "
                         f"the dongle.  See the note at the top of this file.")

    try:
        from pn511_block import pn511_block as pn511
    except Exception as e:
        print(f"  PN511 unavailable ({e}) -- refusing, it is the measurement")
        return

    t_end = time.time() + a.hours * 3600
    print(f"  CONFIG {a.config!r} · dongle {serial_of(a.index)!r} · "
          f"{a.rate/1e6:.2f} MS/s gain {a.gain} dB · alternating every {a.period_s:.0f} s")
    print(f"  ch26 is the MEASUREMENT, ch22 the CONTROL.  Decision rule: ch26 above")
    print(f"  ~12 sigma with no lost blocks -> 7 dB safe; below ~10 or dropping -> too hot.\n")

    with radio(a.who, a.what, device=a.device), open(a.out, "a") as fh:
        # ---- comb-off bracket, start only, restart verified before the night run
        if a.comb_off_blocks:
            print("  comb OFF for the pedestal bracket...")
            if not comb(False):
                print("  *** could not turn the comb off -- skipping the bracket, "
                      "leaving the comb as it is")
            else:
                for i in range(a.comb_off_blocks):
                    for ch, edge in sorted(CHANNELS.items()):
                        rec = block(a.index, a.rate, edge, a.gain, a.nsamp,
                                    a.nfft, a.comb, pn511)
                        rec.update({"t": time.time(), "ch": ch, "comb_on": False,
                                    "config": a.config})
                        fh.write(json.dumps(rec) + "\n"); fh.flush()
                        p = rec.get("pn511") or {}
                        print(f"    comb-off ch{ch}: mid {rec.get('mid_db')}  "
                              f"floor {rec.get('floor_db')}  "
                              f"PN511 {p.get('best')}")
                ok = comb(True, freq=int(a.comb))
                print(f"  comb back ON: {'verified' if ok else '*** FAILED ***'}")
                if not ok:
                    print("  *** ABORTING -- the comb did not restart and the night "
                          "would be wasted.  Restore by hand:")
                    print("      sudo python3 ~/tools/sdpout.py /dev/ptp0 perout "
                          "--pin 1 --chan 1 --freq 32000")
                    return
                time.sleep(3)

        n = 0
        while time.time() < t_end:
            for ch, edge in ((26, CHANNELS[26]), (22, CHANNELS[22])):
                if time.time() >= t_end:
                    break
                t0 = time.time()
                rec = block(a.index, a.rate, edge, a.gain, a.nsamp, a.nfft,
                            a.comb, pn511)
                rec.update({"t": t0, "ch": ch, "comb_on": True, "config": a.config})
                fh.write(json.dumps(rec) + "\n"); fh.flush()
                n += 1
                p = rec.get("pn511") or {}
                best = p.get("best")
                def f2(v):
                    return "  none" if v is None else f"{v:6.2f}"
                print(f"   {time.strftime('%H:%M:%S')} ch{ch}  "
                      f"sigma {f2(best)}  "
                      f"n_over {p.get('n_over')}/{p.get('n_slots')}  "
                      f"mid {f2(rec.get('mid_db'))}  "
                      f"disc {f2(rec.get('discriminant_db'))}"
                      f"{'' if rec.get('clean') else '   [capture not clean]'}")
                dt = a.period_s - (time.time() - t0)
                if dt > 0:
                    time.sleep(dt)
        print(f"\n  {n} blocks written to {a.out}")


if __name__ == "__main__":
    main()
