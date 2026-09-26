#!/usr/bin/env python3
"""RFSPACE Cloud-IQ capture: a 0-56 MHz direct-sampling HF receiver on the NETWORK.

WHY THIS IS A SUBCLASS AND NOT A NEW FILE.  Everything that makes `rspcap.Rsp.capture`
worth having is receiver-independent -- the settle window that discards the stale-buffer
overflow, the wall-clock check that only votes on long blocks, the over-read-and-trim that
stopped the rate check reading -23%.  Forking it would leave the next fix to the loss
discipline in one file and not the other, which is this project's most reliable way to
lose a night.  So ONLY the two things that genuinely differ are overridden: the wire
format and the gain model.

THREE WAYS THIS RECEIVER IS NOT LIKE THE OTHERS
-----------------------------------------------
1. **It is on the network, so opening it proves NOTHING about what it is connected to.**
   A USB receiver is at least in the room.  This one answers on TCP 50000 from any host
   that can route to it, and it will hand you a beautiful clean capture of an antenna
   port with nothing on it.  RULE 1 is therefore not a formality here -- it is the only
   thing standing between a successful open and a night of fitting noise.

2. **Gain is an ATTENUATOR ONLY: -30..0 dB in 10 dB steps, four settings.**  There is no
   LNA and `Supports AGC: NO`.  So there is no IFGR/RFGR to bisect and the "linear
   envelope" is a four-point axis, which is a mercy.  `set_ifgr`/`set_rfgr` are overridden
   to RAISE rather than inherit: `Device.setGain(..., "IFGR", x)` on a device with no such
   element does not error, so a bisection loop aimed at this receiver would converge on a
   gain that never moved and report a perfectly linear front end.  Same family as the
   `getBandwidth(0, 0)` trap -- a call that silently addresses nothing.

3. **Native format is CF32, and CF32 ONLY** (`full-scale=1`).  CS16 is not offered.  The
   scale factor is therefore 1, not 1/32768; applying the RSPduo's scaling here would put
   every ADC-headroom number off by 90 dB and make a clipping receiver look ice cold.

WHAT IT DOES NOT HAVE, measured from the probe and the SDR-IP control protocol:
  * no hardware timestamps (`Timestamps: NO`) -- comb+PPS is the only time axis, so an
    absolute delay is only comparable WITHIN one capture (the nuisance offset spreads over
    a whole comb period).  Same limitation as the dongles and the RSPduo.
  * no external reference input -- it cannot take the lab's 10 MHz.  Its clock error is
    whatever the comb slope says it is, and that is the only way to know it.
  * max 1.80706 MS/s, from a discrete list.  1.024 MS/s is the rate to prefer: at a
    32 kHz PEROUT (64 kHz line spacing) 1024000/32000 = 32 and 1024000/64000 = 16, both
    EXACT and both EVEN, so the fold preserves harmonic parity and cannot wash an
    even/odd ratio toward equality.  0.512 MS/s is the other clean choice.  Avoid
    0.096 MS/s (ratio 3 -- ODD, flips parity) and the non-integer ratios.

ADDRESSING.  The SoapySDR devargs key is `cloudiq=<host>:<port>`, NOT `addr=` or
`address=` -- read off the module's own strings after both of those silently found
nothing.  UDP discovery on 48321 does not answer on this network either, so bare
`SoapySDRUtil --find` reports no devices and that is not evidence of absence.
"""
import argparse, contextlib, json, os, re, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import SoapySDR
from SoapySDR import SOAPY_SDR_RX, SOAPY_SDR_CF32

from rspcap import Rsp

DEFAULT_DEVARGS = "driver=rfspace,cloudiq=10.168.60.137:50000"

# The four settings the hardware actually has.  Written out rather than derived from
# the range triple so a driver that reports a different step cannot silently change
# what "the envelope" means between runs -- the readback below is what is recorded.
ATT_STEPS_DB = (-30.0, -20.0, -10.0, 0.0)

