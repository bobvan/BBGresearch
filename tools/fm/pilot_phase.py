#!/usr/bin/env python3
"""
BBGresearch - 19 kHz stereo-pilot phase tracking of two FM stations at once.

Why the pilot and not the RF carrier: wideband FM has no recoverable residual
carrier (J0(beta) with beta ~ 5-50 on programme audio averages to ~0; measured
line/pedestal was 3-5 dB, i.e. nothing). The 19 kHz stereo pilot, by contrast,
is continuous, unmodulated, constant-amplitude, and held to +/-2 Hz by
47 CFR 73.322 -- and it is derived from the station's own frequency reference.

Receiver-clock cancellation still holds. Our assumed sample rate is nominal
while the true rate is FS*(1+eps); a true 19 kHz pilot therefore appears at
19000*(1-eps). eps is common to both stations (one dongle, one clock), so the
DIFFERENCE of the two pilot phases is independent of the receiver TCXO.

Chain per 1 s block: one full FFT -> per-station spectral slice -> ifft (exact
brick-wall channeliser, no aliasing) -> FM discriminator -> single-frequency
DFT at 19 kHz.
"""
import argparse, os, subprocess, sys
import numpy as np

FS     = 2048000
SETTLE = 1 << 19
M      = 262144          # channeliser slice width in 1 Hz bins -> 262144 Hz rate
PILOT  = 19000.0
EDGE   = 512             # discard per block edge after ifft

def capture_to_file(fc, gain, dur, path, dev=0, ppm=0):
    nbytes = 2 * (int(FS * dur) + SETTLE)
    cmd = ["rtl_sdr", "-d", str(dev), "-f", str(int(fc)), "-s", str(int(FS)),
           "-g", str(gain)] + (["-p", str(int(ppm))] if ppm else []) + ["-"]
    pr = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    got = 0
    try:
        with open(path, "wb") as fh:
            while got < nbytes:
                b = pr.stdout.read(min(1 << 22, nbytes - got))
                if not b: break
                fh.write(b); got += len(b)
    finally:
        pr.kill()
        try: pr.stdout.close()
        except Exception: pass
        pr.wait(timeout=10)
    if got < nbytes:
        raise RuntimeError(f"short capture {got}/{nbytes}")

