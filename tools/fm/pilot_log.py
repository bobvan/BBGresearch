#!/usr/bin/env python3
"""Long-duration 19 kHz pilot phase logger for ADEV/TDEV.

Streams continuously and processes online (no raw storage -- an hour at
2.048 MS/s would be 14.7 GB). The heavy full-FFT channeliser used earlier cannot
keep up in real time, so this uses a polyphase decimator (upfirdn computes only
the samples it keeps, ~8x cheaper than filtering then discarding).

Writes one CSV row per second, flushed immediately, so a crash still leaves a
usable series. Filter and demodulator state carry across blocks, so phase is
continuous over the whole run.
"""
import argparse, os, signal, subprocess, sys, time
import numpy as np
from scipy.signal import firwin, upfirdn

FS     = 2048000
DEC    = 8
CH_FS  = FS // DEC          # 256000
NTAPS  = 129                # NTAPS-1 = 128, divisible by DEC -> exact alignment
CUTOFF = 110e3
PILOT  = 19000.0
SETTLE = 1 << 19

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--fc", type=float, required=True)
    p.add_argument("--stations", required=True)
    p.add_argument("--gain", type=float, required=True)
    p.add_argument("--dur", type=float, required=True, help="seconds")
    p.add_argument("--out", required=True)
    p.add_argument("--dev", type=int, default=0)
    a = p.parse_args()

    freqs = [float(x) for x in a.stations.split(",")]
    offs  = [f - a.fc for f in freqs]
    names = [f"{f/1e6:.1f}" for f in freqs]
    for o in offs:
        assert abs(o - round(o)) < 1e-9 and abs(o) < FS/2 - 150e3, f"bad offset {o}"

    h = firwin(NTAPS, CUTOFF, fs=FS).astype(np.float32)
    t1 = np.arange(FS, dtype=np.float64) / FS
    mixers = [np.exp(-2j*np.pi*o*t1).astype(np.complex64) for o in offs]
    # 19000 Hz is an exact integer number of cycles per 1 s block at CH_FS,
    # so this reference repeats block to block and phase stays continuous.
    n_ch = np.arange(CH_FS, dtype=np.float64)
    pref = np.exp(-2j*np.pi*PILOT*n_ch/CH_FS)
    win  = np.hanning(CH_FS)

    tails = [np.zeros(NTAPS-1, np.complex64) for _ in freqs]
    lastz = [None]*len(freqs)
    snr_cache = [float('nan')]*len(freqs)

    cmd = ["rtl_sdr","-d",str(a.dev),"-f",str(int(a.fc)),"-s",str(FS),
           "-g",str(a.gain),"-"]
    # Keep stderr: librtlsdr reports "lost at least N bytes" there when the
    # reader falls behind. Discarding it hides sample drops that would silently
    # break phase continuity.
    errlog = open(a.out + ".rtlerr", "wb")
    pr = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=errlog)
    nbytes = 2*FS
    t0 = time.time()
    nsec = 0
    try:
        # discard settle
        got = 0
        while got < 2*SETTLE:
            b = pr.stdout.read(2*SETTLE - got)
            if not b: raise RuntimeError("rtl_sdr died in settle")
            got += len(b)

        fh = open(a.out, "w")
        fh.write("sec," + ",".join(f"ph_{n},amp_{n},snr_{n}" for n in names) + "\n")
        fh.flush()

        while nsec < int(a.dur):
            buf = bytearray()
            while len(buf) < nbytes:
                b = pr.stdout.read(nbytes - len(buf))
                if not b:
                    print(f"stream ended at {nsec} s", flush=True); raise SystemExit
                buf += b
            raw = np.frombuffer(bytes(buf), dtype=np.uint8)
            x = (raw.astype(np.float32) - 127.5)/127.5
            blk = (x[0::2] + 1j*x[1::2]).astype(np.complex64)

            row = [str(nsec)]
            for i in range(len(freqs)):
                xm = blk * mixers[i]
                xe = np.concatenate([tails[i], xm])
                y  = upfirdn(h, xe, 1, DEC)
                z  = y[NTAPS//DEC : NTAPS//DEC + CH_FS].astype(np.complex64)
                tails[i] = xm[-(NTAPS-1):]
                if len(z) < CH_FS:
                    z = np.pad(z, (0, CH_FS-len(z)))
                prev = lastz[i] if lastz[i] is not None else z[0]
                zz = np.concatenate([[prev], z])
                lastz[i] = z[-1]
                mpx = np.angle(zz[1:]*np.conj(zz[:-1])).astype(np.float64)
                mpx -= mpx.mean()
                zc = np.dot(mpx, pref)/CH_FS
                # Pilot-line SNR costs a 256k FFT per station; at 4 stations that
                # alone put the loop at 0.98x realtime, which would slowly overrun
                # the pipe and drop samples. Sample it every 10 s instead.
                if nsec % 10 == 0:
                    S = np.abs(np.fft.rfft(mpx*win))**2
                    k = int(round(PILOT*CH_FS/CH_FS/(CH_FS/len(mpx))/1.0))
                    fm = np.fft.rfftfreq(len(mpx), 1/CH_FS)
                    k = int(np.argmin(np.abs(fm-PILOT)))
                    near = (np.abs(fm-PILOT)>300)&(np.abs(fm-PILOT)<3000)
                    snr = 10*np.log10(S[k]/np.median(S[near])) if near.any() else float("nan")
                    snr_cache[i] = snr
                else:
                    snr = snr_cache[i]
                row += [f"{np.angle(zc):.9f}", f"{np.abs(zc):.7f}", f"{snr:.2f}"]
            fh.write(",".join(row)+"\n"); fh.flush()
            nsec += 1
            if nsec % 60 == 0:
                el = time.time()-t0
                print(f"  {nsec} s logged, wall {el:.0f} s, realtime factor "
                      f"{nsec/el:.2f}x", flush=True)
    finally:
        try:
            pr.send_signal(signal.SIGINT); pr.wait(timeout=5)
        except Exception:
            try: pr.kill(); pr.wait(timeout=5)
            except Exception: pass
        try: pr.stdout.close()
        except Exception: pass
        try: fh.close()
        except Exception: pass
        try: errlog.close()
        except Exception: pass
    print(f"done: {nsec} s -> {a.out}", flush=True)

if __name__ == "__main__":
    sys.exit(main())
