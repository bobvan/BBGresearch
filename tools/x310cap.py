#!/usr/bin/env python3
r"""USRP X310 capture, with the same surface as rspcap.Rsp so the comb analysis is shared.

THE REFERENCE IS ASSERTED, NEVER ASSUMED
----------------------------------------
This X310 was found on its INTERNAL TCXO on 2026-09-15 and again on 2026-09-18:
`clock_source` and `time_source` both read `internal`, putting +1.3539 ppm on
every absolute frequency, and **`ref_locked` read `true` the whole time**.  The
sensor reports the internal PLL locked to whatever source is selected, so it is
green in both states and cannot catch this.  Nothing on the host sets the source
by default.

So: set it, then ASSERT what the hardware says it is, because the request can
fail silently.  `conditions()` records `clock_source`, `time_source` and
`ref_locked` in every artefact, so a stored row can be re-judged later.

THE X310 HAS THE BEST LOSS CHECK ON THIS BENCH
----------------------------------------------
Every received packet carries a hardware timestamp from the receiver's own clock.
Consecutive packets must advance by exactly (samples / rate).  A gap is loss, and
the gap NAMES the number of lost samples exactly -- no statistics, no wall-clock
arithmetic, and no dependence on host scheduling.

That matters because the two other receivers cannot do it.  The RTL-SDR has no
timestamps at all and must infer loss from elapsed time
(`rtlsdr-lossless-capture`).  The RSPduo has none through SoapySDR either, and
its wall-clock check carries a fixed ~10 ms offset that leaves it powerless on
short blocks (`docs/measurements/2026-09-18-rspduo-capture-path.md`).  Here the
check is exact, so it is the primary verdict and `error_code` is the backstop.

GAIN IS EXPRESSED AS A REDUCTION
--------------------------------
The WBX-120's gain is a real gain, 0-31.5 dB in 0.5 dB steps.  `set_ifgr` takes a
REDUCTION from maximum so the sense matches the RSPduo (larger = less signal) and
the shared linearity arithmetic in rspbands.probe() needs no special case.  It
returns the reduction actually applied after snapping to the hardware's step, so
the recorded condition is what the hardware did, not what we asked for.
"""
import time
import sys
import types
import numpy as np
try:
    import uhd
except ImportError:            # only --selftest may run without UHD; X310() needs the real one
    uhd = None

# A referenced device clock reads a real epoch (~1.8e9 s); an unreferenced one reads
# seconds since device creation (~1 s). Five orders apart, so no value can straddle.
TIME_REFERENCED_MIN_SECS = 1e8

WBX_FLOOR_HZ = 25e6     # MEASURED from the device: WBX-120 RX is 25-2200 MHz.
                        # An older note here said 50 MHz; the hardware disagrees.


