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
CB = ctypes.CFUNCTYPE(None, ctypes.POINTER(ctypes.c_ubyte), ctypes.c_uint32, ctypes.c_void_p)
_lib.rtlsdr_read_async.argtypes=[ctypes.c_void_p, CB, ctypes.c_void_p,
                                 ctypes.c_uint32, ctypes.c_uint32]

def serial_of(index=0):
    m=ctypes.create_string_buffer(256); p=ctypes.create_string_buffer(256)
    s=ctypes.create_string_buffer(256)
    _lib.rtlsdr_get_device_usb_strings(index, m, p, s)
    return s.value.decode(errors="replace")

class Rtl:
    def __init__(self, index=0, rate=2.4e6, freq=10e6, direct=0, gain=None, agc=0):
        self.dev=ctypes.c_void_p()
        if _lib.rtlsdr_open(ctypes.byref(self.dev), index) != 0:
            raise RuntimeError("rtlsdr_open failed")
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
        self.conditions = {"direct": self.direct, "rate_hz": self.rate, "freq_hz": self.freq,
                           "tuner_gain_db": self.gain, "tuner_gain_mode": "manual",
                           "agc_mode_commanded": self.agc_req,
                           "agc_mode_readback": "NOT AVAILABLE -- librtlsdr has no getter"}
    def close(self):
        try: _lib.rtlsdr_close(self.dev)
        except Exception: pass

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

if __name__ == "__main__":
    import sys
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
