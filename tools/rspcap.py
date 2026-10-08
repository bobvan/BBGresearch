#!/usr/bin/env python3
"""SDRplay RSPduo capture, with the same loss discipline the RTL-SDR path earned.

WHY THIS FILE EXISTS, AND WHAT IS DIFFERENT FROM rtldirect.py
------------------------------------------------------------
For the RTL-SDR we abandoned SoapySDR because `readStream` copies out of its own
ring buffer AND converts uint8 -> complex float32 in the hot path (8 bytes out per
2 bytes in).  109 ms contiguous blocks failed *every* attempt through Soapy and
came back 5/5 clean through librtlsdr's async callback.

Two of those three problems are absent here, so Soapy is worth trying FIRST:

  * **No format conversion.**  We ask for the RSPduo's NATIVE CS16 and convert to
    complex64 once, after the capture is complete.  Nothing converts per-read.
  * **No USB bulk-transfer fragility of the RTL kind.**  The SDRplay API service
    owns the USB side in its own process.

What remains is the extra ring buffer, and that is exactly what the loss checks
below are for.  Do not assume this path is clean -- prove it per capture.

**IF SOAPY LOSES SAMPLES, THERE IS A DIRECT PATH, AND IT IS BETTER THAN OURS.**
`libsdrplay_api.so` is itself a callback API, the exact analogue of
`rtlsdr_read_async`: `sdrplay_api_Init()` takes a `StreamACbFn` that libusb's own
thread calls with `short *xi, short *xq`.  Better still, every callback carries
`sdrplay_api_StreamCbParamsT`:

    unsigned int firstSampleNum;   <-- MONOTONIC SAMPLE COUNTER
    int grChanged, rfChanged, fsChanged;
    unsigned int numSamples;

`firstSampleNum` is a *driver-supplied* sample index.  A gap in it names the exact
number of dropped samples -- a loss check strictly stronger than anything the
RTL-SDR path can do, where we must infer loss from wall-clock arithmetic.
SoapySDRPlay3 consumes this field internally and does not expose it.  So the
escape hatch is: ctypes onto libsdrplay_api.so, mirroring rtldirect.py.  The one
hazard is that `sdrplay_api_GetDeviceParams` returns a large nested struct whose
layout we would have to reproduce -- generate the offsets with a throwaway C
program using `offsetof` against the installed headers, never by hand.

THE GAIN IS INVERTED -- THIS IS NOT A DETAIL
--------------------------------------------
The SDRplay API works in **gain reduction**, and Soapy exposes both conventions
on the same device:

    listGains()  -> ('IFGR', 'RFGR')     IFGR 20..59 dB, RFGR 0..9 (LNA state)
    getGainRange() -> 0..48              an aggregate "gain", higher = MORE gain
    ⚠ MEASURED 2026-10-07 (Caleb, SoapySDRPlay3 on MadHat): getGain() READ BACK 0 at IFGR 20/RFGR 0 and 39 at
    IFGR 59, i.e. it behaves as a REDUCTION on this build -- the line above is wrong here. Trust IFGR/RFGR and the data.

So a larger IFGR is LESS signal and a larger overall gain is MORE signal.  A
compression sweep written against the wrong one runs backwards and produces a
clean, plausible, inverted answer -- this project's characteristic failure.
`gain_direction()` below MEASURES the sign rather than trusting this comment.

THERE ARE NO HARDWARE TIMESTAMPS
--------------------------------
`SoapySDRUtil --probe` reports `Timestamps: NO`.  Any `timeNs` coming back from
readStream is host clock, not receiver clock.  Do not build an epoch on it; the
comb+PPS is the only time reference this receiver has.

THREE LOSS CHECKS, ALWAYS ON (the standing requirement)
-------------------------------------------------------
  1. Driver-reported: negative return codes (OVERFLOW/TIMEOUT) and short reads.
     Only catches what the driver notices.
  2. Wall-clock vs sample count.  Needs no driver support: on a drop you still
     RECEIVE the count you asked for, spanning a LONGER interval.
  3. Signal continuity -- `half_continuity()` here, so check 3 is runnable and
     not merely "the caller's job".

  Trap in check 1: the first read after `activateStream` reports a stale-buffer
  overflow.  Rejecting any capture carrying it discards every capture, so a
  settle window is discarded before counting begins.
"""
import time
import numpy as np

