#!/usr/bin/env python3
"""How late is the FIRST SAMPLE after bbgld's session t_start?  Replicates bbgld_radio._session's order on one dongle:
t_start = time.time(); set_center_freq; (set gain); reset_buffer; read_async(4 x 64 KiB).  Per callback k: t_cb_k - N_k/fs
(N_k = samples delivered INCLUDING this callback's buffer -- a callback fires only after its buffer has filled, so
counting only the samples BEFORE it bounds sample 0 one buffer (16 ms) late; CORRECTED 2026-10-08 after the lead caught it; the
first 2026-10-08 run's absolute lags 47.8 / 88.0 ms are therefore 31.8 / 72.0 ms; differences and scatter are unaffected) bounds sample-0's arrival plus USB latency from above; its MIN over
callbacks is the best estimate of when sample 0 was taken (+ a fixed latency).  Reports (that - t_start) per session.
Usage: sessionlag.py <serial> [sessions] [fc_hz]"""
import sys, os, time, threading, ctypes, json, statistics as st
sys.path.insert(0, os.path.expanduser("~/bbg/dev/tools"))
from radiolock import radio
from rtldirect import Rtl, serial_of, _lib
SER = sys.argv[1]; NS = int(sys.argv[2]) if len(sys.argv) > 2 else 30; FC = float(sys.argv[3]) if len(sys.argv) > 3 else 30.048e6
RATE = 2.048e6; BUFS, BUFLEN = 4, 65536; PER = BUFLEN // 2
idx = {serial_of(i): i for i in range(_lib.rtlsdr_get_device_count())}[SER]
CB = ctypes.CFUNCTYPE(None, ctypes.POINTER(ctypes.c_ubyte), ctypes.c_uint32, ctypes.c_void_p)
rows = []
with radio("caleb", "session start-lag measurement (bbgld t_start replica)", device="rtl-" + SER):
    r = Rtl(index=idx, rate=RATE, freq=FC, direct=0, gain=None)          # open once, like bbgld (open-once-retune)
    try:
        for s in range(NS):
            cbt = []; st_ = {"n": 0}
            def _cb(buf, blen, ctx):
                st_["n"] += int(blen) // 2; cbt.append((time.time(), st_["n"]))   # count INCLUDING this buffer (lead, 10-08)
            cb = CB(_cb)
            t_start = time.time()                                            # bbgld_radio line 270
            _lib.rtlsdr_set_center_freq(r.dev, int(FC + (s % 2) * 1e6))      # alternate so it really retunes
            _lib.rtlsdr_set_tuner_gain_mode(r.dev, 1); _lib.rtlsdr_set_tuner_gain(r.dev, 297 if s % 2 else 166); _lib.rtlsdr_reset_buffer(r.dev)
            def stopper():
                while st_["n"] < 40 * PER: time.sleep(0.005)
                _lib.rtlsdr_cancel_async(r.dev)
            th = threading.Thread(target=stopper, daemon=True); th.start()
            _lib.rtlsdr_read_async(r.dev, cb, None, BUFS, BUFLEN); th.join(2)
            est = min(t - n / RATE for t, n in cbt)                           # sample-0 time + fixed latency (upper-bounded)
            first = cbt[0][0] - t_start
            rows.append({"lag_ms": (est - t_start) * 1e3, "first_cb_ms": first * 1e3})
            time.sleep(0.2)
    finally:
        r.close()
lag = [x["lag_ms"] for x in rows]; fc = [x["first_cb_ms"] for x in rows]
print("  %d sessions on %s: sample-0 (+latency) after t_start: median %.1f ms, min %.1f, max %.1f, sd %.1f; first callback median %.1f ms" %
      (len(lag), SER, st.median(lag), min(lag), max(lag), st.pstdev(lag), st.median(fc)))
print("  per session (ms):", " ".join("%.0f" % v for v in lag))
print("  ATSC field = 24.2 ms; spread in fields: %.2f" % ((max(lag) - min(lag)) / 24.2))
json.dump(rows, open(os.path.expanduser("~/combprove/sessionlag-%s-%s.json" % (SER, time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()))), "w"))