class X310:
    def __init__(self, addr="addr=192.168.10.2", rate=12.5e6, freq=521e6,
                 gain_reduction=0.0, subdev_match="WBX", antenna="RX2",
                 clock_source="external", time_source="external"):
        self.addr = addr
        self.u = uhd.usrp.MultiUSRP(addr)
        self.u.set_clock_source(clock_source)
        self.u.set_time_source(time_source)
        # SETTLE BEFORE READING ref_locked.  Read immediately after a source
        # change it returns `false` because the PLL has not relocked yet -- which
        # on 2026-09-18 looked exactly like "the external reference is missing"
        # and cost a false alarm.  After ~1 s it reads true.  (It then reads true
        # on the INTERNAL source too, which is the whole point of the
        # pre-registered test: the sensor is not evidence either way.)
        time.sleep(1.5)
        cs, ts = self.u.get_clock_source(0), self.u.get_time_source(0)
        if cs != clock_source or ts != time_source:
            raise SystemExit(
                f"  *** refusing: clock_source={cs} time_source={ts}, wanted "
                f"{clock_source}/{time_source}.\n"
                f"      The request failed silently and ref_locked would still "
                f"read true.  Every absolute frequency would carry the error.")
        self.clock_source, self.time_source = cs, ts
        self.ref_locked = str(self.u.get_mboard_sensor("ref_locked", 0).value)
        # Recorded, never trusted: MEASURED true on internal AND on external.

        chans = [c for c in range(self.u.get_rx_num_channels())
                 if subdev_match in self.u.get_rx_subdev_name(c)]
        if not chans:
            raise SystemExit(f"no RX channel matching {subdev_match!r}")
        self.ch = chans[0]
        self.subdev = self.u.get_rx_subdev_name(self.ch)
        if antenna:
            self.u.set_rx_antenna(antenna, self.ch)
        self.antenna = self.u.get_rx_antenna(self.ch)
        # REFUSE A PORT WE DID NOT ASK FOR (2026-11-14, the lead + Survey): on UHD 4 a BasicRX is ONE subdev, "BasicRX (0)",
        # and the ANTENNA picks the mode -- "A" or "B" real, "AB"/"BA" complex. Survey's tracks opened it with no antenna
        # and got "AB", so a second input on port B rides in as Q. A request the hardware did not take must stop the run.
        if antenna and self.antenna != antenna:
            raise SystemExit(f"  *** refusing: asked antenna {antenna!r} on {self.subdev!r}, hardware reports "
                             f"{self.antenna!r}; the capture would come from a port nobody chose")

        gr = self.u.get_rx_gain_range(self.ch)
        self.gain_max = gr.stop()
        self.gain_step = gr.step() or 0.5
        self.set_ifgr(gain_reduction)

        self.u.set_rx_rate(float(rate), self.ch)
        self.rate = float(self.u.get_rx_rate(self.ch))
        self.rate_req = float(rate)
        self.set_freq(freq)

        sa = uhd.usrp.StreamArgs("fc32", "sc16")
        sa.channels = [self.ch]
        self.rx = self.u.get_rx_stream(sa)
        self.mtu = int(self.rx.get_max_num_samps())
        self._buf = np.zeros(self.mtu, np.complex64)
        self._md = uhd.types.RXMetadata()

    # ---- tuning and gain -----------------------------------------------------
    def set_freq(self, hz):
        tr = self.u.set_rx_freq(uhd.types.TuneRequest(float(hz)), self.ch)
        # KEEP THE SPLIT (2026-11-14, the lead's review): get_rx_freq returns the COMBINED frequency (RF LO + DSP), which
        # hides where the LO actually sits. A tune below a daughterboard's LO range parks the LO and makes up the rest in
        # the DDC, putting the signal off-centre in the analog baseband filter -- whose group-delay slope then enters any
        # dispersion measured there. The tune result names both parts.
        try:
            self.tune = {"target_rf_hz": float(tr.target_rf_freq), "actual_rf_hz": float(tr.actual_rf_freq),
                         "target_dsp_hz": float(tr.target_dsp_freq), "actual_dsp_hz": float(tr.actual_dsp_freq)}
        except Exception:
            self.tune = None
        time.sleep(0.05)
        self.freq = float(self.u.get_rx_freq(self.ch))
        self.freq_req = float(hz)
        return self.freq

    def set_freq_checked(self, hz, tol_hz=2e3):
        """Retune and refuse to continue if the hardware did not go there.

        The X310's readback is the ACTUAL combined tune (RF LO + DSP), not an echo
        of the request, so unlike the RSPduo and the dongle this genuinely reports
        where the radio is -- which is why the tolerance can be tight. It does NOT
        show the LO/DSP split; self.tune does (2026-11-14).
        """
        got = self.set_freq(hz)
        if abs(got - float(hz)) > tol_hz:
            raise RuntimeError(f"retune refused: asked {hz/1e6:.6f} MHz, "
                               f"radio reports {got/1e6:.6f} MHz")
        return got

    def set_ifgr(self, reduction):
        want = self.gain_max - float(reduction)
        want = max(0.0, min(self.gain_max, want))
        self.u.set_rx_gain(want, self.ch)
        self.gain = float(self.u.get_rx_gain(self.ch))
        self.ifgr = self.gain_max - self.gain      # the reduction ACTUALLY applied
        return self.ifgr

    def set_rfgr(self, v):
        return 0.0

    def set_reference(self, clock_source, time_source=None, settle_s=1.5):
        """Switch reference mid-session, for the interleaved known-bad test.

        Returns the asserted state.  Settles before reading, for the reason in
        __init__.  Interleaving the two states rather than running them in
        sequence is this project's standing rule: a sequential split leaves a
        drift and the treatment confounded, with no way to separate them.
        """
        time_source = time_source or clock_source
        self.u.set_clock_source(clock_source)
        self.u.set_time_source(time_source)
        time.sleep(settle_s)
        self.clock_source = self.u.get_clock_source(0)
        self.time_source = self.u.get_time_source(0)
        self.ref_locked = str(self.u.get_mboard_sensor("ref_locked", 0).value)
        if self.clock_source != clock_source:
            raise RuntimeError(f"reference switch failed: asked {clock_source}, "
                               f"hardware reports {self.clock_source}")
        return self.clock_source, self.time_source, self.ref_locked

    def conditions(self):
        return {"radio": "x310", "addr": self.addr, "subdev": self.subdev,
                "antenna": self.antenna, "rate_hz": self.rate,
                "rate_requested_hz": self.rate_req, "freq_hz": self.freq,
                "freq_requested_hz": self.freq_req,
                "gain_db": self.gain, "gain_max_db": self.gain_max,
                "ifgr_equivalent_db": self.ifgr,
                "clock_source": self.clock_source, "time_source": self.time_source,
                "ref_locked": self.ref_locked, "hw_timestamps": True,
                "mtu_samples": self.mtu}

    def close(self):
        self.rx = None
        self.u = None

    # ---- capture -------------------------------------------------------------
    def capture(self, nsamp, timeout_s=3.0, bulk=None):
        """Return (iq complex64, report).  report['clean'] is the verdict.

        bulk (2026-11-14, opt-in): receive STRAIGHT INTO the output array in calls of up to `bulk` samples instead of one
        packet-sized read at a time.  The lead measured the per-packet loop at 12.5 MS/s on MadHat losing 28,273 samples by
        timestamp with 0 overflows (68,682 reads in Python); Survey's recv-into-one-view path ran clean.  The same checks
        apply per call: error_code, and the receiver's timestamp of each call against the expected one.  Default None keeps
        the old per-packet path for every existing caller.

        Loss is judged on the RECEIVER's own timestamps, not on host wall clock.
        """
        nsamp = int(nsamp)
        out = np.empty(nsamp, np.complex64)
        rep = {"requested": nsamp, "received": 0, "reads": 0, "errors": [],
               "overflows": 0, "timestamp_gaps": [], "lost_samples_ts": 0,
               "t0_secs": None, "t0_full_secs": None, "t0_frac_secs": None,
               "t0_at_sample": None}

        cmd = uhd.types.StreamCMD(uhd.types.StreamMode.num_done)
        cmd.num_samps = nsamp
        cmd.stream_now = True
        self.rx.issue_stream_cmd(cmd)

        got = 0
        t_expect = None
        t_start = time.time()
        while got < nsamp and (time.time() - t_start) < (nsamp / self.rate + 20):
            if bulk:
                view = out[got:got + min(int(bulk), nsamp - got)].reshape(1, -1)   # a contiguous view: UHD writes in place
                n = self.rx.recv(view, self._md, timeout_s)
            else:
                n = self.rx.recv(self._buf, self._md, timeout_s)
            rep["reads"] += 1
            ec = str(self._md.error_code).split(".")[-1].upper()
            if ec != "NONE":
                if "OVERFLOW" in ec:
                    rep["overflows"] += 1
                else:
                    rep["errors"].append(ec)
                    break
            if n <= 0:
                continue
            if self._md.has_time_spec:
                # FULL AND FRAC SECONDS ARE KEPT APART (Survey, 2026-12-16). get_real_secs()
                # returns one float64, and at a referenced epoch (~1.8e9 s) a float64 resolves
                # only 238 ns: 2.4 samples at 10 MS/s. That faked "gaps" of 2.38 samples here
                # and rounded t0. So loss detection runs on time RELATIVE to the first packet,
                # built from the integer and fractional parts separately, and t0 is also
                # reported as the pair t0_full_secs + t0_frac_secs. t0_secs stays for old
                # callers and carries the 238 ns rounding: never use it for sub-microsecond
                # timing; use t0_full_secs + t0_frac_secs. `--selftest` keeps this trap shut.
                ts = self._md.time_spec
                full, frac = int(ts.get_full_secs()), float(ts.get_frac_secs())
                if rep["t0_secs"] is None:
                    # THE EPOCH OF SAMPLE 0, in the receiver's own disciplined time.
                    # Loss detection only ever used timestamp DIFFERENCES, so this value
                    # was computed and thrown away.  It is the one thing that makes a
                    # delay comparable BETWEEN captures: without it an unknown start time
                    # adds to every delay in the capture, and a band-to-band comparison
                    # is unobservable rather than merely noisy -- which is the state the
                    # untimestamped receivers are permanently in.
                    full0, frac0 = full, frac
                    rep["t0_full_secs"], rep["t0_frac_secs"] = full0, frac0
                    rep["t0_secs"] = float(full0) + frac0
                    # The epoch belongs to the first TIME-STAMPED packet, which is sample 0
                    # only if nothing came before it (Caleb, 2026-12-16): record which sample.
                    rep["t0_at_sample"] = got
                    # ...BUT ONLY IF IT IS REFERENCED TO ANYTHING. Caleb, 2026-09-24:
                    # this class sets time_source=external and verifies the readback, and
                    # NEVER CALLS set_time_next_pps -- so the device clock starts at zero
                    # on creation and t0_secs is TIME SINCE DEVICE CREATION. It came back
                    # ~1.624 s on every run regardless of when the run happened, and was
                    # used to gate PPS-containing versus PPS-free windows that were
                    # therefore neither. A TIMESTAMP THAT EXISTS IS NOT A TIMESTAMP THAT
                    # IS REFERENCED, and `has_time_spec: True` is true and useless for
                    # absolute work. Referenced device time is a real epoch (~1.8e9 s);
                    # unreferenced is seconds-since-boot. The separation is ~5 orders, so
                    # the test is blunt on purpose and cannot straddle.
                    # Test full0, the ABSOLUTE epoch, never t below: t is relative and is
                    # ~0 on the first packet, so "t > TIME_REFERENCED_MIN_SECS" would read
                    # False on every capture.
                    rep["time_referenced"] = bool(full0 > TIME_REFERENCED_MIN_SECS)
                t = float(full - full0) + (frac - frac0)     # seconds since the first stamped packet, exact
                if t_expect is not None:
                    # a gap here is loss, and its size names the lost samples
                    gap = (t - t_expect) * self.rate
                    if abs(gap) > 1.0:
                        rep["timestamp_gaps"].append(
                            {"at_sample": got, "lost_samples": float(gap)})
                        rep["lost_samples_ts"] += float(gap)
                t_expect = t + n / self.rate
            k = min(n, nsamp - got)
            if not bulk:
                out[got:got + k] = self._buf[:k]
            got += k

        rep["received"] = got
        rep["clean"] = (got >= nsamp and not rep["errors"]
                        and rep["overflows"] == 0
                        and abs(rep["lost_samples_ts"]) < 1.0)
        rep["checks_with_power"] = ["hardware timestamps", "driver error_code"]
        rep["recv_mode"] = f"bulk {int(bulk)}" if bulk else "per-packet"
        if got < nsamp:
            return None, rep
        return out, rep


