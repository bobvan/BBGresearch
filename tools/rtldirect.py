#!/usr/bin/env python3
"""Direct librtlsdr access via ctypes -- the same async path every long-running ham
application uses, with no SoapySDR ring buffer and no format conversion in between.

Why bother: SoapySDR's readStream copies out of its own ring buffer AND converts uint8 to
complex float32 on every read (4x the memory traffic). librtlsdr's rtlsdr_read_async hands
the raw USB buffer straight to a callback from libusb's own thread, which is what rtl_fm,
rtl_tcp and gqrx do to run for hours without loss.

LOSS DETECTION IS PERMANENT AND THREEFOLD, because no single check is sufficient:
  1. Short/irregular callback buffers -- librtlsdr normally delivers a constant length.
  2. Wall-clock vs sample count. If samples are dropped you still RECEIVE the number you
     asked for, but they span a longer real interval, so elapsed*rate > received. This one
     needs no driver support and catches losses the driver never reports.
  3. (caller's job) signal-level continuity -- e.g. comb phase agreeing between the halves
     of a block. A drop shows up as a phase step.
"""
import ctypes, time, numpy as np

# Debian ships soname .so.0 pointing at librtlsdr.so.2.0.1 -- try both
_lib = None
for _n in ("librtlsdr.so.0", "librtlsdr.so.2", "librtlsdr.so"):
    try: _lib = ctypes.CDLL(_n); break
    except OSError: pass
if _lib is None: raise OSError("librtlsdr not found")
_lib.rtlsdr_open.argtypes=[ctypes.POINTER(ctypes.c_void_p), ctypes.c_uint32]
_lib.rtlsdr_close.argtypes=[ctypes.c_void_p]
_lib.rtlsdr_set_sample_rate.argtypes=[ctypes.c_void_p, ctypes.c_uint32]
_lib.rtlsdr_get_sample_rate.argtypes=[ctypes.c_void_p]; _lib.rtlsdr_get_sample_rate.restype=ctypes.c_uint32
_lib.rtlsdr_set_center_freq.argtypes=[ctypes.c_void_p, ctypes.c_uint32]
_lib.rtlsdr_get_center_freq.argtypes=[ctypes.c_void_p]; _lib.rtlsdr_get_center_freq.restype=ctypes.c_uint32
_lib.rtlsdr_set_direct_sampling.argtypes=[ctypes.c_void_p, ctypes.c_int]
_lib.rtlsdr_get_direct_sampling.argtypes=[ctypes.c_void_p]
# THE CRYSTAL IS A CONDITION, NOT A CONSTANT.  librtlsdr programs the DDC NCO as
# if_freq = (f * 2**22) / xtal, so the frequency grid the tune truncates onto is set
# by THIS BOARD's crystal.  28.8 MHz is the RTL2832 reference design, not a guarantee:
# a board with a different reference has a different grid, and assuming 28.8 would
# compute the wrong truncation offset while looking exactly as authoritative.
_lib.rtlsdr_get_xtal_freq.argtypes=[ctypes.c_void_p,
                                    ctypes.POINTER(ctypes.c_uint32),
                                    ctypes.POINTER(ctypes.c_uint32)]
# THE RTL2832U's OWN DIGITAL AGC IS IN THE DIRECT-SAMPLING PATH, and librtlsdr gives you NO
# WAY TO READ IT BACK -- rtlsdr_set_agc_mode exists, rtlsdr_get_agc_mode does not.  So the only
# way to have a known state is to SET it every time and record what was set.  Until 2026-09-26
# this binding was absent entirely, so the AGC was in whatever state the device was last left
# in, on a bench where BBG0 has years of use and NESDR1 is new.  That made a 56.6 dB
# dongle-to-dongle difference in measured comb level uninterpretable: an active AGC drives peaks
# to the rail, and BBG0 read peak exactly 1.0000 while NESDR1 used 3% of full scale.  Caught by
# Bob asking whether one could simply be in AGC.
_lib.rtlsdr_set_agc_mode.argtypes=[ctypes.c_void_p, ctypes.c_int]
_lib.rtlsdr_set_tuner_gain_mode.argtypes=[ctypes.c_void_p, ctypes.c_int]
_lib.rtlsdr_set_tuner_gain.argtypes=[ctypes.c_void_p, ctypes.c_int]
_lib.rtlsdr_get_tuner_gain.argtypes=[ctypes.c_void_p]
_lib.rtlsdr_get_tuner_gain.restype=ctypes.c_int
_lib.rtlsdr_get_tuner_gains.argtypes=[ctypes.c_void_p, ctypes.POINTER(ctypes.c_int)]
_lib.rtlsdr_get_tuner_gains.restype=ctypes.c_int
_lib.rtlsdr_reset_buffer.argtypes=[ctypes.c_void_p]
_lib.rtlsdr_cancel_async.argtypes=[ctypes.c_void_p]
_lib.rtlsdr_get_device_count.restype=ctypes.c_uint32
_lib.rtlsdr_get_device_usb_strings.argtypes=[ctypes.c_uint32, ctypes.c_char_p,
                                             ctypes.c_char_p, ctypes.c_char_p]