# Rates whose ratio to BOTH the 32 kHz PEROUT and the 64 kHz line spacing is an exact
# EVEN integer.  See the module docstring; `comb_grid_db` refuses a non-integer ratio
# outright, and an ODD ratio silently destroys the parity discriminant instead.
PARITY_SAFE_RATES = (512000.0, 1024000.0)



# ---------------------------------------------------------------------------
# THE MODULE SHOUTS ON STDERR AND readStream NEVER HEARS IT
# ---------------------------------------------------------------------------
# MEASURED 2026-09-24, and it is the single most important thing learned bringing this
# receiver up.  The Cloud-IQ's IQ path is UDP (TCP 50000 is CONTROL only), and when
# packets go missing the rfspace module prints
#
#     Lost 20004 packets from <host>:50000
#
# to STDERR.  SoapySDR's readStream return code says nothing, so all three of our loss
# checks -- driver flags, wall clock, half-continuity -- passed a capture the module was
# actively complaining about, and the verdict came back `clean=True`.  A pipe then threw
# the message away.
#
# This is the `defects-that-cancel-in-the-checker` shape: the evidence existed, was
# printed, and did not reach the gate.  So stderr is CAPTURED AT THE FILE-DESCRIPTOR
# LEVEL (not by reassigning sys.stderr -- the writer is C++ and never looks at Python's
# object) and any reported loss makes the block DIRTY.  A lost packet corrupts the time
# axis, and every frequency derived from it is wrong but plausible.
_LOST_RE = re.compile(r"Lost\s+(\d+)\s+packets", re.I)


@contextlib.contextmanager
def _capture_fd2():
    """Capture what the C++ module writes to fd 2.  Yields a callable returning the text."""
    with tempfile.TemporaryFile(mode="w+b") as tmp:
        sys.stderr.flush()
        saved = os.dup(2)
        try:
            os.dup2(tmp.fileno(), 2)
            yield lambda: (tmp.flush(), tmp.seek(0), tmp.read().decode("utf-8", "replace"))[2]
        finally:
            sys.stderr.flush()
            os.dup2(saved, 2)
            os.close(saved)