import SoapySDR
from SoapySDR import (SOAPY_SDR_RX, SOAPY_SDR_CS16, SOAPY_SDR_CF32,
                      SOAPY_SDR_OVERFLOW, SOAPY_SDR_TIMEOUT)

# A number below which we would rather fail than report.  A real capture that
# genuinely ran 5000 ppm slow is a broken capture either way.
RATE_ERROR_PPM_MAX = 5000.0

# MEASURED on NewHat 2026-09-18: the wall-clock check carries a fixed startup
# bias of roughly 15 ms, about half a driver chunk, which no amount of excluding
# the first read removes.  Over 300 reads (9.8 s) it washes out to 1900 ppm; over
# 5 reads (131 ms) it is 14000 ppm and swamps any real loss.  So check 2 only has
# power on LONG blocks, and below this span it is reported but does not vote.
# This is the honest limit of wall-clock arithmetic on this driver, and the
# reason the direct-API firstSampleNum counter matters: it detects a single
# dropped chunk with no statistics at all.
RATE_CHECK_MIN_SPAN_S = 2.0


def find(devargs="driver=sdrplay"):
    """Enumerate matching devices.  Returns a list of dicts."""
    return [dict(r) for r in SoapySDR.Device.enumerate(devargs)]


class Rsp:
    """One opened RSPduo.  Every constructor argument is recorded as a CONDITION,
    read back from the hardware where the hardware will tell us, because a number
    without its conditions is not a result.

    mode is chosen at OPEN time and cannot be changed afterwards:
        ST  single tuner (1 Rx)      DT  dual tuner (2 Rx)
        MA  master                   SL  slave
    """

    def __init__(self, devargs="driver=sdrplay", rate=2e6, freq=10e6,
                 bandwidth=None, antenna=None, ifgr=None, rfgr=None, agc=False):
        self.devargs = devargs
        self.dev = SoapySDR.Device(devargs)
        self.dev.setSampleRate(SOAPY_SDR_RX, 0, float(rate))
        # Set bandwidth explicitly: left alone the driver picks one for us, and
        # an unrecorded anti-alias filter is an unrecorded condition.
        bws = sorted(float(b) for b in self.dev.listBandwidths(SOAPY_SDR_RX, 0))
        if bandwidth is None:
            usable = [b for b in bws if b <= float(rate)]
            bandwidth = usable[-1] if usable else bws[0]
        self.dev.setBandwidth(SOAPY_SDR_RX, 0, float(bandwidth))
        if antenna is not None:
            self.dev.setAntenna(SOAPY_SDR_RX, 0, antenna)
        self.dev.setFrequency(SOAPY_SDR_RX, 0, float(freq))

        # AGC off unless asked: an AGC that moves during a gain sweep destroys it.
        if self.dev.hasGainMode(SOAPY_SDR_RX, 0):
            self.dev.setGainMode(SOAPY_SDR_RX, 0, bool(agc))
        if ifgr is not None:
            self.dev.setGain(SOAPY_SDR_RX, 0, "IFGR", float(ifgr))
        if rfgr is not None:
            self.dev.setGain(SOAPY_SDR_RX, 0, "RFGR", float(rfgr))

        # Read back what the hardware actually took, never what we asked for.
        self.rate = self.dev.getSampleRate(SOAPY_SDR_RX, 0)
        self.freq = self.dev.getFrequency(SOAPY_SDR_RX, 0)
        self.bandwidth = self.dev.getBandwidth(SOAPY_SDR_RX, 0)
        self.antenna = self.dev.getAntenna(SOAPY_SDR_RX, 0)
        self.ifgr = self.dev.getGain(SOAPY_SDR_RX, 0, "IFGR")
        self.rfgr = self.dev.getGain(SOAPY_SDR_RX, 0, "RFGR")
        self.gain_overall = self.dev.getGain(SOAPY_SDR_RX, 0)
        self.agc = self.dev.getGainMode(SOAPY_SDR_RX, 0) if \
            self.dev.hasGainMode(SOAPY_SDR_RX, 0) else False
        self.rate_req, self.freq_req = float(rate), float(freq)
        self.ifgr_req, self.rfgr_req = ifgr, rfgr

        self.fmt = SOAPY_SDR_CS16
        self.stream = self.dev.setupStream(SOAPY_SDR_RX, self.fmt)
        self.mtu = int(self.dev.getStreamMTU(self.stream))

    # ---- conditions, for the record that goes with every number -------------
    def conditions(self):
        return {"devargs": self.devargs, "rate_hz": self.rate, "freq_hz": self.freq,
                "bandwidth_hz": self.bandwidth, "antenna": self.antenna,
                "ifgr_db": self.ifgr, "rfgr_state": self.rfgr,
                "gain_overall_db": self.gain_overall, "agc": self.agc,
                "rate_requested_hz": self.rate_req, "freq_requested_hz": self.freq_req,
                "mtu_samples": self.mtu, "hw_timestamps": False}

    def set_ifgr(self, ifgr):
        self.dev.setGain(SOAPY_SDR_RX, 0, "IFGR", float(ifgr))
        self.ifgr = self.dev.getGain(SOAPY_SDR_RX, 0, "IFGR")
        self.gain_overall = self.dev.getGain(SOAPY_SDR_RX, 0)
        return self.ifgr

    def set_freq(self, hz):
        """Retune, and return what the tuner reports.

        Exists so no caller has to type a Soapy direction constant.  Passing 0
        positionally means SOAPY_SDR_TX -- on a receive-only device that call
        silently does NOTHING, and a whole frequency scan then measures one
        frequency while printing the numbers it was asked for.  Verify the
        readback against the request; see `set_freq_checked`.
        """
        self.dev.setFrequency(SOAPY_SDR_RX, 0, float(hz))
        self.freq = self.dev.getFrequency(SOAPY_SDR_RX, 0)
        self.freq_req = float(hz)
        return self.freq

    def set_freq_checked(self, hz, tol_hz=2e3):
        """Retune and REFUSE to continue if the tuner did not go there.

        The readback is the tuner's idea of where it is, not the truth -- the comb
        measures a real LO offset of up to -14.4 kHz that this will never show.
        It does catch the failure that matters here: a retune that did not happen
        at all.
        """
        got = self.set_freq(hz)
        if abs(got - float(hz)) > tol_hz:
            raise RuntimeError(
                f"retune refused: asked {hz/1e6:.6f} MHz, tuner reports "
                f"{got/1e6:.6f} MHz (>{tol_hz:.0f} Hz away)")
        return got

    def set_rfgr(self, rfgr):
        self.dev.setGain(SOAPY_SDR_RX, 0, "RFGR", float(rfgr))
        self.rfgr = self.dev.getGain(SOAPY_SDR_RX, 0, "RFGR")
        self.gain_overall = self.dev.getGain(SOAPY_SDR_RX, 0)
        return self.rfgr

    def close(self):
        try:
            self.dev.deactivateStream(self.stream)
        except Exception:
            pass
        try:
            self.dev.closeStream(self.stream)
        except Exception:
            pass
        self.dev = None

    # ---- the capture --------------------------------------------------------
    def capture(self, nsamp, settle_reads=4, settle_max_s=1.0,
                timeout_us=1_000_000, manage_stream=True):
        """Return (iq complex64 of length nsamp, report dict).

        report['clean'] is the verdict; a False verdict means DISCARD, not
        "interpret carefully".  Loss corrupts the time axis, so every frequency
        derived from a lossy block is wrong but plausible.
        """
        nsamp = int(nsamp)
        out = np.empty(nsamp, dtype=np.complex64)
        # The wire format is a per-RECEIVER property, not a policy choice: the
        # RSPduo offers CS16 natively and the RFSPACE Cloud-IQ offers ONLY CF32
        # (`Stream formats: CF32`, native, full-scale 1).  Asking a device for a
        # format it does not list makes readStream fill the buffer through a
        # converter, or fail -- so the format is read off the subclass and the
        # de-interleave below follows it.  Everything else in this method is
        # format-independent and MUST NOT be duplicated per receiver: the loss
        # discipline is the whole value of this file.
        if self.fmt == SOAPY_SDR_CS16:
            buf = np.empty(2 * self.mtu, dtype=np.int16)
        elif self.fmt == SOAPY_SDR_CF32:
            buf = np.empty(self.mtu, dtype=np.complex64)
        else:
            raise ValueError(f"unsupported stream format {self.fmt!r}")

        rep = {"requested": nsamp, "received": 0, "reads": 0, "zero_reads": 0,
               "overflows": 0, "timeouts": 0, "errors": [], "settle_reads": 0,
               "settle_overflows": 0}

        # manage_stream=False leaves activate/deactivate to the CALLER, for receivers
        # where the transition itself loses data.  MEASURED on the RFSPACE Cloud-IQ
        # 2026-09-24: its IQ path is UDP, and cycling the stream per capture produced
        # "Lost 20004 packets" from the module plus 306,004 UDP datagrams to an unknown
        # port -- the device keeps sending after the stop and the socket is gone.  Kernel
        # counters showed 0 receive buffer errors, so this is NOT buffer pressure and
        # raising rmem would not have touched it.
        if manage_stream:
            self.dev.activateStream(self.stream)
        try:
            # --- settle: discard a COUNT of reads, not a duration, so the ring
            # buffer is in steady state before the clock starts.  A duration
            # drains a variable number of chunks and leaves the backlog in a
            # different state every time.  This also discards the stale-buffer
            # overflow on the first read, which would otherwise condemn every
            # capture.
            t_settle_end = time.time() + settle_max_s
            while rep["settle_reads"] < settle_reads and time.time() < t_settle_end:
                sr = self.dev.readStream(self.stream, [buf], self.mtu,
                                         timeoutUs=timeout_us)
                rep["settle_reads"] += 1
                if sr.ret < 0:
                    if sr.ret == SOAPY_SDR_OVERFLOW:
                        rep["settle_overflows"] += 1
                    elif sr.ret == SOAPY_SDR_TIMEOUT:
                        break

            # --- the block proper.
            # The clock starts when the FIRST read returns, not before it: the
            # first read may block waiting on the driver, and counting that wait
            # as capture time fakes a huge negative rate error.  Likewise the
            # first read's samples are excluded from the span, because they
            # arrived before the interval we are timing (same reasoning as
            # rtldirect.py excludes the final buffer).
            got = 0          # samples KEPT
            arrived = 0      # samples the driver handed us, kept or trimmed
            t0 = None
            n_first = 0
            t_last = None
            while got < nsamp:
                # ALWAYS ask for a whole chunk, never just the remainder.  The
                # driver hands over a fixed 65520 at a time; asking for the last
                # 64 samples still waits a full chunk period but consumes almost
                # none of it, which made the wall-clock check read -23%.  Over-
                # read and trim: then every read consumes exactly one chunk and
                # elapsed time and sample count describe the same thing.
                sr = self.dev.readStream(self.stream, [buf], self.mtu,
                                         timeoutUs=timeout_us)
                rep["reads"] += 1
                if sr.ret < 0:
                    if sr.ret == SOAPY_SDR_OVERFLOW:
                        rep["overflows"] += 1
                        continue            # counted, and the block is condemned below
                    if sr.ret == SOAPY_SDR_TIMEOUT:
                        rep["timeouts"] += 1
                        break
                    rep["errors"].append(int(sr.ret))
                    break
                n = int(sr.ret)
                if n <= 0:
                    # A zero-length read is not loss; it is the driver having
                    # nothing yet.  A read returning FEWER samples than asked is
                    # also not loss -- SoapySDR's contract is "up to numElems" --
                    # so neither is counted against the verdict.  Only a storm of
                    # empty reads is worth recording.
                    rep["zero_reads"] += 1
                    continue
                arrived += n
                keep = min(n, nsamp - got)
                if self.fmt == SOAPY_SDR_CS16:
                    # CS16 -> complex64 once, here, not per sample in a hot loop
                    pair = buf[:2 * keep].astype(np.float32) / 32768.0
                    out[got:got + keep] = pair[0::2] + 1j * pair[1::2]
                else:
                    # CF32 is already full-scale +-1; no scaling, and scaling it
                    # by 32768 would put every ADC-headroom check off by 90 dB.
                    out[got:got + keep] = buf[:keep]
                got += keep
                t_last = time.time()
                if t0 is None:
                    t0, n_first = t_last, n
        finally:
            if manage_stream:
                self.dev.deactivateStream(self.stream)

        rep["received"] = got

        # --- check 2: wall clock vs sample count.  Span runs from the end of
        # the first read to the end of the last, and counts only the samples that
        # arrived inside it -- everything the first read delivered is excluded.
        span = (t_last - t0) if (t0 is not None and t_last is not None) else 0.0
        rep["arrived"] = arrived
        rep["rate_check"] = "no data"
        if span > 0 and arrived > n_first:
            # count what ARRIVED in the span, not what we kept
            delivered = arrived - n_first
            rep["elapsed_s"] = span
            rep["implied_rate"] = delivered / span
            rep["rate_error_ppm"] = (rep["implied_rate"] / self.rate - 1.0) * 1e6
            rep["missing_estimate"] = span * self.rate - delivered
            rep["rate_check"] = ("applied" if span >= RATE_CHECK_MIN_SPAN_S
                                 else "no power (span < %.1f s)" % RATE_CHECK_MIN_SPAN_S)

        rate_ok = True
        if rep["rate_check"] == "applied":
            rate_ok = abs(rep["rate_error_ppm"]) < RATE_ERROR_PPM_MAX

        rep["clean"] = (got >= nsamp
                        and rep["overflows"] == 0
                        and rep["timeouts"] == 0
                        and not rep["errors"]
                        and rate_ok)
        # Say plainly which checks actually had power on this block, so a "clean"
        # verdict is never mistaken for more evidence than it is.
        rep["checks_with_power"] = (["driver flags"]
                                    + (["wall clock"] if rep["rate_check"] == "applied"
                                       else []))
        if got < nsamp:
            return None, rep
        return out, rep