# The serial of the device a HANDLE actually opened -- the only check that ties an open to an identity
# (rtlsdr_get_device_usb_strings above takes an INDEX, i.e. a list position, and opens nothing).
_lib.rtlsdr_get_usb_strings.argtypes=[ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p]
CB = ctypes.CFUNCTYPE(None, ctypes.POINTER(ctypes.c_ubyte), ctypes.c_uint32, ctypes.c_void_p)
_lib.rtlsdr_read_async.argtypes=[ctypes.c_void_p, CB, ctypes.c_void_p,
                                 ctypes.c_uint32, ctypes.c_uint32]

def serial_of(index=0):
    m=ctypes.create_string_buffer(256); p=ctypes.create_string_buffer(256)
    s=ctypes.create_string_buffer(256)
    _lib.rtlsdr_get_device_usb_strings(index, m, p, s)
    return s.value.decode(errors="replace")

class WrongDevice(RuntimeError):
    """An open by serial could not be tied to that serial: absent, ambiguous, or the opened handle reads back another."""


def handle_serial(dev):
    """Serial read back from an OPENED handle (rtlsdr_get_usb_strings), or None if the read fails."""
    m, p, s = (ctypes.create_string_buffer(256) for _ in range(3))
    if _lib.rtlsdr_get_usb_strings(dev, m, p, s) != 0:
        return None
    return s.value.decode(errors="replace")


class _LibBackend:
    """The four librtlsdr calls open_by_serial needs, behind an interface the selftest can replace."""
    def count(self): return int(_lib.rtlsdr_get_device_count())
    def serial_at(self, i): return serial_of(i)
    def open(self, i):
        dev = ctypes.c_void_p()
        if _lib.rtlsdr_open(ctypes.byref(dev), int(i)) != 0:
            raise RuntimeError(f"rtlsdr_open({i}) failed (device busy, absent, or wedged)")
        return dev
    def readback(self, dev): return handle_serial(dev)
    def close(self, dev):
        try: _lib.rtlsdr_close(dev)
        except Exception: pass


def open_by_serial(serial, backend=None):
    """Open the dongle whose USB serial is `serial`; return (dev, index).  Raises WrongDevice.

    AN INDEX IS A POSITION, A SERIAL IS AN IDENTITY (2026-10-12).  librtlsdr's index is a position in libusb's device
    list, and the list moves when another dongle on the host is plugged, opened, closed or re-enumerated.  On MadHat,
    after BBG2 was added, bbgld's rtl-NANO1 worker -- holding NANO1's radiolock -- reopened by a stored index and
    captured from BBG2 for 8 minutes (pn511 eps +550 -> +3255 ppb, comb 15 dB instead of 45), with nothing erroring.
    The radiolock protected a NAME while the open went by POSITION.  So:
      1. resolve the index from the serial IMMEDIATELY before rtlsdr_open -- never cache it across opens;
      2. refuse if the serial is absent or matches more than one device (vendor-default serials: see radiolock);
      3. read the serial back from the OPENED handle and refuse on a mismatch.  Step 1 alone still loses the race
         between enumerating and opening (two libusb enumerations, another process in between); step 3 is what makes
         the open safe, so it is not optional.
    No retry on a mismatch: the caller decides whether to try again (bbgld retries on its next session).
    """
    b = backend or _LibBackend()
    n = b.count()
    hits = [i for i in range(n) if b.serial_at(i) == serial]
    if not hits:
        raise WrongDevice(f"serial {serial!r} not on the bus ({n} RTL devices)")
    if len(hits) > 1:
        raise WrongDevice(f"serial {serial!r} matches {len(hits)} devices (indices {hits}) -- not an identity; "
                          "give each dongle a unique serial (rtl_eeprom -s)")
    idx = hits[0]
    dev = b.open(idx)
    got = b.readback(dev)
    if got != serial:
        b.close(dev)
        raise WrongDevice(f"opened index {idx} for serial {serial!r} but the handle reads back {got!r} -- "
                          "the device list moved between enumeration and open; refusing")
    return dev, idx