class CloudIQ(Rsp):
    """One opened Cloud-IQ.  Conditions are read back from the hardware, never assumed."""

    def __init__(self, devargs=DEFAULT_DEVARGS, rate=1024000.0, freq=10e6,
                 att=0.0, bandwidth=None):
        self.devargs = devargs
        self.dev = SoapySDR.Device(devargs)
        self.dev.setSampleRate(SOAPY_SDR_RX, 0, float(rate))

        # This part reports ONE filter bandwidth (34 MHz, the front-end LPF) and it is
        # not ours to choose.  Set it only if asked, and record what came back either
        # way: an unrecorded anti-alias filter is an unrecorded condition.
        if bandwidth is not None:
            self.dev.setBandwidth(SOAPY_SDR_RX, 0, float(bandwidth))

        self.dev.setFrequency(SOAPY_SDR_RX, 0, float(freq))
        if self.dev.hasGainMode(SOAPY_SDR_RX, 0):
            self.dev.setGainMode(SOAPY_SDR_RX, 0, False)   # probe says NO; assert it anyway
        self.set_att(att)

        # SOAPY_SDR_RX is 1.  Passing 0 positionally reads the TX direction, which on a
        # receive-only device returns 0.0 and reports it as authoritatively as a real
        # number -- that is how a bandwidth of 0.0 Hz got into a results file.
        self.rate      = self.dev.getSampleRate(SOAPY_SDR_RX, 0)
        self.freq      = self.dev.getFrequency(SOAPY_SDR_RX, 0)
        self.bandwidth = self.dev.getBandwidth(SOAPY_SDR_RX, 0)
        self.antenna   = self.dev.getAntenna(SOAPY_SDR_RX, 0)
        self.rate_req, self.freq_req = float(rate), float(freq)

        self.fmt = SOAPY_SDR_CF32          # CF32 is the ONLY format this device offers
        self.stream = self.dev.setupStream(SOAPY_SDR_RX, self.fmt)
        self.mtu = int(self.dev.getStreamMTU(self.stream))

        # The rate list is discrete, so a request between entries is snapped.  Say so
        # loudly rather than letting a 1.2288 MS/s request become 1.024 in silence --
        # `rate/comb` integrality, and therefore the whole fold, depends on this number.
        if abs(self.rate - self.rate_req) > 1.0:
            print(f"  NOTE: rate request {self.rate_req:.0f} was snapped to "
                  f"{self.rate:.0f} S/s by the driver", file=sys.stderr, flush=True)


    # ---- stream lifecycle, owned here because the TRANSITION is what loses data ----
    def activate(self):
        """Activate, WITH fd 2 captured -- the transition itself loses packets.

        MEASURED 2026-09-24: an attenuator sweep printed "Lost 4126 / 3984 / 3679 packets"
        BEFORE its first row, while every row reported lost=0.  The loss was real and
        happened outside any wrapped window -- activate() and set_att() were not covered,
        so 11,789 lost packets reached a stderr nobody was reading and no report recorded
        them.  Wrapping the read loop alone is not enough: ANY path that talks to this
        device can emit a loss line, and an unwrapped one is a silent hole in the check.
        The samples immediately after an activate are therefore suspect; discard a block.
        """
        with _capture_fd2() as read_err:
            self.dev.activateStream(self.stream)
            err = read_err()
        self._active = True
        self.startup_lost = sum(int(m.group(1)) for m in _LOST_RE.finditer(err))
        if err.strip():
            print(err.rstrip(), file=sys.stderr, flush=True)
        if self.startup_lost:
            print(f"  NOTE: {self.startup_lost} packets lost at stream activation -- "
                  f"expected on this part; discard the first block rather than trusting it.",
                  flush=True)
        return self.startup_lost

    def deactivate(self):
        if getattr(self, "_active", False):
            self.dev.deactivateStream(self.stream)
            self._active = False

    def capture(self, nsamp, **kw):
        """Capture, and let the module's own stderr VOTE on the verdict.

        Holds the stream across calls once `activate()` has been used, because cycling it
        per capture is what produced the 20,004-packet loss -- see `_capture_fd2` above.
        """
        kw.setdefault("manage_stream", not getattr(self, "_active", False))
        with _capture_fd2() as read_err:
            x, rep = Rsp.capture(self, nsamp, **kw)
            err = read_err()
        # Pass the module's words through to our own stderr so nothing is swallowed, but
        # keep them in the report too -- a message only a human might notice is not a check.
        if err.strip():
            print(err.rstrip(), file=sys.stderr, flush=True)
        lost = sum(int(m.group(1)) for m in _LOST_RE.finditer(err))
        rep["module_stderr"] = err.strip() or None
        rep["packets_lost"] = lost
        rep["checks_with_power"] = list(rep.get("checks_with_power", [])) + ["module stderr"]
        if lost:
            rep["clean"] = False
            rep["why_dirty"] = (f"the rfspace module reported {lost} lost UDP packets; "
                               f"readStream returned no error, so this is the ONLY check "
                               f"that can see it")
        return x, rep

    def close(self):
        self.deactivate()
        Rsp.close(self)

    # ---- gain: an attenuator, and ONLY an attenuator ------------------------
    def set_att(self, db):
        """Set the ATT element.  Returns the readback, which is the recorded value.

        fd 2 is captured here too: a gain change on a live UDP stream can drop packets,
        and an unwrapped path is a hole in the loss check (see activate()).
        """
        with _capture_fd2() as read_err:
            self.dev.setGain(SOAPY_SDR_RX, 0, "ATT", float(db))
            err = read_err()
        lost = sum(int(m.group(1)) for m in _LOST_RE.finditer(err))
        self.att_change_lost = getattr(self, "att_change_lost", 0) + lost
        if err.strip():
            print(err.rstrip(), file=sys.stderr, flush=True)
        self.att = self.dev.getGain(SOAPY_SDR_RX, 0, "ATT")
        self.gain_overall = self.dev.getGain(SOAPY_SDR_RX, 0)
        self.att_req = float(db)
        return self.att

    def set_freq(self, hz, tries=8, tol_hz=2e3):
        """Retune and CONFIRM it, or raise.  Never cache an unconfirmed frequency.

        *** getFrequency() ON THIS MODULE IS NOT TRUSTWORTHY, AND THAT INVERTS THE HOUSE
        RULE. *** Everywhere else here the discipline is "read back what the hardware took,
        never what you asked for" -- correct for the RSPduo, whose rate request is silently
        promoted.  On the Cloud-IQ the REQUEST is the reliable half and the READBACK is the
        broken one.

        MEASURED 2026-09-24, retuning on a live stream with captures between:

            asked   5.000 -> agreed after 3 reads:  0.335877, 0.335877, 5.0
            asked   7.000 -> agreed after 6 reads:  5.0 x3, 0.335877 x2, 7.0
            asked  10.000 -> agreed after 8 reads:  7.0 x5, 0.335877 x2, 10.0
            asked  20.000 -> NEVER agreed in 8:     20.0 asked, 10.0 returned 8 times
            asked  50.000 -> NEVER agreed in 8:     50.0 asked, 20.0 returned 8 times

        The replies are the values we asked for, IN ORDER, arriving LATE -- so setFrequency
        is honoured and the control channel's reply pipeline runs behind, with the lag
        GROWING per retune (and 0.335877 MHz appearing as a mis-parsed reply).  Because the
        lag grows without bound, a flush loop is not a fix, which is why this raises instead
        of retrying forever.

        THE WORKING PATTERN IS A FRESH DEVICE PER TUNE.  A new connection has no accumulated
        queue: the constructor's read is the first control read and is correct, and 8/8
        tunes read correctly when nothing had retuned before them.  See cloudiqsweep.py.

        This also invalidated a whole sweep before it was caught: every row after the first
        reported 0.336 MHz, and the derived numbers (e from 20 to 2873 ppm, a "clock error"
        of -5921 ppm) were computed against a tune that was never where the readback said.
        `Rsp.set_freq_checked` existed for exactly this and was not used.
        """
        self.dev.setFrequency(SOAPY_SDR_RX, 0, float(hz))
        seen = []
        for _ in range(int(tries)):
            got = float(self.dev.getFrequency(SOAPY_SDR_RX, 0))
            seen.append(got)
            if abs(got - float(hz)) <= tol_hz:
                self.freq = float(hz)          # the REQUEST, now corroborated
                self.freq_req = float(hz)
                return self.freq
        raise RuntimeError(
            f"Cloud-IQ retune to {hz/1e6:.6f} MHz could not be CONFIRMED in {tries} reads; "
            f"getFrequency returned {[round(v/1e6, 6) for v in seen]}. The reply pipeline "
            f"on this module runs behind and the lag GROWS per retune, so this is expected "
            f"after a few retunes on one connection. Open a FRESH device per tune instead "
            f"of retuning -- a new connection reads correctly.")

    def _no_such_gain(self, which):
        raise NotImplementedError(
            f"the Cloud-IQ has no {which} -- gain is an ATTENUATOR only, "
            f"{ATT_STEPS_DB} dB.  Use set_att().  This raises instead of inheriting "
            f"because setGain() with an unknown element name does NOT error, so a "
            f"bisection loop would converge on a gain it never changed and report a "
            f"perfectly linear receiver.")

    def set_ifgr(self, ifgr):  self._no_such_gain("IFGR")
    def set_rfgr(self, rfgr):  self._no_such_gain("RFGR")

    def conditions(self):
        return {"devargs": self.devargs, "receiver": "rfspace-cloudiq",
                "rate_hz": self.rate, "freq_hz": self.freq,
                "bandwidth_hz": self.bandwidth, "antenna": self.antenna,
                "att_db": self.att, "gain_overall_db": self.gain_overall,
                "rate_requested_hz": self.rate_req, "freq_requested_hz": self.freq_req,
                "att_requested_db": self.att_req,
                "stream_format": "CF32", "full_scale": 1.0,
                "mtu_samples": self.mtu,
                # Recorded so a later reader does not have to rediscover either.
                "hw_timestamps": False, "external_ref": False,
                "startup_packets_lost": getattr(self, "startup_lost", None),
                "att_change_packets_lost": getattr(self, "att_change_lost", 0)}