# ---- check 3, made runnable ------------------------------------------------
def half_continuity(x, rate, f_offset):
    """Phase step, in radians, of a tone at f_offset between the two halves of x.

    A sample drop inside the block shows up as a phase discontinuity here even
    when the driver reported nothing and the wall-clock check passed.  Returns
    (step_rad, drop_estimate_samples): a drop of k samples at offset f puts the
    second half ahead by 2*pi*f*k/rate.
    """
    x = np.asarray(x)
    h = len(x) // 2
    n = np.arange(h)
    lo = np.exp(-2j * np.pi * f_offset * n / rate).astype(np.complex64)
    a = np.angle(np.sum(x[:h] * lo))
    b = np.angle(np.sum(x[h:2 * h] * lo))
    # expected advance of the second half under NO loss
    expect = 2 * np.pi * f_offset * h / rate
    step = np.angle(np.exp(1j * (b - a - expect)))
    drop = step * rate / (2 * np.pi * f_offset) if f_offset else float("nan")
    return float(step), float(drop)


# ---- prove the gain sign rather than trusting the docstring -----------------
def gain_direction(rsp, low=20.0, high=50.0, nsamp=1 << 17):
    """MEASURE whether a larger IFGR number means more or less signal.

    Returns a dict including 'ifgr_is_reduction' (True when the bigger number
    gave the smaller signal).  Run this before any compression or linearity
    sweep.  The project has already published one result from a control that
    never ran; an assumed sign is the same class of error.
    """
    out = {}
    for tag, v in (("low", low), ("high", high)):
        applied = rsp.set_ifgr(v)
        x, rep = rsp.capture(nsamp)
        if x is None:
            raise RuntimeError(f"gain_direction: capture failed at IFGR={v}: {rep}")
        out[tag] = {"ifgr_requested": v, "ifgr_applied": applied,
                    "rms": float(np.sqrt(np.mean(np.abs(x) ** 2))),
                    "peak": float(np.max(np.abs(x))), "clean": rep["clean"]}
    if out["low"]["ifgr_applied"] == out["high"]["ifgr_applied"]:
        raise RuntimeError("gain_direction: both settings landed on the SAME applied "
                           f"IFGR ({out['low']['ifgr_applied']}) -- the test proves "
                           "nothing.  Pick values the hardware can distinguish.")
    out["ifgr_is_reduction"] = out["high"]["rms"] < out["low"]["rms"]
    lo, hi = out["low"]["rms"], out["high"]["rms"]
    out["db_high_minus_low"] = 20 * np.log10(hi / lo) if lo > 0 else float("nan")
    return out


