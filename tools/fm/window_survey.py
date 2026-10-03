#!/usr/bin/env python3
"""Find the best 2.048 MHz window for a multi-station pilot comparison.

90.9 (5 kW, ~2 miles) desenses the front end. The R820T has a tunable RF
preselector, so tuning away from it should permit more gain. This measures, per
candidate window, the highest gain that does not clip and how many channels clear
a usable-SNR threshold at that gain.
"""
import argparse, os, signal, subprocess, sys
import numpy as np

FS, SETTLE, NPERSEG = 2048000, 1 << 17, 4096
USABLE, CHAN_BW, DC_NOTCH = 1.6e6, 100e3, 15e3

def capture(fc, nsamp, gain, dev=0):
    nbytes = 2 * int(nsamp + SETTLE)
    pr = subprocess.Popen(["rtl_sdr", "-d", str(dev), "-f", str(int(fc)),
                           "-s", str(FS), "-g", str(gain), "-"],
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        buf = bytearray()
        while len(buf) < nbytes:
            b = pr.stdout.read(min(1 << 20, nbytes - len(buf)))
            if not b: break
            buf += b
    finally:
        try:
            pr.send_signal(signal.SIGINT); pr.wait(timeout=5)
        except Exception:
            try: pr.kill(); pr.wait(timeout=5)
            except Exception: pass
        try: pr.stdout.close()
        except Exception: pass
    raw = np.frombuffer(bytes(buf), dtype=np.uint8)
    if raw.size < 2 * (SETTLE + 4096):
        raise RuntimeError(f"short capture at {fc/1e6:.1f}")
    raw = raw[2 * SETTLE:]; raw = raw[: 2 * (raw.size // 2)]
    clip = float(np.mean((raw <= 1) | (raw >= 254)))
    iq = (raw.astype(np.float32) - 127.5) / 127.5
    return iq[0::2] + 1j * iq[1::2], clip

def welch(x, nperseg=NPERSEG):
    w = np.hanning(nperseg); step = nperseg // 2
    nseg = max(1, (len(x) - nperseg) // step + 1)
    acc = np.zeros(nperseg)
    for i in range(nseg):
        s = x[i*step:i*step+nperseg]
        if len(s) < nperseg: break
        acc += np.abs(np.fft.fft(s * w)) ** 2
    acc /= nseg * (FS * (w**2).sum())
    return np.fft.fftshift(np.fft.fftfreq(nperseg, 1/FS)), np.fft.fftshift(acc)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--centers", default="")
    p.add_argument("--thresh", type=float, default=15.0, help="usable SNR dB")
    p.add_argument("--dev", type=int, default=0)
    a = p.parse_args()

    gains = [float(g) for g in subprocess.run(["rtl_test","-t"], capture_output=True,
             timeout=30).stderr.decode().split("Supported gain values")[1]
             .split(":")[1].split("\n")[0].split()]
    gains = [g for g in gains if g > 0]     # 0 == AGC

    if a.centers:
        centers = [float(c)*1e6 for c in a.centers.split(",")]
    else:
        centers = [88.9, 92.5, 94.5, 96.5, 98.5, 100.5, 102.5, 104.5, 106.5]
        centers = [c*1e6 for c in centers]

    print(f"usable-SNR threshold {a.thresh:.0f} dB; 8 channels fit per 1.6 MHz window\n")
    print(f"  {'centre':>8} {'gain':>6} {'clip%':>7} {'floor':>8} {'usable':>7}   channels")
    print("  " + "-"*76)
    best = None
    for fc in centers:
        gsel, gclip = gains[0], 1.0
        for g in gains:                      # highest gain that stays clean
            try: _, c = capture(fc, 1 << 17, g, a.dev)
            except Exception: break
            if c <= 1e-4: gsel, gclip = g, c
            else: break
        try:
            x, clip = capture(fc, int(0.5*FS), gsel, a.dev)
        except Exception as e:
            print(f"  {fc/1e6:8.1f}  capture failed: {e}"); continue
        off, psd = welch(x)
        keep = (np.abs(off) <= USABLE/2) & (np.abs(off) >= DC_NOTCH)
        F, P = fc + off[keep], psd[keep]
        floor = np.percentile(P, 10)
        lo = (fc - USABLE/2 - 87.9e6) / 200e3
        chans = [87.9e6 + 200e3*k for k in range(int(np.ceil(lo)), int(np.ceil(lo))+9)]
        good = []
        for f0 in chans:
            m = np.abs(F - f0) <= CHAN_BW
            if m.sum() < 8: continue
            pw = np.trapezoid(P[m], F[m]) if hasattr(np,"trapezoid") else np.trapz(P[m],F[m])
            snr = 10*np.log10(max(pw - floor*2*CHAN_BW, 1e-30)/(floor*2*CHAN_BW))
            if snr >= a.thresh: good.append((f0/1e6, snr))
        print(f"  {fc/1e6:8.1f} {gsel:6.1f} {gclip*100:7.4f} "
              f"{10*np.log10(floor):8.1f} {len(good):7d}   "
              + " ".join(f"{f:.1f}({s:.0f})" for f, s in good))
        if best is None or len(good) > len(best[1]):
            best = (fc, good, gsel)
    if best:
        print(f"\n  BEST: centre {best[0]/1e6:.1f} MHz at gain {best[2]} dB with "
              f"{len(best[1])} usable stations")
        print(f"  --fc {best[0]:.0f} --stations "
              + ",".join(f"{f*1e6:.0f}" for f, _ in best[1]))
    return 0

if __name__ == "__main__":
    sys.exit(main())