def blocks(path, nblk):
    with open(path, "rb") as fh:
        fh.seek(2 * SETTLE)
        for _ in range(nblk):
            raw = np.frombuffer(fh.read(2 * FS), dtype=np.uint8)
            if raw.size < 2 * FS: return
            x = (raw.astype(np.float32) - 127.5) / 127.5
            yield (x[0::2] + 1j * x[1::2]).astype(np.complex64)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--fc", type=float, default=90.5e6)
    p.add_argument("--stations", default="90.1e6,90.9e6")
    p.add_argument("--dur", type=float, default=30)
    p.add_argument("--gain", type=float, default=49.6)
    p.add_argument("--dev", type=int, default=0)
    p.add_argument("--raw", default="/tmp/pp_raw.bin")
    p.add_argument("--png", default="pilot_phase.png")
    p.add_argument("--csv", default="pilot_phase.csv")
    p.add_argument("--ref", type=int, default=0,
                   help="index of the reference station for differentials")
    a = p.parse_args()

    freqs = [float(x) for x in a.stations.split(",")]
    offs  = [f - a.fc for f in freqs]
    names = [f"{f/1e6:.1f}" for f in freqs]
    nblk  = int(a.dur)
    fs_ch = float(M)                      # channelised rate = M bins * 1 Hz

    print(f"tuner {a.fc/1e6:.3f} MHz, gain {a.gain} dB, {nblk} x 1 s")
    print(f"stations {', '.join(names)} MHz; channelised to {fs_ch/1e3:.1f} kHz")
    print(f"capturing {2*(FS*nblk+SETTLE)/1e6:.0f} MB ...")
    capture_to_file(a.fc, a.gain, a.dur + 1, a.raw, a.dev)
    print("  capture done\n")

    idx = [((np.arange(-M // 2, M // 2) + int(round(o))) % FS) for o in offs]
    n_ch = np.arange(M - 2 * EDGE - 1, dtype=np.float64)
    mixp = np.exp(-2j * np.pi * PILOT * n_ch / fs_ch)
    nsamp_used = len(n_ch)

    ph  = [[] for _ in freqs]
    amp = [[] for _ in freqs]
    snr = [[] for _ in freqs]
    spec_acc = [None] * len(freqs)

    for b, blk in enumerate(blocks(a.raw, nblk)):
        S = np.fft.fft(blk)
        for i in range(len(freqs)):
            ch = np.fft.ifft(np.fft.ifftshift(S[idx[i]]))
            ch = ch[EDGE:M - EDGE]
            mpx = np.angle(ch[1:] * np.conj(ch[:-1])).astype(np.float64)  # FM demod
            mpx -= mpx.mean()
            # pilot phase by direct single-frequency DFT
            z = np.dot(mpx, mixp) / nsamp_used
            ph[i].append(np.angle(z)); amp[i].append(np.abs(z))
            # pilot line vs local MPX noise, for an honest quality number
            Sm = np.abs(np.fft.rfft(mpx * np.hanning(len(mpx)))) ** 2
            fm = np.fft.rfftfreq(len(mpx), 1 / fs_ch)
            k = np.argmin(np.abs(fm - PILOT))
            near = (np.abs(fm - PILOT) > 300) & (np.abs(fm - PILOT) < 3000)
            snr[i].append(10 * np.log10(Sm[k] / np.median(Sm[near])))
            if spec_acc[i] is None: spec_acc[i] = Sm
            else: spec_acc[i] += Sm
        if (b + 1) % 10 == 0:
            print(f"  block {b+1}/{nblk}")
    os.unlink(a.raw)

    nsec = len(ph[0])
    if nsec < 4:
        print("ERROR: too few blocks"); return 1
    ph  = np.array([np.unwrap(x) for x in ph])
    amp = np.array(amp); snr = np.array(snr)
    ts  = np.arange(nsec)

    print()
    for i, n in enumerate(names):
        print(f"  {n} MHz: pilot line {snr[i].mean():5.1f} dB above local MPX noise, "
              f"mean |z| {amp[i].mean():.5f}")
    if np.any(snr.mean(axis=1) < 10):
        print("\n  !! WARNING: weak pilot on at least one station "
              "(mono programme, or too little signal).")

    ref = min(a.ref, len(freqs) - 1)
    diffs = [np.unwrap(ph[i] - ph[ref]) if i != ref else None
             for i in range(len(freqs))]

    print(f"\n  per-station pilot offsets (each still contains the common "
          f"receiver clock error):")
    print(f"  {'station':>9} {'offset mHz':>12} {'ppm':>10} {'scatter deg':>12} "
          f"{'pilot dB':>9}")
    print("  " + "-" * 56)
    rate = {}
    for i, n in enumerate(names):
        fit = np.polyfit(ts, ph[i], 1)
        rms = np.degrees(np.std(ph[i] - np.polyval(fit, ts)))
        df  = fit[0] / (2 * np.pi)
        rate[i] = df
        print(f"  {n:>9} {df*1e3:+12.2f} {df/PILOT*1e6:+10.3f} {rms:12.2f} "
              f"{snr[i].mean():9.1f}")

    print(f"\n  DIFFERENTIAL vs {names[ref]} MHz (receiver clock cancels exactly):")
    print(f"  {'station':>9} {'d-rate mHz':>12} {'d-rate ppm':>12} "
          f"{'scatter deg':>12} {'ns @19kHz':>11}")
    print("  " + "-" * 60)
    for i, n in enumerate(names):
        if i == ref: continue
        d = diffs[i]
        fit = np.polyfit(ts, d, 1); df = fit[0] / (2 * np.pi)
        rms = np.degrees(np.std(d - np.polyval(fit, ts)))
        print(f"  {n:>9} {df*1e3:+12.2f} {df/PILOT*1e6:+12.3f} {rms:12.2f} "
              f"{rms/360/PILOT*1e9:11.1f}")

    # Are any two stations locked to a common reference?
    print(f"\n  pairwise rate differences (ppm) -- near-zero => common reference:")
    hdr = "  " + " " * 9 + "".join(f"{n:>10}" for n in names)
    print(hdr); print("  " + "-" * (9 + 10 * len(names)))
    for i, ni in enumerate(names):
        row = f"  {ni:>9}"
        for j in range(len(names)):
            row += "         ." if i == j else \
                   f"{(rate[j]-rate[i])/PILOT*1e6:>10.3f}"
        print(row)
    diff = diffs[1] if len(freqs) > 1 and ref == 0 else None

    with open(a.csv, "w") as fh:
        fh.write("sec," + ",".join(f"phase_deg_{n},snr_db_{n}" for n in names)
                 + (",diff_deg\n" if diff is not None else "\n"))
        for s in range(nsec):
            fh.write(f"{s}," + ",".join(f"{np.degrees(ph[i][s]):.4f},{snr[i][s]:.2f}"
                                        for i in range(len(freqs)))
                     + (f",{np.degrees(diff[s]):.4f}\n" if diff is not None else "\n"))
    print(f"\n  CSV -> {os.path.abspath(a.csv)}")

    try:
        import matplotlib; matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(3, 1, figsize=(11, 10))
        fmax = np.fft.rfftfreq(len(mpx), 1 / fs_ch)
        for i, n in enumerate(names):
            ax[0].plot(fmax / 1e3, 10 * np.log10(spec_acc[i] / nsec + 1e-30),
                       lw=.6, label=f"{n} MHz")
        ax[0].axvline(19, color="#c0392b", ls="--", lw=1, label="19 kHz pilot")
        ax[0].set_xlim(0, 60); ax[0].set_xlabel("MPX baseband (kHz)")
        ax[0].set_ylabel("dB"); ax[0].legend(fontsize=8); ax[0].grid(alpha=.3)
        ax[0].set_title("Demodulated MPX spectrum - pilot at 19 kHz, "
                        "stereo subcarrier at 38 kHz, RDS at 57 kHz")
        for i, n in enumerate(names):
            ax[1].plot(ts, np.degrees(ph[i]), lw=1.2, label=f"{n} MHz")
        ax[1].set_ylabel("pilot phase (deg)"); ax[1].legend(fontsize=8)
        ax[1].grid(alpha=.3); ax[1].set_xlabel("seconds")
        ax[1].set_title("19 kHz pilot phase (includes receiver sample-clock drift)")
        if diff is not None:
            ax[2].plot(ts, np.degrees(diff), lw=1.2, color="#c0392b")
        ax[2].set_ylabel("difference (deg)"); ax[2].set_xlabel("seconds")
        ax[2].grid(alpha=.3)
        ax[2].set_title("Station A - station B: receiver TCXO cancels")
        fig.tight_layout(); fig.savefig(a.png, dpi=130)
        print(f"  PNG -> {os.path.abspath(a.png)}")
    except Exception as e:
        print(f"  (plot skipped: {e})")
    return 0

if __name__ == "__main__":
    sys.exit(main())