if __name__ == "__main__":
    import argparse, json
    ap = argparse.ArgumentParser(description="RSPduo capture self-test")
    ap.add_argument("--devargs", default="driver=sdrplay")
    ap.add_argument("--rate", type=float, default=2e6)
    ap.add_argument("--freq", type=float, default=10e6)
    ap.add_argument("--bandwidth", type=float, default=None)
    ap.add_argument("--antenna", default=None)
    ap.add_argument("--ifgr", type=float, default=40.0)
    ap.add_argument("--rfgr", type=float, default=0.0)
    ap.add_argument("--nsamp", type=int, default=1 << 20)
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--tone", type=float, default=None,
                    help="baseband offset (Hz) of a known tone, to enable the "
                         "signal-continuity check; meaningless without one")
    ap.add_argument("--gain-direction", action="store_true",
                    help="measure whether a larger IFGR is less signal")
    ap.add_argument("--who", default="caleb")
    ap.add_argument("--what", default="RSPduo capture self-test")
    a = ap.parse_args()

    import os, sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from radiolock import radio

    found = find(a.devargs)
    print(f"  found {len(found)} device(s) for {a.devargs!r}")
    for f in found:
        print("   ", {k: f[k] for k in ("label", "serial", "mode") if k in f})

    with radio(a.who, a.what, resource=a.devargs):
        r = Rsp(a.devargs, rate=a.rate, freq=a.freq, bandwidth=a.bandwidth,
                antenna=a.antenna, ifgr=a.ifgr, rfgr=a.rfgr)
        try:
            print("  conditions: " + json.dumps(r.conditions(), sort_keys=True))
            if a.gain_direction:
                gd = gain_direction(r)
                print("  gain direction: " + json.dumps(gd, sort_keys=True))
                print("  => larger IFGR is " +
                      ("LESS signal (a reduction, as documented)"
                       if gd["ifgr_is_reduction"] else
                       "MORE signal -- THE DOCSTRING IS WRONG, stop and re-read"))
                r.set_ifgr(a.ifgr)
            nclean = 0
            for i in range(a.reps):
                x, rep = r.capture(a.nsamp)
                ok = "CLEAN" if rep["clean"] else "SUSPECT"
                nclean += bool(rep["clean"])
                extra = ""
                if x is not None:
                    extra = f"  mean|x| {np.abs(x).mean():.5f}"
                    if a.tone:
                        # Check 3 is only a check against a KNOWN tone; run on
                        # noise it returns a uniformly random angle and would
                        # condemn every clean capture.
                        step, drop = half_continuity(x, r.rate, a.tone)
                        extra += (f"  half-phase step {step:+.4f} rad"
                                  f" ({drop:+.1f} samples)")
                print(f"   rep {i}: {ok}  got {rep['received']}/{rep['requested']}"
                      f"  reads {rep['reads']}  ovf {rep['overflows']}"
                      f"  zero {rep['zero_reads']}  to {rep['timeouts']}"
                      f"  rate err {rep.get('rate_error_ppm', float('nan')):+.1f} ppm"
                      f" [{rep['rate_check']}]" + extra)
            blk_ms = a.nsamp / r.rate * 1e3
            print(f"  {nclean}/{a.reps} clean at {a.nsamp} samples "
                  f"({blk_ms:.1f} ms per block)")
            if blk_ms < RATE_CHECK_MIN_SPAN_S * 1e3:
                print(f"  NOTE: at {blk_ms:.0f} ms the wall-clock check has no "
                      f"power (needs >= {RATE_CHECK_MIN_SPAN_S:.0f} s), so "
                      f"'clean' here rests on driver flags alone -- which is "
                      f"exactly the evidence that has been wrong before.")
            if nclean < a.reps:
                print("  SoapySDR is losing samples here.  The direct "
                      "libsdrplay_api path is described at the top of this file, "
                      "and its firstSampleNum counter names the exact loss.")
        finally:
            r.close()