# ---- selftest: a simulated receiver, no hardware, no UHD needed ---------------
def _selftest():
    """The 238 ns trap (Survey, 2026-12-16), kept shut. A simulated receiver hands out packets
    whose time_spec is exact (integer + fraction, as UHD does). Asserts: a referenced capture
    with no loss reads clean with 0 gaps; a 7-sample drop reads exactly 7; a capture across a
    whole second reads clean; an unreferenced one is clean and time_referenced is False; and the
    OLD single-float comparison, run on the same packets, DOES fake gaps (so the test can fire)."""
    global uhd
    if uhd is None:
        uhd = types.SimpleNamespace(types=types.SimpleNamespace(
            StreamCMD=lambda mode: types.SimpleNamespace(num_samps=0, stream_now=False),
            StreamMode=types.SimpleNamespace(num_done=0)))

    class TS:
        def __init__(s, full, frac): s.full, s.frac = full, frac
        def get_full_secs(s): return s.full
        def get_frac_secs(s): return s.frac
        def get_real_secs(s): return s.full + s.frac

    class MD:
        error_code, has_time_spec, time_spec = "ErrorCode.NONE", True, None

    class RX:
        def __init__(s, rate, pkt, full0, frac0, drop_at, drop):
            s.rate, s.pkt, s.i, s.full0, s.frac0, s.drop_at, s.drop = rate, pkt, 0, full0, frac0, drop_at, drop
        def issue_stream_cmd(s, c): pass
        def recv(s, buf, md, to):
            k = s.i * s.pkt + (s.drop if s.drop_at is not None and s.i >= s.drop_at else 0)
            tf = s.frac0 + k / s.rate
            md.time_spec = TS(s.full0 + int(tf // 1), tf % 1)
            s.i += 1
            return s.pkt

    def run(full0, frac0, drop_at=None, drop=0):
        o = object.__new__(X310)
        o.rate, o._md = 10e6, MD()
        o.rx = RX(o.rate, 1000, full0, frac0, drop_at, drop)
        o._buf = np.zeros((1, 1000), np.complex64)
        return o.capture(200_000)[1]

    epoch = 1_797_465_600
    r = run(epoch, 0.3333333)
    assert r["clean"] and not r["timestamp_gaps"] and r["time_referenced"], r
    assert r["t0_full_secs"] == epoch and abs(r["t0_frac_secs"] - 0.3333333) < 1e-12 and r["t0_at_sample"] == 0, r
    r = run(epoch, 0.3333333, 50, 7)
    assert not r["clean"] and len(r["timestamp_gaps"]) == 1 and abs(r["lost_samples_ts"] - 7) < 1e-6, r
    r = run(epoch, 0.9999)
    assert r["clean"] and not r["timestamp_gaps"], r
    r = run(1, 0.624)
    assert r["clean"] and r["time_referenced"] is False, r
    # the old comparison on the same packets: single floats at a 1.8e9 s epoch
    rx, md, fake, t_exp = RX(10e6, 1000, epoch, 0.3333333, None, 0), MD(), 0, None
    for _ in range(200):
        rx.recv(None, md, 0)
        t = md.time_spec.get_real_secs()
        if t_exp is not None and abs((t - t_exp) * 10e6) > 1.0:
            fake += 1
        t_exp = t + 1000 / 10e6
    assert fake > 10, f"the old single-float path should fake gaps here, got {fake}"
    print(f"x310cap selftest OK: referenced clean, 7-sample drop = 7.000, second crossing clean, "
          f"unreferenced flagged; the old single-float path faked {fake} gaps on the same packets")


if __name__ == "__main__":
    if "--selftest" in sys.argv[1:]:
        _selftest()
    else:
        print(__doc__.strip().splitlines()[0])
        print("usage: import x310cap (no command-line capture); python3 x310cap.py --selftest")