class RetuneModeChange(RuntimeError):
    """retune() was asked to change the direct-sampling branch. Open a fresh Rtl instead."""


def _check_retune_mode(current, requested):
    """Refuse a branch change inside retune(). Pure, so it is testable without hardware.

    Separated from Rtl.retune so the guard can be FIRED on a constructed case -- a safeguard
    that exists and passes is not evidence, only one that has fired is.
    """
    if requested is None:
        return
    if int(requested) != int(current):
        raise RetuneModeChange(
            f"retune() refuses to change direct sampling {current} -> {int(requested)}. "
            "set_direct_sampling must precede the tune and the branch decides which gain "
            "stages apply, so changing it here would leave a half-configured device. "
            "Open a fresh Rtl(direct=%d) -- still one open per branch per run." % int(requested))


class Rtl:
    def __init__(self, index=0, rate=2.4e6, freq=10e6, direct=0, gain=None, agc=0, serial=None):
        # PREFER serial=.  Opening by index opens whatever sits at that list position NOW (see open_by_serial); it is kept
        # for single-dongle bench scripts, and the serial it actually got is recorded either way.
        if serial is not None:
            self.dev, self.index = open_by_serial(serial)
        else:
            self.dev=ctypes.c_void_p(); self.index=int(index)
            if _lib.rtlsdr_open(ctypes.byref(self.dev), index) != 0:
                raise RuntimeError("rtlsdr_open failed")
        self.serial = handle_serial(self.dev)
        self.serial_req = serial
        _lib.rtlsdr_set_sample_rate(self.dev, int(rate))
        # direct sampling BEFORE tuning: the mode changes what set_center_freq programs
        _lib.rtlsdr_set_direct_sampling(self.dev, int(direct))
        _lib.rtlsdr_set_center_freq(self.dev, int(freq))
        # SET THE GAIN CONFIGURATION UNCONDITIONALLY, including in direct-sampling mode.
        # The old code did this only for direct == 0, so a direct-sampling capture inherited
        # whatever gain mode and AGC state the device happened to hold -- neither set nor
        # recorded.  The tuner is bypassed when direct != 0, but the RTL2832U's digital AGC is
        # NOT, and it is the stage that can silently supply tens of dB.
        self.agc_req = int(agc)
        _lib.rtlsdr_set_agc_mode(self.dev, self.agc_req)       # write-only: no getter exists
        _lib.rtlsdr_set_tuner_gain_mode(self.dev, 1)           # manual, so nothing auto-ranges
        if direct == 0 and gain is not None:
            _lib.rtlsdr_set_tuner_gain(self.dev, int(round(gain*10)))
        self.rate=_lib.rtlsdr_get_sample_rate(self.dev)
        self.freq=_lib.rtlsdr_get_center_freq(self.dev)
        self.direct=_lib.rtlsdr_get_direct_sampling(self.dev)
        _rtl=ctypes.c_uint32(0); _tun=ctypes.c_uint32(0)
        self.xtal_hz=(float(_rtl.value)
                      if _lib.rtlsdr_get_xtal_freq(self.dev, ctypes.byref(_rtl),
                                                   ctypes.byref(_tun)) == 0 and _rtl.value
                      else None)
        self.tuner_xtal_hz=float(_tun.value) or None
        # Record the gain as a CONDITION, not as a request. The readback is a
        # cached echo (librtlsdr sets dev->gain = gain on success, 0 on failure),
        # so it is the caller's job to snap to a real tuner step first --
        # combcompress.py does. 24.0 dB is not an R820T2 step.
        self.gain=(_lib.rtlsdr_get_tuner_gain(self.dev)/10.0) if direct==0 else None
        self.gain_req=gain
        # RECORD THE OPERATING POINT, not just the request.  agc has no readback, so what is
        # recorded is what was COMMANDED -- say so, rather than implying a confirmation.
        self.conditions = {"serial": self.serial, "serial_requested": self.serial_req, "index": self.index,
                           "direct": self.direct, "rate_hz": self.rate, "freq_hz": self.freq,
                           "tuner_gain_db": self.gain, "tuner_gain_mode": "manual",
                           "agc_mode_commanded": self.agc_req,
                           "agc_mode_readback": "NOT AVAILABLE -- librtlsdr has no getter"}
    def close(self):
        try: _lib.rtlsdr_close(self.dev)
        except Exception: pass

    def retune(self, freq, direct=None):
        """Retune the ALREADY-OPEN handle. One open per RUN, not one per capture.

        WHY THIS EXISTS -- it is a reliability fix, not a convenience.  MEASURED 2026-09-27/28
        on NewHat: a dongle wedges (enumerates, answers control transfers, ZERO bulk
        transfers) after 2,000 / 2,550 / 3,400 opens on three occasions.  A geometric
        distribution with sd = mean fits all three from ONE per-open hazard of ~3.8e-4, and
        the DVB blacklist was installed and confirmed for the third, so the driver re-probe
        is not the cause.  **Recovery needs VBUS removal** -- USB unbind/bind and
        re-enumeration do NOT clear it, so the stuck state is in the RTL2832U's own
        endpoint/FIFO logic, and an unattended node cannot recover itself as wired.
        Cycling open/close per tune spends ~7 opens per cycle and so wedges in ~380 cycles;
        one open per run spends ~1 and pushes that out ~700x.  Whichever per-open step is
        the culprit, doing it two orders of magnitude less often is the deployment answer.

        ⚠ REFUSES A DIRECT-SAMPLING MODE CHANGE.  `set_direct_sampling` must precede the
        tune (the mode decides what `set_center_freq` programs), and changing branch also
        changes which gain stages are in play -- so a mode change here would hand back a
        half-configured device, which is the state RULE 2 exists to forbid.  Open a fresh
        `Rtl` per branch: that is still one open per branch per run, not one per capture.

        ⚠ THE READBACK IS A CACHED ECHO, NOT A CONFIRMATION.  `rtlsdr_get_center_freq`
        returns librtlsdr's stored `dev->freq`, so it echoes what was ACCEPTED, not what the
        hardware realised -- the same caveat this file already records for the gain.  The
        realised tune truncates onto the DDC grid `f_xtal / 2**22` (6.866 Hz at 28.8 MHz),
        so the true frequency comes from the crystal and `ddc_offset_hz`, never from here.
        Verify a retune loop FROM THE DATA; do not trust getter-agrees-with-setter.
        """
        _check_retune_mode(self.direct, direct)
        rc = _lib.rtlsdr_set_center_freq(self.dev, int(freq))
        if rc != 0:
            raise RuntimeError(f"rtlsdr_set_center_freq({int(freq)}) failed, rc={rc}")
        self.freq_req = int(freq)
        self.freq = _lib.rtlsdr_get_center_freq(self.dev)      # echo, see docstring
        self.n_retunes = getattr(self, "n_retunes", 0) + 1
        # UPDATE THE RECORDED OPERATING POINT.  Without this the conditions dict keeps the
        # freq from __init__ and every post-retune capture is filed under the wrong tune --
        # the "record the operating point beside every result" failure, made worse because
        # the record would look complete.
        self.conditions["freq_hz"] = self.freq
        self.conditions["freq_hz_requested"] = self.freq_req
        self.conditions["freq_hz_is_cached_echo"] = True
        self.conditions["n_retunes"] = self.n_retunes
        return self.freq

    def capture(self, nsamp, bufs=16, buflen=262144, settle=0.25,
                timeout_factor=4.0):
        """Return (iq complex64, report dict). report['clean'] is the verdict.

        CANCEL FROM A SEPARATE THREAD, NEVER FROM THE CALLBACK.
        The callback runs on libusb's own event thread. Calling
        rtlsdr_cancel_async() from inside it leaves transfers to drain and, above
        ~2^19 samples, does not stop the stream at all -- a request for 2^20 once
        delivered 118,226,944 samples and wedged the dongle (see the
        rtldirect-capture-runaway memory). librtlsdr's own tools cancel from a
        signal handler, i.e. off the callback thread, and that is what this does.

        Two further guards, because a runaway is silent and looks like a result:
          * a HARD DEADLINE proportional to the requested duration, so an
            unresponsive cancel can never stream unbounded;
          * the callback does ONE copy (ctypes.string_at) into a list, instead of
            three copies into a growing bytearray, so it cannot become the reason
            the event loop falls behind.
        """
        import threading
        need=nsamp*2
        chunks=[]
        st={"n":0,"t0":None,"t1":None,"lens":set(),"short":0,"total":0,
            "settle_until":None,"hit":False,"forced":False}
        _lib.rtlsdr_reset_buffer(self.dev)
        t_start=time.time()
        st["settle_until"]=t_start+settle
        enough=threading.Event()

        def _cb(buf, blen, ctx):
            now=time.time()
            if now < st["settle_until"]:
                return                      # discard the first moments after reset
            if st["t0"] is None: st["t0"]=now
            st["t1"]=now; st["n"]+=1
            n=int(blen)
            st["lens"].add(n)
            if n != buflen: st["short"]+=1
            chunks.append(ctypes.string_at(buf, n))
            st["total"]+=n
            if st["total"] >= need and not st["hit"]:
                st["hit"]=True
                enough.set()                # DO NOT cancel here

        def _canceller():
            # Deadline covers settle + the requested span with generous slack, so a
            # cancel that does not take cannot stream forever.
            deadline=t_start+settle+(nsamp/float(self.rate))*timeout_factor+2.0
            while not enough.is_set():
                if time.time()>deadline:
                    st["forced"]=True
                    break
                time.sleep(0.002)
            # Retry: a cancel issued before read_async marks itself RUNNING is a
            # no-op, and then nothing would ever stop the stream.
            for _ in range(50):
                _lib.rtlsdr_cancel_async(self.dev)
                time.sleep(0.02)
                if not th_alive[0]:
                    break

        th_alive=[True]
        th=threading.Thread(target=_canceller, daemon=True)
        cb=CB(_cb)
        th.start()
        _lib.rtlsdr_read_async(self.dev, cb, None, bufs, buflen)
        th_alive[0]=False
        th.join(timeout=2.0)

        raw=b"".join(chunks)
        got=len(raw)//2
        rep={"requested":nsamp,"received":got,"callbacks":st["n"],
             "buffer_lengths":sorted(st["lens"]),"short_buffers":st["short"],
             "forced_deadline":st["forced"]}
        if st["t0"] and st["t1"] and st["t1"]>st["t0"] and got>0:
            span=st["t1"]-st["t0"]
            expect=span*self.rate
            delivered=got - (buflen//2)
            rep["elapsed_s"]=span
            rep["implied_rate"]=delivered/span if span>0 else float("nan")
            rep["rate_error_ppm"]=(rep["implied_rate"]/self.rate-1)*1e6
            rep["missing_estimate"]=expect-delivered
        # A forced deadline means the cancel did not take: the block is suspect
        # even if every other check passes, so it can never read as clean.
        rep["clean"]=(got>=nsamp and st["short"]==0 and not st["forced"]
                      and abs(rep.get("rate_error_ppm",1e9))<5000)
        if got<nsamp: return None, rep
        a=np.frombuffer(raw[:need], dtype=np.uint8).astype(np.float32)
        x=((a[0::2]-127.5)+1j*(a[1::2]-127.5)).astype(np.complex64)/127.5
        return x, rep

def _selftest():
    """Fire open_by_serial on constructed device lists; no hardware."""
    class Fake:
        def __init__(self, at_enum, at_open=None):
            self.at_enum, self.at_open = list(at_enum), list(at_open if at_open is not None else at_enum)
            self.opened, self.closed = [], []
        def count(self): return len(self.at_enum)
        def serial_at(self, i): return self.at_enum[i]
        def open(self, i): self.opened.append(i); return ("dev", self.at_open[i])
        def readback(self, dev): return dev[1]
        def close(self, dev): self.closed.append(dev)
    def refuses(f, word):
        try: f()
        except WrongDevice as e:
            assert word in str(e), e; return True
        raise AssertionError("did not refuse")
    # (a) THE INCIDENT, constructed: a worker resolved NANO1 -> index 0 at start; BBG2 then appears ahead of it in the list.
    stale_index = 0
    moved = Fake(["BBG2", "NANO1"])
    assert moved.readback(moved.open(stale_index)) == "BBG2"      # the old open-by-stored-index lands on the WRONG dongle
    dev, idx = open_by_serial("NANO1", Fake(["BBG2", "NANO1"]))   # open-by-serial follows the identity
    assert idx == 1 and dev[1] == "NANO1", (dev, idx)
    # (b) the list moves BETWEEN enumeration and open: resolve says index 0 is NANO1, but index 0 opens BBG2 -> refuse, close
    f = Fake(["NANO1", "BBG2"], at_open=["BBG2", "NANO1"])
    assert refuses(lambda: open_by_serial("NANO1", f), "reads back") and f.closed == [("dev", "BBG2")], f.closed
    # (c) absent, and (d) ambiguous (two vendor-default serials) -> refuse without opening anything
    f = Fake(["BBG2"]); assert refuses(lambda: open_by_serial("NANO1", f), "not on the bus") and f.opened == []
    f = Fake(["00000001", "00000001"]); assert refuses(lambda: open_by_serial("00000001", f), "matches 2") and f.opened == []
    # (e) a handle whose serial cannot be read back is not trusted either
    f = Fake(["NANO1"], at_open=[None]); assert refuses(lambda: open_by_serial("NANO1", f), "reads back")
    # (f) COMPLIANT case passes unchanged (a check that fires on compliant input is worse than none)
    dev, idx = open_by_serial("BBG2", Fake(["NANO1", "BBG2", "BBG0"])); assert idx == 1 and dev[1] == "BBG2"
    print("rtldirect selftest OK -- stored index opens the wrong dongle after the list moves; open_by_serial follows the "
          "serial, refuses a mid-race mismatch (and closes it), an absent, an ambiguous and an unreadable serial, and passes "
          "the compliant case")


if __name__ == "__main__":
    import sys
    # Intercept BEFORE any hardware work: `--help` must never open a dongle (CLAUDE.md, rspgain.py 2026-09-24).
    if any(x in ("-h", "--help") for x in sys.argv[1:]):
        print("usage: rtldirect.py [--selftest] | [direct rate nsamp reps]   (the second form OPENS dongle index 0)"); sys.exit(0)
    if "--selftest" in sys.argv[1:]:
        _selftest(); sys.exit(0)
    direct=int(sys.argv[1]) if len(sys.argv)>1 else 2
    rate=float(sys.argv[2]) if len(sys.argv)>2 else 2.4e6
    n=int(sys.argv[3]) if len(sys.argv)>3 else 1<<18
    reps=int(sys.argv[4]) if len(sys.argv)>4 else 5
    print(f"  dongle serial: {serial_of(0)!r}")
    r=Rtl(0, rate=rate, freq=10e6, direct=direct, gain=40.2)
    print(f"  rate {r.rate} Hz  freq {r.freq} Hz  direct_sampling={r.direct}")
    try:
        for i in range(reps):
            x, rep = r.capture(n)
            ok = "CLEAN" if rep["clean"] else "SUSPECT"
            print(f"   rep {i}: {ok}  got {rep['received']}/{rep['requested']}  "
                  f"cbs {rep['callbacks']}  lens {rep['buffer_lengths']}  "
                  f"short {rep['short_buffers']}  "
                  f"rate err {rep.get('rate_error_ppm', float('nan')):+.1f} ppm  "
                  f"mean|x| {np.abs(x).mean():.4f}" if x is not None else
                  f"   rep {i}: FAILED {rep}")
    finally:
        r.close()