def adc_peak(x):
    """Peak |sample| on a full-scale-1 stream, plus the fraction above 0.4.

    0.4 is the RSPduo's MEASURED compression guidance used here as a CONSERVATIVE
    DEFAULT, not a Cloud-IQ number -- the failure mode is generic, the threshold is not.
    Recorded so the operating point sits beside the result; a headroom figure computed
    and then dropped is worse than one never taken, because the code looks like it
    checked."""
    a = np.abs(x)
    return float(a.max()), float(np.mean(a > 0.4))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--devargs", default=DEFAULT_DEVARGS)
    ap.add_argument("--freq", type=float, default=10e6, help="Hz")
    ap.add_argument("--rate", type=float, default=1024000.0, help="S/s")
    ap.add_argument("--att", type=float, default=0.0, help="dB, one of -30/-20/-10/0")
    ap.add_argument("--secs", type=float, default=5.0,
                    help="PPS_SPLIT_MIN_SECS is 5.0 and longer is NOT better")
    ap.add_argument("--comb", type=float, default=32000.0, help="PEROUT Hz, for the grid score")
    ap.add_argument("--who", default="caleb")
    ap.add_argument("--what", default="Cloud-IQ bring-up capture")
    ap.add_argument("--json", default=None, help="append conditions+result as one JSON line")
    ap.add_argument("--prove", action="store_true",
                    help="RULE 1: prove comb AND PPS are OURS by toggling each generator. "
                         "A presence score cannot do this -- anything periodic in the band "
                         "scores on a grid; only going away when we switch it off ties the "
                         "signal to our generator. Re-arms both even if it fails.")
    ap.add_argument("--ptp", default="/dev/ptp0", help="PHC device to toggle the SDPs on")
    ap.add_argument("--sdpout", default=None, help="default: sdpout.py beside this file")
    a = ap.parse_args()          # -h returns here, before ANY hardware is touched

    from radiolock import radio
    import require_signals as RS

    found = SoapySDR.Device.enumerate(a.devargs)
    print(f"  enumerate({a.devargs!r}) -> {len(found)} device(s)")

    # Lock what this DEPENDS ON, not only what it touches.  The comb is bench-wide --
    # one generator feeds every receiver -- so a capture whose verdict is a comb score
    # depends on the comb for its whole length whether or not it armed it.  A neighbour
    # disarming SDP1 for their own comb-free control would otherwise turn this run's
    # "no comb" into a hardware conclusion.
    with radio(a.who, a.what, resource=a.devargs), \
         radio(a.who, f"comb for: {a.what}", device="comb"):
        r = CloudIQ(a.devargs, rate=a.rate, freq=a.freq, att=a.att)
        try:
            # ONE activate for the whole run.  18 activate/deactivate cycles is exactly
            # what lost 20,004 packets on 2026-09-24.
            r.activate()
            cond = r.conditions()
            print("  conditions: " + json.dumps(cond, sort_keys=True))
            if r.rate not in PARITY_SAFE_RATES:
                print(f"  WARNING: {r.rate:.0f} S/s is not in {PARITY_SAFE_RATES} -- "
                      f"check rate/comb integrality before trusting any parity result")

            n = int(round(a.secs * r.rate))
            x, rep = r.capture(n)
            print(f"  capture {a.secs:.3f} s, {n} samples, clean={rep['clean']}"
                  f"  (checks with power: {', '.join(rep['checks_with_power'])})")
            if rep.get("packets_lost"):
                print(f"  UDP LOSS: {rep['packets_lost']} packets -- {rep['why_dirty']}")
            if x is None:
                print(f"  CAPTURE FAILED: {json.dumps(rep)}")
                return 1

            pk, over = adc_peak(x)
            print(f"  ADC peak {pk:.4f}   fraction over 0.4: {over*100:.3f}%   "
                  f"at ATT {r.att:+.0f} dB")

            # Rival-grid score, NOT a single declared spacing.  A lone carrier scores
            # every rival alike, so a FLAT spread is the tell for contamination and a
            # structured one is the tell for a real comb.  This is a presence LOOK, not
            # RULE 1 -- only prove_by_toggle settles whether the comb is OURS.
            rivals = sorted({12800, 16000, 25000, 32000, 50000, 64000, 80000,
                             int(a.comb), int(2 * a.comb)})
            scores = {}
            for g in rivals:
                if abs(r.rate / g - round(r.rate / g)) > 1e-9:
                    scores[g] = None          # non-integer fold: refuse, do not fudge
                    continue
                scores[g] = RS.comb_grid_db(x, r.rate, float(g))
            shown = "  ".join(f"{g/1000:g}k:{'  n/a' if v is None else f'{v:+.1f}'}"
                              for g, v in scores.items())
            vals = [v for v in scores.values() if v is not None]
            print(f"  grid score (on vs mid, carriers notched): {shown}")
            print(f"  spread {max(vals) - min(vals):.1f} dB over {len(vals)} rival grids"
                  f"   -- FLAT means a carrier is faking it, STRUCTURED means a comb")
            best = max((g for g in scores if scores[g] is not None), key=lambda g: scores[g])
            print(f"  strongest grid: {best/1000:g} kHz at {scores[best]:+.2f} dB")

            split = RS.pps_parity_db(x, r.rate)
            print(f"  PPS odd/even harmonic split: {split:+.2f} dB "
                  f"(gate {RS.PPS_MIN_SPLIT_DB:.0f} dB, needs >= "
                  f"{RS.PPS_SPLIT_MIN_SECS:.0f} s and this capture is {a.secs:.1f} s)")

            proof = None
            if a.prove:
                if a.secs < RS.PPS_SPLIT_MIN_SECS:
                    print(f"  REFUSING to prove the PPS on {a.secs:.1f} s blocks: below "
                          f"{RS.PPS_SPLIT_MIN_SECS:.0f} s the 1 Hz harmonics OVERLAP and "
                          f"armed vs disarmed differ by 0.3 dB -- no discrimination at all.")
                    return 1
                sdpout = a.sdpout or os.path.join(
                    os.path.dirname(os.path.abspath(__file__)), "sdpout.py")
                ncap = int(round(a.secs * r.rate))

                def cap():
                    y, rp = r.capture(ncap)
                    if y is None:
                        raise RS.SignalAbsent(f"capture failed during the proof: {rp}")
                    return y

                print(f"  RULE 1 proof: toggling each generator, {RS.PPS_SPLIT_MIN_SECS:.0f}+ s "
                      f"blocks, 3 reps per arm, OFF -> ON -> OFF")
                proof = RS.require_comb_pps(cap, r.rate, dev=a.ptp, comb_hz=a.comb,
                                            sdpout=sdpout)

            if a.json:
                row = dict(cond)
                row.update({"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                            "secs": a.secs, "clean": rep["clean"],
                            "adc_peak": pk, "clip_frac": over,
                            "grid_scores_db": {str(k): v for k, v in scores.items()},
                            "grid_best_hz": best, "pps_split_db": split,
                            "capture_report": {k: v for k, v in rep.items()
                                               if k != "errors"},
                            "rule1_proof": proof})
                with open(a.json, "a") as fh:
                    fh.write(json.dumps(row, sort_keys=True) + "\n")
                print(f"  appended to {a.json}")
        finally:
            r.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
